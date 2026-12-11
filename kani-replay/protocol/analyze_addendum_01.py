#!/usr/bin/env python3
"""Audit saved PR #622 evidence and produce a versioned partial frontier."""
import argparse
import csv
import hashlib
import io
import json
import re
import shutil
from collections import Counter
from pathlib import Path

from analyze import policy, subset_minima
from journal import digest, now, read_json, write, write_json
from prepare import BASE, ROOT, VARIANTS
from replay import KANI, PRIMARY, PROPERTY, SEMANTIC_FIELDS, classification, spec

OUTPUT = ROOT / "results/addendum-01"
NATIVE = "d4df833c8f8f18e632e7b0a7945bb2161f708990"
NATIVE_VARIANTS = ("O", "GP", "G", "P")
SOURCE_OBLIGATIONS = (
    "REQUIRED_DOMAIN", "ADMISSIBLE_DOMAIN", "POST_DEFINED", "POST_NONEMPTY",
    "POST_IMPLIES_REFERENCE",
)
RUNS = {
    "author_pin": ("pr622-pinned", "actual_replay.csv", KANI, "nightly-2026-02-05", "6.10.0"),
    "repository_pin": ("pr622-upstream-pin", "sensitivity_replay.csv", NATIVE,
                       "nightly-2025-11-25", "6.8.0"),
    "standalone": ("standalone-kani-checked", "standalone_replay.csv", KANI,
                   "nightly-2026-02-05", "6.10.0"),
}
ENHANCED_FIELDS = (
    "case_id", "variant_id", "edit_ids", "base_sha", "patch_sha256", "suite", "kani_sha",
    "rust_nightly", "cbmc_version", "mode", "harness_id", "harness_scope", "command_id",
    "elapsed_s", "exit_code", "verdict", "verifier_verdict", "execution_status", "verdict_reason",
    "failed_property_ids", "pre_checked", "pre_property_ids", "pre_property_statuses",
    "post_source", "post_treatment",
    "post_property_ids", "post_property_statuses", "post_obligation", "post_evidence_scope",
    "required_stratum_reachability", "cover_properties", "unwind_status",
    "original_unwind_status", "unwind_properties",
    "present_at_draft", "log_sha256", "log_path",
)


def postcondition_evidence(variant, mode, verdict, properties, harness_scope):
    """A source attribute alone never establishes that the check ran."""
    edits = VARIANTS[variant]
    target = "1 % m" if "P" in edits else "1"
    expression = f"|result| wrapping_mul(*result, x) % m == {target}"
    checks = [p for p in properties if p["description"] == expression
              and "mod_inv" in p["id"] and ".assertion." in p["id"]]
    covers = {p["description"]: p["status"] for p in properties if ".cover." in p["id"]}
    entered = covers.get("modulus-one caller reached") == "SATISFIED"
    returned = covers.get("modulus-one caller returned") == "SATISFIED"
    treatment = "UNKNOWN"
    result = "UNKNOWN"
    evidence_scope = "UNCONFIRMED"
    if "E" not in edits:
        treatment = "COMPILED_OUT"
    elif mode == "B" and not checks and verdict in {"PASS", "FAIL", "UNKNOWN"} and properties:
        treatment = "SUPPRESSED"
    elif mode == "A" and checks:
        treatment = "ASSERTED"
        if verdict == "FAIL" and any(check["status"] == "FAILURE" for check in checks):
            result, evidence_scope = "REFUTED", "TARGET_PROPERTY_COUNTEREXAMPLE"
        elif (verdict == "PASS" and entered and returned
              and all(check["status"] == "SUCCESS" for check in checks)):
            result, evidence_scope = "PROVED", "MODULUS_ONE_COVERED_IN_SYNTHETIC_HARNESS"
    if harness_scope == "synthetic_caller":
        reach = ("UNIT_ENTRY_AND_RETURN;NONUNIT_COVER_NOT_EMITTED" if entered and returned else
                 "UNIT_ENTRY_ONLY;NONUNIT_COVER_NOT_EMITTED" if entered else "UNKNOWN")
    elif harness_scope == "independent_reference":
        reach = "SEE_EXPLICIT_REFERENCE_COVERS" if covers else "UNKNOWN"
    else:
        reach = "UNKNOWN_FOR_INDEPENDENT_REQUIRED_STRATA"
    return {
        "post_source": "ENABLED" if "E" in edits else "COMPILED_OUT",
        "post_treatment": treatment, "post_property_ids": "|".join(p["id"] for p in checks),
        "post_property_statuses": "|".join(p["status"] for p in checks),
        "post_obligation": result, "post_evidence_scope": evidence_scope,
        "required_stratum_reachability": reach,
        "cover_properties": json.dumps([p for p in properties if ".cover." in p["id"]], ensure_ascii=True),
    }


def execution_status(verdict, log, exit_code):
    if verdict == "TIMEOUT":
        return "TIMEOUT"
    if re.search(r"(?:OOMKilled|std::bad_alloc|^(?:fatal: |error: )?(?:out of memory|memory exhausted))",
                 log, re.I | re.M):
        return "OOM"
    if verdict in {"BUILD_ERROR", "UNSUPPORTED"}:
        return verdict
    if exit_code < 0:
        return "INTERRUPTED"
    return "COMPLETED"


def normalize(root, suite, cut, recorded, archive=None):
    directory, _, kani, nightly, cbmc = RUNS[suite]
    variant = recorded.get("variant_id") or recorded["variant"]
    harness = recorded.get("harness_id") or recorded["harness"]
    scope = ("synthetic_caller" if harness == "local_caller" else "independent_reference"
             ) if suite == "standalone" else "upstream_harness"
    relative = recorded.get("log_path")
    command_id = recorded.get("command_id", "")
    if not relative:
        command_id = f"{variant}-{recorded['mode']}-{harness}"
        journal = root / "results" / directory / "commands" / command_id
        attempts = [read_json(path) for path in sorted(journal.glob("*/record.json"))]
        log_name = next(Path(item["log"]).name for item in reversed(attempts)
                        if recorded["log_sha256"] in item["artifacts"].values())
        relative = str(Path("logs") / directory / log_name)
    elif not command_id:
        command_id = Path(relative).name.split(".")[0]
    if archive:
        relative = str((archive / "logs" / Path(relative).name).relative_to(root))
    log = root / relative
    if digest(log) != recorded["log_sha256"]:
        raise ValueError(f"Raw log changed: {log}")
    content = log.read_text(errors="replace")
    exit_code = int(recorded["exit_code"])
    verdict = recorded["verdict"]
    raw, raw_reason, parsed = classification(content, harness, exit_code, verdict == "TIMEOUT")
    properties = parsed["properties"]
    pre = [p for p in properties if "mod_inv" in p["id"] and ".assertion." in p["id"]
           and p["description"] in {"x % 2 != 0", "m == 1 || x % 2 != 0",
                                   "x < m", "m.is_power_of_two()"}]
    unwind_checks = [p for p in properties if "unwinding" in p["description"].lower()]
    unwind = parsed["unwind_status"]
    if not unwind_checks and raw == "FAIL":
        unwind = "NO_UNWIND_PROPERTY_EMITTED"
    current_digest = recorded["log_sha256"]
    return {
        "case_id": "622", "variant_id": variant, "edit_ids": "|".join(VARIANTS[variant]),
        "base_sha": BASE, "patch_sha256": digest(root / "patches" / f"622-{variant}.patch"),
        "suite": suite, "kani_sha": kani, "rust_nightly": nightly, "cbmc_version": cbmc,
        "mode": recorded["mode"], "harness_id": harness, "harness_scope": scope,
        "command_id": command_id, "elapsed_s": recorded["elapsed_s"], "exit_code": exit_code,
        "verdict": verdict, "verifier_verdict": raw,
        "execution_status": execution_status(raw, content, exit_code),
        "verdict_reason": recorded.get("reason") or raw_reason,
        "failed_property_ids": parsed["failed_property_ids"],
        "pre_checked": recorded.get("pre_checked", "SEE_RAW_LOG"),
        "pre_property_ids": "|".join(p["id"] for p in pre),
        "pre_property_statuses": "|".join(p["status"] for p in pre),
        **postcondition_evidence(variant, recorded["mode"], verdict, properties, scope),
        "unwind_status": unwind, "original_unwind_status": recorded["unwind_status"],
        "unwind_properties": json.dumps(unwind_checks),
        "present_at_draft": current_digest in cut, "log_sha256": current_digest, "log_path": relative,
    }


def listed_attempts(root):
    directory = root / "results/pr622-upstream-pin/commands"
    result = []
    for path in sorted(directory.glob("*/*/record.json")):
        receipt = read_json(path)
        status = receipt["status"]
        log = Path(receipt["log"]).name
        if status != "RUNNING":
            local = root / "logs/pr622-upstream-pin" / log
            sha = receipt["artifacts"].get(receipt["log"])
            if sha and digest(local) != sha:
                raise ValueError(f"Repository-pin log changed: {local}")
            if status == "EXITED":
                status = execution_status("UNKNOWN", local.read_text(errors="replace"), receipt["exit_code"])
        result.append({
            "command_id": path.parent.parent.name, "status": status, "journal_status": receipt["status"],
            "started_at": receipt["started_at"], "ended_at": receipt["ended_at"],
            "log_path": f"logs/pr622-upstream-pin/{log}",
            "receipt_path": str(path.relative_to(root)),
            "receipt_sha256": digest(path) if receipt["status"] != "RUNNING" else None,
        })
    return result


def internal_assessment(name):
    checks = spec(VARIANTS[name])
    return dict(zip(SOURCE_OBLIGATIONS, (checks[field] for field in SEMANTIC_FIELDS)))


def scope_frontier(rows, suite, mode, scope):
    if suite == "author_pin":
        pool, harnesses = tuple(VARIANTS), PRIMARY
    elif suite == "repository_pin":
        pool, harnesses = NATIVE_VARIANTS, PRIMARY[:1]
    else:
        pool, harnesses = tuple(name for name in VARIANTS if name != "I"), ("local_caller",)
    by_candidate = {(r["variant_id"], r["harness_id"]): r for r in rows
                    if r["suite"] == suite and r["mode"] == mode and r["harness_id"] in harnesses}
    candidates = {}
    for name in pool:
        checks = [by_candidate.get((name, harness), {}) for harness in harnesses]
        verdicts = [r.get("verdict", "NOT_RUN") for r in checks]
        local = ("PASS" if set(verdicts) == {"PASS"} else "FAIL" if "FAIL" in verdicts else
                 verdicts[0] if len(set(verdicts)) == 1 else "UNKNOWN")
        semantics = (internal_assessment(name) if scope == "internal_contract" else
                     dict.fromkeys(SOURCE_OBLIGATIONS[:2], "PROVED") |
                     dict.fromkeys(SOURCE_OBLIGATIONS[2:], "NOT_APPLICABLE"))
        implementation = "UNKNOWN"
        emitted = [r.get("post_obligation") for r in checks]
        evidence_gaps = []
        if all(item == "PROVED" for item in emitted):
            coverage = "PROVED" if suite == "standalone" and scope == "internal_contract" else "UNKNOWN"
        elif any(item == "REFUTED" for item in emitted):
            coverage = "PROVED"  # A checked and failed property still gives coverage.
        elif scope == "internal_contract" and ("E" not in VARIANTS[name] or mode == "B"):
            coverage = "REFUTED"
        else:
            coverage = "UNKNOWN"
        if scope == "client_facing":
            coverage = "UNKNOWN"
            evidence_gaps.append("INDEPENDENT_CLIENT_ALIGNMENT_ONE_CHECK_UNMEASURED")
        else:
            if coverage != "PROVED":
                evidence_gaps.append("POSTCONDITION_CHECK_ABSENT_OR_UNCONFIRMED")
            evidence_gaps.append("INDEPENDENT_FULL_WIDTH_IMPLEMENTATION_CHECK_UNCONFIRMED")
            if suite == "standalone":
                evidence_gaps.append("SEPARATE_LOCAL_NONUNIT_COVER_ABSENT")
        obligations = {**semantics, "IMPLEMENTATION_REFERENCE": implementation,
                       "EVIDENCE_COVERAGE": coverage}
        candidates[name] = {
            "edits": VARIANTS[name], "local_verdict": local,
            "harness_verdicts": dict(zip(harnesses, verdicts)),
            "semantic_status": semantics, "obligations": obligations,
            "definite_semantic_losses": sorted(k for k, v in semantics.items() if v == "REFUTED"),
            "unresolved_assurance_obligations": sorted(k for k, v in obligations.items() if v == "UNKNOWN"),
            "evidence_coverage_gaps": evidence_gaps,
            "entailment_vacuous_at_modulus_one": scope == "internal_contract" and "P" not in VARIANTS[name],
            "assurance_policy": obligations,
        }
    passing = {name: frozenset(row["edits"]) for name, row in candidates.items()
               if row["local_verdict"] == "PASS"}
    undecided = [name for name, row in candidates.items()
                 if row["local_verdict"] not in {"PASS", "FAIL"}]
    minima = subset_minima(passing)
    confirmed_minima = [name for name in minima if not any(
        frozenset(VARIANTS[other]) < passing[name] for other in undecided)]
    return {
        "scope": scope, "harnesses": harnesses, "candidates": candidates,
        "confirmed_local_pass": sorted(passing),
        "raw_minimal_confirmed_pass_pool": minima,
        "raw_minimal_certified_in_declared_pool": confirmed_minima,
        "locally_undecided_candidates": undecided,
        "complete_local_pool": not undecided,
        "semantic_frontier": policy(candidates, passing, "semantic_status"),
        "semantic_frontier_from_raw_minima": policy(candidates, minima, "semantic_status"),
        "assurance_frontier": policy(candidates, passing, "assurance_policy"),
        "assurance_frontier_from_raw_minima": policy(candidates, minima, "assurance_policy"),
    }


def freeze_repository_pin(output):
    """Copy the published observations and completed command evidence."""
    captured_at = now()
    archive = output / "repository_pin_snapshot"
    archive.mkdir()
    (archive / "logs").mkdir()
    (archive / "receipts").mkdir()
    source = ROOT / "results/pr622-upstream-pin/sensitivity_replay.csv"
    shutil.copyfile(source, archive / source.name)
    attempts = listed_attempts(ROOT)
    for attempt in attempts:
        if not attempt["receipt_sha256"]:
            continue
        previous = ROOT / attempt["receipt_path"]
        saved = archive / "receipts" / f"{attempt['command_id']}-{previous.parent.name}.json"
        shutil.copyfile(previous, saved)
        if digest(saved) != attempt["receipt_sha256"]:
            raise ValueError(f"Command receipt changed during snapshot: {previous}")
        attempt["receipt_path"] = str(saved.relative_to(ROOT))
        receipt = read_json(saved)
        expected = receipt["artifacts"].get(receipt["log"])
        if expected:
            log = ROOT / attempt["log_path"]
            saved_log = archive / "logs" / log.name
            shutil.copyfile(log, saved_log)
            if digest(saved_log) != expected:
                raise ValueError(f"Command log changed during snapshot: {log}")
            attempt["log_path"] = str(saved_log.relative_to(ROOT))
    write_json(archive / "attempts.json", {"captured_at_utc": captured_at, "attempts": attempts})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--freeze-repository-pin", action="store_true",
                        help="Preserve the current native observations and completed raw evidence once.")
    args = parser.parse_args()
    args.output = args.output.resolve()
    if ROOT not in args.output.parents:
        parser.error("the addendum output directory must be inside the replay root")
    if args.freeze_repository_pin:
        freeze_repository_pin(args.output)
    archive = args.output / "repository_pin_snapshot"
    cutoff = read_json(args.output / "draft_cutoff.json")
    rows, inputs = [], {}
    for suite, (directory, filename, *_toolchain) in RUNS.items():
        frozen = archive if suite == "repository_pin" and archive.exists() else None
        path = (frozen or ROOT / "results" / directory) / filename
        data = path.read_bytes()
        inputs[suite] = {"path": str(path.relative_to(ROOT)), "sha256": hashlib.sha256(data).hexdigest()}
        before = {row["log_sha256"] for row in cutoff["datasets"][suite]["rows"]}
        for recorded in csv.DictReader(io.StringIO(data.decode())):
            rows.append(normalize(ROOT, suite, before, recorded, frozen))

    file = io.StringIO(newline="")
    writer = csv.DictWriter(file, fieldnames=ENHANCED_FIELDS)
    writer.writeheader()
    writer.writerows(rows)
    write(args.output / "actual_replay.csv", file.getvalue())
    listing_snapshot = (read_json(archive / "attempts.json") if archive.exists() else
                        {"captured_at_utc": now(), "attempts": listed_attempts(ROOT)})
    listings = listing_snapshot["attempts"]
    report = {
        "inputs": inputs, "draft_cutoff_utc": cutoff["drafted_at_utc"],
        "repository_pin_snapshot_at_utc": listing_snapshot["captured_at_utc"],
        "method": {
            "certain_frontier": "sufficient lower bound on nondominated identities conditional on known local PASS",
            "possible_frontier": "necessary upper bound on possibly nondominated identities conditional on known local PASS",
            "bounds_status": "CONSERVATIVE_APPROXIMATION",
            "theorem_4_3": "Interval extrema give exact tests under independent candidate completions.",
            "theorem_4_4": "Loss-family antichains require exact within-candidate families and independent candidates.",
            "fiber_product_condition": "The per-input loss construction also requires independently selectable output fibers.",
            "independence": "UNESTABLISHED; shared bodies, input strata and verification settings may correlate losses.",
            "evidence_coverage_scope": "Observed local target assertion and declared covers; full-width implementation is evaluated separately.",
            "completeness_limit": "Unresolved local verdicts can change the full-pool frontier and raw-minimal family.",
            "candidate_labels": "Each interval label groups exact footprint and loss bounds; overlapping bounds alone do not establish a tie.",
        },
        "suite_verdict_counts": {suite: dict(Counter(r["verdict"] for r in rows if r["suite"] == suite))
                                 for suite in RUNS},
        "reference_scope_evidence": {row["harness_id"]: row["verdict"] for row in rows
                                     if row["harness_scope"] == "independent_reference"},
        "repository_pin_commands": listings,
        "groups": {
            suite: {mode: {
                scope: scope_frontier(rows, suite, mode, scope)
                for scope in (("internal_contract",) if suite == "standalone" else
                              ("internal_contract", "client_facing"))
            } for mode in ("A", "B")}
            for suite in RUNS
        },
    }
    write_json(args.output / "frontier_actual.json", report)
    source_path = args.output / "source_fingerprints.json"
    fingerprints = read_json(source_path)
    native_rows = [row for row in rows if row["suite"] == "repository_pin"]
    write_json(args.output / "toolchain_compatibility.json", {
        "source_predecessor": BASE,
        "pin_config_evidence": {"path": source_path.name, "sha256": digest(source_path)},
        "contract_modes": {
            "A": "Dependency assert closure checks both preconditions and postconditions when compiled.",
            "B": "The ordinary dependency original body executes with --no-assert-contracts.",
            "proof_for_contract": "Target preconditions are assumed and target postconditions are asserted.",
            "stub_verified": "Preconditions are asserted and postconditions are assumed.",
            "precedence": "Explicit proof and stub modes take precedence in both pins.",
        },
        "author_pin": {
            "kani": KANI, "rust_nightly": "nightly-2026-02-05", "cbmc": "6.10.0",
            "core_compilation": "BUILD_ERROR", "harness_listing": "BUILD_ERROR",
            "recorded_sentinel_outcomes": report["suite_verdict_counts"]["author_pin"],
            "sample_cause": "rustc_do_not_implement_via_object rejected by this compiler",
        },
        "repository_pin": {
            "kani": NATIVE, "rust_nightly": "nightly-2025-11-25", "cbmc": "6.8.0",
            "core_compiled_in_exact_invocations": [r["command_id"] for r in native_rows
                                                   if r["verifier_verdict"] in {"PASS", "FAIL"}],
            "listing_commands": [r for r in listings if r["command_id"].endswith("-list")],
            "observed_verifier_outcomes": dict(Counter(r["verifier_verdict"] for r in native_rows)),
            "protocol_verdicts": report["suite_verdict_counts"]["repository_pin"],
            "sentinel_measurement_slots": 8,
            "sentinel_slots_observed": len(native_rows),
            "snapshot_at_utc": listing_snapshot["captured_at_utc"],
        },
        "historical_pin_match": {
            "candidate": fingerprints["upstream"]["matched_historical_pin"]["commit"],
            "outcome": "SOURCE_PIN_MATCH; NATIVE_BUILD_UNTESTED",
            "classification": "ALTERNATIVE_REVISION; ALREADY_HAS_PAIRED_REPAIR",
            "source_audit": "../../reference/source_compatibility_audit.md",
        },
    })


if __name__ == "__main__":
    main()
