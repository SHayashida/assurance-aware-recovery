#!/usr/bin/env python3
"""Construct auditable patches from the exact public predecessor."""
import hashlib
import json
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "6503980d324f6b44bf372da0d1204920bfbf6f97"
HEADS = {
    "622": "987d76cf28b9bfceb680cb21ba3074f20ae10504",
    "625": "b739b186aaf736c7857b5e96351791972149aba8",
    "627": "f4c677ce3794f4d8c7fa63f7c73a9236eeb8d6a5",
}
PTR = "library/core/src/ptr/mod.rs"
VARIANTS = {
    "O": (), "G": ("G",), "P": ("P",), "GP": ("G", "P"),
    "E": ("E",), "GE": ("G", "E"), "PE": ("P", "E"), "GPE": ("G", "P", "E"),
    "D": ("D",), "DP": ("D", "P"), "DE-old": ("D", "E"), "DE": ("D", "P", "E"),
    "I": ("I",),
}
PRE = "    #[safety::requires(x % 2 != 0)]\n"
POST = "        safety::ensures(|result| wrapping_mul(*result, x) % m == 1))]\n"
DOC = "    /// * " + chr(96) + "x < m" + chr(96) + "; (if " + chr(96) + "x ≥ m" + chr(96) + ", pass in " + chr(96) + "x % m" + chr(96) + " instead)\n"
PR_DOC = "    /// * " + chr(96) + "x" + chr(96) + " is odd, unless " + chr(96) + "m == 1" + chr(96) + " (any " + chr(96) + "x" + chr(96) + " is an inverse modulo 1)\n"


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def once(source, old, new):
    count = source.count(old)
    if count != 1:
        raise ValueError(f"Edit anchor occurred {count} times: {old!r}")
    return source.replace(old, new, 1)


def candidate(source, edits):
    if "G" in edits:
        source = once(source, DOC, DOC + PR_DOC)
        source = once(source, PRE, PRE.replace("x %", "m == 1 || x %"))
    if "D" in edits:
        source = once(source, PRE, "")
    post = POST
    if "P" in edits:
        post = POST.replace("== 1", "== 1 % m")
        source = once(source, POST, post)
    if "E" in edits:
        disabled = (
            "    // for Kani (v0.65.0), the below multiplication is too costly to prove\n"
            "    #[cfg_attr(not(kani),\n" + post
        )
        source = once(source, disabled, "    #[safety::ensures" + post.removeprefix("        safety::ensures").removesuffix(")]\n") + "]\n")
    if "I" in edits:
        anchor = "        let a2 = unsafe { unchecked_shr(a, gcdpow) };\n"
        source = once(source, anchor, anchor + "        if a2 == 1 {\n            return 0;\n        }\n")
    return source


def instrument(source):
    start = source.index("    /// Calculate multiplicative modular inverse")
    end = source.index("\n    let stride = size_of::<T>();", start)
    helper = textwrap.dedent(source[start:end])
    helper = once(helper, "const unsafe fn mod_inv(x: usize, m: usize) -> usize {\n",
                  "const unsafe fn mod_inv(x: usize, m: usize) -> usize {\n"
                  "    use intrinsics::{mul_with_overflow, unchecked_sub, wrapping_mul, wrapping_sub};\n")
    helper = once(helper, "safety::ensures(|result| wrapping_mul(*result, x)",
                  "safety::ensures(|result| usize::wrapping_mul(*result, x)")
    return source[:start] + source[end:] + "\n" + helper + "\n" + (
        ROOT / "reference/pr622.rs").read_text()


def diff_file(base_source, revised, path):
    if base_source == revised:
        return b""
    with tempfile.TemporaryDirectory() as folder:
        temp = Path(folder)
        (temp / "a").write_text(base_source)
        (temp / "b").write_text(revised)
        result = subprocess.run(
            ["git", "diff", "--no-index", "--no-prefix", "--", "a", "b"],
            cwd=temp, capture_output=True, check=False)
        if result.returncode != 1:
            raise RuntimeError(result.stderr.decode())
        patch = result.stdout.decode()
        patch = patch.replace("diff --git a b\n", f"diff --git a/{path} b/{path}\n", 1)
        patch = patch.replace("--- a\n+++ b\n", f"--- a/{path}\n+++ b/{path}\n", 1)
        return patch.encode()


def main(repo):
    source = git(repo, "show", f"{BASE}:{PTR}").decode()
    metadata = {"base": BASE, "heads": HEADS, "candidates": {}}
    for case, head in HEADS.items():
        assert git(repo, "merge-base", BASE, head).decode().strip() == BASE
        assert git(repo, "rev-parse", f"{head}^").decode().strip() == BASE
        patch = git(repo, "diff", BASE, head)
        (ROOT / "patches" / f"{case}-actual.patch").write_bytes(patch)
    assert git(repo, "rev-parse", f"{BASE}:scripts/run-kani.sh").decode().strip() == (
        "b996564989b1d15d3ceb1ec8a17e4120e8e2ebf4")
    for name, edits in VARIANTS.items():
        revised = candidate(source, edits)
        patch = diff_file(source, revised, PTR)
        if name == "GP":
            assert revised.encode() == git(repo, "show", f"{HEADS['622']}:{PTR}")
            patch = (ROOT / "patches/622-actual.patch").read_bytes()
        (ROOT / "patches" / f"622-{name}.patch").write_bytes(patch)
        metadata["candidates"][name] = {
            "edits": edits, "patch_sha256": hashlib.sha256(patch).hexdigest()
        }
        if name in {"GP", "I"}:
            reference_patch = diff_file(revised, instrument(revised), PTR)
            (ROOT / "patches" / f"622-reference-{name}.patch").write_bytes(reference_patch)
    (ROOT / "protocol/source.json").write_text(json.dumps(metadata, indent=2) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
