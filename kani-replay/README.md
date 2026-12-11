# Assurance-aware recovery replay

The preserved handoff lives under `baseline/`. The canonical upstream experiment
uses its `CODEX_TASK.md` and the frozen `protocol/pr622.md`. Superseding runs
require a new ID and leave prior records in place. The reduced model, historical
reports, upstream measurements, and the extracted Rust/Kani probe have separate
data files.

## Inspect or resume the existing run

The experimental root is mounted at `/replay` in the Linux container. Run these
from a host terminal with access to the existing container:

```sh
docker exec assurance-replay-amd64 /replay/reproduce.sh status --run-id pr622-pinned
docker exec -d assurance-replay-amd64 bash -c '
  cd /replay
  exec ./reproduce.sh all --run-id pr622-pinned \
    --adopt-build-log /replay/logs/toolchain-bulk-retry.log \
    >> logs/pr622-pinned-launch.log 2>&1
'
```

Use the same ID, container, and arguments after closing the terminal, an
interrupted command, or a Docker restart. `docker exec -d` does not keep the
terminal open. Keep the checkout and receipt paths stable. A stopped container
can be restarted with `docker start assurance-replay-amd64`. The bind-mounted
records survive removal of the container, but a replacement must supply the
same validated toolchain and archives. If the old runtime cannot be revalidated,
start a new run ID and compare the two records.

The canonical run already has terminal compiler outcomes. Resuming the same
experiment reuses those raw outcomes. A separate run ID is required to repeat
a terminal compiler error or timeout under a changed toolchain, solver, budget,
or protocol. A successful stage receipt means its commands and artifact checks
completed. Harness-level verification results are in the CSV.

## Reproduce from a new Linux environment

This path assumes Docker, network access to the listed public dependency
sources, and Ubuntu x86-64. Use the repository's `kani-replay/` directory as the
current directory.

```sh
docker run -d --name assurance-replay-repro --platform linux/amd64 \
  --mount "type=bind,src=$PWD,dst=/replay" \
  ubuntu@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391 \
  sleep infinity
docker exec assurance-replay-repro /replay/reproduce.sh provision --run-id pr622-clean
docker exec -d assurance-replay-repro bash -c '
  cd /replay
  exec ./reproduce.sh all --run-id pr622-clean >> logs/pr622-clean-launch.log 2>&1
'
docker exec assurance-replay-repro /replay/reproduce.sh status --run-id pr622-clean
```

On a base image without Python, the launcher first installs Python and records
that bootstrap under `logs/bootstrap-python.*`. Provisioning installs Ubuntu
build dependencies inside the dedicated container,
stages the checksum-verified Rust distribution and CBMC archive, fetches the
fixed source revisions, and builds Kissat. Kani is built in the separate
`build` stage with its tracked Cargo lockfile. `provision`, `environment`,
`build`, `verify`, and `aggregate` are individually invocable through
`reproduce.sh` with the same run ID. Use `all` after provisioning to run
environment through aggregation in order. `aggregate` can read incomplete data
and records missing harnesses. The historical bootstrap and recovery logs
show how the installed toolchain was recovered in the existing container.
`--adopt-build-log` is only for a prior build with recorded hashes that match
both current Kani binaries. Build receipts also hash the full Kani distribution.

The measured container had about 8 GB of RAM, 10 visible logical CPUs, and
used 4-5 Cargo jobs during setup. Provisioning and compilation take minutes
and can take longer under x86 emulation or a slow network. Provisioning and
building each have a one-hour budget. The protocol's
600-second wall limit applies separately to each harness command, including
compilation. With 136 planned PR #622 measurements, their total serial time
can exceed 22 hours at that cap before adding list/build time. The runner
stops the author-pin comparison at the sentinel gate if it obtains no usable
harness in either source configuration. PR #625 and #627 have separate
`--case 625` and `--case 627` run IDs and should follow the sentinel gate.

## Reading and auditing the records

| Location | Contents |
| --- | --- |
| `state/<run>/<stage>/<attempt>/record.json` | Command, environment inputs, UTC timestamps, exit code, tool versions, and SHA-256 receipts |
| `state/<run>/<stage>/<attempt>/stage.log` | Stage diagnostics, commands, and tool output |
| `results/<run>/commands/<id>/<attempt>/record.json` | Per-command checkpoint with its input binding, exact argv, timing, exit code, and raw log checksum |
| `results/<run>/actual_replay.csv` | Upstream harness attempts, including build errors that produced no verification verdict |
| `results/<run>/measurement_summary.json` | Planned, recorded, and unexecuted rows, with separate PASS/FAIL and error counts |
| `results/<run>/frontier_actual.json` | Inclusion minima and Pareto bounds restricted to observed local PASS candidates |
| `results/<run>/proxy_comparison.csv` | Intervention mapping and availability of a comparable upstream verdict for each reduced variant |
| `results/reduced/` | Reproduced hand-translated semantic models and SMT queries |
| `results/standalone-rust/`, `results/standalone-kani-checked/` | Separate execution of extracted modular-inverse arithmetic |
| `baseline/provenance.md` | Historical upstream commits and PR reports |

The durable stage states are `NOT_RUN`, `RUNNING`, `INTERRUPTED`,
`SUCCEEDED`, `FAILED`, `TIMEOUT`, and `BLOCKED`. Raw commands additionally record
`EXITED` or `TIMEOUT`; the Kani parser assigns the scientific verdict from the
harness, property, and unwinding evidence in the log. Readers can inspect CSV
and JSON while the job runs. Verified terminal command receipts are checked
against exact input and log hashes. An interrupted attempt retains its
previous log, gets an interruption observation in its record, and is retried
under a new attempt number. A changed source, patch or toolchain cannot be
silently appended to a bound replay.

`./reproduce.sh status` checks artifact paths in the container's filesystem.
Stage receipts use container-absolute paths so command provenance is directly
replayable there. The separate repository-relative `SHA256SUMS` checks the
published experiment bundle from either host. Generate or check it with
`python3 protocol/manifest.py` or `sha256sum -c SHA256SUMS` from this directory.
The manifest is a snapshot. Regenerate it after any intentional continuation.
While a detached run is writing, `--exclude <relative-path>` can be repeated
to publish a snapshot of the completed artifacts. Each completed command in
the active run still has its own checksum receipt.

For the offline checker tests and reduced model use:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
python3 protocol/reduced_models.py --libz3 /path/to/libz3.so --out /path/to/new/reduced-output
```

The reduced model requires Python 3 and a Z3 shared library. The checked run
used Z3 4.16.0.0 and matched the archived queries and verdicts. The manuscript
can be compiled twice with `pdflatex -halt-on-error -interaction=nonstopmode
paper.tex` from `manuscript/` using LaTeX with the packages imported in
`paper.tex`.

To reproduce the separate Kani probe after building the author pin, run inside
the same container with the toolchain already staged:

```sh
export PATH="/root/.cargo/bin:$PATH"
export RUSTUP_HOME=/work/rustup-bulk RUSTUP_TOOLCHAIN=nightly-2026-02-05 RUSTUP_AUTO_INSTALL=0
python3 protocol/standalone622.py --archive /tmp/assurance-std-base.tar.gz \
  --run-id standalone-new --kani /work/kani/scripts/kani
python3 protocol/analyze_standalone.py results/standalone-new
```

Supply the same standalone run ID to resume that probe. The source adaptation,
inputs, and scope are recorded in `protocol/standalone622.md`. Its measured
frontier is separate from the upstream frontier.

For the current research decision and evidence locations, see
[REPLAY_REPORT.md](REPLAY_REPORT.md).

For the predecessor-pin sensitivity sentinel experiment, see
[`protocol/pr622-sensitivity.md`](protocol/pr622-sensitivity.md).
The separate setup is `bash protocol/sensitivity-linux.sh` within the prepared
container. Then invoke `python3 protocol/sensitivity622.py` with
`RUSTUP_HOME=/work/rustup-upstream` and
`/work/cbmc-6.8/usr/bin:/root/.cargo/bin` prepended to PATH. It uses its own
run ID and CSV. The sensitivity observations do not enter the author-pin
aggregation.

When sharing this bundle, include `results/`, `logs/`, and `state/` explicitly.
The parent repository's normal ignore rules omit some generated results from
Git's default file selection.

## Retrospective protocol addendum 01

See [the frozen addendum](protocol/addendum_01.md), the
[drafting cutoff](results/addendum-01/draft_cutoff.json), and the
[source and macro audit](reference/source_compatibility_audit.md).
The [versioned measurements](results/addendum-01/actual_replay.csv),
[partial frontier](results/addendum-01/frontier_actual.json), and
[toolchain compatibility record](results/addendum-01/toolchain_compatibility.json)
preserve the historical experiment files. Regenerate the addendum
aggregation with `PYTHONDONTWRITEBYTECODE=1 python3 protocol/analyze_addendum_01.py`
from this directory. This uses the versioned native observation snapshot,
including completed logs and receipts. A subsequent sensitivity snapshot
belongs in a separate output directory.
The original replay manifest is the snapshot captured in commit `7be56d9`.
The addendum has a separate artifact manifest, `SHA256SUMS.addendum-01`.

## Protocol Addendum 02

The [targeted replay protocol](protocol/addendum_02.md) keeps the original
inventory gate and separately assesses one exact upstream harness.
[The completed factorial](results/addendum-02/targeted_replay.csv),
[property audit](results/addendum-02/target_property_audit.json),
[GP-label certificate](results/addendum-02/theorem_4_1_witness.json), and
[conditional frontier](results/addendum-02/frontier_actual.json) use a
snapshot of the eight original invocations. The native job finished
serially. Regenerate these analyses without invoking Kani by running
`PYTHONDONTWRITEBYTECODE=1 python3 protocol/targeted_replay_02.py`.
`SHA256SUMS.addendum-02` covers the new publication and its evidence.
The previous publication's mutable files are archived under
`results/addendum-02/prior_addendum_01_publication/`.
