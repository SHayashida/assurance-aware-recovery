# Predecessor-pin checkpoint for candidate O

This snapshot records two completed sentinel invocations from the separate
predecessor-pin sensitivity experiment. Candidate O fails its oddness contract
assertion under mode A. The mode B verifier invocation exited successfully,
but the Kani listing timed out and the frozen classifier records UNKNOWN.
The snapshot omits the comparison candidates, whose measurements were pending
at capture. It is separate from the author-pin aggregate and the manuscript's
original replay snapshot.

The copied receipts preserve the original container paths and hashes. The CSV
points to the matching raw logs included here. See the
[sensitivity protocol](../../protocol/pr622-sensitivity.md) for the toolchain,
comparison rules, and scope.
