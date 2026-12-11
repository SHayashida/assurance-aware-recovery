# Protocol addendum 01

This retrospective addendum follows peer feedback. The UTC drafting cutoff,
the exact source CSV hashes, all verdicts observed at that cutoff, and open
repository-pin command receipts are recorded in
`results/addendum-01/draft_cutoff.json`. The existing author-pin protocol,
repository-pin sensitivity protocol, reference harnesses, raw logs, datasets,
and budgets remain archived under their original paths and in commit
`7be56d9` where previously committed. Observations that arrived later are
identified separately. There is no alternative preregistration claim.

## A1. Contract activation and nonvacuity

Inspect the exact Kani macro and compiler sources for both pins. Distinguish
source availability from verification treatment. The treatment field is
`ASSERTED`, `ASSUMED`, `SUPPRESSED`, `COMPILED_OUT`, or `UNKNOWN`. Require
an identified target property and its result to report an asserted check.
Check reachability using explicit covers for the required strata, or retain
unknown reachability when a sufficient cover is absent. Keep an observed
property failure even when a cover after the failing check fails. Record
emitted unwind properties and their results separately from missing
unwind properties. Report scope as an upstream harness, independent
reference harness, or synthetic caller.

GE is the negative control for the old postcondition at modulus one.
A target-property counterexample is evidence for that inconsistency. A pass
without confirmed activation or a failure on another property leaves the
GE postcondition experiment unresolved.

## A2. Partial-evidence frontier

Report REQUIRED_DOMAIN, ADMISSIBLE_DOMAIN, POST_DEFINED, POST_NONEMPTY,
POST_IMPLIES_REFERENCE, IMPLEMENTATION_REFERENCE, and EVIDENCE_COVERAGE
separately. Record vacuous entailment and a failed nonemptiness obligation
independently. Use mathematical source-contract evidence for the first
five where justified, direct implementation checks for the sixth, and
property and coverage evidence for the seventh. Preserve UNKNOWN and
TIMEOUT in the observation layer and identify their effect on assurance.

Use the original touch-any footprint map for internal scope. For each
scope and toolchain report the confirmed local PASS set, definite semantic
losses, unresolved assurance obligations, evidence gaps, raw minima and
conditional certain/possible frontier bounds. Candidate loss bounds are
conservative where exact correlated loss families or candidate independence
are unestablished. Report unknown local eligibility separately and qualify
coverage of the full declared candidate family. Compare candidates and
unique frontier labels. Full-pool guarantee loss requires examining all
potentially relevant raw minima, including I within its own scope.

## A3. Scope and candidates

* Internal contract recovery: the original 13 feasible source variants
  O, G, P, GP, E, GE, PE, GPE, D, DP, DE-old, DE, and I, with A/B modes
  evaluated separately. The original mathematical modular-inverse domain
  and contract obligations apply to the internal helper. The caller patch
  I leaves the old internal precondition and postcondition in place.
* Client-facing recovery: the same upstream variants, source fingerprints,
  four-harness primary local comparison, and A/B settings. The independent
  reference obligation in the existing independent harness is the least
  offset at alignment one for a raw u16 pointer across all addresses,
  without dereference. The API documentation specifies the alignment
  relation and element units. Least-offset zero is the harness's
  additional explicit requirement within this restricted scope. The
  public API signature and align_offset precondition are unchanged by these
  patches. This assessment scope covers alignment one only. An independent
  client proof or counterexample determines implementation conformance.
  The reference does not impose an internal inverse contract on a call
  that I bypasses. Compare the same change footprints and flag any
  unavailable client-scope result.
* The already-executed extracted-body suite keeps its original 12-variant
  pool and synthetic caller. It has no client-facing substitute for I.
  The repository-pin sensitivity suite keeps its original O/GP/G/P
  sentinel-only pool. Neither is pooled with the four-harness author-pin
  cohort. Scoped suppression S remains outside the measured pool.

## A4. Resources and interruption

Run harnesses serially at the original 600-second cap. A changed budget
requires a separate condition. Report TIMEOUT, confirmed OOM, BUILD_ERROR,
UNSUPPORTED, verification FAIL, and execution interruption independently.
A signal alone does not establish OOM. Preserve interrupted and raw
observations. If a safety control interrupts an action, record its stage
and completed artifacts.

## A5. Artifact integrity

Validate the existing baseline files against the preserved handoff
manifest. The cross-ZIP equality of `application_frontier.json` and
`check_correlations.py` is a supplied audit fact. Record only the local
archive checks that were independently executed. The package has no
`application_frontier_2.json`.

## A6. Replay provenance

Verify the predecessor configuration and each Kani source pin directly.
Distinguish successful core compilation, a completed harness listing,
and a property-level result from an exact invocation. Preserve the
frozen listing gate and raw verifier verdict when these disagree.
Audit any historically plausible compatible commit against the
predecessor's helper, caller, harness, and verification settings before
calling it a replay. Treat a source change or a different toolchain as a
separate experiment. Preserve the author-pin compiler failures and the
extracted-body measurements. Publish all new derived evidence in
`results/addendum-01/` so the raw CSVs and original frontiers remain intact.
