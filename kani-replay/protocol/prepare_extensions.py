#!/usr/bin/env python3
"""Derive controls for the exact contract changes in PRs #625 and #627."""
import difflib
import re
import sys
from pathlib import Path

from prepare import BASE, HEADS, ROOT, diff_file, git, once

PTR_STEM = "library/core/src/ptr/"
CORE_FILES = tuple(PTR_STEM + name for name in ("const_ptr.rs", "mut_ptr.rs", "non_null.rs"))


def delete_offset_clause(old):
    if "wrapping_offset(count as isize)))]" in old:
        return re.sub(r"        && core::ub_checks::same_allocation.*\)\)\)\]\n", "", old)
    if "self.as_ptr(), subtracted.as_ptr()" in old:
        return ""
    if "wrapping_sub(count))\n" in old:
        return "        true\n"
    if old.lstrip().startswith("#[ensures"):
        return ""
    return "        true\n"


def offset_patches(old, new):
    a, b = old.splitlines(keepends=True), new.splitlines(keepends=True)
    changed = [[], [], []]
    deletions = 0
    for op, i, j, x, y in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            for out in changed:
                out.extend(a[i:j])
            continue
        old_fragment, new_fragment = "".join(a[i:j]), "".join(b[x:y])
        is_post = old_fragment.lstrip().startswith("#[ensures")
        assert "same_allocation" in old_fragment and "same_allocation" in new_fragment
        changed[0].append(old_fragment if is_post else new_fragment)
        changed[1].append(new_fragment if is_post else old_fragment)
        deleted = delete_offset_clause(old_fragment)
        if "wrapping_offset(count as isize)))]" in old_fragment:
            # Preserve the preceding multiline requires close.
            assert changed[2][-1].rstrip().endswith("// check wrapping add")
            changed[2][-1] += "    )]\n"
        assert "same_allocation" not in deleted
        changed[2].append(deleted)
        deletions += 1
    assert deletions in (3, 6)
    return tuple("".join(out) for out in changed)


def main(repo):
    files = {}
    for case in ("625", "627"):
        files[case] = {
            "O": b"", "actual": (ROOT / f"patches/{case}-actual.patch").read_bytes(),
        }
    files["625"].update(pre=b"", post=b"", delete=b"")
    for path in CORE_FILES:
        old = git(repo, "show", f"{BASE}:{path}").decode()
        new = git(repo, "show", f"{HEADS['625']}:{path}").decode()
        for name, value in zip(("pre", "post", "delete"), offset_patches(old, new)):
            files["625"][name] += diff_file(old, value, path)

    path = PTR_STEM + "non_null.rs"
    old = git(repo, "show", f"{BASE}:{path}").decode()
    new = git(repo, "show", f"{HEADS['627']}:{path}").decode()
    files["627"]["delete"] = diff_file(old, once(
        old, "        && result.pointer as *const T == data.pointer\n"
             "        && unsafe { result.as_ref() }.len() == len)]",
        "        && result.pointer as *const T == data.pointer)]"), path)
    files["627"]["reference-actual"] = diff_file(
        new, new + "\n" + (ROOT / "reference/pr627.rs").read_text(), path)
    path = PTR_STEM + "mod.rs"
    base = git(repo, "show", f"{BASE}:{path}").decode()
    files["625"]["reference-actual"] = diff_file(
        base, base + "\n" + (ROOT / "reference/pr625.rs").read_text(), path)
    for case, patches in files.items():
        for name, patch in patches.items():
            (ROOT / f"patches/{case}-{name}.patch").write_bytes(patch)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
