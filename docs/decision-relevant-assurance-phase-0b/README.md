# Phase 0B — Repair-search information loss

**Phase 0B decision: STOP.** The source audit confirms that real tools can omit candidate branches or stop before generating other candidates. It did not establish an acceptable repair lost through one of those decisions. On the single tested benchmark, ordinary domain checking and direct constraint search both retain the same acceptable repair as the reported tool search. The prior Phase 0 decision remains **REDESIGN**. This is a bounded empirical result, with no inference about unobserved candidates. [Phase 0 decision](../decision-relevant-assurance/GO_NO_GO.md) · [Tool-by-tool source audit](search_audit.md)

## One benchmark, DivRem

The published case supplies a preexisting caller requirement that includes negative divisors. The authors report both a callee weakening and a caller strengthening. Both discharge the same original call-precondition failure in this phase's serial Dafny checks. The callee weakening preserves the caller's domain. The caller strengthening rejects previously legal inputs such as `(d,n) = (1,-1)`. The mixed variant also excludes those inputs. Its omission does not hide an acceptable candidate. [Published case and Table I](https://haslab.github.io/SpecRep/pubs/ASYDE-ASE23.pdf) · [Protocol and candidate provenance](divrem_protocol.md)

| Candidate | Source of the edit | Local Dafny verdict | Preserves original caller domain | Local inclusion-minimal |
| --- | --- | --- | --- | --- |
| O | Exact pinned benchmark | FAIL at the call precondition | Yes | Ineligible |
| W | Published callee weakening | PASS | Yes | Yes |
| S | Published caller strengthening | PASS | No | Yes |
| WS | Researcher-constructed combination | PASS | No | No |

The two historical candidates were reconstructed from the authors' reported formulas. The measurements are new full-file verification and domain-implication checks. The original ContractChecking generator was not rerun. In particular, the absence of WS from the relevant source branch is explained by how `Strengthening` receives seeds and by the paper's reported passing pure weakening. It is not an observation from a fresh candidate trace at the audited checkout. The aggregate C# expression grammar also differs from the case's clause-level published description. [Source audit](search_audit.md) · [Raw measurements](divrem_results.json)

## Strong baselines

All comparisons below use the same four-candidate edit vocabulary and the same original caller domain. Time is the sum of observed single-run process latencies for the listed work. The first two rows share the same recorded four Dafny outcomes. These sums describe retrospective schedules over the recorded checks. They provide no tool-throughput comparison. No check timed out or returned UNKNOWN. [Raw measurements](divrem_results.json)

| Selection policy | Work accounted for | Wall time | Retained | Acceptable candidates lost within measured pool |
| --- | --- | ---: | --- | ---: |
| Local verification, inclusion minima, then domain check | 4 local verifications, 2 separate domain checks | 4.316 s | W | 0 |
| Local and domain checks before minimization | 4 local verifications, 4 separate domain checks | 4.329 s | W | 0 |
| Direct search with acceptance in the constraints | 1 solver process with 2 `check-sat` queries, 1 full verifier confirmation of W | 1.086 s | W | 0 |

The direct constraints encode the two contract choices, call-site compatibility and preservation of the original caller domain. Z3 selected `weaken = true, strengthen = false`. Excluding that assignment made the constraints unsatisfiable. The separate Dafny run establishes that W verifies with the unchanged implementation. The direct template covers this benchmark's declared vocabulary. It is not a general Dafny repair generator.

## Interpretation

The finite benchmark can exercise the distinction between a locally sufficient subset and a larger repair. All assurance-acceptable evidence here points to a repair already among the raw minima. Theorem 4.1 concerns reuse of inclusion-minimal local passes for the report frontier. The SpeciFix budgets and DafnyFix early stopping are different mechanisms. The ContractChecking seed gate resembles a subset skip in this particular two-edit comparison, but WS does not supply a lost assurance label. There is no positive empirical witness for the theorem's failure condition in Phase 0B.

SpeciFix's per-fault experiment archives could not be recovered from the advertised URLs. No acceptable repair omitted by its proposal caps was verified. DafnyFix's frozen implementation search provides an early-stopping example without a contract-edit witness. ICEBAR already demonstrates oracle-gated acceptance in a related repair domain. These evidence limits bound the STOP decision to this investigation. [Tool-by-tool source audit](search_audit.md)

## Reproducing the checks

Fetch `xbreu/ContractChecking@a0e1fd17c1b607c01f1b2ea7e7d484a5e5100dcf` and extract `test.dfy` with `git show`. Its SHA-256 is `fbbf94f4b7969ab74e8fd3010e8c09bccbec6f27699be9897a48bf60cb0be4c5`. Keep its bytes as `O.dfy`. For `W.dfy` replace the callee's `requires n > 0` with `requires n != 0`. For `S.dfy` insert ` requires d < n` on a new line after the caller's original ` requires n != 0`. Apply both to obtain `WS.dfy`. Preserve the original indentation, newlines and trailing bytes. The result JSON has the expected input hashes, argument lists and solver input text. [Pinned benchmark](https://github.com/xbreu/ContractChecking/blob/a0e1fd17c1b607c01f1b2ea7e7d484a5e5100dcf/test.dfy) · [Raw measurements](divrem_results.json)

Use the official arm64 macOS Dafny 4.11.0 archive with the SHA-256 recorded in the results. Its verifier reports commit `fcb2042d6d043a2634f0854338c08feeaaaf4ae2`. Use the bundled Z3 4.12.1 for both the independent solver and Dafny's `--solver-path`. Write the `domain_input` and `direct_input` strings from the results to the indicated `.smt2` files and invoke the serial commands recorded there. Executable names in the ledger stand for the corresponding archive paths. The arm64 archive includes both `z3-4.12.1` and `z3-4.14.1`. The chosen solver version is explicit in every command. [Dafny release](https://github.com/dafny-lang/dafny/releases/tag/v4.11.0)
