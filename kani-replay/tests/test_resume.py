import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "protocol"))
from analyze import measurement_summary
from journal import Journal, intact, read_json
from replay import PRIMARY, Replay


class ResumeTests(unittest.TestCase):
    def make_replay(self, root):
        protocol = root / "protocol"
        protocol.mkdir()
        (protocol / "source.json").write_text("{}")
        (root / "logs").mkdir()
        (root / "results").mkdir()
        args = SimpleNamespace(kani_dir=root, run_id="test")
        fake_root = patch("replay.ROOT", root)
        fake_root.start()
        self.addCleanup(fake_root.stop)
        replay = Replay(args)
        replay.inputs = {"frozen": "test-input"}
        replay.tool_versions = {"kani": "test version"}
        return replay

    def test_reuses_terminal_attempt_and_retries_tampered_log(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            replay = self.make_replay(root)
            command = [sys.executable, "-c", "print('output')"]
            log, outcome, record = replay.invoke("harness", command, root)
            self.assertEqual(outcome[0], 0)
            self.assertTrue(intact(record["artifacts"]))
            with patch("replay.run", side_effect=AssertionError("must reuse")):
                self.assertEqual(replay.invoke("harness", command, root)[:2], (log, outcome))
            log.write_text("changed")
            fresh, outcome, record = replay.invoke("harness", command, root)
            self.assertNotEqual(fresh, log)
            self.assertEqual(outcome[0], 0)
            self.assertTrue(intact(record["artifacts"]))

    def test_interrupted_attempt_retains_original_record(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = Journal(Path(directory))
            first, _ = journal.begin({"argv": ["example"]})
            second, _ = journal.begin({"argv": ["example"]})
            self.assertEqual(read_json(first)["status"], "INTERRUPTED")
            self.assertIsNone(read_json(first)["ended_at"])
            self.assertEqual(read_json(second)["attempt"], 2)
            self.assertEqual(read_json(second)["status"], "RUNNING")

    def test_break_between_directory_and_record_keeps_attempt_number_unique(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = Journal(Path(directory))
            (journal.directory / "000001").mkdir()
            path, record = journal.begin({"argv": ["example"]})
            self.assertEqual(path.parent.name, "000002")
            self.assertEqual(record["attempt"], 2)

    def test_build_error_does_not_count_as_validation_or_unexecuted(self):
        row = dict(case_id="622", variant_id="O", mode="A", harness_id=PRIMARY[0],
                   harness_scope="primary", verdict="BUILD_ERROR")
        result = measurement_summary([row], "622")
        self.assertEqual(result["recorded"], 1)
        self.assertEqual(result["with_pass_or_fail"], 0)
        self.assertEqual(result["verdict_counts"], {"BUILD_ERROR": 1})
        self.assertEqual(result["not_run_count"], result["planned"] - 1)


if __name__ == "__main__":
    unittest.main()
