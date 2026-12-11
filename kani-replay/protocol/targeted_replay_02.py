#!/usr/bin/env python3
"""Audit the exact sentinel and test the GP label against the frozen pool."""
import argparse
import csv
import io
import json
import re
import subprocess
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

from analyze import UNITS, policy, subset_minima
from analyze_addendum_01 import internal_assessment
from journal import artifacts, digest, intact, now, read_json, write, write_json
from prepare import BASE, PTR, ROOT, VARIANTS, candidate
from replay import BACKTRACE, FLAGS, PRIMARY, archive_commit
from sensitivity622 import NIGHTLY, REVISION, RUN_ID

OUTPUT = ROOT / "results/addendum-02"
NATIVE = ROOT / "results" / RUN_ID
HARNESS = PRIMARY[0]
VARIANT_ORDER = ("O", "P", "G", "GP")
SENTINEL_SOURCE = "library/core/src/slice/mod.rs"
WRAPPER = "/work/kani-upstream/scripts/kani"
RUSTC_COMMIT = "c871d09d1cc32a649f4c5177bb819646260ed120"
GATE_FIELDS = (
    "variant_id", "mode", "harness_id", "base_sha", "kani_sha", "rust_toolchain", "cbmc_version",
    "measurement_timing", "started_at", "exit_code", "elapsed_s",
    "verifier_verdict", "original_protocol_verdict", "targeted_verdict", "harness_identity_confirmed",
    "relevant_property_checked", "dependency_guard_checked", "harness_inventory_coverage",
    "obligation_coverage", "unwind_status", "reason", "log_path", "log_sha256",
)


def freeze_input_binding(output):
    """Verify the unchanged inputs of the existing runs in their Linux VM."""
    run_input = read_json(NATIVE / "sensitivity_inputs.json")
    for group in ("archives", "protocol", "toolchain"):
        if not intact(run_input[group]):
            raise ValueError(f"Changed {group} in historical run binding")
    archive = Path("/tmp/assurance-std-base.tar.gz")
    backtrace = Path("/tmp/assurance-backtrace.tar.gz")
    if archive_commit(archive) != BASE or archive_commit(backtrace) != BACKTRACE:
        raise ValueError("Source archive commit mismatch")
    pin = subprocess.check_output(["git", "-C", "/work/kani-upstream", "rev-parse", "HEAD"], text=True).strip()
    rustc = subprocess.check_output(["rustc", "-vV"], text=True)
    cbmc = subprocess.check_output(["cbmc", "--version"], text=True).strip()
    if pin != REVISION or RUSTC_COMMIT not in rustc or cbmc.split()[0] != "6.8.0":
        raise ValueError("Native Kani/Rust/CBMC mismatch")
    with tarfile.open(archive) as tree:
        ptr = tree.extractfile(PTR).read().decode()
        sentinel = tree.extractfile(SENTINEL_SOURCE).read()
    variants = {}
    for name in VARIANT_ORDER:
        path = Path(f"/work/replay/{RUN_ID}/622-{name}")
        marker = path / ".replay-checkout.json"
        snapshot = read_json(marker)
        expected = run_input["archives"] | artifacts([ROOT / f"patches/622-{name}.patch"])
        if snapshot["inputs"] != expected or not intact(
            {path / file: sha for file, sha in snapshot["files"].items()}
        ):
            raise ValueError(f"Checkout marker validation failed: {path}")
        source = (path / PTR).read_bytes()
        if source != candidate(ptr, VARIANTS[name]).encode() or (path / SENTINEL_SOURCE).read_bytes() != sentinel:
            raise ValueError(f"Variant or sentinel source mismatch: {path}")
        inverse = source.decode().index("    /// Calculate multiplicative modular inverse")
        end = source.decode().index("    #[inline]", inverse)
        requires = [index + 1 for index, line in enumerate(source.decode().splitlines())
                    if "safety::requires" in line and "x % 2" in line]
        if len(requires) != 1 or "cfg_attr(not(kani)," not in source.decode()[inverse:end]:
            raise ValueError(f"Unexpected inverse contract layout: {path}")
        variants[name] = {
            "checkout": str(path), "tracked_source_files_verified": len(snapshot["files"]),
            "checkout_manifest_sha256": digest(marker), "ptr_sha256": digest(path / PTR),
            "harness_source_sha256": digest(path / SENTINEL_SOURCE),
            "patch_sha256": digest(ROOT / f"patches/622-{name}.patch"),
            "guard_source_line": requires[0], "post_compiled_out_under_kani": True,
        }
    write_json(output / "native_binding.json", {
        "verified_at_utc": now(), "source_predecessor": BASE, "backtrace_revision": BACKTRACE,
        "kani_sha": pin, "rust_toolchain": NIGHTLY, "rustc": rustc, "cbmc": cbmc,
        "verifier_binary_hashes": artifacts([Path("/work/cbmc-6.8/usr/bin/cbmc"),
                                               Path("/work/cbmc-6.8/usr/bin/goto-instrument"),
                                               Path(subprocess.check_output(["rustup", "which", "rustc"],
                                                                            text=True).strip())]),
        "historical_run_inputs": run_input, "variants": variants,
    })


def properties(log):
    """Capture Kani property blocks including multiline clause descriptions."""
    parts = re.split(r"(?m)^Check \d+: ([^\n]+)\n", log)
    result = []
    for ident, body in zip(parts[1::2], parts[2::2]):
        match = re.search(r'(?ms)^\s*- Status: ([^\n]+)\n\s*- Description: "(.*?)"\s*(?:\n|$)', body)
        if match:
            loc = re.search(r"(?m)^\s*- Location: ([^\n]+)$", body)
            result.append({"id": ident, "status": match[1], "description": match[2],
                           "location": loc[1] if loc else ""})
    return result


def command_for(mode):
    command = [WRAPPER, "verify-std", "-Z", "unstable-options", "./library", *FLAGS,
               "--harness", HARNESS, "--exact", "-p", "core", "--features", "core/kani"]
    if mode == "B":
        command.append("--no-assert-contracts")
    return command + ["--cbmc-args", "--object-bits", "12"]


def verify_receipt(recorded, receipt, binding, log):
    name, mode = recorded["variant_id"], recorded["mode"]
    command = receipt["command"]
    versions = command["tool_versions"]
    expected_paths = binding["variants"][name]
    return (
        recorded["harness_id"] == HARNESS and command["argv"] == command_for(mode)
        and command["cwd"] == expected_paths["checkout"]
        and command["id"] == f"622-{name}-{mode}-sentinel"
        and command["wall_budget_s"] == 600
        and command["environment"]["RUSTUP_TOOLCHAIN"] == NIGHTLY
        and versions["kani_source"] == REVISION and versions["rustc"] == binding["rustc"].strip()
        and versions["cbmc"] == binding["cbmc"] and versions["os"] == "Linux x86_64"
        and command["inputs"] == binding["historical_run_inputs"]
        and command["inputs"]["protocol"][f"/replay/patches/622-{name}.patch"] == expected_paths["patch_sha256"]
        and receipt["exit_code"] == int(recorded["exit_code"])
        and receipt["artifacts"].get(receipt["log"]) == recorded["log_sha256"]
        and digest(log) == recorded["log_sha256"]
    )


def assess(log, variant, mode, source_line, exit_code, terminal, binding_ok):
    log = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", log)
    results = properties(log)
    selected = re.findall(r"(?m)^Checking harness (.+?)\.\.\.$", log)
    summaries = re.findall(
        r"(?m)^Complete - (\d+) successfully verified harnesses, (\d+) failures, (\d+) total\.$", log)
    identity = binding_ok and selected == [HARNESS]
    success = (terminal == "EXITED" and exit_code == 0 and identity
               and summaries == [("1", "0", "1")] and "VERIFICATION:- SUCCESSFUL" in log)
    failure = (terminal == "EXITED" and exit_code == 1 and identity
               and summaries == [("0", "1", "1")] and "VERIFICATION:- FAILED" in log)
    raw = "PASS" if success else "FAIL" if failure else "UNKNOWN"
    expected = "m == 1 || x % 2 != 0" if "G" in VARIANTS[variant] else "x % 2 != 0"
    guard = [p for p in results if p["description"] == expected and "align_offset" in p["id"]
             and "mod_inv" in p["id"] and ".assertion." in p["id"]
             and f"library/core/src/ptr/mod.rs:{source_line}:" in p["location"]]
    own_posts = [p for p in results if "slice::<impl [u16]>::align_to::<u8>" in p["id"]
                 and ".assertion." in p["id"] and p["description"].startswith("|(prefix, ")]
    unwind = [p for p in results if "unwinding assertion" in p["description"].lower()
              or ".unwind." in p["id"]]
    smooth = bool(unwind) and all(p["status"] in {"SUCCESS", "UNREACHABLE"} for p in unwind)
    hard = any(p["status"] == "UNDETERMINED"
               or p["status"] == "FAILURE" and ("unsupported" in p["description"].lower()
                                               or "undefined function" in p["description"].lower())
               for p in results)
    relevant = guard if mode == "A" else own_posts
    checked = any(p["status"] in {"SUCCESS", "FAILURE"} for p in relevant)
    guard_checked = any(p["status"] in {"SUCCESS", "FAILURE"} for p in guard)
    target = any(p["status"] == "FAILURE" for p in guard)
    complete_end = f"[replay exit={exit_code} timeout=False]" in log
    verdict, reason = "UNKNOWN", "Targeted evidence gate did not close."
    if terminal == "TIMEOUT":
        verdict, reason = "TIMEOUT", "Invocation reached its frozen 600-second budget."
    elif re.search(r"OOMKilled|std::bad_alloc|(?m:^error: out of memory)", log):
        verdict, reason = "OOM", "An explicit memory-exhaustion diagnostic was logged."
    elif exit_code < 0:
        verdict, reason = "INTERRUPTED", "Invocation ended by signal without an OOM diagnosis."
    elif re.search(r"error: could not compile|error\[E\d+\]|failed to build", log, re.I):
        verdict, reason = "BUILD_ERROR", "Compiler or build diagnostics preceded verification."
    elif any(p["status"] == "FAILURE" and "unsupported" in p["description"].lower() for p in results):
        verdict, reason = "UNSUPPORTED", "An unsupported property is reachable."
    elif complete_end and smooth and not hard and mode == "A" and failure and target:
        verdict, reason = "FAIL", "Reachable inverse dependency guard produced a counterexample."
    elif (complete_end and smooth and not hard and success and checked and
          not any(p["status"] == "FAILURE" for p in results) and (mode == "A" or not guard)):
        verdict, reason = "PASS", ("Reachable dependency guard succeeded." if mode == "A" else
                                   "Slice target postconditions succeeded under dependency suppression.")
    coverage = {
        "targeted_scope": "UPSTREAM_SLICE_SENTINEL",
        "internal_guard": ("ASSERTED_REACHABLE" if guard_checked else
                           "SUPPRESSED" if identity and mode == "B" and not guard else "UNCONFIRMED"),
        "internal_inverse_postcondition": "COMPILED_OUT",
        "slice_proof_target": "ASSUMED_REQUIRES; ASSERTED_ENSURES",
        "explicit_stubs_or_harness_assume": "ABSENT_IN_AUDITED_HARNESS_SOURCE",
        "source_binding_confirmed": binding_ok,
        "modulus_one_case": ("REACHABLE_GUARD; (0,1) specialist call established by source arithmetic"
                            if guard_checked else "GUARD_COVERAGE_UNAVAILABLE"),
        "independent_full_width_inverse_implementation": "UNKNOWN",
        "independent_public_alignment_one_implementation": "UNKNOWN",
    }
    return {
        "verifier_verdict": raw, "targeted_verdict": verdict, "harness_identity_confirmed": identity,
        "relevant_property_checked": checked, "dependency_guard_checked": guard_checked,
        "obligation_coverage": coverage, "unwind_status": "PASS" if smooth else "UNCONFIRMED",
        "reason": reason, "dependency_guard_properties": guard, "slice_postcondition_properties": own_posts,
        "unwind_properties": unwind, "failed_properties": [p for p in results if p["status"] == "FAILURE"],
        "relevant_property_failure": target,
    }


def archive_factorial(output, frozen):
    source = NATIVE / "sensitivity_replay.csv"
    with source.open(newline="") as file:
        records = list(csv.DictReader(file))
    expected = {(variant, mode) for variant in VARIANT_ORDER for mode in ("A", "B")}
    if len(records) != len(expected) or {(r["variant_id"], r["mode"]) for r in records} != expected:
        raise ValueError("Historical factorial still incomplete")
    with TemporaryDirectory(dir=output) as temporary:
        stage = Path(temporary) / frozen.name
        stage.mkdir()
        (stage / source.name).write_bytes(source.read_bytes())
        for variant in VARIANT_ORDER:
            ids = (f"622-{variant}-list", *(f"622-{variant}-{mode}-sentinel" for mode in ("A", "B")))
            for ident in ids:
                path = NATIVE / f"commands/{ident}/000001/record.json"
                receipt = read_json(path)
                log = ROOT / "logs" / RUN_ID / Path(receipt["log"]).name
                if receipt["artifacts"].get(receipt["log"]) != digest(log):
                    raise ValueError(f"Log fingerprint mismatch: {ident}")
                (stage / log.name).write_bytes(log.read_bytes())
                (stage / f"{ident}.json").write_bytes(path.read_bytes())
        stage.rename(frozen)


def read_factorial(output, allow_freeze=False):
    cutoff = read_json(output / "freeze_cutoff.json")
    binding = read_json(output / "native_binding.json")
    cut_rows = {(r["variant_id"], r["mode"]): r["log_sha256"] for r in cutoff["native_rows"]}
    frozen = output / "native_factorial_snapshot"
    if not frozen.exists():
        if not allow_freeze:
            raise ValueError("Use --freeze-factorial once after the historical suite finishes")
        archive_factorial(output, frozen)
    with (frozen / "sensitivity_replay.csv").open(newline="") as file:
        old = {(row["variant_id"], row["mode"]): row for row in csv.DictReader(file)}
    rows = []
    for variant in VARIANT_ORDER:
        listing = read_json(frozen / f"622-{variant}-list.json")
        listing_log = frozen / Path(listing["log"]).name
        if listing["artifacts"].get(listing["log"]) != digest(listing_log):
            raise ValueError(f"Inventory log fingerprint mismatch: {variant}")
        coverage = ("COMPLETED" if listing["status"] == "EXITED" and listing["exit_code"] == 0
                    else listing["status"])
        for mode in ("A", "B"):
            row = old[(variant, mode)]
            ident = f"622-{variant}-{mode}-sentinel"
            receipt_copy = frozen / f"{ident}.json"
            receipt = read_json(receipt_copy)
            log = frozen / Path(row["log_path"]).name
            if not verify_receipt(row, receipt, binding, log):
                raise ValueError(f"Identity or provenance mismatch: {ident}")
            evaluation = assess(log.read_text(errors="replace"), variant, mode,
                                binding["variants"][variant]["guard_source_line"],
                                receipt["exit_code"], receipt["status"], True)
            rows.append({
                "variant_id": variant, "mode": mode, "harness_id": HARNESS,
                "base_sha": BASE, "kani_sha": REVISION, "rust_toolchain": NIGHTLY, "cbmc_version": "6.8.0",
                "measurement_timing": "BEFORE_CUTOFF" if cut_rows.get((variant, mode)) == row["log_sha256"]
                else ("PRE_CUTOFF_START" if receipt["started_at"] < cutoff["utc"]
                      else "POST_CUTOFF_PREEXISTING_SERIAL_JOB"),
                "started_at": receipt["started_at"], "exit_code": receipt["exit_code"],
                "elapsed_s": receipt["elapsed_s"], "original_protocol_verdict": row["verdict"],
                "harness_inventory_coverage": coverage,
                "inventory_log_path": str(listing_log.relative_to(ROOT)),
                "inventory_log_sha256": digest(listing_log),
                "log_path": str(log.relative_to(ROOT)), "log_sha256": digest(log),
                "receipt": str(receipt_copy.relative_to(ROOT)), "receipt_sha256": digest(receipt_copy),
                **evaluation,
            })
    return rows


def candidates_for(rows, mode, scope, assurance):
    local = {r["variant_id"]: r["targeted_verdict"] for r in rows if r["mode"] == mode}
    cases = {}
    for name, edits in VARIANTS.items():
        losses = internal_assessment(name) if scope == "internal" else {
            "REQUIRED_DOMAIN": "PROVED", "ADMISSIBLE_DOMAIN": "PROVED",
        }
        if assurance:
            losses.update(IMPLEMENTATION_REFERENCE="UNKNOWN",
                          EVIDENCE_COVERAGE=("REFUTED" if scope == "internal" and ("E" not in edits or mode == "B")
                                             else "UNKNOWN"))
        cases[name] = {
            "edits": edits, "local": local.get(name, "NOT_RUN"), "obligations": losses,
            "footprint": sorted({UNITS[edit] for edit in edits}),
            "certain_loss": sorted(k for k, value in losses.items() if value == "REFUTED"),
            "unresolved_loss": sorted(k for k, value in losses.items() if value == "UNKNOWN"),
        }
    return cases


def check_gp_witness(cases):
    passing = {name: frozenset(row["edits"]) for name, row in cases.items() if row["local"] == "PASS"}
    raw = subset_minima(passing)
    gp = cases["GP"]
    gp_q = set(gp["footprint"])
    gp_lower = set(gp["certain_loss"])
    gp_upper = gp_lower | set(gp["unresolved_loss"])
    decisions = {}
    for name, row in cases.items():
        subsets = [other for other, item in cases.items() if set(item["edits"]) < set(row["edits"])]
        passes = sorted(other for other in subsets if other in passing)
        outside = sorted(set(row["footprint"]) - gp_q)
        losses = sorted(set(row["certain_loss"]) - gp_upper)
        reasons = []
        if row["local"] == "FAIL":
            reasons.append("LOCAL_FAILURE")
        if passes:
            reasons.append("PASSING_PROPER_SUBSET")
        if outside:
            reasons.append("FOOTPRINT_NOT_SUBSET")
        if losses:
            reasons.append("DEFINITE_LOSS_OUTSIDE_GP_UPPER_BOUND")
        raw_assured = (name in raw and all(cases[other]["local"] == "FAIL" for other in subsets))
        loss_assured = set(row["certain_loss"] + row["unresolved_loss"]) <= gp_lower
        conclusion = ("EXCLUDED" if reasons else "CONFIRMED_WEAK_DOMINATOR"
                      if raw_assured and loss_assured else "UNRESOLVED")
        decisions[name] = {
            **row, "proper_subsets": subsets, "confirmed_passing_proper_subsets": passes,
            "footprint_outside_gp": outside, "certain_loss_outside_gp_upper_bound": losses,
            "rule_out_reasons": reasons, "status": conclusion,
        }
    cover = [name for name, d in decisions.items() if d["status"] == "CONFIRMED_WEAK_DOMINATOR"]
    unresolved = [name for name, d in decisions.items() if d["status"] == "UNRESOLVED"]
    verdict = "INCONCLUSIVE"
    if gp["local"] == "PASS":
        if cover:
            verdict = "REFUTED"
        elif not unresolved:
            verdict = "SUPPORTED"
    return {
        "verdict_for_gp_label": verdict, "target": "GP", "gp_target_label": gp,
        "tested_condition": "There is a locally passing raw-minimal candidate with a label weakly dominating GP.",
        "confirmed_weak_dominators": cover, "unresolved_weak_dominators": unresolved,
        "confirmed_local_pass": sorted(passing), "raw_minima_known_pass_pool": raw,
        "raw_minima_certified_full_pool": [name for name in raw if all(
            cases[other]["local"] == "FAIL" for other in decisions[name]["proper_subsets"])],
        "unknown_local_eligibility": sorted(name for name, row in cases.items()
                                           if row["local"] not in {"PASS", "FAIL"}),
        "candidate_certificate": decisions,
        "conditional_frontier": policy(cases, passing, "obligations"),
    }


def publish(output, rows):
    csv_file = io.StringIO(newline="")
    writer = csv.DictWriter(csv_file, fieldnames=GATE_FIELDS, extrasaction="ignore")
    writer.writeheader()
    writer.writerows({**row, "obligation_coverage": json.dumps(row["obligation_coverage"], sort_keys=True)}
                     for row in rows)
    write(output / "targeted_replay.csv", csv_file.getvalue())
    stamp = read_json(output / "freeze_cutoff.json")["utc"]
    write_json(output / "target_property_audit.json", {
        "cutoff_utc": stamp, "source_predecessor": BASE, "native_kani": REVISION,
        "assessment_design": "Retrospective adjudication of existing and post-cutoff measurements from the previously frozen serial job.",
        "rows": rows,
    })
    assessments = {
        mode: {
            scope: {
                kind: check_gp_witness(candidates_for(rows, mode, scope, kind == "assurance"))
                for kind in ("specification", "assurance")
            }
            for scope in ("internal", "public")
        }
        for mode in ("A", "B")
    }
    critical = assessments["A"]["internal"]["specification"]
    write_json(output / "theorem_4_1_witness.json", {
        "final_verdict": critical["verdict_for_gp_label"],
        "primary_test_scope": "Exact predecessor, repository-pin upstream slice sentinel, mode A, internal source-specification policy.",
        "mode_b_scope": "Suppression control; labels do not measure recovery of the dependent guard.",
        "assessments": assessments,
        "resource_decision": "The certificate adjudicates the GP label without requiring extra candidate runs.",
    })
    write_json(output / "frontier_actual.json", {
        "conditional_only": "Bounds apply to targeted-confirmed passes; undecided local eligibility can change the full frontier.",
        "independence": "Unestablished. Theorems 4.3 and 4.4 provide conditions for exactness that are not assumed here.",
        "bounds": "Certain IDs form a sufficient lower bound; possible IDs form a conservative upper bound.",
        "groups": {
            mode: {
                scope: {
                    kind: {k: result[k] for k in (
                        "confirmed_local_pass", "raw_minima_known_pass_pool", "raw_minima_certified_full_pool",
                        "unknown_local_eligibility", "conditional_frontier",
                    )} for kind, result in group.items()
                } for scope, group in scopes.items()
            } for mode, scopes in assessments.items()
        },
        "obligation_bounds_per_candidate": {
            scope: {name: row for name, row in candidates_for(rows, "A", scope, True).items()}
            for scope in ("internal", "public")
        },
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture-binding", action="store_true")
    parser.add_argument("--freeze-factorial", action="store_true")
    args = parser.parse_args()
    if args.capture_binding:
        freeze_input_binding(OUTPUT)
        return
    publish(OUTPUT, read_factorial(OUTPUT, args.freeze_factorial))


if __name__ == "__main__":
    main()
