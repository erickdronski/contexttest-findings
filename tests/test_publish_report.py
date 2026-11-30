"""Report export regressions; no agent or network calls."""

import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "publish_report", ROOT / "tools/publish_report.py"
)
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)


class TestPublishReport(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "input.json"
        self.destination = self.root / "published"
        self.source.write_text(json.dumps({"output": "safe sample", "score": 0.5}))

    def render(self, command, **kwargs):
        source = Path(command[-1])
        source.with_name("report.html").write_text(source.read_text())

    def publish(self, renderer=None, flags=()):
        with (
            patch.object(publisher, "repository_root", return_value=str(self.root)),
            patch.object(
                publisher.subprocess, "run", side_effect=renderer or self.render
            ),
            patch.dict(os.environ, {"CONTEXTTEST_CLI": "test-renderer"}),
        ):
            publisher.main(
                ["publish_report.py", *flags, str(self.source), str(self.destination)]
            )

    def test_complete_pair_published_after_rendering(self):
        self.publish()
        data = json.loads((self.destination / "report.json").read_text())
        self.assertEqual(data["score"], 0.5)
        self.assertEqual(
            data["artifacts"], {"json": "report.json", "html": "report.html"}
        )
        self.assertTrue((self.destination / "report.html").is_file())
        self.assertFalse(list(self.root.glob(".report-draft-*")))

    def test_agent_transcripts_remain_in_default_export(self):
        trial = {"stdout": "agent's answer", "stderr": "ordinary agent diagnostic"}
        self.source.write_text(json.dumps({"variants": [{"trials": [trial]}]}))
        self.publish()
        data = json.loads((self.destination / "report.json").read_text())
        self.assertEqual(data["variants"][0]["trials"], [trial])

    def test_omit_transcripts_preserves_grader_output_and_measurements(self):
        trial = {
            "stdout": "agent run /Users/anotherperson/task",
            "stderr": "private run identifier",
            "assertions": [{"stdout": "grader output", "stderr": "grader diagnostic"}],
            "durationMs": 1234,
            "exitCode": 1,
            "passed": False,
            "score": 0.5,
            "usage": {"outputTokens": 45},
        }
        quiet_trial = {"stdout": "", "passed": True}
        report = {"variants": [{"trials": [trial]}, {"trials": [quiet_trial]}]}
        self.source.write_text(json.dumps(report))
        self.publish(flags=["--omit-agent-transcripts"])
        placeholder = "[Agent transcript omitted from public export]"
        expected = {**trial, "stdout": placeholder, "stderr": placeholder}
        for path in ("report.json", "report.html"):
            # The test renderer copies JSON so both artifacts can be checked exactly.
            exported = json.loads((self.destination / path).read_text())
            self.assertEqual(exported["variants"], [
                {"trials": [expected]}, {"trials": [quiet_trial]}
            ])
        self.assertEqual(json.loads(self.source.read_text()), report)

    def test_renderer_failure_leaves_no_partial_publication(self):
        def fail(*args, **kwargs):
            raise subprocess.CalledProcessError(1, "test-renderer")

        with self.assertRaises(subprocess.CalledProcessError):
            self.publish(fail)
        self.assertFalse(self.destination.exists())
        self.assertFalse(list(self.root.glob(".report-draft-*")))

    def test_existing_results_are_never_overwritten(self):
        self.destination.mkdir()
        target = self.destination / "report.json"
        target.write_text("original evidence")
        with self.assertRaisesRegex(ValueError, "destination already exists"):
            self.publish()
        self.assertEqual(target.read_text(), "original evidence")

    def test_foreign_home_paths_are_rejected_before_publication(self):
        for path in (
            "/Users/anotherperson/work/repo",
            "/home/anotherperson/work/repo",
            r"C:\Users\anotherperson\repo",
        ):
            with self.subTest(path=path):
                self.source.write_text(json.dumps({"output": path}))
                with self.assertRaisesRegex(ValueError, "machine home path"):
                    self.publish()
                self.assertFalse(self.destination.exists())

    def test_renderer_cannot_introduce_a_machine_home_path(self):
        def leak(command, **kwargs):
            Path(command[-1]).with_name("report.html").write_text(
                "/home/anotherperson/repo"
            )

        with self.assertRaisesRegex(ValueError, "machine home path"):
            self.publish(leak)
        self.assertFalse(self.destination.exists())

    def test_paths_in_dictionary_keys_are_scrubbed_without_losing_values(self):
        data = {str(self.root / "file"): {"score": 0.5}}
        self.assertEqual(
            publisher.walk(data, publisher.scrubber(str(self.root))),
            {"<repo>/file": {"score": 0.5}},
        )
        with self.assertRaisesRegex(ValueError, "merge distinct"):
            publisher.walk(
                {str(self.root): 1, "<repo>": 2}, publisher.scrubber(str(self.root))
            )


if __name__ == "__main__":
    unittest.main()
