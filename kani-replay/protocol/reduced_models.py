#!/usr/bin/env python3
"""Replay the preserved Python scripts in a separate output directory."""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ("evaluate", "guard_check", "smt_check", "check_correlations", "apply_frontier")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--libz3", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "results/reduced")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    bootstrap = (
        "import ctypes.util, runpy, sys; "
        "find_library = ctypes.util.find_library; "
        "ctypes.util.find_library = lambda name: sys.argv[1] if name == 'z3' else find_library(name); "
        "runpy.run_path(sys.argv[2], run_name='__main__')"
    )
    print("Python:", sys.version, flush=True)
    scripts = [args.out / f"{name}.py" for name in SCRIPTS]
    for script in scripts:
        shutil.copyfile(ROOT / "baseline" / script.name, script)
    for script in scripts:
        name = script.stem
        cmd = [sys.executable, str(script)]
        if name == "smt_check":
            cmd = [sys.executable, "-c", bootstrap, str(args.libz3.resolve()), str(script)]
        print(name, flush=True)
        subprocess.run(cmd, cwd=args.out, check=True)
    for script in scripts:
        script.unlink()
    for file in sorted(args.out.glob("*.json")):
        actual = json.loads(file.read_text())
        original = json.loads((ROOT / "baseline" / file.name).read_text())
        if file.name == "smt_results.json":
            # Solver versions and model printouts can legitimately differ.
            fields = ("case", "name", "smtlib", "expected", "status")
            signature = lambda data: [tuple(row[key] for key in fields) for row in data["queries"]]
            assert signature(actual) == signature(original), file
            print(f"{file.name}: query/expected/verdict match; versions {original['version']} → {actual['version']}")
        else:
            assert actual == original, file
            print(f"{file.name}: matches baseline")
    assert (args.out / "variants.csv").read_bytes() == (ROOT / "baseline/variants.csv").read_bytes()


if __name__ == "__main__":
    main()
