# Assurance-Aware Recovery of Contract-Based Programs

Companion artifact for *When Verification Passes after Relaxation: Assurance-Aware Recovery of Contract-Based Programs*.

The study asks when locally inclusion-minimal verification repairs preserve the information needed for assurance assessment. One pinned upstream Kani harness gives a counterexample under the internal source-contract policy. The guard-only repair covers the target label under the public source policy. In the DivRem control, three selection strategies retain the same acceptable repair. The archive preserves both negative study decisions and the unresolved public implementation claim.

| Material | Location |
| --- | --- |
| Final manuscript | [PDF](manuscript/paper.pdf) · [LaTeX](manuscript/paper.tex) |
| Evidence and reproduction | [Guide](manuscript/REPRODUCIBILITY.md) · [Claim–evidence matrix](manuscript/CLAIM_EVIDENCE_MATRIX.csv) · [Empirical audit](manuscript/EMPIRICAL_AUDIT.md) · [Theorem audit](manuscript/THEOREM_AUDIT.md) |
| Exact upstream targeting | [Frozen protocol](kani-replay/protocol/addendum_02.md) · [Replay CSV](kani-replay/results/addendum-02/targeted_replay.csv) · [Property audit](kani-replay/results/addendum-02/target_property_audit.json) · [Thirteen-candidate certificate](kani-replay/results/addendum-02/theorem_4_1_witness.json) |
| Reduced and extracted experiments | [Finite and SMT models](kani-replay/baseline/) · [Extracted Kani ledger](kani-replay/results/standalone-kani-checked/standalone_replay.csv) |
| Maintenance and search controls | [Phase 0 decision](docs/decision-relevant-assurance/GO_NO_GO.md) · [Phase 0B report](docs/decision-relevant-assurance-phase-0b/README.md) · [DivRem raw outputs](docs/decision-relevant-assurance-phase-0b/divrem_results.json) |
| Claim boundaries | [Negative results](manuscript/NEGATIVE_RESULTS.md) · [Related-work audit](manuscript/NOVELTY_AUDIT.md) |

## Offline verification

Run from the repository root with Python 3 and a SHA-256 utility. The tests and checker use archived evidence and work without a Kani installation or network access.

    shasum -a 256 -c SHA256SUMS
    python3 manuscript/check_evidence.py
    (cd kani-replay && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v)

On Linux, use sha256sum -c SHA256SUMS if shasum is unavailable. The checker reads the raw logs, checks the targeted factorial and postcondition controls, recomputes the certificate, and checks the recorded DivRem verdicts. It also verifies the frozen manifests against their corresponding snapshots. Reports and earlier drafts under kani-replay are historical evidence. Use the final manuscript above for interpretation. To build it, run latexmk -pdf paper.tex from the manuscript directory.

The [release notes](RELEASE.md) record provenance, third-party notices, and the relationship between the review archive and a future public release.
