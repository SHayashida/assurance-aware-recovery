# Predecessor-pin sensitivity protocol

This separate analysis uses the same base and the O, GP, G, and P patches,
but uses the toolchain specified by the predecessor's own configuration:
Kani d4df833c8f8f18e632e7b0a7945bb2161f708990, Rust nightly-2025-11-25,
CBMC 6.8.0 and Kissat 4.0.1 where the harness requests it. This differs from
the author-reported replay. The author-pin compilation blocker was known
before this protocol was written. No sensitivity verdict had been observed.

Apply both assertion modes and the same flags, properties and 600-second
wall budget using the single sentinel. Run O and exact GP first. Attempt G
and P when at least one O or GP invocation produces a usable property
verdict. Report the eight-slot denominator; unexecuted variants remain
unexecuted. This is a sentinel-only sensitivity comparison. It does not
satisfy the declared four-harness upstream cohort or independently establish
implementation-reference conformance and is never pooled with the author-pin
measurements. The canonical frontier analysis excludes these rows.
