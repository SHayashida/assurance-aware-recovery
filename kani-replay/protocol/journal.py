"""Atomic, content-checked records shared by stages and verifier commands."""
import contextlib
import datetime
import fcntl
import hashlib
import json
import os
import tempfile
from pathlib import Path


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def digest(path):
    hasher = hashlib.sha256()
    with Path(path).open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def write(path, content):
    path = Path(path)
    fd, temporary = tempfile.mkstemp(prefix="." + path.name + "-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def write_json(path, record):
    write(path, json.dumps(record, indent=2, sort_keys=True) + "\n")


def read_json(path):
    return json.loads(Path(path).read_text())


def artifacts(paths):
    return {str(path): digest(path) for path in sorted(set(paths))}


def intact(hashes):
    return all(Path(path).is_file() and digest(path) == sha
               for path, sha in hashes.items())


@contextlib.contextmanager
def lock(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as file:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


class Journal:
    def __init__(self, directory):
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)

    def records(self):
        return [(path, read_json(path)) for path in sorted(self.directory.glob("*/record.json"))]

    def next_number(self):
        return 1 + max((int(p.name) for p in self.directory.iterdir()
                        if p.name.isdecimal()), default=0)

    def begin(self, values):
        previous = self.records()
        if previous and previous[-1][1]["status"] == "RUNNING":
            path, record = previous[-1]
            record.update(status="INTERRUPTED", observed_interruption_at=now())
            write_json(path, record)
        attempt = self.next_number()
        directory = self.directory / f"{attempt:06d}"
        directory.mkdir()
        path = directory / "record.json"
        record = dict(values, status="RUNNING", attempt=attempt, started_at=now(),
                      ended_at=None, exit_code=None, artifacts={})
        write_json(path, record)
        return path, record

    @staticmethod
    def finish(path, record, status, code, outputs, **extra):
        record.update(status=status, exit_code=code, ended_at=now(),
                      artifacts=artifacts(outputs), **extra)
        write_json(path, record)
