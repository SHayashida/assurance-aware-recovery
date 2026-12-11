# Reproducibility

This final directory contains the manuscript, claim and audit records, an offline evidence checker and two source diffs. Its companion evidence stays in the same repository checkout. Preserve the directory layout when transferring the package.

| Evidence | Repository location |
| --- | --- |
| Final target gate, factorial receipts, raw logs, property and frontier audit | [Addendum 02 results](../kani-replay/results/addendum-02/) and [protocol](../kani-replay/protocol/addendum_02.md) |
| Prior source compatibility, author pin and scope policies | [Addendum 01](../kani-replay/protocol/addendum_01.md), [source audit](../kani-replay/reference/source_compatibility_audit.md), [replay report](../kani-replay/REPLAY_REPORT.md) |
| Native patch identity and independent arithmetic reference | [Patches](../kani-replay/patches/) and [reference assessment](../kani-replay/reference/PR622.md) |
| Extracted caller, assertions, covers and reference probes | [Archived CSV](../kani-replay/results/standalone-kani-checked/standalone_replay.csv) and [logs](../kani-replay/logs/standalone-kani-checked/) |
| Finite models, guard vocabulary, SMT formulas and regressions | [Baseline scripts and immutable outputs](../kani-replay/baseline/) |
| External maintenance, case feasibility and CI evidence | [Phase 0 gate](../docs/decision-relevant-assurance/GO_NO_GO.md) |
| Tool-source revisions, DivRem inputs via hashes, raw solver output | [Phase 0B report](../docs/decision-relevant-assurance-phase-0b/README.md) and [case ledger](../docs/decision-relevant-assurance-phase-0b/divrem_results.json) |

## Read-only artifact checks

From the repository root:

```sh
python3 manuscript/check_evidence.py
(cd kani-replay && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v)
(cd manuscript && shasum -a 256 -c SHA256SUMS)
```

The checker verifies published manifests and raw log hashes, checks the target assertions and reachability classifications, independently recomputes the internal certificate from the declared edit and source predicates, and verifies the recorded DivRem results. With an optional `--divrem-dir` the four reconstructed Dafny inputs are checked against the recorded hashes. The reconstruction uses the pinned benchmark and exact edits in the [Phase 0B protocol](../docs/decision-relevant-assurance-phase-0b/divrem_protocol.md). The optional `--z3 /path/to/z3` flag replays the twenty archived reduced SMT-LIB queries. Existing query predictions and historical verdicts are still checked without that flag. This checker makes no network calls and launches no Kani proofs.

To rerun the four existing finite scripts, copy `evaluate.py`, `guard_check.py`, `check_correlations.py` and `apply_frontier.py` from `kani-replay/baseline` to a scratch directory and execute them in that order. Compare their JSON and CSV outputs to the archived counterparts. The original C-API SMT script uses a shared Z3 library. The consolidation used the bundled Dafny 4.11.0 Z3 4.12.1 CLI to replay the same archived formulas. All twenty verdicts agreed.

Exact historical Kani commands and pins are in the archived receipts and the [replay guide](../kani-replay/README.md). Follow the guide for a separate restart only if needed. The consolidation checked evidence and did not rebuild Kani, restart a verification job or verify full replay from a clean third-party environment.

## Compile and review

From this final directory, with TeX Live and packages imported by `paper.tex`:

```sh
mkdir -p build
latexmk -pdf -halt-on-error -interaction=nonstopmode -outdir=build paper.tex
pdftoppm -r 100 -png build/paper.pdf build/page
```

The bibliography is embedded in TeX. Listings and tables are self-contained. The delivered PDF is the archived compile. PDF metadata can vary across build dates or TeX distributions. Verify publication-style layout, artifact anonymity and author disclosures against the selected venue's requirements before submission.

## Manuscript snapshot

The current TeX and PDF are the final consolidation. Their exact hashes are listed in this directory's manifest. Earlier manuscript states preserved as part of the replay evidence are linked in the [artifact guide](../README.md). The main review entry point is the current manuscript.
