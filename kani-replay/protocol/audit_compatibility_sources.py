#!/usr/bin/env python3
"""Fingerprint exact helper, caller, harness declarations, and Kani inputs."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

BASE = "6503980d324f6b44bf372da0d1204920bfbf6f97"
HEAD = "987d76cf28b9bfceb680cb21ba3074f20ae10504"
CANDIDATE = "d106d2f1dce51b510482a1dd95a45a9a3b152904"
AUTHOR = "152c6a8c875d9886a67e229247b4826d6105ccfd"
NATIVE = "d4df833c8f8f18e632e7b0a7945bb2161f708990"


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def source(repo, ref, name):
    return git(repo, "show", f"{ref}:{name}")


def signature(body):
    return hashlib.sha256(body).hexdigest()


def block(code, marker, indent):
    start = code.index(marker)
    end = code.index(b"\n" + b" " * indent + b"}\n", start) + indent + 3
    return code[start:end]


def revision_fingerprints(repo, ref):
    ptr = source(repo, ref, "library/core/src/ptr/mod.rs")
    const_ptr = source(repo, ref, "library/core/src/ptr/const_ptr.rs")
    mut_ptr = source(repo, ref, "library/core/src/ptr/mut_ptr.rs")
    slice_rs = source(repo, ref, "library/core/src/slice/mod.rs")
    caller = block(ptr, b"pub(crate) unsafe fn align_offset<T:", 0)
    helper = block(caller, b"    const unsafe fn mod_inv(", 4)
    attrs_start = caller.index(b"    /// Calculate multiplicative modular inverse")
    before_helper = caller.index(helper)
    after_helper = before_helper + len(helper)
    functions = {
        "mod_inv_function": helper,
        "align_offset_body_except_mod_inv": caller[:attrs_start] + caller[after_helper:],
        "const_ptr_align_offset": block(const_ptr, b"    pub fn align_offset(", 4),
        "mut_ptr_align_offset": block(mut_ptr, b"    pub fn align_offset(", 4),
        "slice_align_to": block(slice_rs, b"    pub unsafe fn align_to<U>", 4),
        "slice_align_to_mut": block(slice_rs, b"    pub unsafe fn align_to_mut<U>", 4),
    }
    # The sentinel is instantiated by a macro. Keep the declaration and
    # its macro definition whole, including the selected input setup.
    harness_lines = [line.decode() for line in slice_rs.splitlines()
                     if b"align_to_from_u16" in line]
    verify_ptr = ptr[ptr.index(b"mod verify {"):]
    verify_slice = slice_rs[slice_rs.index(b"mod verify {"):]
    marker_source = source(repo, ref, "library/core/src/marker.rs")
    return {
        "commit": ref,
        "commit_timestamp": git(repo, "show", "-s", "--format=%cI", ref).decode().strip(),
        "toolchain_toml": source(repo, ref, "rust-toolchain.toml").decode(),
        "kani_config_toml": source(repo, ref, "tool_config/kani-version.toml").decode(),
        "function_sha256": {name: signature(body) for name, body in functions.items()},
        "verification_modules_sha256": {"ptr": signature(verify_ptr), "slice": signature(verify_slice)},
        "sentinel_invocation_lines": harness_lines,
        "mod_inv_attributes": [line.strip().decode() for line in caller[attrs_start:before_helper].splitlines()
                               if b"safety::" in line or b"cfg_attr" in line],
        "build_script_sha256": signature(source(repo, ref, "scripts/run-kani.sh")),
        "workflows_sha256": signature(git(repo, "ls-tree", "-r", ref, ".github/workflows")),
        "safety_kani_adapter_sha256": signature(source(repo, ref, "library/contracts/safety/src/kani.rs")),
        "marker_internal_attributes": {
            "rustc_do_not_implement_via_object": marker_source.count(b"#[rustc_do_not_implement_via_object]"),
        },
    }


def kani_semantics(repo, ref):
    paths = {
        "cli": ("kani-driver/src/call_single_file.rs", b"if self.args.no_assert_contracts"),
        "selection": ("kani-compiler/src/kani_middle/transform/contracts.rs", b"fn contract_mode("),
        "macro": ("library/kani_macros/src/sysroot/contracts/mod.rs", b"## Assert closure"),
    }
    result = {"commit": ref, "rust_toolchain_toml": source(repo, ref, "rust-toolchain.toml").decode(),
              "dependencies": source(repo, ref, "kani-dependencies").decode(), "files": {}}
    for name, (path, anchor) in paths.items():
        body = source(repo, ref, path)
        result["files"][name] = {
            "path": path, "sha256": signature(body),
            "anchor_line": body[:body.index(anchor)].count(b"\n") + 1,
        }
        if name == "selection":
            result["files"][name]["contract_mode_body_sha256"] = signature(block(body, anchor, 4))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("author_kani", type=Path)
    parser.add_argument("native_kani", type=Path)
    args = parser.parse_args()
    result = {
        "upstream": {name: revision_fingerprints(args.upstream, ref) for name, ref in
                     (("exact_predecessor", BASE), ("exact_pr_head", HEAD), ("matched_historical_pin", CANDIDATE))},
        "kani": {"author_pin": kani_semantics(args.author_kani, AUTHOR),
                 "repository_pin": kani_semantics(args.native_kani, NATIVE)},
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
