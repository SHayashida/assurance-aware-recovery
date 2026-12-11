# PR #622 source compatibility and property audit

## Toolchain pins and historical revision

The exact predecessor `6503980d324f6b44bf372da0d1204920bfbf6f97` and exact PR
head `987d76cf28b9bfceb680cb21ba3074f20ae10504` both specify Rust
`nightly-2025-11-25` and Kani `d4df833c8f8f18e632e7b0a7945bb2161f708990`.
The Kani checkout's own Rust file confirms that nightly. Its
`kani-dependencies` specifies CBMC 6.8.0 and Kissat 4.0.1. The author-reported
Kani source `152c6a8c875d9886a67e229247b4826d6105ccfd` instead pins
`nightly-2026-02-05` and CBMC 6.10.0. The experiment keeps these toolchains
and their results separate. [Predecessor Rust pin](https://github.com/model-checking/verify-rust-std/blob/6503980d324f6b44bf372da0d1204920bfbf6f97/rust-toolchain.toml) · [Predecessor Kani pin](https://github.com/model-checking/verify-rust-std/blob/6503980d324f6b44bf372da0d1204920bfbf6f97/tool_config/kani-version.toml) · [Native CBMC pin](https://github.com/model-checking/kani/blob/d4df833c8f8f18e632e7b0a7945bb2161f708990/kani-dependencies) · [Author CBMC pin](https://github.com/model-checking/kani/blob/152c6a8c875d9886a67e229247b4826d6105ccfd/kani-dependencies)

The public Rust and Kani pin histories contain a historical match,
`d106d2f1dce51b510482a1dd95a45a9a3b152904` (12 September 2026), which
explicitly pins the author-reported Rust and Kani combination. The audit
fetched the three exact revisions and computed SHA-256 fingerprints.
[Historical update](https://github.com/model-checking/verify-rust-std/commit/d106d2f1dce51b510482a1dd95a45a9a3b152904) · [Historical Rust pin](https://github.com/model-checking/verify-rust-std/blob/d106d2f1dce51b510482a1dd95a45a9a3b152904/rust-toolchain.toml) · [Historical Kani pin](https://github.com/model-checking/verify-rust-std/blob/d106d2f1dce51b510482a1dd95a45a9a3b152904/tool_config/kani-version.toml)

| Compared element | Exact predecessor versus historical pin match |
| --- | --- |
| `mod_inv` executable function | Byte-identical from the function signature through its closing brace |
| `mod_inv` contract | Historical revision already contains GP's modulus-one guard and normalized residue. The postcondition remains compiled out for Kani. |
| Caller bodies | The body of internal `align_offset` excluding its nested helper and its attributes, both raw-pointer wrappers, and slice `align_to` / `align_to_mut` are byte-identical within the audited blocks. |
| Caller attributes and surrounding sources | The later source adds RAPX annotations. Other pointer and slice operations changed, including allocation-related pointer contracts. Whole-source equivalence was not established. |
| Sentinel and regression harness source | The pointer and slice `verify` module blocks are byte-identical. The u16 sentinel macro invocation matches. |
| Verification configuration | The later wrapper adds `KANI_JOBS` support and still passes `--no-assert-contracts` for its standard subset runs. Workflow fingerprints differ. |
| Compiler-internal attribute | The predecessor and exact PR head each use `rustc_do_not_implement_via_object` nine times in `core/src/marker.rs`. The historical pin match has zero uses in that file. The author-pin compiler rejected the attribute on the exact predecessor. |

The historical revision is a source-level pin match. It already has the
repair and carries differences outside the audited bodies, so its
unexecuted build cannot serve as either a replay of the exact failing
predecessor or a verified historical alternative. Reversing the contract on
that revision would be a separate constructed experiment.

[Fingerprints and exact pins](../results/addendum-01/source_fingerprints.json)
· [Git source-diff log](../results/addendum-01/historical_source_diff.log)
· [Author's public report](https://github.com/model-checking/verify-rust-std/pull/622)

## Contract activation at both pins

The Rust safety adapter expands `requires` and `ensures` into their
`kani_core` macro counterparts under Kani. The audited Kani macro source
hash and driver's flag-forwarding hash match between the two pins. Both
compiler revisions use the same source logic to select the contract mode:
a proof of the target contract checks the target body under assumed
preconditions and asserts its postconditions. Verified stubs assert
preconditions and assume postconditions. An ordinary dependency uses the
assert closure by default, which executes the body and checks both kinds
of clauses. The `--no-assert-contracts` flag switches an otherwise ordinary
dependency to the original body. Explicit contract proof targets and stubs
retain precedence. The inverse helper in these local probes is an ordinary
dependency. The shipped GP postcondition is absent from Kani compilation in
both modes. [Rust adapter](https://github.com/model-checking/verify-rust-std/blob/6503980d324f6b44bf372da0d1204920bfbf6f97/library/contracts/safety/src/kani.rs) · [Native selection](https://github.com/model-checking/kani/blob/d4df833c8f8f18e632e7b0a7945bb2161f708990/kani-compiler/src/kani_middle/transform/contracts.rs#L460) · [Author selection](https://github.com/model-checking/kani/blob/152c6a8c875d9886a67e229247b4826d6105ccfd/kani-compiler/src/kani_middle/transform/contracts.rs#L463) · [Macro expansion](https://github.com/model-checking/kani/blob/152c6a8c875d9886a67e229247b4826d6105ccfd/library/kani_macros/src/sysroot/contracts/mod.rs#L119)

In the extracted-body A-mode run, GE's target
`mod_inv::{closure#3}.assertion.5` reports FAILURE for the old residue
condition. The modulus-one entry cover is satisfied and the return cover
is unsatisfiable. GPE's corrected postcondition at the same property
suffix and DE's `mod_inv::{closure#3}.assertion.3` report SUCCESS, and both
unit covers are satisfied. Each log has its own property-ID namespace.
Their B-mode counterparts have no such postcondition property. The
extracted synthetic caller offers two inputs and emits explicit covers
only for the modulus-one branch. These runs report no loop unwind
properties. Their scope therefore cannot establish independent full-width
implementation conformance. The separately instrumented reference proof
at modulus one and with modulus at most 256 has explicit successful covers.
The full-width nonunit reference invocation timed out at 600 seconds.

[Versioned per-harness audit](../results/addendum-01/actual_replay.csv)

## Independent client-facing reference for I

The public const-pointer wrapper checks that its alignment argument is a
power of two and delegates to the internal helper. The API documentation
describes an element offset satisfying alignment. The preexisting
independent harness further specifies the least offset, zero, for an
arbitrary raw `u16` address at alignment one, with no dereference.

By source inspection, stride two and alignment one reduce the greatest
common divisor to one. Every address is divisible by that divisor.
Consequently I's added `a2 == 1` branch returns zero before invoking
`mod_inv`. This is a source-level argument for the selected client scope.
The independent upstream harness for I remains unexecuted, so its
implementation evidence and local cohort verdict are UNKNOWN. The
internal contract still excludes `(0,1)` and the embedded reference
nonemptiness obligation still fails there. The client scope does not
penalize those internal clauses. I remains in the declared author-pin
pool for both scopes. The native sensitivity pool and the extracted
experiment do not include I. [Public wrapper and documentation](https://github.com/model-checking/verify-rust-std/blob/6503980d324f6b44bf372da0d1204920bfbf6f97/library/core/src/ptr/const_ptr.rs#L1366) · [I patch](../patches/622-I.patch) · [Independent harness](pr622.rs)
