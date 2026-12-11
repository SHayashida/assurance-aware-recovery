# Separate extraction study for PR #622

This study uses the author-pinned Linux x86-64 Rust, Kani and CBMC to examine
a copy of the `mod_inv` body extracted from the verified base archive. Its
scope excludes upstream harnesses and the Rust standard library rebuilt
from the experimental base. The synthetic caller selects (0,1) and (3,8);
its only output assertion is the result range. Each control uses the
corresponding frozen pre/post edit, with upstream safety attributes
adapted to Kani attributes. Compiled-out posts stay absent. The mode-B
reference harnesses call the unmodified body on mathematically specified
unit, small, and full nonunit domains, with independent widened integer
residue and cover checks. Use 600 seconds per Kani command and retain all
terminal outcomes. I and scoped suppression are outside this extracted
callee experiment. No standalone outcome is admitted to the upstream
frontier. The native Rust sample, which has already run, separately covers
all required inputs through m=65536 and six points for each larger modulus.
