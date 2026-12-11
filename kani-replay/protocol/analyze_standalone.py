#!/usr/bin/env python3
"""Compare synthetic caller outcomes and source obligations, outside upstream."""
import argparse
import csv
from pathlib import Path

from analyze import policy, subset_minima
from journal import digest, read_json, write_json
from prepare import ROOT, VARIANTS
from replay import PROPERTY, spec
from standalone622 import CONTROLS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    with (args.directory / "standalone_replay.csv").open(newline="") as file:
        rows = list(csv.DictReader(file))
    indexed = {(row["variant"], row["mode"], row["harness"]): row for row in rows}
    if len(rows) != len(indexed):
        raise ValueError("Duplicate standalone observations")
    checks = {}
    log_digests = {}
    for key, row in indexed.items():
        journal = args.directory / "commands" / "-".join(key)
        records = [read_json(path) for path in sorted(journal.glob("*/record.json"))]
        matching = [Path(record["log"]).name for record in records
                    if row["log_sha256"] in record["artifacts"].values()]
        if not matching:
            raise ValueError(f"No log receipt for {key}")
        log = ROOT / "logs" / args.directory.name / matching[-1]
        if digest(log) != row["log_sha256"]:
            raise ValueError(f"Standalone raw log hash mismatch: {log}")
        log_digests[str(log.relative_to(ROOT))] = row["log_sha256"]
        checks[key] = [p.groupdict() for p in PROPERTY.finditer(log.read_text(errors="replace"))]

    references = {name: indexed.get(("GP", "B", name), {}).get("verdict", "NOT_RUN")
                  for name in ("reference_unit", "reference_small", "reference_full_nonunit")}
    implementation = ("PROVED" if references["reference_unit"] == references["reference_full_nonunit"] == "PASS"
                      else "UNKNOWN")
    report = {
        "scope": "synthetic caller of an extracted Rust function; excluded from upstream frontier",
        "local_inputs": [[0, 1], [3, 8]],
        "source": "frozen PR #622 contract clauses and extracted unchanged helper body",
        "local_post_evidence_scope": "two synthetic inputs only",
        "reference_proof_scope": references,
        "csv_sha256": digest(args.directory / "standalone_replay.csv"),
        "logs": log_digests, "modes": {},
    }
    for mode in ("A", "B"):
        candidates = {}
        for name in CONTROLS:
            key = name, mode, "local_caller"
            edits = VARIANTS[name]
            result = indexed.get(key, {})
            post_status = "REFUTED" if ("E" not in edits or mode == "B") else "UNKNOWN"
            if any("% m ==" in prop["description"] and prop["status"] == "SUCCESS"
                   for prop in checks.get(key, [])):
                post_status = "PROVED"
            semantics = spec(edits)
            candidates[name] = {
                "edits": edits, "verdict": result.get("verdict", "NOT_RUN"),
                "semantics": semantics, "local_post_evidence": post_status,
                "evidence_policy": {**semantics, "local_post_check": post_status,
                                    "independent_full_width_evidence": implementation if name == "GP"
                                    else "UNKNOWN"},
            }
        passing = {name: frozenset(row["edits"]) for name, row in candidates.items()
                   if row["verdict"] == "PASS"}
        minima = subset_minima(passing)
        report["modes"][mode] = {
            "candidates": candidates, "raw_minimal_known_pass_ids": minima,
            "complete_local_pool": all(r["verdict"] in {"PASS", "FAIL"} for r in candidates.values()),
            "semantic": policy(candidates, passing, "semantics"),
            "raw_minima_semantic": policy(candidates, minima, "semantics"),
            "evidence_aware": policy(candidates, passing, "evidence_policy"),
            "raw_minima_evidence_aware": policy(candidates, minima, "evidence_policy"),
        }
    write_json(args.directory / "frontier_standalone.json", report)


if __name__ == "__main__":
    main()
