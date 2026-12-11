# Protocol Addendum 02 — Targeted Upstream Confirmation

## Scope and cutoff

This addendum is retrospective for all observations in
`results/addendum-02/freeze_cutoff.json`. That file records the UTC cutoff,
available rows, and command receipts. The previously started serial
sensitivity job continues under its own frozen protocol. Its commands that
start after this cutoff are identified as post-cutoff observations from the
pre-existing job. The original protocol and Addendum 01 retain their verdicts.
No inventory is rerun for this track.

The targeted factorial is O, P, G, GP under modes A and B. It uses the original
upstream sentinel `slice::verify::align_to_from_u16::align_to_u8` at the exact
predecessor `6503980d324f6b44bf372da0d1204920bfbf6f97`, Kani
`d4df833c8f8f18e632e7b0a7945bb2161f708990`, Rust `nightly-2025-11-25`,
and CBMC 6.8.0. Keep the original 600-second wall budget and serial execution.
If a valid existing row is available, reuse its raw log and receipt. A changed
time budget, source, harness, toolchain or configuration requires a separate
measurement condition. Record an active, interrupted, timed-out, OOM, build
error, unsupported, or completed invocation explicitly.

## Targeted eligibility

The evidence gate for an individual invocation requires all of the following.

1. A verified base archive, variant and pin binding, matching checkout and raw
   log fingerprints, and the receipt's exact `verify-std` argument vector.
   The existing unstable features, `--exact`, package/feature selection,
   object bits 12, and mode-specific dependency flag must match. Confirm
   the end status, process exit code, Kani's exact-name checking message,
   and its single-harness summary.
2. At least one reported unwind assertion, the existing unwind checks left
   enabled, and every reported unwind result SUCCESS or UNREACHABLE. Reject
   an otherwise reported success with undetermined properties, a reachable
   unsupported construct, an undefined function, or a failed required check.
   Preserve failures separately from execution and tool failures.
3. Mode A requires a reported SUCCESS or FAILURE for an actual
   `ptr::align_offset` / `mod_inv` assertion at the source requires clause
   matching the variant. Keep other copies of that clause identified as
   UNREACHABLE. The native pin enables assertion reachability checks; its
   renderer changes successes of unreachable assertions to UNREACHABLE.
   A PASS requires a reachable successful target assertion and no failures.
   A target FAIL requires an actual FAILURE for the matching assertion in
   the exact invocation. The slice destination has alignment one and the
   source element stride is two. On the reachable dependency path the
   source arithmetic specializes the helper call to (0,1).
4. Mode B requires the explicit `--no-assert-contracts` flag, absence of
   the dependency guard assertion, and a successful reachable postcondition
   property of the harness's proof target `[u16]::align_to::<u8>` for PASS.
   This is a suppression control. It cannot establish the dependent guard.
   The proof target's own precondition is assumed by `proof_for_contract`;
   its postconditions are checked. The upstream harness chooses a valid
   subslice from a nondeterministic 100-element array. The audited harness
   adds no explicit stub or assumption. Upstream implementations and
   verifier models retain their existing assumptions.
5. The helper's advertised inverse postcondition is compiled out in Kani for
   O/P/G/GP in both modes. No targeted PASS establishes that postcondition,
   a full-width independent reference proof, a public alignment-one proof,
   or a complete harness inventory. Record inventory coverage separately.
   A listing TIMEOUT does not change the targeted gate or the historical
   original-protocol verdict.

## Theorem 4.1 test

The readout tests the criterion directly, for the repository-pin sentinel in
mode A and the internal source-contract specification policy. Keep the original
13 feasible candidate identities, including I; the four factorial observations
can constrain this larger fixed pool. Use exact edit sets and the existing
set-valued footprint, with precondition, postcondition, and implementation
units. The internal semantic loss includes only the five independently audited
source-contract obligations. Implementation and evidence obligations are
tracked separately and also evaluated as an uncertainty-aware policy.

For each candidate compare its footprint to GP's, its definite loss to GP's
label, its local eligibility, and every proper-subset relation. A confirmed
passing proper subset rules out raw minimality even if the superset is
unmeasured. A definite loss outside GP's exact semantic loss or a footprint
outside GP's footprint rules out weak dominance. Exhibit a supported
counterexample to reuse if GP passes and each candidate is excluded from
being a raw-minimal weak dominator by one of these facts. Otherwise retain
unresolved candidates and test the weaker known-pass subpool separately.
A single confirmed covering raw minimum refutes a GP-label counterexample
only for the stated scope and loss policy. It cannot establish equality of
the entire frontier.

Assess the public alignment-one scope independently. Its API domain is
unchanged and there is no edited advertised public postcondition. With an
implementation requirement, the independent public guarantee is unknown
until a scoped proof exists. I is retained under both scopes. An implementation
footprint cannot weakly dominate GP's pre-/postcondition footprint under
componentwise set inclusion, even if I independently achieves zero public
loss. A public source-specification comparison may differ from the internal
label test. Do not infer public verification from the slice sentinel.

Use conservative conditional Certain/Possible bounds for unresolved losses.
Theorem 4.3 needs independent interval completions and Theorem 4.4 exact
loss families with the independence assumptions specified in the paper.
Shared source and evidence do not justify those assumptions here. Retain
all unknown local eligibilities and report completeness separately.

## Additional resource decision

Decide whether D, I, GE or GPE need another targeted invocation only after
applying the weak-dominance certificate. In the internal semantic GP-label
test they can be excluded by known semantic losses, a non-subset footprint,
or an observed passing proper subset. If these facts settle the
certificate, do not launch these extra variants just to complete the frontier.
The existing synthetic GE/GPE checks remain separate negative and positive
controls. Keep the safety boundary and all historical receipts.
