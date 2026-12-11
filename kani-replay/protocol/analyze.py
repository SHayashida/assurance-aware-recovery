#!/usr/bin/env python3
"""Compute pool-relative inclusion minima and conservative frontier bounds."""
import argparse
import csv
import io
from collections import Counter
from pathlib import Path

from journal import write, write_json
from prepare import ROOT, VARIANTS
from replay import EXTENSIONS, PRIMARY, REFERENCE, REGRESSION, SEMANTIC_FIELDS, spec

UNITS = {"G": "precondition", "D": "precondition", "P": "postcondition",
         "E": "postcondition", "I": "implementation"}
PROXY_VARIANTS = {
    "622": {"original": "O", "delete-pre": "D", "guard-only": "G",
            "PR-guard-and-post": "GP", "PR-plus-modeled-post-check": "GPE",
            "blanket-plus-modeled-post-check": "DE"},
    "625": {"original": "O", "delete-both": "delete", "guard-pre-only": "pre",
            "guard-post-only": "post", "PR-guard-both": "actual"},
    "627": {"original": "O", "delete-post": "delete", "PR-read-metadata": "actual"},
}


def subset_minima(sets):
    return sorted(name for name, edits in sets.items()
                  if not any(other < edits for other in sets.values()))


def dominates(left, right):
    return left != right and left[0] <= right[0] and left[1] <= right[1]


def frontier_bounds(objectives):
    certain, possible = [], []
    for candidate, (low, high) in objectives.items():
        others = [bounds for name, bounds in objectives.items() if name != candidate]
        if not any(dominates(other_low, high) for other_low, _ in others):
            certain.append(candidate)
        if not any(dominates(other_high, low) for _, other_high in others):
            possible.append(candidate)
    return sorted(certain), sorted(possible)


def group_labels(objectives, identities):
    groups = {}
    for name in identities:
        low, high = objectives[name]
        key = (tuple(sorted(low[0])), tuple(sorted(low[1])), tuple(sorted(high[1])))
        groups.setdefault(key, []).append(name)
    return [
        {"footprint": list(footprint), "loss_lower": list(lower), "loss_upper": list(upper),
         "candidate_ids": names}
        for (footprint, lower, upper), names in sorted(groups.items())
    ]


def policy(results, names, field):
    objectives = {}
    for name in names:
        row = results[name]
        footprint = frozenset(UNITS[edit] for edit in row["edits"])
        low = frozenset(item for item, value in row[field].items() if value == "REFUTED")
        high = low | frozenset(item for item, value in row[field].items() if value == "UNKNOWN")
        objectives[name] = ((footprint, low), (footprint, high))
    certain, possible = frontier_bounds(objectives)
    return {
        "certain_ids": certain, "possible_upper_ids": possible,
        "labels_by_bounds": group_labels(objectives, possible),
        "bounded": any(low != high for low, high in objectives.values()),
    }


def assess(rows, mode, cohort):
    local = {}
    for row in rows:
        if row["case_id"] != "622" or row["mode"] != mode or row["harness_id"] not in cohort:
            continue
        key = row["variant_id"], row["harness_id"]
        if key in local:
            raise ValueError(f"Duplicate local observation: {key}")
        local[key] = row
    reference = {
        r["harness_id"].split("::")[-1]: r for r in rows
        if r["case_id"] == "622" and r["harness_scope"] == "reference"
    }
    required = ("modulus_one", "full_nonunit")
    if all(reference.get(h, {}).get("verdict") == "PASS" for h in required):
        impl = "PROVED"
    elif any(reference.get(h, {}).get("verdict") == "FAIL" and
             "integer inverse" in reference[h].get("reason", "") for h in required):
        impl = "REFUTED"
    else:
        impl = "UNKNOWN"
    variants = {}
    for name, edits in VARIANTS.items():
        observed = [local.get((name, h), {}) for h in cohort]
        by_harness = {h: r.get("verdict", "NOT_RUN") for h, r in zip(cohort, observed)}
        verdicts = set(by_harness.values())
        if verdicts == {"PASS"}:
            verdict = "PASS"
        elif "FAIL" in verdicts:
            verdict = "FAIL"
        elif len(verdicts) == 1:
            verdict = verdicts.pop()
        else:
            verdict = "UNKNOWN"
        coverage = {r.get("post_checked", "UNKNOWN") for r in observed}
        if coverage == {"CHECKED"}:
            post = "PROVED" if verdict == "PASS" else "UNKNOWN"
        elif "E" not in edits or mode == "B":
            post = "REFUTED"
        else:
            post = "UNKNOWN"
        # GP directly instruments the unchanged mathematical helper body.
        # Other variants' implementation scope can depend on their contracts.
        ref_impl = impl if name == "GP" else "UNKNOWN"
        variants[name] = {
            "edits": list(edits), "local": verdict, "harnesses": by_harness,
            "target_fail_harnesses": [h for h, r in zip(cohort, observed)
                                      if str(r.get("target_fail", "")).lower() == "true"],
            "semantics": spec(edits), "implementation_reference": ref_impl,
            "operational_evidence": {
                "local_post_check": post,
                "independent_implementation_evidence": ref_impl,
            },
        }
    measured = {name: frozenset(row["edits"]) for name, row in variants.items()
                if row["local"] == "PASS"}
    raw = subset_minima(measured)
    undecided = sorted(name for name, row in variants.items() if row["local"] not in {"PASS", "FAIL"})
    confirmed = [name for name in raw if not any(
        frozenset(VARIANTS[other]) < measured[name] for other in undecided)]
    comparison = "INCONCLUSIVE"
    if (variants["O"]["target_fail_harnesses"] and {"G", "GP"} <= measured.keys()
            and frozenset(VARIANTS["G"]) < frozenset(VARIANTS["GP"])
            and variants["G"]["semantics"]["ref_post_nonempty"] == "REFUTED"
            and variants["GP"]["semantics"]["ref_post_nonempty"] == "PROVED"):
        comparison = "SUPPORTED_CASE_SPECIFIC_SUBSUMPTION"
    equivalent = [name for name in raw if all(
        v == "PROVED" for v in variants[name]["semantics"].values()) and
        {UNITS[e] for e in VARIANTS[name]} <= {UNITS[e] for e in VARIANTS["GP"]}]
    for row in variants.values():
        row["evidence_policy"] = {**row["semantics"], **row["operational_evidence"]}
    return {
        "cohort": list(cohort), "candidate_results": variants,
        "frontier_status": "OBSERVED_PASS_SUBPOOL" if measured else "NO_OBSERVED_LOCAL_PASS",
        "known_pass_ids": sorted(measured), "raw_minimal_known_pass_ids": raw,
        "certified_pool_minimal_ids": confirmed, "undecided_ids": undecided,
        "complete_local_pool": not undecided,
        "semantic": policy(variants, measured, "semantics"),
        "semantic_raw_minimal_only": policy(variants, raw, "semantics"),
        "evidence_aware": policy(variants, measured, "evidence_policy"),
        "evidence_aware_raw_minimal_only": policy(variants, raw, "evidence_policy"),
        "comparison": comparison,
        "semantic_zero_loss_alternatives_at_gp_footprint_or_better": equivalent,
        "reference_harness_status": {key: row["verdict"] for key, row in reference.items()},
    }


def planned_rows(case):
    if case != "622":
        variants, names, reference = EXTENSIONS[case]
        result = {(variant, mode, name, "extension") for variant in variants
                  for mode in ("A", "B") for name in names}
        mode = "A" if case == "625" else "B"
        return result | {("actual", mode, name, "reference") for name in reference}
    result = {(variant, mode, name, "primary") for variant in VARIANTS
              for mode in ("A", "B") for name in PRIMARY}
    result.update((variant, mode, name, "regression") for variant in ("O", "GP")
                  for mode in ("A", "B") for name in REGRESSION)
    result.update(("GP", "B", REFERENCE + name, "reference")
                  for name in ("modulus_one", "small", "full_nonunit"))
    result.add(("I", "B", REFERENCE + "public_alignment_one", "reference"))
    return result


def measurement_summary(rows, case):
    expected = planned_rows(case)
    observed = {}
    for row in rows:
        if row["case_id"] == case:
            key = tuple(row[field] for field in ("variant_id", "mode", "harness_id", "harness_scope"))
            if key not in expected or key in observed:
                raise ValueError(f"Unexpected or duplicate observation: {key}")
            observed[key] = row["verdict"]
    counts = Counter(observed.values())
    return {
        "case": case, "planned": len(expected), "recorded": len(observed),
        "with_pass_or_fail": counts["PASS"] + counts["FAIL"], "verdict_counts": dict(counts),
        "not_run_count": len(expected - observed.keys()),
        "not_run": [dict(zip(("variant_id", "mode", "harness_id", "harness_scope"), key))
                    for key in sorted(expected - observed.keys())],
    }


def proxy_comparison(rows, output):
    file = io.StringIO(newline="")
    writer = csv.writer(file)
    writer.writerow(("case_id", "proxy_variant", "proxy_local_pass", "upstream_variant",
                     "assertions_enabled_attempt_verdicts", "comparison_status"))
    with (ROOT / "baseline/variants.csv").open(newline="") as proxies:
        for proxy in csv.DictReader(proxies):
            case = proxy["case"].removeprefix("Kani-")
            variant = PROXY_VARIANTS[case].get(proxy["variant"])
            outcomes = sorted({row["verdict"] for row in rows if
                               row["case_id"] == case and row["variant_id"] == variant
                               and row["mode"] == "A" and row["harness_scope"] in {"primary", "extension"}})
            status = "NO_EXACT_INTERVENTION_ANALOGUE" if variant is None else "UPSTREAM_NOT_RUN"
            if outcomes:
                status = ("SCOPED_COMPARISON_ONLY" if {"PASS", "FAIL"}.intersection(outcomes)
                          else "NO_UPSTREAM_PROPERTY_VERDICT")
            writer.writerow((case, proxy["variant"], proxy["local_pass"], variant,
                             "|".join(outcomes), status))
    write(output, file.getvalue())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, nargs="*")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    parser.add_argument("--case", choices=("622", *EXTENSIONS), default="622")
    args = parser.parse_args()
    rows = []
    for path in args.input or []:
        with path.open(newline="") as file:
            rows.extend(csv.DictReader(file))
    answer = {"evidence": "measured upstream replay rows only",
              "bounds": "conservative under correlated loss, conditional on measured PASS subpool",
              "modes": {mode: {name: assess(rows, mode, cohort) for name, cohort in (
                  ("primary", PRIMARY), ("sentinel", PRIMARY[:1]))} for mode in ("A", "B")}}
    args.output.mkdir(exist_ok=True)
    write_json(args.output / "measurement_summary.json", measurement_summary(rows, args.case))
    proxy_comparison(rows, args.output / "proxy_comparison.csv")
    write_json(args.output / "frontier_actual.json", answer)
    file = io.StringIO(newline="")
    writer = csv.writer(file)
    writer.writerow(("mode", "cohort", "variant_id", "verdict", "harnesses",
                     "raw_minimal_observed", "pool_minimal_certified"))
    for mode, cohorts in answer["modes"].items():
        for cohort, result in cohorts.items():
            for name, row in result["candidate_results"].items():
                writer.writerow((mode, cohort, name, row["local"],
                                 "|".join(row["harnesses"].values()),
                                 name in result["raw_minimal_known_pass_ids"],
                                 name in result["certified_pool_minimal_ids"]))
    write(args.output / "variant_aggregate.csv", file.getvalue())


if __name__ == "__main__":
    main()
