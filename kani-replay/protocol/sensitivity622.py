#!/usr/bin/env python3
"""Sentinel factorial under the base repository's alternate Kani pin."""
import csv
import io
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

from journal import artifacts, digest, lock, read_json, write, write_json
from prepare import BASE, PTR, ROOT, VARIANTS
from replay import BACKTRACE, FLAGS, PRIMARY, Replay, archive_commit, classification, property_coverage

REVISION = "d4df833c8f8f18e632e7b0a7945bb2161f708990"
NIGHTLY = "nightly-2025-11-25"
RUN_ID = "pr622-upstream-pin"


def main():
    args = SimpleNamespace(
        kani_dir=Path("/work/kani-upstream"), archive=Path("/tmp/assurance-std-base.tar.gz"),
        backtrace=Path("/tmp/assurance-backtrace.tar.gz"),
        work_dir=Path("/work/replay") / RUN_ID, run_id=RUN_ID,
    )
    with lock(ROOT / "results" / RUN_ID / ".lock"):
        replay = Replay(args)
        replay.env["RUSTUP_TOOLCHAIN"] = NIGHTLY
        os.environ.update(replay.env)
        execute(replay, args)


def execute(replay, args):
    tool_commands = {
        "kani_source": ["git", "-C", str(args.kani_dir), "rev-parse", "HEAD"],
        "kani": [replay.kani, "--version"], "rustc": ["rustc", "-vV"], "cargo": ["cargo", "-V"],
        "cbmc": ["cbmc", "--version"], "kissat": ["kissat", "--version"], "os": ["uname", "-sm"],
    }
    replay.tool_versions = {
        name: subprocess.check_output(command, text=True).strip()
        for name, command in tool_commands.items()
    }
    if (replay.tool_versions["kani_source"] != REVISION or replay.tool_versions["os"] != "Linux x86_64"
            or replay.tool_versions["cbmc"].split()[0] != "6.8.0"):
        raise ValueError("Incorrect sensitivity toolchain")
    if archive_commit(args.archive) != BASE or archive_commit(args.backtrace) != BACKTRACE:
        raise ValueError("Incorrect sensitivity source archives")
    subprocess.run(["sha256sum", "-c", "protocol/pr622.sha256"], cwd=ROOT, check=True)
    replay.inputs = {
        "archives": artifacts([args.archive, args.backtrace]),
        "protocol": artifacts([Path(__file__), ROOT / "protocol/pr622.md",
                               ROOT / "protocol/pr622-sensitivity.md", ROOT / "protocol/replay.py",
                               *(ROOT / "patches" / f"622-{name}.patch" for name in ("O", "GP", "G", "P"))]),
        "toolchain": artifacts([args.kani_dir / "target/kani/bin" / name
                               for name in ("kani-compiler", "kani-driver")]),
    }
    binding = replay.results / "sensitivity_inputs.json"
    if binding.is_file() and read_json(binding) != replay.inputs:
        raise ValueError("Sensitivity inputs changed; preserve existing run")
    write_json(binding, replay.inputs)
    harness = PRIMARY[0]
    result = io.StringIO(newline="")
    writer = csv.writer(result)
    writer.writerow(("variant_id", "mode", "harness_id", "verdict", "reason", "elapsed_s",
                     "exit_code", "pre_checked", "post_checked", "target_fail",
                     "failed_property_ids", "unwind_status", "log_path", "log_sha256"))
    usable = False
    for variant in ("O", "GP", "G", "P"):
        if variant == "G" and not usable:
            break
        checkout = replay.checkout("622", variant)
        listing, _ = replay.list_harnesses(checkout, f"622-{variant}")
        for mode in ("A", "B"):
            command = [replay.kani, "verify-std", "-Z", "unstable-options", "./library", *FLAGS,
                       "--harness", harness, "--exact", "-p", "core", "--features", "core/kani"]
            if mode == "B":
                command.append("--no-assert-contracts")
            command += ["--cbmc-args", "--object-bits", "12"]
            ident = f"622-{variant}-{mode}-sentinel"
            log, (code, elapsed, timeout), _ = replay.invoke(ident, command, checkout)
            verdict, reason, details = classification(log.read_text(errors="replace"), harness, code, timeout)
            if verdict == "PASS" and (listing is None or harness not in listing):
                verdict, reason = "UNKNOWN", "missing exact harness listing"
            pre, post, target = property_coverage(details["properties"], checkout / PTR,
                                                   VARIANTS[variant], mode)
            usable |= verdict in {"PASS", "FAIL"}
            writer.writerow((variant, mode, harness, verdict, reason, elapsed, code, pre, post, target,
                             details["failed_property_ids"], details["unwind_status"],
                             str(log.relative_to(ROOT)), digest(log)))
            write(replay.results / "sensitivity_replay.csv", result.getvalue())
    # The canonical replay CSV is never populated by sensitivity observations.
    print("Sensitivity sentinel comparison finished", flush=True)


if __name__ == "__main__":
    main()
