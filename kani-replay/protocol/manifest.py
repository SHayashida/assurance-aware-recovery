#!/usr/bin/env python3
"""Publish a repository-relative checksum snapshot of the replay bundle."""
import argparse
from pathlib import Path

from journal import digest, write

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "SHA256SUMS"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exclude", type=Path, action="append", default=[],
                        help="Omit an active run path from this completed-artifact snapshot.")
    args = parser.parse_args()
    for path in args.exclude:
        if path.is_absolute() or ".." in path.parts:
            parser.error("--exclude paths must be relative to the replay directory")
    records = []
    for path in sorted(ROOT.rglob("*")):
        relative = path.relative_to(ROOT)
        if (path == MANIFEST or "__pycache__" in relative.parts
                or any(part.startswith(".") for part in relative.parts)
                or any(relative == item or item in relative.parents for item in args.exclude)
                or not path.is_file()):
            continue
        records.append(f"{digest(path)}  {relative.as_posix()}\n")
    write(MANIFEST, "".join(records))


if __name__ == "__main__":
    main()
