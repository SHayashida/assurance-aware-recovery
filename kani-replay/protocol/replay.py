#!/usr/bin/env python3
"""Pinned upstream harness execution and property-level classification."""
import argparse
import csv
import gzip
import hashlib
import json
import os
import re
import shlex
import signal
import subprocess
import tarfile
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from journal import Journal, artifacts, digest, intact, lock, read_json, write, write_json
from prepare import BASE, PTR, ROOT, VARIANTS

KANI = "152c6a8c875d9886a67e229247b4826d6105ccfd"
NIGHTLY = "nightly-2026-02-05"
BACKTRACE = "b65ab935fb2e0d59dba8966ffca09c9cc5a5f57c"
STEPS = "function-contracts mem-predicates float-lib c-ffi loop-contracts quantifiers stubbing"
FLAGS = [item for option in STEPS.split() for item in ("-Z", option)]
PRIMARY = (
    "slice::verify::align_to_from_u16::align_to_u8",
    "slice::verify::align_to_mut_from_char::align_to_mut_u8",
    "slice::verify::align_to_mut_from_u32::align_to_mut_u8",
    "ptr::verify::check_align_offset_u16",
)
REGRESSION = tuple(
    f"ptr::verify::check_align_offset_{suffix}"
    for suffix in ("zst", "u8", "u32", "u64", "u128", "4096", "5")
)
REFERENCE = "ptr::assurance_replay_reference::"
VARIANT_ORDER = ("O", "GP", "G", "P", "I", "GE", "GPE", "E", "PE", "D", "DP", "DE-old", "DE")
EXTENSIONS = {
    "625": (
        {"O": (), "pre": ("requires_guards",), "post": ("ensures_guards",),
         "actual": ("requires_guards", "ensures_guards"), "delete": ("delete_allocation_clauses",)},
        tuple(f"slice::iter::verify::verify_tup::{name}"
              for name in ("check_next_back_unchecked", "check_advance_back_by")),
        {
            "ptr::assurance_replay_offset::dangling_zero":
                (1, ("zero-size offset preserves address",)),
            "ptr::assurance_replay_offset::allocated_nonzero":
                (1, ("one-element offset points at next element",)),
        },
    ),
    "627": (
        {"O": (), "actual": ("metadata_length",), "delete": ("delete_length",)},
        tuple(f"ptr::non_null::verify::non_null_check_{suffix}" for suffix in (
            "as_uninit_slice_mut", "slice_from_raw_parts", "as_uninit_slice", "len",
        )),
        {"ptr::non_null::assurance_replay_metadata::safe_construction":
            (3, ("raw slice length preserved", "raw data address preserved"))},
    ),
}
REFERENCE_CHECKS = {
    REFERENCE + suffix: (
        covers, ("smallest alignment-one offset" if suffix == "public_alignment_one"
                 else "integer inverse",),
    )
    for suffix, covers in (("modulus_one", 2), ("small", 3), ("full_nonunit", 4),
                           ("public_alignment_one", 2))
}
for _, _, checks in EXTENSIONS.values():
    REFERENCE_CHECKS.update(checks)
SEMANTIC_FIELDS = (
    "ref_domain", "ref_no_overadmit", "ref_post_defined",
    "ref_post_nonempty", "ref_post_entailment",
)
FIELDS = (
    "case_id", "variant_id", "edit_ids", "base_sha", "patch_sha256", "kani_sha",
    "cbmc_version", "mode", "harness_id", "harness_scope", "command_id",
    "elapsed_s", "exit_code", "verdict", "failed_property_ids", "unwind_status",
    "pre_checked", "post_checked", *SEMANTIC_FIELDS, "ref_implementation",
    "ref_evidence_status", "reference_patch_sha256", "log_sha256", "log_path", "reason",
    "target_fail",
)
PROPERTY = re.compile(
    r'^Check \d+: (?P<id>[^\n]+)\n\s+- Status: (?P<status>[^\n]+)\n'
    r'\s+- Description: "(?P<description>[^\n]+)"'
    r'(?:\n\s+- Location: (?P<location>[^\n]+))?', re.M,
)
SUMMARY = re.compile(r"Complete - (\d+) successfully verified harnesses, (\d+) failures, (\d+) total\.")


def classification(log, harness, code, timed_out=False):
    log = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", log)
    props = [match.groupdict() for match in PROPERTY.finditer(log)]
    failed = [p for p in props if p["status"] == "FAILURE"]
    undetermined = [p for p in props if p["status"] == "UNDETERMINED"]
    unwinds = [p for p in props if "unwinding" in p["description"].lower()]
    unwind_failed = any(p in failed for p in unwinds)
    unwind = "FAILED" if unwind_failed else "UNKNOWN"
    if unwinds and all(p["status"] in {"SUCCESS", "UNREACHABLE"} for p in unwinds):
        unwind = "PASS"
    summary = SUMMARY.findall(log)
    exactly_one = (
        len(summary) == 1 and summary[0][2] == "1"
        and re.findall(r"Checking harness (.+?)\.\.\.", log) == [harness]
    )
    details = {"failed_property_ids": "|".join(p["id"] for p in failed),
               "unwind_status": unwind, "properties": props}
    if timed_out or "CBMC timed out." in log:
        return "TIMEOUT", "wall or solver limit", details
    if unwind_failed:
        return "UNKNOWN", "unwinding bound failed", details
    if any("unsupported" in (p["id"] + " " + p["description"]).lower() for p in failed):
        return "UNSUPPORTED", "reachable unsupported property", details
    if not exactly_one:
        if re.search(r"error: could not compile|error\[E\d+\]|failed to build|failed to compile"
                     r"|cargo metadata.*(failed|error)", log, re.I):
            return "BUILD_ERROR", "compiler or cargo error", details
        return "UNKNOWN", "missing exact single-harness result", details
    if failed and summary[0][:2] == ("0", "1") and "VERIFICATION:- FAILED" in log:
        return "FAIL", "reported property counterexample", details
    if (code == 0 and summary[0][:2] == ("1", "0")
            and "VERIFICATION:- SUCCESSFUL" in log and not failed and not undetermined
            and any(p["status"] == "SUCCESS" for p in props)):
        if not unwinds:
            details["unwind_status"] = "NO_UNWIND_PROPERTY_EMITTED"
        return "PASS", "successful exact harness with checked properties", details
    return "UNKNOWN", "missing or inconclusive property evidence", details


def archive_commit(path):
    with gzip.open(path, "rb") as file:
        return subprocess.check_output(["git", "get-tar-commit-id"],
                                       input=file.read(1024)).decode().strip()


def run(args, cwd, log_path, budget=600):
    start = time.monotonic()
    timed_out = False
    with log_path.open("w") as log:
        log.write(f"$ cd {shlex.quote(str(cwd))}\n$ {shlex.join(args)}\n")
        log.flush()
        process = subprocess.Popen(args, cwd=cwd, stdout=log, stderr=subprocess.STDOUT,
                                   start_new_session=True)
        try:
            code = process.wait(timeout=budget)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGKILL)
            code = process.wait()
        log.write(f"\n[replay exit={code} timeout={timed_out}]\n")
        log.flush()
        os.fsync(log.fileno())
    return code, round(time.monotonic() - start, 3), timed_out


def parse_listing(path):
    listing = json.loads(path.read_text())
    if listing["file-version"] != "0.1":
        raise ValueError("Unknown Kani list format")
    return {
        name for kind in ("standard-harnesses", "contract-harnesses")
        for names in listing[kind].values() for name in names
    }


def spec(edits):
    return dict(zip(SEMANTIC_FIELDS, (
        "PROVED" if {"G", "D"}.intersection(edits) else "REFUTED",
        "REFUTED" if "D" in edits else "PROVED",
        "PROVED",
        "PROVED" if "P" in edits else "REFUTED",
        "PROVED",
    )))


def property_coverage(props, path, edits, mode):
    if not props:
        return "UNKNOWN", "UNKNOWN", False
    if mode == "B":
        return "SUPPRESSED_DEPENDENCY", (
            "SUPPRESSED_DEPENDENCY" if "E" in edits else "COMPILED_OUT"), False
    text = path.read_text().splitlines()
    pre_lines = {
        index + 1 for index, value in enumerate(text)
        if "safety::requires" in value and any(
            token in value for token in ("x < m", "x % 2", "m.is_power_of_two"))
    }
    odd_lines = {index for index in pre_lines if "x % 2" in text[index - 1]}
    post_lines = {
        index + 1 for index, value in enumerate(text)
        if "safety::ensures" in value and "% m ==" in value
    }

    def at_lines(lines):
        return [p for p in props if (location := re.search(
            r"ptr/mod\.rs:(\d+)", p["location"] or "")) and int(location[1]) in lines
            and p["status"] in {"SUCCESS", "FAILURE"}]

    pre = "CHECKED" if at_lines(pre_lines) else "NO_REACHABLE_CHECK_IDENTIFIED"
    post = "COMPILED_OUT"
    if "E" in edits:
        post = "CHECKED" if at_lines(post_lines) else "NO_REACHABLE_CHECK_IDENTIFIED"
    target = any(p["status"] == "FAILURE" for p in at_lines(odd_lines))
    return pre, post, target


def assess_reference(name, verdict, properties):
    expected_covers, expected_assertions = REFERENCE_CHECKS[name]
    if verdict == "FAIL" and any(p["status"] == "FAILURE"
           and any(message in p["description"] for message in expected_assertions)
           for p in properties):
        return verdict, "REFUTED", "independent reference assertion counterexample"
    covers = sum(p["status"] == "SATISFIED" for p in properties)
    if verdict == "PASS":
        if covers < expected_covers or not all(
            any(p["status"] == "SUCCESS" and message in p["description"] for p in properties)
            for message in expected_assertions
        ):
            return "UNKNOWN", "UNKNOWN", "reference assertion or required cover missing"
        return verdict, "PROVED", "independent reference assertions and required covers checked"
    return verdict, "UNKNOWN", None


class Replay:
    def __init__(self, args):
        self.args = args
        self.kani = str(args.kani_dir / "scripts/kani")
        self.logs = ROOT / "logs" / args.run_id
        self.logs.mkdir(exist_ok=True)
        self.results = ROOT / "results" / args.run_id
        self.results.mkdir(exist_ok=True)
        self.rows = {}
        existing = self.results / "actual_replay.csv"
        if existing.is_file():
            with existing.open(newline="") as file:
                for row in csv.DictReader(file):
                    self.rows[self.row_id(row)] = row
        self.commands = {}
        existing = self.results / "commands.json"
        if existing.is_file():
            self.commands.update((row["id"], row) for row in read_json(existing))
        self.env = {
            "RUSTUP_TOOLCHAIN": NIGHTLY,
            "CARGO_BUILD_JOBS": "3",
            "CARGO_TERM_COLOR": "never",
            "NO_COLOR": "1",
        }
        os.environ.update(self.env)
        self.source = json.loads((ROOT / "protocol/source.json").read_text())

    @staticmethod
    def row_id(row):
        return tuple(row[key] for key in ("case_id", "variant_id", "mode", "harness_id", "harness_scope"))

    def save(self):
        import io

        rows_file = self.results / "actual_replay.csv"
        file = io.StringIO(newline="")
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(self.rows.values())
        write(rows_file, file.getvalue())
        write_json(self.results / "commands.json", list(self.commands.values()))

    def invoke(self, ident, command, checkout, listing=None):
        description = {"id": ident, "argv": command, "cwd": str(checkout),
                       "environment": self.env, "wall_budget_s": 600,
                       "inputs": self.inputs, "tool_versions": self.tool_versions}
        journal = Journal(self.results / "commands" / ident)
        previous = journal.records()
        for _, record in reversed(previous):
            if (record["status"] in {"EXITED", "TIMEOUT"}
                    and record["command"] == description and intact(record["artifacts"])):
                log = Path(record["log"])
                return log, (record["exit_code"], record["elapsed_s"], record["status"] == "TIMEOUT"), record
        log = self.logs / f"{ident}.{len(previous) + 1:06d}.log"
        record_path, record = journal.begin({"command": description, "log": str(log)})
        self.commands[ident] = dict(description, log=str(log))
        self.save()
        print(ident, flush=True)
        if listing:
            listing.unlink(missing_ok=True)
        outcome = run(command, checkout, log)
        code, elapsed, timed_out = outcome
        outputs = [log]
        if listing and code == 0 and listing.is_file():
            saved_listing = record_path.parent / "kani-list.json"
            write(saved_listing, listing.read_text())
            outputs.append(saved_listing)
        journal.finish(record_path, record, "TIMEOUT" if timed_out else "EXITED",
                       code, outputs, elapsed_s=elapsed,
                       listing=str(saved_listing) if len(outputs) == 2 else None)
        return log, outcome, record

    def checkout(self, case, variant, reference=False):
        label = f"{case}-{variant}" + ("-reference" if reference else "")
        target = self.args.work_dir / label
        patches = [ROOT / "patches" / f"{case}-{variant}.patch"]
        if reference:
            patches.append(ROOT / "patches" / f"{case}-reference-{variant}.patch")
        for patch in patches:
            if case == "622" and patch == patches[0]:
                assert digest(patch) == self.source["candidates"][variant]["patch_sha256"]
        sources = self.inputs["archives"] | artifacts(patches)
        marker = target / ".replay-checkout.json"
        if target.exists():
            snapshot = read_json(marker)
            if snapshot["inputs"] != sources or not intact(
                {target / path: sha for path, sha in snapshot["files"].items()}
            ):
                raise ValueError(f"Checkout input or file mismatch: {target}")
            return target
        self.args.work_dir.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=self.args.work_dir) as temporary:
            stage = Path(temporary) / label
            stage.mkdir()
            with tarfile.open(self.args.archive) as source:
                source.extractall(stage, filter="data")
            with tarfile.open(self.args.backtrace) as source:
                source.extractall(stage / "library/backtrace", filter="data")
            for patch in patches:
                if patch.stat().st_size:
                    subprocess.run(["git", "apply", "--check", str(patch)], cwd=stage, check=True)
                    subprocess.run(["git", "apply", str(patch)], cwd=stage, check=True)
            files = {str(path.relative_to(stage)): digest(path)
                     for path in sorted(stage.rglob("*")) if path.is_file()}
            write_json(stage / marker.name, {"files": files, "inputs": sources})
            stage.rename(target)
        return target

    def list_harnesses(self, checkout, label):
        ident = f"{label}-list"
        command = [self.kani, "list", *FLAGS, "./library", "--std", "--format", "json"]
        log, (code, _, _), record = self.invoke(ident, command, checkout, checkout / "kani-list.json")
        if code != 0 or not record["listing"]:
            return None, log
        listing = Path(record["listing"])
        data = listing.read_bytes()
        write(self.results / f"{label}-kani-list.json", data.decode())
        return parse_listing(listing), log

    def harness(self, case, checkout, variant, mode, name, scope, listing):
        listed, list_log = listing
        ident = f"{case}-{variant}-{mode}-" + name.replace("::", "-")
        command = [self.kani, "verify-std", "-Z", "unstable-options", "./library", *FLAGS,
                   "--harness", name, "--exact", "-p", "core", "--features", "core/kani"]
        if mode == "B":
            command.append("--no-assert-contracts")
        command += ["--cbmc-args", "--object-bits", "12"]
        if listed is not None and name not in listed:
            verdict, reason, details = "UNKNOWN", "exact harness absent from Kani list", {
                "failed_property_ids": "", "unwind_status": "UNKNOWN", "properties": []}
            log, code, elapsed = list_log, "", ""
        else:
            log, (code, elapsed, timed_out), _ = self.invoke(ident, command, checkout)
            verdict, reason, details = classification(log.read_text(errors="replace"), name, code, timed_out)
            if verdict == "PASS" and listed is None:
                verdict, reason = "UNKNOWN", "exact harness list did not complete"
        properties = details.pop("properties")
        reference_result = "UNKNOWN"
        reference_patch = ""
        if scope == "reference":
            verdict, reference_result, reference_reason = assess_reference(name, verdict, properties)
            reason = reference_reason or reason
            reference_patch = digest(ROOT / "patches" / f"{case}-reference-{variant}.patch")
        edits = VARIANTS[variant] if case == "622" else EXTENSIONS[case][0][variant]
        pre, post, target = property_coverage(properties, checkout / PTR, edits, mode)
        if case != "622":
            pre, post, target = "NOT_ASSESSED", "NOT_ASSESSED", False
        patch = ROOT / "patches" / f"{case}-{variant}.patch"
        row = dict(
            case_id=case, variant_id=variant,
            edit_ids="|".join(edits),
            base_sha=BASE, patch_sha256=digest(patch), kani_sha=KANI, cbmc_version="6.10.0",
            mode=mode, harness_id=name, harness_scope=scope,
            command_id=ident if code != "" else list_log.stem,
            elapsed_s=elapsed, exit_code=code, verdict=verdict, **details,
            pre_checked=pre, post_checked=post,
            **(spec(edits) if case == "622" else dict.fromkeys(SEMANTIC_FIELDS, "UNKNOWN")),
            ref_implementation=reference_result,
            ref_evidence_status=reference_result if scope == "reference" else "NOT_ASSESSED",
            reference_patch_sha256=reference_patch,
            log_sha256=digest(log),
            log_path=str(log.relative_to(ROOT)), reason=reason, target_fail=target,
        )
        self.rows[self.row_id(row)] = row
        write_json(self.results / f"{ident}-properties.json", properties)
        self.save()
        return verdict

    def main(self):
        assert subprocess.check_output(["git", "-C", str(self.args.kani_dir), "rev-parse", "HEAD"]
                                       ).decode().strip() == KANI
        assert subprocess.check_output(["uname", "-sm"]).decode().strip() == "Linux x86_64"
        assert subprocess.check_output(["cbmc", "--version"]).decode().split()[0] == "6.10.0"
        assert "db3e99bba" in subprocess.check_output(["rustc", "-vV"]).decode()
        assert archive_commit(self.args.archive) == BASE
        assert archive_commit(self.args.backtrace) == BACKTRACE
        self.tool_versions = {
            tool: subprocess.check_output(command, text=True).strip()
            for tool, command in {
                "kani": [self.kani, "--version"], "rustc": ["rustc", "-vV"],
                "cargo": ["cargo", "-V"], "cbmc": ["cbmc", "--version"],
                "kissat": ["kissat", "--version"], "python": ["python3", "--version"],
            }.items()
        }
        self.inputs = {
            "archives": artifacts([self.args.archive, self.args.backtrace]),
            "tool_files": artifacts([self.args.kani_dir / "target/kani/bin" / name
                                     for name in ("kani-compiler", "kani-driver")]),
            "toolchain_record": (digest(self.args.toolchain_record)
                                 if self.args.toolchain_record else None),
            "protocol": artifacts([ROOT / "protocol" / name for name in (
                "replay.py", "prepare.py", "source.json", "pr622.md", "pr625-627.md",
            )] + list((ROOT / "patches").glob("*.patch"))),
            "work_dir": str(self.args.work_dir),
            "base": BASE, "base_archive_sha256": digest(self.args.archive),
            "backtrace": BACKTRACE, "backtrace_archive_sha256": digest(self.args.backtrace),
            "kani": KANI, "rust_toolchain": NIGHTLY, "cbmc": "6.10.0",
        }
        binding = self.results / "inputs.json"
        if binding.is_file() and read_json(binding) != self.inputs:
            raise ValueError("Replay inputs changed; create a new run ID")
        write_json(binding, self.inputs)
        subprocess.run(["sha256sum", "-c", "protocol/pr622.sha256"], cwd=ROOT, check=True)
        if self.args.case != "622":
            self.extension()
            return
        if self.args.suite == "reference":
            self.pr622_reference()
            return
        sentinels = {}
        usable = False
        for variant in ("O", "GP"):
            checkout = self.checkout("622", variant)
            listed = self.list_harnesses(checkout, f"622-{variant}")
            sentinels[variant] = (checkout, listed)
            for mode in ("A", "B"):
                usable |= self.harness("622", checkout, variant, mode, PRIMARY[0], "primary", listed) in {
                    "PASS", "FAIL"}
        if not usable:
            return 2
        for variant in self.args.variants:
            if variant in sentinels:
                checkout, listed = sentinels[variant]
            else:
                checkout = self.checkout("622", variant)
                listed = sentinels["O"][1]
            for mode in ("A", "B"):
                for index, name in enumerate(PRIMARY):
                    if index == 0 and variant in sentinels:
                        continue
                    self.harness("622", checkout, variant, mode, name, "primary", listed)
        if not self.args.primary_only:
            for variant, (checkout, listed) in sentinels.items():
                for mode in ("A", "B"):
                    for name in REGRESSION:
                        self.harness("622", checkout, variant, mode, name, "regression", listed)
        if self.args.suite == "all" and not self.args.primary_only:
            self.pr622_reference()

    def pr622_reference(self):
        self.reference("622", "GP", (REFERENCE + suffix for suffix in (
            "modulus_one", "small", "full_nonunit",
        )))
        self.reference("622", "I", (REFERENCE + "public_alignment_one",))

    def reference(self, case, variant, harnesses, mode="B"):
        checkout = self.checkout(case, variant, reference=True)
        listed = self.list_harnesses(checkout, f"{case}-{variant}-reference")
        for name in harnesses:
            self.harness(case, checkout, variant, mode, name, "reference", listed)

    def extension(self):
        case = self.args.case
        subprocess.run(["sha256sum", "-c", "protocol/pr625-627.sha256"], cwd=ROOT, check=True)
        variants, harnesses, reference = EXTENSIONS[case]
        baseline = self.checkout(case, "O")
        listing = self.list_harnesses(baseline, f"{case}-O")
        for variant in variants:
            checkout = baseline if variant == "O" else self.checkout(case, variant)
            for mode in ("A", "B"):
                for name in harnesses:
                    self.harness(case, checkout, variant, mode, name, "extension", listing)
        # #625 exercises the guarded contract and the independent assertion together.
        # #627 checks the raw fields independently of the constructor contract.
        self.reference(case, "actual", reference, "A" if case == "625" else "B")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--kani-dir", type=Path, default=Path("/work/kani"))
    parser.add_argument("--archive", type=Path, default=Path("/tmp/assurance-std-base.tar.gz"))
    parser.add_argument("--backtrace", type=Path, default=Path("/tmp/assurance-backtrace.tar.gz"))
    parser.add_argument("--work-dir", type=Path, default=Path("/work/replay"))
    parser.add_argument("--toolchain-record", type=Path)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--case", choices=("622", *EXTENSIONS), default="622")
    parser.add_argument("--primary-only", action="store_true")
    parser.add_argument("--suite", choices=("local", "reference", "all"), default="all")
    parser.add_argument("--variants", nargs="+", choices=VARIANTS, default=VARIANT_ORDER)
    options = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", options.run_id):
        parser.error("invalid run ID")
    with lock(ROOT / "results" / options.run_id / ".lock"):
        raise SystemExit(Replay(options).main())
