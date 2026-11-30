"""Report export regressions; no agent or network calls."""

import contextlib
import importlib.util
import io
import json
import os
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools/publish_report.py"
spec = importlib.util.spec_from_file_location(
    "publish_report", ROOT / "tools/publish_report.py"
)
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)


def report(**fields):
    """The smallest document the tool accepts as a ContextTest report."""
    return {"schemaVersion": 1, "kind": "experiment", "variants": [], **fields}


class TestPublishReport(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "input.json"
        self.destination = self.root / "published"
        self.source.write_text(json.dumps(report(output="safe sample", score=0.5)))

    def render(self, command, **kwargs):
        source = Path(command[-1])
        source.with_name("report.html").write_text(source.read_text())
        return subprocess.CompletedProcess(command, 0, "", "")

    def publish(self, renderer=None, flags=()):
        # ExitStack rather than a parenthesised with-statement: that grammar is
        # documented from Python 3.10, and these tools support 3.9. The home
        # directory is fixed so the suite does not depend on the runner's HOME.
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(publisher, "repository_root", return_value=str(self.root)))
            stack.enter_context(patch.object(publisher.subprocess, "run", side_effect=renderer or self.render))
            stack.enter_context(patch.object(publisher.os.path, "expanduser", return_value="/Users/test-runner"))
            stack.enter_context(patch.dict(os.environ, {"CONTEXTTEST_CLI": "test-renderer"}))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            publisher.main(["publish_report.py", *flags, str(self.source), str(self.destination)])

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
        self.source.write_text(json.dumps(report(variants=[{"trials": [trial]}])))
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
        original = report(variants=[{"trials": [trial]}, {"trials": [quiet_trial]}])
        self.source.write_text(json.dumps(original))
        self.publish(flags=["--omit-agent-transcripts"])
        placeholder = "[Agent transcript omitted from public export]"
        expected = {**trial, "stdout": placeholder, "stderr": placeholder}
        for path in ("report.json", "report.html"):
            # The test renderer copies JSON so both artifacts can be checked exactly.
            exported = json.loads((self.destination / path).read_text())
            self.assertEqual(exported["variants"], [
                {"trials": [expected]}, {"trials": [quiet_trial]}
            ])
            self.assertEqual(exported["export"], {"agentTranscripts": "omitted"})
        self.assertEqual(json.loads(self.source.read_text()), original)

    def transcripts_left(self, value):
        """Every non-placeholder stdout/stderr string inside any trial."""
        left = []
        for trials in publisher.trial_lists(value):
            for trial in trials:
                for stream in ("stdout", "stderr"):
                    if trial.get(stream) not in (None, "", "[Agent transcript omitted from public export]"):
                        left.append(trial[stream])
        return left

    def test_omit_transcripts_covers_ablation_and_pooled_reports(self):
        trial = {"variant": "full", "stdout": "agent's answer", "stderr": "diagnostic", "passed": True}
        documents = {
            "ablation": {"schemaVersion": 1, "kind": "ablation",
                         "arms": [{"name": "full", "trials": [dict(trial)]},
                                  {"name": "without-scope", "trials": [dict(trial, variant="without-scope")]}]},
            "aggregate": {"schemaVersion": 1, "kind": "aggregate",
                          "variants": [{"name": "a", "trials": [dict(trial)]}],
                          "sources": [{"variants": [{"name": "a", "trials": [dict(trial)]}]}]},
        }
        for kind, document in documents.items():
            with self.subTest(kind=kind):
                self.assertTrue(self.transcripts_left(document))
                self.source.write_text(json.dumps(document))
                destination = self.root / f"published-{kind}"
                self.destination = destination
                self.publish(flags=["--omit-agent-transcripts"])
                exported = json.loads((destination / "report.json").read_text())
                self.assertEqual(self.transcripts_left(exported), [])
                self.assertEqual(exported["export"], {"agentTranscripts": "omitted"})

    def test_omit_transcripts_refuses_an_unknown_report_kind(self):
        self.source.write_text(json.dumps({"schemaVersion": 1, "kind": "sweep", "runs": [{"trials": []}]}))
        with self.assertRaisesRegex(ValueError, "kind 'sweep' is not one of"):
            self.publish(flags=["--omit-agent-transcripts"])
        self.assertFalse(self.destination.exists())

    def test_renderer_failure_leaves_no_partial_publication(self):
        def fail(command, **kwargs):
            return subprocess.CompletedProcess(command, 1, "", "Error: renderer broke")

        with self.assertRaisesRegex(ValueError, r"renderer failed with exit status 1 \(Error: renderer broke\)"):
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
                self.source.write_text(json.dumps(report(output=path)))
                with self.assertRaisesRegex(ValueError, "still contains a machine path"):
                    self.publish()
                self.assertFalse(self.destination.exists())

    def test_renderer_cannot_introduce_a_machine_home_path(self):
        def leak(command, **kwargs):
            Path(command[-1]).with_name("report.html").write_text(
                "/home/anotherperson/repo"
            )
            return subprocess.CompletedProcess(command, 0, "", "")

        with self.assertRaisesRegex(ValueError, "still contains a machine path"):
            self.publish(leak)
        self.assertFalse(self.destination.exists())

    def test_a_report_produced_in_another_checkout_is_scrubbed_for_that_checkout_too(self):
        other = "/Users/sam/other-checkout"
        self.source.write_text(json.dumps(report(
            artifacts={"json": other + "/.contexttest/reports/run-1/report.json"},
            variants=[{"trials": [{"stdout": "edited " + other + "/.contexttest/worktrees/run-1/fix-rule-1/x.py"
                                             + " and read " + other + "/README.md"}]}],
        )))
        self.publish()
        data = json.loads((self.destination / "report.json").read_text())
        self.assertEqual(data["variants"][0]["trials"][0]["stdout"], "edited <worktree>/x.py and read <repo>/README.md")

    def test_a_report_with_an_unrecognised_worktree_path_is_refused(self):
        self.source.write_text(json.dumps(report(
            variants=[{"trials": [{"stdout": "edited /srv/build/.contexttest/worktrees/run-1/fix-1/x.py"}]}],
        )))
        with self.assertRaisesRegex(ValueError, "still contains a machine path"):
            self.publish()
        self.assertFalse(self.destination.exists())

    def test_paths_in_dictionary_keys_are_scrubbed_without_losing_values(self):
        data = {str(self.root / "file"): {"score": 0.5}}
        self.assertEqual(
            publisher.walk(data, publisher.scrubber(str(self.root), "/Users/test-runner")),
            {"<repo>/file": {"score": 0.5}},
        )
        with self.assertRaisesRegex(ValueError, "merge distinct"):
            publisher.walk(
                {str(self.root): 1, "<repo>": 2}, publisher.scrubber(str(self.root), "/Users/test-runner")
            )


class TestBadInput(unittest.TestCase):
    """Wrong-shape input gives one line on stderr and exit 1, never a traceback."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.dir = Path(temporary.name)

    def run_tool(self, content, name="input.json"):
        source = self.dir / name
        if isinstance(content, bytes):
            source.write_bytes(content)
        elif content is not None:
            source.write_text(content, encoding="utf-8")
        destination = self.dir / "out"
        result = subprocess.run(
            [sys.executable, str(TOOL), str(source), str(destination)],
            cwd=ROOT, capture_output=True, text=True,
            env={**os.environ, "CONTEXTTEST_CLI": "false"}, check=False,
        )
        self.assertFalse(destination.exists())
        return result

    def test_each_wrong_shape_is_refused_in_one_line(self):
        # Python 3.9's decoder stops at this depth; later versions read it and
        # the scrubber's walk stops instead. Either way: one line, exit 1.
        deep = '{"schemaVersion": 1, "variants": [], "x": ' + "[" * 5000 + "]" * 5000 + "}"
        cases = {
            "[1,2,3]": "top level is a list, expected an object",
            '"just a string"': "top level is a string, expected an object",
            '{"variants": []}': "it has no integer schemaVersion",
            '{"schemaVersion": "1", "variants": []}': "it has no integer schemaVersion",
            '{"schemaVersion": 1, "variants": null}': "variants is null, expected a list",
            '{"schemaVersion": 1, "variants": ["x"]}': "variants[0] is a string, expected an object",
            '{"schemaVersion": 1, "variants": [{"trials": "x"}]}': "variants[0].trials is a string",
            '{"schemaVersion": 1, "variants": [{"trials": [7]}]}': "variants[0].trials[0] is a number",
            '{"schemaVersion": 1, "kind": "ablation", "variants": []}': "arms is null, expected a list",
            '{"schemaVersion": 1, "kind": "sweep"}': "kind 'sweep' is not one of",
            '{"schemaVersion": 1, "variants": [], "winner": "a", "winner": "b"}': "duplicate key 'winner'",
            "": "is not valid JSON (line 1, column 1",
            "{not json": "is not valid JSON",
            deep: "nested too deeply",
            b'{"name": "caf\xe9"}': "is not UTF-8 (byte 0xe9 at offset 13)",
        }
        for content, expected in cases.items():
            with self.subTest(content=content[:40]):
                result = self.run_tool(content)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(len(result.stderr.strip().splitlines()), 1, result.stderr)
                self.assertIn(expected, result.stderr)
                self.assertTrue(result.stderr.startswith("publish_report: "))

    def test_missing_file_and_directory_are_refused_in_one_line(self):
        for name, expected in (("missing.json", "cannot read"), (".", "cannot read")):
            with self.subTest(name=name):
                result = self.run_tool(None, name=name)
                self.assertEqual(result.returncode, 1)
                self.assertIn(expected, result.stderr)
                self.assertEqual(len(result.stderr.strip().splitlines()), 1, result.stderr)

    def test_interrupt_exits_130_and_publishes_nothing(self):
        source = self.dir / "input.json"
        source.write_text(json.dumps(report()))
        destination = self.dir / "out"

        def interrupt(*args, **kwargs):
            raise KeyboardInterrupt

        with patch.object(publisher, "repository_root", return_value=str(self.dir)), \
                patch.object(publisher.subprocess, "run", side_effect=interrupt), \
                patch.object(publisher.os.path, "expanduser", return_value="/Users/test-runner"), \
                patch.dict(os.environ, {"CONTEXTTEST_CLI": "test-renderer"}):
            status = publisher.run(["publish_report.py", str(source), str(destination)])
        self.assertEqual(status, 130)
        self.assertFalse(destination.exists())
        self.assertFalse(list(self.dir.glob(".report-draft-*")))


class TestInterruptedExport(unittest.TestCase):
    """An export stopped part-way leaves nothing behind, not even new parent directories."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.dir = Path(temporary.name)
        self.source = self.dir / "input.json"
        self.source.write_text(json.dumps(report()))
        self.parent = self.dir / "results/new-experiment/2026-12-01"
        self.destination = self.parent / "run-1"

    def start(self, renderer):
        return subprocess.Popen(
            [sys.executable, str(TOOL), str(self.source), str(self.destination)],
            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            env={**os.environ, "CONTEXTTEST_CLI": renderer},
        )

    def assert_nothing_left(self):
        self.assertFalse(self.destination.exists())
        self.assertFalse((self.dir / "results").exists(), "created parent directories must be removed")

    @unittest.skipUnless(hasattr(signal, "SIGHUP"), "POSIX signals")
    def test_sigterm_and_sighup_remove_the_staging_directory(self):
        slow = f"{sys.executable} -c 'import time; time.sleep(30)'"
        for signum in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(signal=signum):
                process = self.start(slow)
                deadline = time.time() + 20
                while time.time() < deadline and not list(self.parent.glob(".report-draft-*")):
                    time.sleep(0.05)
                self.assertTrue(list(self.parent.glob(".report-draft-*")), "the export never started staging")
                process.send_signal(signum)
                _, stderr = process.communicate(timeout=20)
                self.assertEqual(process.returncode, 128 + signum, stderr)
                self.assertIn("nothing was published", stderr)
                self.assert_nothing_left()

    def test_failed_render_removes_parents_it_created(self):
        process = self.start("false")
        process.communicate(timeout=20)
        self.assertEqual(process.returncode, 1)
        self.assert_nothing_left()

    def test_staging_directories_are_ignored_by_git(self):
        ignored = subprocess.run(
            ["git", "check-ignore", "-q", "results/x/2026-12-01/.report-draft-abc123/report.json"],
            cwd=ROOT, check=False,
        )
        self.assertEqual(ignored.returncode, 0)


class TestMessages(unittest.TestCase):
    """Each external failure says what went wrong and what to do, in one line."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.dir = Path(temporary.name)
        self.source = self.dir / "input.json"
        self.source.write_text(json.dumps(report()))

    def run_tool(self, renderer="false", cwd=ROOT, destination=None, env=None):
        environment = {**os.environ, "CONTEXTTEST_CLI": renderer, **(env or {})}
        return subprocess.run(
            [sys.executable, str(TOOL), str(self.source), str(destination or self.dir / "out")],
            cwd=cwd, capture_output=True, text=True, env=environment, check=False,
        )

    def assert_message(self, result, expected, status=1):
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(len(result.stderr.strip().splitlines()), 1, result.stderr)
        self.assertIn(expected, result.stderr)

    def test_outside_a_git_checkout(self):
        outside = self.dir / "not-a-checkout"
        outside.mkdir()
        self.assert_message(self.run_tool(cwd=outside, env={"GIT_CEILING_DIRECTORIES": str(self.dir)}),
                            "run this from inside the contexttest-findings checkout")

    def test_git_missing(self):
        self.assert_message(self.run_tool(env={"PATH": str(self.dir / "empty")}), "git was not found on PATH")

    def test_renderer_problems(self):
        cases = {
            'node "unterminated': "CONTEXTTEST_CLI is not a valid command line (No closing quotation)",
            "   ": "CONTEXTTEST_CLI must name a renderer",
            "no-such-renderer-xyz": "renderer not found: no-such-renderer-xyz (check CONTEXTTEST_CLI)",
            "false": "renderer failed with exit status 1",
            "true": "renderer exited 0 but wrote no report.html; nothing was published",
        }
        for renderer, expected in cases.items():
            with self.subTest(renderer=renderer):
                self.assert_message(self.run_tool(renderer=renderer), expected)
                self.assertFalse((self.dir / "out").exists())

    def test_destination_under_a_file(self):
        (self.dir / "afile").write_text("x")
        self.assert_message(self.run_tool(destination=self.dir / "afile/child/run-1"),
                            "afile is not a directory")

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root can write anywhere")
    def test_destination_parent_not_writable(self):
        locked = self.dir / "locked"
        locked.mkdir()
        locked.chmod(0o500)
        self.addCleanup(locked.chmod, 0o700)
        self.assert_message(self.run_tool(destination=locked / "run-1"), "(permission denied)")

    def test_help_names_the_environment_network_use_and_exit_status(self):
        result = subprocess.run([sys.executable, str(TOOL), "--help"], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0)
        for text in ("CONTEXTTEST_CLI", "npx downloads", "Git top level of the current directory",
                     "exit status:", "130  interrupted"):
            self.assertIn(text, result.stdout)

    def test_default_renderer_is_the_pinned_release_that_rendered_the_published_reports(self):
        # An unpinned default ran whatever the harness's default branch held that day.
        self.assertEqual(publisher.DEFAULT_CLI, "npx --yes github:erickdronski/contexttest#v0.3.2")
        versions = {json.loads(p.read_text(encoding="utf-8"))["version"]
                    for p in ROOT.glob("results/currency-format-codex/2026-11-24/report.json")}
        self.assertEqual(versions, {"0.3.2"})

    def test_success_names_only_the_published_files(self):
        # CONTEXTTEST_CLI is split like a shell line, so a path with spaces is quoted.
        renderer = f"{shlex.quote(sys.executable)} {shlex.quote(str(ROOT / 'tests/stub-agent/copy_renderer.py'))}"
        result = self.run_tool(renderer=renderer)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip().splitlines(), [
            f"publish_report: wrote {self.dir / 'out'}/report.json and report.html"
        ])


class TestMachinePathCheck(unittest.TestCase):
    HOME = "/Users/runner-of-this-tool"

    def test_home_paths_in_every_common_form_are_found(self):
        refused = [
            "cwd was /Users/alice (not scrubbed)",
            "cd /home/bob && ls",
            'HOME="/Users/carol"',
            "/Users/dave/project/x",
            "/home/erin/",
            r"C:\Users\frank\repo",
            r"C:\\Users\\frank\\repo",
            "C:/Users/grace",
            "/root/work/repo/x.py",
            "cd /root",
            "/mnt/c/Users/heidi/x",
            "~ivan/project",
            "/Users/Shared/x",
            "/var/home/judy/x",
            r"\\wsl$\Ubuntu\home\ken\x",
            "/data/home/laura/x",
            "/users/mallory/x",
            "~/Projects/x/.contexttest/worktrees/run/trial/file",
            "file:///Users/nina/report.html",
            "/Users/runner-of-this-tool",
        ]
        for text in refused:
            with self.subTest(text=text):
                self.assertIsNotNone(publisher.find_machine_path(text, self.HOME))

    def test_placeholders_and_ordinary_paths_are_accepted(self):
        accepted = [
            "<worktree>/experiments/x.py and ~/notes and <repo>/tools",
            "~/.claude/projects/<repo-key>/memory/",
            "see /rooted/path and /homes/x and https://example.com/a",
            "https://api.github.com/users/octocat and https://example.com/home/index",
            "/usr/bin/python3 and /private/tmp/build and /opt/homebrew",
        ]
        for text in accepted:
            with self.subTest(text=text):
                self.assertIsNone(publisher.find_machine_path(text, self.HOME))

    def test_refusal_names_the_path_with_the_user_name_masked(self):
        with self.assertRaises(ValueError) as caught:
            publisher.assert_no_machine_paths("cwd was /Users/alice/work", "report.json")
        message = str(caught.exception)
        self.assertIn("'/Users/a***'", message)
        self.assertNotIn("alice", message)


class TestScrubber(unittest.TestCase):
    ROOT = "/Users/sam/Projects/findings"
    HOME = "/Users/sam"
    TRIAL = ROOT + "/.contexttest/worktrees/20261130T010830508Z-currency-format-codex-554e/format-price-no-currency-rule-1"

    def scrub(self, text):
        return publisher.scrubber(self.ROOT, self.HOME)(text)

    def test_newline_after_a_worktree_path_survives_inside_embedded_json(self):
        # The October Codex transcripts lost "\\nexperiments" here.
        line = json.dumps({"aggregated_output": self.TRIAL + "\nexperiments/currency-format/fixture/money.py\n"})
        out = json.loads(self.scrub(line))["aggregated_output"]
        self.assertEqual(out.splitlines(), ["<worktree>", "experiments/currency-format/fixture/money.py"])

    def test_escaped_quote_after_a_worktree_path_survives_inside_embedded_json(self):
        # Six October Claude Code transcripts stopped parsing here.
        line = json.dumps({"command": f'cd "{self.TRIAL}" && python3 -m unittest'})
        self.assertEqual(json.loads(self.scrub(line))["command"], 'cd "<worktree>" && python3 -m unittest')

    def test_punctuation_after_a_path_is_kept(self):
        trial = self.TRIAL
        text = f"not a git repository: {trial}: stopping. Looked in ({trial}), then {trial}; done. In {trial}."
        self.assertEqual(
            self.scrub(text),
            "not a git repository: <worktree>: stopping. Looked in (<worktree>), then <worktree>; done. In <worktree>.",
        )
        self.assertEqual(self.scrub(f"cd {self.ROOT}."), "cd <repo>.")

    def test_a_longer_path_that_starts_like_the_repository_is_not_rewritten(self):
        text = "%s-backup/x.py and %s.old/notes.txt and %s/experiments/x.py" % ((self.ROOT,) * 3)
        self.assertEqual(
            self.scrub(text),
            "~/Projects/findings-backup/x.py and ~/Projects/findings.old/notes.txt and <repo>/experiments/x.py",
        )

    def test_home_matches_only_the_whole_user_directory(self):
        self.assertEqual(
            self.scrub("/Users/sam and /Users/samantha/notes and /Users/sam/Desktop"),
            "~ and /Users/samantha/notes and ~/Desktop",
        )

    def test_repository_key_matches_only_as_a_whole_word(self):
        self.assertEqual(
            self.scrub("~/.claude/projects/-Users-sam-Projects-findings/memory and pre-Users-sam-Projects-findingsX"),
            "~/.claude/projects/<repo-key>/memory and pre-Users-sam-Projects-findingsX",
        )

    def test_text_without_machine_paths_is_returned_unchanged(self):
        samples = [
            "",
            "plain text with /usr/bin/env, C:/Program Files and https://example.com/Users/x",
            json.dumps({"stdout": "line one\nline two \"quoted\" \\ backslash", "n": 1}),
            "\u202e right-to-left override, NUL \x00 and \x1b[31m colour",
            "".join(chr(c) for c in range(32, 127)) * 3,
        ]
        for text in samples:
            with self.subTest(text=text[:30]):
                self.assertEqual(self.scrub(text), text)

    def test_repository_paths_too_short_to_replace_safely_are_refused(self):
        # "/app" would otherwise turn "web-app" and "/application" into placeholders.
        for root in ("/", "/app", "/w"):
            with self.subTest(root=root), self.assertRaisesRegex(ValueError, "too short to replace safely"):
                publisher.scrubber(root, self.HOME)

    def test_a_home_too_short_to_identify_anyone_is_left_alone(self):
        for home in ("/", ""):
            with self.subTest(home=home):
                scrub = publisher.scrubber(self.ROOT, home)
                self.assertEqual(scrub(f"see /usr/bin and {self.ROOT}/x"), "see /usr/bin and <repo>/x")


if __name__ == "__main__":
    unittest.main()
