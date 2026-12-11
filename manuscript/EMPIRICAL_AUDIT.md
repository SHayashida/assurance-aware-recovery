# Independent empirical audit

## Evidence and source selection

The supplied TeX is the primary editorial base. It contains the complete Addendum 02 factorial, the original gate distinction, the internal and public GP-label claims, and the extracted coverage qualifications. A content diff against the repository version showed these editorial refinements on top of the same matrix. The originals are preserved. Audit used both protocol addenda, the historical author-pin replay report, source and patch artifacts, property records and logs, the two decision studies and the original reduced outputs. Data availability was judged by file content and linkage.

## Native and extracted results

| Record | Audited finding | Evidence boundary |
| --- | --- | --- |
| Exact repository-pin factorial | A: O and P fail the reachable oddness property. G and GP pass the reachable guarded property. B: all four pass with the dependency guard absent and a reached slice postcondition. | One upstream slice sentinel. All four 600 s inventory calls timed out. Original-protocol PASS eligibility remains UNKNOWN while the direct target result is retained. |
| Author-pin predecessor | Four direct invocations fail to build. The logs identify unsupported internal Rust attributes during compilation of core. | BUILD_ERROR. A source audit of the later author-pin revision supplies no execution verdict. |
| Native property scope | The guard's active property ends in `mod_inv::{closure#3}.assertion.2`. One generated copy is unreachable in each A run. All retained unwinding results are SUCCESS or UNREACHABLE. | The audited source specializes the reached helper call to (0,1). The helper inverse postcondition is compiled out. The slice proof target's requirements are assumed and its postconditions checked. |
| Extracted activation controls | GE and GPE use the same postcondition-property suffix `mod_inv::{closure#3}.assertion.5`. GE fails with entry satisfied and return unsatisfiable. GPE succeeds with both covers satisfied. | Synthetic two-input caller and author pin. This is the actual activation test, separate from the native compiled-out clause. |
| Extracted implementation checks | GP passes the independent arithmetic check at modulus one and nonunit powers of two through 256. Nonunit full-width check hits the wall cap. | Extracted body only. The separate concrete arithmetic execution reports 65,536 exhaustive and 282 boundary inputs. |
| Public scope | G with zero public source loss covers GP's public source label. The independent alignment-one implementation proof remains unresolved. | Source coverage of one label does not give whole-frontier equality. I remains in the declared pool with its own implementation footprint. |

The checker verified 46 Addendum 02 manifest entries, and all 27 extracted log hashes. It parsed the eight exact names and reachable property results against the stored audit, checked the emitted unwind records, and re-read the GE/GPE assertion and cover blocks. It used existing measurements only.

## Independent certificate recomputation

| Candidate(s) | Sufficient condition ruling out a raw-minimal weak dominator |
| --- | --- |
| O, P | Measured targeted A failure |
| G | Definite loss of POST_NONEMPTY |
| E, PE | Definite loss of REQUIRED_DOMAIN |
| D, DP, DE-old, DE | Definite loss of ADMISSIBLE_DOMAIN |
| GE, GP, GPE | Measured A pass of proper subset G |
| I | Implementation report unit outside GP's footprint |

The G patch changes only oddness admission, so the old congruence cannot be realized at one. The P patch changes the comparison to the residue of one, while wrapping preserves congruence because the modulus divides the word size. The retained preconditions and Bèzout's identity give exact source admission under G and a feasible corrected result relation. The D family admits the explicit noninvertible pair (0,2). The I patch adds a caller branch and retains the old internal contract. Re-evaluating the declared units and strict subset relations yields the table above without equating an unmeasured candidate to failure. GP's zero loss is for the five declared internal source obligations. It coexists with a compiled-out check and missing full-width implementation evidence.

## Contrast and external evidence

The DivRem input files retained locally match all four logged input hashes. The published W and S formulas are reconstructed edits. WS is a researcher-constructed union. The raw four Dafny outputs, domain formulas, one positive Z3 assignment, and the blocked unsatisfiability query identify W as the sole locally successful, domain-preserving member. Both filter schedules and direct constrained search retain W. This is a preservation result for one hard acceptance condition. It provides neither whole Pareto equality nor a fresh trace of the original generator.

The maintenance study inspected six PRs and keeps issue/review discussion distinct from code and CI evidence. Its public check ledger contains 1,214 records, including reruns where present. The #544 change request concerns shared loop annotations and verification coverage. The final closure credits #637's work on existing vacuous proofs and covers. Neither stage isolates the causal effect of raw-minimum selection. Phase 0 REDESIGN and Phase 0B STOP are maintained.

The four finite Python scripts reproduced their archived artifacts byte-for-byte in a temporary directory. The twenty archived SMT-LIB queries were replayed with Z3 4.12.1 and matched their recorded verdicts. The historical reduced-model runs use separately recorded Z3 versions. The 25 replay/checker tests passed. There was no new verifier campaign or clean third-party build of the pinned Kani environment.
