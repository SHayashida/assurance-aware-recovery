#!/usr/bin/env python3
"""Independently resumable stages for the pinned experimental run."""
import argparse
import contextlib
import csv
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from journal import Journal, artifacts, digest, intact, lock, read_json, write_json
from prepare import BASE, ROOT
from replay import BACKTRACE, KANI, NIGHTLY, archive_commit

CHARON = "30cab88265206f4fa849736e704983e39a404d96"
RUSTC = "db3e99bbab28c6ca778b13222becdea54533d908"
STAGES = ("provision", "environment", "build", "verify", "aggregate")
PROTOCOL = ROOT / "protocol"


def get(command, cwd=None):
    return subprocess.check_output(command, cwd=cwd, text=True).strip()


def repository(path, commit):
    revision = get(["git", "rev-parse", "HEAD"], path)
    if revision != commit or get(["git", "status", "--porcelain", "--untracked-files=no"], path):
        raise ValueError(f"Expected clean tracked source at {commit}: {path}")


class Pipeline:
    def __init__(self, args):
        self.args = args
        self.state = ROOT / "state" / args.run_id
        self.result = ROOT / "results" / args.run_id
        self.journals = {name: Journal(self.state / name) for name in STAGES}
        self.env = {key: os.environ[key] for key in (
            "PATH", "RUSTUP_HOME", "CARGO_HOME", "CARGO_NET_OFFLINE",
            "CARGO_NET_GIT_FETCH_WITH_CLI", "CARGO_BUILD_JOBS", "RUSTUP_AUTO_INSTALL",
        ) if key in os.environ}
        self.env.update(RUSTUP_TOOLCHAIN=NIGHTLY, PYTHONDONTWRITEBYTECODE="1")
        os.environ.update(self.env)

    def current(self, stage):
        history = self.journals[stage].records()
        return history[-1] if history else (None, {})

    def receipt(self, stage):
        path, record = self.current(stage)
        if record.get("status") != "SUCCEEDED" or not intact(record["artifacts"]):
            raise ValueError(f"Stage {stage} needs a valid successful receipt")
        return path, record

    def build_receipt_for_replay(self, current):
        binding = self.result / "inputs.json"
        if not binding.is_file():
            return current
        expected = read_json(binding)["toolchain_record"]
        if expected == digest(current):
            return current
        for path, record in self.journals["build"].records():
            if (digest(path) == expected and record["status"] == "SUCCEEDED"
                    and intact(record["artifacts"])):
                return path
        raise ValueError("Original toolchain receipt no longer validates; use a new run ID")

    def versions(self):
        checks = {
            "os": ["uname", "-sm"], "python": [sys.executable, "--version"],
            "git": ["git", "--version"], "rustc": ["rustc", "-vV"], "cargo": ["cargo", "-V"],
            "cbmc": ["cbmc", "--version"], "goto-instrument": ["goto-instrument", "--version"],
            "kissat": ["kissat", "--version"],
        }
        values = {}
        for name, command in checks.items():
            print("$", shlex.join(command), flush=True)
            values[name] = get(command)
            print(values[name], flush=True)
        if (values["os"] != "Linux x86_64" or RUSTC not in values["rustc"]
                or values["cbmc"].split()[0] != "6.10.0" or values["kissat"] != "4.0.1"):
            raise ValueError("Pinned Linux x86_64, Rust, CBMC, or Kissat version check failed")
        return values

    def plan(self, stage):
        args = self.args
        inputs = [PROTOCOL / "pipeline.py", PROTOCOL / "journal.py"]
        versions = {}
        command = None
        if stage == "provision":
            inputs += [PROTOCOL / "provision-linux.sh", PROTOCOL / "stage-linux.sh"]
            command = ["timeout", "3600", "bash", str(PROTOCOL / "provision-linux.sh")]
        elif stage == "environment":
            repository(args.kani_dir, KANI)
            repository(args.kani_dir / "charon", CHARON)
            versions = self.versions()
            if archive_commit(args.archive) != BASE or archive_commit(args.backtrace) != BACKTRACE:
                raise ValueError("Wrong base or backtrace archive revision")
            inputs += [args.archive, args.backtrace, args.kani_dir / "Cargo.lock",
                       args.kani_dir / "rust-toolchain.toml", args.kani_dir / "scripts/kani",
                       Path("/etc/os-release"),
                       *(Path(shutil.which(tool)).resolve() for tool in (
                           "cbmc", "goto-instrument", "kissat", "git")),
                       *(Path(get(["rustup", "which", tool])) for tool in ("rustc", "cargo"))]
        elif stage == "build":
            receipt, record = self.receipt("environment")
            inputs += [receipt]
            versions = record["tool_versions"]
            if args.adopt_build_log:
                inputs.append(args.adopt_build_log)
            else:
                command = ["timeout", "3600", "cargo", "build-dev", "--", "--locked"]
        elif stage == "verify":
            env_receipt, env_record = self.receipt("environment")
            build_receipt, build_record = self.receipt("build")
            build_receipt = self.build_receipt_for_replay(build_receipt)
            inputs += [env_receipt, build_receipt, *sorted((ROOT / "patches").glob("*.patch")),
                       *(PROTOCOL / name for name in (
                           "replay.py", "prepare.py", "source.json", "pr622.md", "pr622.sha256",
                           "pr625-627.md", "pr625-627.sha256",
                       ))]
            if not intact(env_record["inputs"]):
                raise ValueError("Environment files changed since the pin was verified")
            versions = build_record["tool_versions"]
            command = [sys.executable, str(PROTOCOL / "replay.py"),
                       "--kani-dir", str(args.kani_dir), "--archive", str(args.archive),
                       "--backtrace", str(args.backtrace), "--run-id", args.run_id,
                       "--work-dir", str(args.work_dir), "--case", args.case,
                       "--suite", args.suite, "--toolchain-record", str(build_receipt)]
            if args.primary_only:
                command.append("--primary-only")
        else:
            inputs += [ROOT / "baseline/variants.csv",
                       *(PROTOCOL / name for name in ("analyze.py", "prepare.py", "replay.py"))]
            observed = self.result / "actual_replay.csv"
            if observed.is_file():
                inputs.append(observed)
                with observed.open(newline="") as file:
                    for row in csv.DictReader(file):
                        path = ROOT / row["log_path"]
                        if digest(path) != row["log_sha256"]:
                            raise ValueError(f"Raw verification log hash mismatch: {path}")
                        inputs.append(path)
            command = [sys.executable, str(PROTOCOL / "analyze.py"), "--output", str(self.result),
                       "--case", args.case]
            if observed.is_file():
                command += ["--input", str(observed)]
            versions = {"python": sys.version}
        return artifacts(inputs), versions, command

    def action(self, stage, command, folder, versions):
        args = self.args
        if stage == "provision":
            code = self.call(command)
            if code:
                return code, []
            versions.update(self.versions())
            return 0, [args.archive, args.backtrace, args.kani_dir / "Cargo.lock",
                       *(Path(shutil.which(tool)).resolve() for tool in (
                           "cbmc", "goto-instrument", "kissat")),
                       *(Path(get(["rustup", "which", tool])) for tool in ("rustc", "cargo"))]
        if stage == "environment":
            path = folder / "environment.json"
            print(json.dumps(versions, indent=2), flush=True)
            write_json(path, {"tools": versions, "environment": self.env,
                              "base": BASE, "backtrace": BACKTRACE,
                              "kani": KANI, "charon": CHARON})
            return 0, [path]
        if stage == "build":
            repository(args.kani_dir, KANI)
            repository(args.kani_dir / "charon", CHARON)
            dist = args.kani_dir / "target/kani"
            if args.adopt_build_log:
                hashes = dict(re.findall(r"^([0-9a-f]{64})  (target/kani/bin/\S+)$",
                                         args.adopt_build_log.read_text(), re.M))
                logged = {filename: sha for sha, filename in hashes.items()}
                for name in ("kani-compiler", "kani-driver"):
                    path = dist / "bin" / name
                    if logged.get(str(path.relative_to(args.kani_dir))) != digest(path):
                        raise ValueError(f"Existing Kani binary lacks a matching build receipt: {name}")
            elif (code := self.call(command, args.kani_dir)):
                return code, []
            wrapper = args.kani_dir / "scripts/kani"
            versions["kani"] = get([str(wrapper), "--version"])
            for words in (("verify-std", "-Z", "unstable-options"), ("list", "-Z", "unstable-options")):
                code = self.call([str(wrapper), *words, "--help"])
                if code:
                    return code, []
            outputs = [path for path in dist.rglob("*") if path.is_file()]
            return 0, outputs
        code = self.call(command)
        if stage == "verify":
            outputs = [path for path in self.result.rglob("*") if path.is_file() and path.name != ".lock"
                       and path.name not in {"frontier_actual.json", "variant_aggregate.csv",
                                             "measurement_summary.json", "proxy_comparison.csv"}]
            outputs += sorted((ROOT / "logs" / args.run_id).glob("*.log"))
        else:
            outputs = [self.result / name for name in (
                "frontier_actual.json", "variant_aggregate.csv", "measurement_summary.json",
                "proxy_comparison.csv",
            )]
        return code, [path for path in outputs if path.is_file()]

    @staticmethod
    def call(command, cwd=ROOT):
        print("$ cd", cwd, flush=True)
        print("$", shlex.join(command), flush=True)
        return subprocess.run(command, cwd=cwd, check=False).returncode

    def execute(self, stage):
        journal = self.journals[stage]
        previous_path, previous = self.current(stage)
        try:
            inputs, versions, command = self.plan(stage)
            problem = None
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            inputs, versions, command = {}, {}, None
            problem = str(exc)
        if (not problem and previous.get("status") == "SUCCEEDED"
                and (previous["inputs"], previous["argv"], previous["environment"]) ==
                (inputs, command, self.env) and intact(previous["artifacts"])):
            print(f"REUSED {previous_path}", flush=True)
            return 0
        record_path, record = journal.begin({
            "stage": stage, "argv": command, "cwd": str(self.args.kani_dir if stage == "build" else ROOT),
            "stage_invocation": [sys.executable, *sys.argv], "inputs": inputs,
            "tool_versions": versions, "environment": self.env,
        })
        folder = record_path.parent
        log = folder / "stage.log"
        saved_stdout, saved_stderr = os.dup(1), os.dup(2)
        outputs = []
        with log.open("w") as file, contextlib.redirect_stdout(file), contextlib.redirect_stderr(file):
            os.dup2(file.fileno(), 1)
            os.dup2(file.fileno(), 2)
            try:
                if problem:
                    raise ValueError(problem)
                code, outputs = self.action(stage, command, folder, versions)
            except (OSError, ValueError, subprocess.CalledProcessError) as exc:
                code = 1
                print(f"{type(exc).__name__}: {exc}", flush=True)
            finally:
                file.flush()
                os.fsync(file.fileno())
                os.dup2(saved_stdout, 1)
                os.dup2(saved_stderr, 2)
                os.close(saved_stdout)
                os.close(saved_stderr)
        if code == 0:
            status = "SUCCEEDED"
        elif code == 124 and stage in {"provision", "build"}:
            status = "TIMEOUT"
        elif code == 2 and stage == "verify":
            status = "BLOCKED"
        else:
            status = "FAILED"
        journal.finish(record_path, record, status, code, [log, *outputs], log=str(log))
        print(f"{status} {record_path}", flush=True)
        return code

    def status(self):
        live = False
        if self.state.exists():
            try:
                with lock(self.state / ".lock"):
                    pass
            except BlockingIOError:
                live = True
        rows = {}
        for stage in STAGES:
            path, record = self.current(stage)
            status = record.get("status", "NOT_RUN")
            if status == "RUNNING" and not live:
                status = "INTERRUPTED"
            rows[stage] = {
                "status": status,
                "record": str(path) if path else None,
                "artifacts_valid": intact(record["artifacts"]) if record.get("ended_at") else None,
                "started_at": record.get("started_at"),
                "ended_at": record.get("ended_at"),
                "exit_code": record.get("exit_code"),
            }
        print(json.dumps(rows, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=(*STAGES, "all", "status"))
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--case", choices=("622", "625", "627"), default="622")
    parser.add_argument("--suite", choices=("local", "reference", "all"), default="all")
    parser.add_argument("--primary-only", action="store_true")
    parser.add_argument("--kani-dir", type=Path, default=Path("/work/kani"))
    parser.add_argument("--archive", type=Path, default=Path("/tmp/assurance-std-base.tar.gz"))
    parser.add_argument("--backtrace", type=Path, default=Path("/tmp/assurance-backtrace.tar.gz"))
    parser.add_argument("--work-dir", type=Path)
    parser.add_argument("--adopt-build-log", type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", args.run_id):
        parser.error("invalid run ID")
    args.work_dir = args.work_dir or Path("/work/replay") / args.run_id
    pipeline = Pipeline(args)
    if args.stage == "status":
        pipeline.status()
        return 0
    try:
        with lock(pipeline.state / ".lock"):
            if args.stage != "all":
                return pipeline.execute(args.stage)
            for stage in ("environment", "build"):
                if status := pipeline.execute(stage):
                    return status
            verification = pipeline.execute("verify")
            aggregate = pipeline.execute("aggregate")
            return verification or aggregate
    except BlockingIOError:
        print(f"Another process holds the pipeline lock for {args.run_id}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
