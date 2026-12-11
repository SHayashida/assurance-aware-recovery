#!/usr/bin/env python3
"""Separate probe of extracted upstream arithmetic. Never emits upstream rows."""
import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import tarfile
import textwrap
from pathlib import Path

from journal import Journal, artifacts, intact, lock, read_json, write, write_json
from prepare import PTR, ROOT, VARIANTS, candidate
from replay import FLAGS, classification, digest, run

CONTROLS = ("O", "G", "P", "GP", "E", "GE", "PE", "GPE", "D", "DP", "DE-old", "DE")
IMPORTS = "use core::intrinsics::{mul_with_overflow, unchecked_sub, wrapping_mul, wrapping_sub};"
PREAMBLE = ("#![feature(core_intrinsics)]\n#![allow(internal_features)]\n"
            "extern crate core;\n" + IMPORTS + "\n\n")


def extract(source, variant):
    source = candidate(source, VARIANTS[variant])
    start = source.index("    /// Calculate multiplicative modular inverse")
    end = source.index("\n    let stride = size_of::<T>();", start)
    section = textwrap.dedent(source[start:end])
    # The advertised postcondition is absent in original Kani builds and in
    # the native arithmetic sample. Only E enables it in the probe.
    lines = []
    for line in section.splitlines():
        if line.startswith(("#[cfg_attr(not(kani),", "    safety::ensures(")):
            continue
        if line.startswith("#[safety::"):
            line = "#[cfg_attr(kani, kani::" + line.removeprefix("#[safety::").removesuffix("]") + ")]"
        lines.append(line)
    harnesses = (ROOT / "reference/standalone622.rs").read_text()
    return PREAMBLE + "\n".join(lines) + "\n\n" + harnesses


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--kani", type=Path)
    parser.add_argument("--variants", nargs="+", choices=CONTROLS, default=CONTROLS)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", args.run_id):
        parser.error("invalid run ID")
    report = ROOT / "results" / args.run_id
    with lock(report / ".lock"):
        return execute(args, report)


def execute(args, report):
    logs = ROOT / "logs" / args.run_id
    logs.mkdir(exist_ok=True)
    with tarfile.open(args.archive) as archive:
        source_file = archive.extractfile(PTR)
        base = source_file.read()
    provenance = {
        "base_ptr_sha256": hashlib.sha256(base).hexdigest(),
        "base_archive_sha256": digest(args.archive),
        "scope": "extracted modular-inverse helper, synthetic Rust harnesses",
        "inputs": artifacts([Path(__file__), ROOT / "reference/standalone622.rs"]),
    }
    if args.kani:
        provenance["inputs"].update(artifacts([
            args.kani, *(args.kani.parent.parent / "target/kani/bin" / name
                         for name in ("kani-driver", "kani-compiler")),
        ]))
    binding = report / "source.json"
    if binding.exists() and read_json(binding) != provenance:
        raise ValueError("Standalone replay input changed; use a new run ID")
    write_json(binding, provenance)
    if not args.kani:
        source = report / "GP.rs"
        source.write_text(extract(base.decode(), "GP"))
        binary = logs / "arithmetic-sample"
        code, _, _ = run(["rustc", "--edition=2024", str(source), "-o", str(binary)],
                         report, logs / "native-build.log")
        if code:
            raise SystemExit(code)
        code, _, _ = run([str(binary)], report, logs / "native-exec.log")
        binary.unlink()
        raise SystemExit(code)

    runs = [("GP", "B", name) for name in ("reference_unit", "reference_small", "reference_full_nonunit")]
    runs += [(variant, mode, "local_caller") for variant in args.variants for mode in ("A", "B")]
    fields = ("variant", "mode", "harness", "verdict", "reason", "elapsed_s", "exit_code",
              "assertion_status", "cover_statuses", "failed_property_ids", "unwind_status", "log_sha256")
    file = io.StringIO(newline="")
    versions = {name: subprocess.check_output(command, text=True).strip()
                for name, command in {"kani": [str(args.kani), "--version"],
                                      "rustc": ["rustc", "-vV"], "cbmc": ["cbmc", "--version"]}.items()}
    results = report / "standalone_replay.csv"
    with file:
        writer = csv.writer(file)
        writer.writerow(fields)
        for variant, mode, name in runs:
            source = report / f"{variant}.rs"
            expected = extract(base.decode(), variant)
            if source.exists() and source.read_text() != expected:
                raise ValueError(f"Generated standalone source changed: {source}")
            write(source, expected)
            command = [str(args.kani), str(source), "-Z", "unstable-options",
                       *FLAGS, "--harness", name, "--exact"]
            if mode == "B":
                command.append("--no-assert-contracts")
            command += ["--cbmc-args", "--object-bits", "12"]
            ident = f"{variant}-{mode}-{name}"
            journal = Journal(report / "commands" / ident)
            history = journal.records()
            record = history[-1][1] if history else {}
            inputs = artifacts([source]) | provenance["inputs"]
            if (record.get("status") in {"EXITED", "TIMEOUT"}
                    and record["inputs"] == inputs and record["argv"] == command
                    and record["tool_versions"] == versions and intact(record["artifacts"])):
                log = Path(record["log"])
                code, seconds, timeout = record["exit_code"], record["elapsed_s"], record["status"] == "TIMEOUT"
            else:
                log = logs / f"{ident}.{len(history) + 1:06}.log"
                record_path, record = journal.begin({
                    "log": str(log), "argv": command, "cwd": str(report),
                    "inputs": inputs, "tool_versions": versions, "wall_budget_s": 600,
                })
                print(log.name, flush=True)
                code, seconds, timeout = run(command, report, log)
                journal.finish(record_path, record, "TIMEOUT" if timeout else "EXITED",
                               code, [log], elapsed_s=seconds)
            verdict, reason, details = classification(log.read_text(errors="replace"), name, code, timeout)
            properties = details["properties"]
            message = "caller range" if name == "local_caller" else "independent reverse product"
            assertions = [p["status"] for p in properties if message in p["description"]]
            covers = [p["status"] for p in properties
                      if p["status"] in ("SATISFIED", "UNSATISFIABLE")]
            if verdict == "PASS" and ("SUCCESS" not in assertions
                                      or sum(p["status"] == "SATISFIED" for p in properties) < 2):
                verdict, reason = "UNKNOWN", "missing assertion success or required reachability evidence"
            writer.writerow((variant, mode, name, verdict, reason, seconds, code,
                             "|".join(assertions), "|".join(covers), details["failed_property_ids"],
                             details["unwind_status"], digest(log)))
            write(results, file.getvalue())


if __name__ == "__main__":
    main()
