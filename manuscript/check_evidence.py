#!/usr/bin/env python3
"""Cross-check frozen evidence without invoking Kani or modifying input files."""
import argparse
import csv
import hashlib
import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
REPLAY = REPO / "kani-replay"
TARGET = REPLAY / "results/addendum-02"
PHASE_0B = REPO / "docs/decision-relevant-assurance-phase-0b"
SENTINEL = "slice::verify::align_to_from_u16::align_to_u8"
PASS_A = {"G", "GP"}
FAIL_A = {"O", "P"}
DOMAIN = "REQUIRED_DOMAIN"
ADMISSION = "ADMISSIBLE_DOMAIN"
NONEMPTY = "POST_NONEMPTY"
EDITS = {
    "O": "", "P": "P", "G": "G", "GP": "GP", "E": "E", "PE": "PE",
    "GE": "GE", "GPE": "GPE", "D": "D", "DP": "DP", "DE-old": "DE",
    "DE": "DPE", "I": "I",
}


def read_json(path):
    return json.loads(path.read_text())


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify_manifest(base, filename, archived_versions=None):
    rows = (base / filename).read_text().splitlines()
    for row in rows:
        expected, name = row.split(maxsplit=1)
        path = (archived_versions or {}).get(name, base / name)
        assert digest(path.read_bytes()) == expected, path
    return len(rows)


def property_status(raw, property_id):
    for block in re.split(r"(?m)^Check \d+: ", raw)[1:]:
        if block.splitlines()[0] == property_id:
            return re.search(r"(?m)^\s*- Status: (\w+)", block)[1]
    raise AssertionError(property_id)


def check_native():
    report = read_json(TARGET / "target_property_audit.json")
    binding = read_json(TARGET / "native_binding.json")
    table = {(row["variant_id"], row["mode"]): row
             for row in read_csv(TARGET / "targeted_replay.csv")}
    assert len(report["rows"]) == len(table) == 8
    inventories = set()
    for row in report["rows"]:
        variant, mode = row["variant_id"], row["mode"]
        expected = "FAIL" if mode == "A" and variant in FAIL_A else "PASS"
        assert row["targeted_verdict"] == row["verifier_verdict"] == expected
        assert table[variant, mode]["targeted_verdict"] == expected
        assert table[variant, mode]["original_protocol_verdict"] == row["original_protocol_verdict"]
        assert row["original_protocol_verdict"] == ("FAIL" if expected == "FAIL" else "UNKNOWN")
        assert row["base_sha"] == binding["source_predecessor"]
        assert row["kani_sha"] == binding["kani_sha"]
        assert row["rust_toolchain"] == binding["rust_toolchain"]
        assert row["obligation_coverage"]["internal_inverse_postcondition"] == "COMPILED_OUT"
        for field in ("log", "inventory_log", "receipt"):
            name = row["receipt"] if field == "receipt" else row[f"{field}_path"]
            assert digest((REPLAY / name).read_bytes()) == row[f"{field}_sha256"], name
        raw = (REPLAY / row["log_path"]).read_text()
        assert f"Checking harness {SENTINEL}..." in raw
        assert ("VERIFICATION:- FAILED" if expected == "FAIL" else "VERIFICATION:- SUCCESSFUL") in raw
        assert row["unwind_properties"]
        for prop in row["unwind_properties"]:
            assert property_status(raw, prop["id"]) == prop["status"] in {"SUCCESS", "UNREACHABLE"}
        guards = row["dependency_guard_properties"]
        if mode == "A":
            statuses = [property_status(raw, prop["id"]) for prop in guards]
            assert sorted(statuses) == sorted(["UNREACHABLE", "FAILURE" if expected == "FAIL" else "SUCCESS"])
        else:
            assert not guards and "mod_inv::{closure#3}.assertion.2" not in raw
            assert any(property_status(raw, prop["id"]) == "SUCCESS" for prop in row["slice_postcondition_properties"])
        assert row["harness_inventory_coverage"] == "TIMEOUT"
        inventories.add(row["inventory_log_path"])
    assert len(inventories) == 4


def check_certificate():
    witness = read_json(TARGET / "theorem_4_1_witness.json")["assessments"]["A"]
    cards = witness["internal"]["specification"]["candidate_certificate"]
    assert set(cards) == set(EDITS)
    # The source premises follow from the guard, the corrected RHS, and the retained domain:
    # old oddness excludes (0,1); deletion admits (0,2); the old result set is empty at m=1.
    # The I branch edits the caller only.
    def facts(name, edits):
        footprint = ({"precondition"} if edits & {"G", "D"} else set())
        footprint |= ({"postcondition"} if edits & {"P", "E"} else set())
        footprint |= ({"implementation"} if "I" in edits else set())
        loss = {DOMAIN} if not edits & {"G", "D"} else set()
        if "D" in edits:
            loss.add(ADMISSION)
        if "P" not in edits:
            loss.add(NONEMPTY)
        expected = "PASS" if name in PASS_A else "FAIL" if name in FAIL_A else "NOT_RUN"
        return footprint, loss, expected

    target_footprint, target_loss, _ = facts("GP", set(EDITS["GP"]))
    for name, actions in EDITS.items():
        edits = set(actions)
        patch = (REPLAY / "patches" / f"622-{name}.patch").read_text().splitlines()
        added = [line[1:].strip() for line in patch if line.startswith("+") and not line.startswith("+++")]
        removed = [line[1:].strip() for line in patch if line.startswith("-") and not line.startswith("---")]
        assert ("#[safety::requires(x % 2 != 0)]" in removed) == bool(edits & {"G", "D"}), name
        assert ("#[safety::requires(m == 1 || x % 2 != 0)]" in added) == ("G" in edits), name
        assert any("ensures" in line and "== 1 % m" in line for line in added) == ("P" in edits), name
        assert any(line.startswith("#[safety::ensures(") for line in added) == ("E" in edits), name
        assert ("return 0;" in added) == ("I" in edits), name
        footprint, losses, status = facts(name, edits)
        row = cards[name]
        assert edits == set(row["edits"])
        assert (footprint, losses, status) == (set(row["footprint"]), set(row["certain_loss"]), row["local"])
        passing_subsets = {p for p in PASS_A if set(EDITS[p]) < edits}
        assert passing_subsets == set(row["confirmed_passing_proper_subsets"])
        assert (status == "FAIL" or passing_subsets or footprint - target_footprint or losses - target_loss), name

    public = witness["public"]
    assert witness["internal"]["specification"]["verdict_for_gp_label"] == "SUPPORTED"
    assert public["specification"]["raw_minima_certified_full_pool"] == ["G"]
    assert public["specification"]["confirmed_weak_dominators"] == ["G"]
    assert public["assurance"]["verdict_for_gp_label"] == "INCONCLUSIVE"


def check_extracted():
    run = "standalone-kani-checked"
    rows = read_csv(REPLAY / "results" / run / "standalone_replay.csv")
    for row in rows:
        path = REPLAY / "logs" / run / f"{row['variant']}-{row['mode']}-{row['harness']}.000001.log"
        assert digest(path.read_bytes()) == row["log_sha256"], path
    callers = [row for row in rows if row["harness"] == "local_caller"]
    assert len(callers) == 24
    assert sum(r["mode"] == "A" and r["verdict"] == "PASS" for r in callers) == 6
    assert sum(r["mode"] == "B" and r["verdict"] == "PASS" for r in callers) == 12
    for name, post, covers in (("GE", "FAILURE", ("SATISFIED", "UNSATISFIABLE")),
                               ("GPE", "SUCCESS", ("SATISFIED", "SATISFIED"))):
        raw = (REPLAY / "logs" / run / f"{name}-A-local_caller.000001.log").read_text()
        assert property_status(raw, "mod_inv::{closure#3}.assertion.5") == post
        for action, expected in zip(("reached", "returned"), covers):
            assert re.search(rf"Status: {expected}\s*- Description: \"modulus-one caller {action}\"", raw)
    assert {r["harness"]: r["verdict"] for r in rows if r["harness"].startswith("reference_")} == {
        "reference_unit": "PASS", "reference_small": "PASS", "reference_full_nonunit": "TIMEOUT"
    }


def check_divrem(source_dir):
    data = read_json(PHASE_0B / "divrem_results.json")
    local = {"O": 4, "W": 0, "S": 0, "WS": 0}
    compatible = {"O": "unsat", "W": "unsat", "S": "sat", "WS": "sat"}
    for name, row in data["cases"].items():
        assert row["local"]["exit_code"] == local[name]
        assert row["domain"]["output"].strip() == compatible[name]
        assert row["domain"]["input_sha256"] == digest(row["domain_input"].encode())
        if source_dir:
            assert row["local"]["input_sha256"] == digest((source_dir / f"{name}.dfy").read_bytes())
    passing = {c for c, status in local.items() if status == 0}
    minima = {c for c in passing if not any(set(d) < set(c) for d in passing)}
    accepted = {c for c in passing if compatible[c] == "unsat"}
    assert minima == {"W", "S"} and accepted == accepted & minima == {"W"}
    assert data["direct"]["input_sha256"] == digest(data["direct_input"].encode())
    assert data["direct"]["output"].splitlines() == ["sat", "((weaken true)", " (strengthen false))", "unsat"]


def check_smt(z3):
    queries = read_json(REPLAY / "baseline/smt_results.json")["queries"]
    assert len(queries) == 20
    for item in queries:
        assert item["expected"] == item["status"]
        if z3:
            result = subprocess.run([z3, "-in", "-smt2"], input=item["smtlib"],
                                    capture_output=True, text=True, timeout=15, check=True)
            assert result.stdout.splitlines()[0] == item["expected"], item["name"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--divrem-dir", type=Path)
    parser.add_argument("--z3", type=Path, help="Replay archived reduced SMT-LIB queries with this executable")
    args = parser.parse_args()
    phase0 = REPO / "docs/decision-relevant-assurance"
    print("Manifest entries:", verify_manifest(REPLAY, "SHA256SUMS.addendum-02"),
          verify_manifest(phase0, "SHA256SUMS"), verify_manifest(PHASE_0B, "SHA256SUMS"))
    versioned_paths = ("README.md", "REPLAY_REPORT.md", "manuscript/paper.tex", "manuscript/paper.pdf")
    original = REPLAY / "archive/pre-addendum"
    addendum_01 = TARGET / "prior_addendum_01_publication"
    print("Historical manifest entries:",
          verify_manifest(REPLAY, "SHA256SUMS", {name: original / name for name in versioned_paths}),
          verify_manifest(REPLAY, "SHA256SUMS.addendum-01", {name: addendum_01 / name for name in versioned_paths}),
          verify_manifest(REPLAY / "baseline", "SHA256SUMS"))
    check_native()
    print("Native: 8 exact invocations and 4 inventory timeouts")
    check_certificate()
    print("Mode A: 13 internal exclusions; public source label covered by G")
    check_extracted()
    print("Extracted: 27 log digests; GE/GPE property and cover control; 3 reference outcomes")
    check_divrem(args.divrem_dir)
    print("DivRem: 4 verdicts; W preserved by all three methods")
    check_smt(args.z3)
    print("Reduced SMT: 20 archived outcomes" + (" replayed" if args.z3 else " checked"))


if __name__ == "__main__":
    main()
