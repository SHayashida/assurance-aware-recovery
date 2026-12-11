# Phase 0 gate decision

**REDESIGN. No minimal verifier replay was started.**

**Challenge 12 has the strongest external decision evidence.** A real reviewer requested a change when #544 removed shared annotations. A real maintainer later named nonvacuity as the main advantage of the accepted #637. Source fingerprints support a legitimate common-base projection of the power mechanisms. These are two distinct decision events. The first concerns where the workaround changes verification. The second compares whole challenge submissions. [Change request](https://github.com/model-checking/verify-rust-std/pull/544#pullrequestreview-4947343751) · [Decision to close #544](https://github.com/model-checking/verify-rust-std/pull/544#issuecomment-5414580840)

| Case | H1: same local goal | H2: independently grounded difference | H3: decision change due to raw-minimum filtering | Gate |
| --- | --- | --- | --- | --- |
| #544 / #637 / #327 / #71 | Plausible for u8 power safety, supported by the matching primitive blocks and historical reports. Published whole-PR verdicts differ in scope, pins, and proof form. | Yes for proof scope and nonvacuity evidence. No demonstrated natural modular client differentiator for the narrow power summaries. | Unestablished. Scope-preserving alternatives can themselves be raw minima. Covers directly address the main reported selection reason. | REDESIGN |
| #627 | Well-defined single-call comparison; deletion needs a same-mode result. | Yes, length of the documented raw slice and defined contract evaluation. | Deletion and preservation are mutually exclusive single-site edits. Both survive raw-minimum filtering if both pass; direct strength analysis separates them. | REDESIGN |
| #625 | Scope one pointer API and establish its observed caller/property. Full PR combines changes. | Yes, zero-size validity and nonzero allocation requirements. | Requires evidence that a weaker proper subset really passes the matched local goal. Direct domain regression is a credible baseline. | REDESIGN |
| #626 | Historical address-comparison recovery is reported. A second comparable repair/client is unestablished. | Existing virtual-dispatch harness exercises behavior; no evidence recovered that it uses the lost metadata predicate as a modular guarantee. | Unestablished. Requiring a researcher-created metadata-identity obligation would bias the comparison. | INCONCLUSIVE |

The observed primary decision is consistent with conventional nonvacuity checks. The study has yet to isolate a decision that changes when the selection policy can consider nonminimal local repairs. A stronger test would require a naturally grounded guarantee that makes the fixed policy select a confirmed nonminimal candidate from the full pool, followed by a comparison with ordinary strength, regression, and nonvacuity baselines.

[Feasibility audit](case_feasibility.md) · [Candidate matrix](candidate_patch_matrix.csv) · [Reference obligations](reference_obligations.md) · [Decision evidence](maintainer_decision_evidence.md) · [Baseline comparison](baseline_comparison.md) · [Conditional replay design](minimal_replay_plan.md)
