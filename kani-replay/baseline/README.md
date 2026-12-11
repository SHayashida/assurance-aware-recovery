# Assurance-aware recovery of contract-based programs

`paper.pdf` is the revised English research manuscript; `paper.tex` is its LaTeX source. This is a research draft, not a claim of peer review or submission readiness.

## Reproduce the new experiments

From this directory, use Python 3 and the system Z3 shared library (tested with Z3 4.13.3):

```sh
python evaluate.py
python guard_check.py
python smt_check.py
python check_correlations.py
python apply_frontier.py
pdflatex paper.tex
pdflatex paper.tex
```

Outputs: `results.json`, `variants.csv`, `guard_results.json`, `smt_results.json`, `correlation_results.json`, `application_frontier.json`. `provenance.md` records the public PRs and exact inspected commits. The five scripts are independent of the original repository except for the declared hand-translated models; the application script consumes `results.json`. No external downloads are necessary for the finite experiments. `smt_check.py` needs libz3 accessible via ctypes.

## Claim boundary

- Six public PRs inspected; three reduced, executable case models. Their authors' Kani/CBMC results are historical evidence only. No actual upstream Kani or Dafny runs, no independent requirements reviewer, no automated AST/VC extraction.
- 18 deliberately constructed variants: 11 local proxy passes, 7 with a specification gap, 8 with an evidence gap. Not population statistics, not actual rejected patches.
- 20 SMT queries of reduced formulas; 44 guards; 46,656 interval and 216,000 correlated loss-family configurations; 3,375 fiber compositions. No mismatch with the specified mathematical predictions. Z3 UNSAT results are not kernel-certified.
- New theorems are ordinary mathematical proofs; no new Lean formalization. The product model assumes independent candidate completions, and the output-fiber composition assumes independent per-input outputs. Uncertain Pareto analysis and abstract diagnosis are established fields; novelty is a candidate hypothesis about the reference-relative verification-evidence interface, not priority for generic optimization mechanics.
- A full upstream replay with independently reviewed reference checks, and a second project/held-out evaluation, remain blockers for strong empirical SE claims.

## Native-verifier replay handoff
`CODEX_TASK.md` contains the actual-replay protocol. The manuscript has been revised for standalone anonymous review, but the Kani/CBMC experiments have not been executed in this environment. The original model artifacts are unchanged in scientific meaning. The prompt prescribes a paired pre/post factorial experiment and independent reference obligations; actual outcomes must be recorded separately.
