"""Deletion-safety regressions for tools/sanitize_worktree.py; no agent or network calls."""

import fnmatch
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SANITIZE = [sys.executable, str(ROOT / "tools/sanitize_worktree.py")]
# Test repositories must not inherit the runner's Git configuration (signing,
# hooks, templates), which would make the suite fail for some contributors.
GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


class Repository:
    """A primary checkout with an experiment, and helpers to make worktrees of it."""

    def __init__(self, base, extra=None):
        self.base = Path(base).resolve()
        self.root = self.base / "source"
        for name, content in (extra or {}).items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(content)
        fixture = self.root / "experiments/sample/fixture"
        fixture.mkdir(parents=True, exist_ok=True)
        (fixture / "task.py").write_text("# fixture\n")
        (self.root / "README.md").write_text("answer\n")
        (self.root / "results/sample").mkdir(parents=True)
        (self.root / "results/sample/report.json").write_text("{}\n")
        (self.root / "experiments/sample/CLAUDE.candidate.md").write_text("answer\n")
        (self.root / "experiments/sample/contexttest.json").write_text("{}\n")
        (self.root / "CLAUDE.md").write_text("treatment\n")
        (self.root / ".gitignore").write_text(".contexttest/\n")
        self.git("init", "-q")
        self.git("add", ".")
        self.git(
            "-c", "user.name=Test", "-c", "user.email=test@localhost",
            "-c", "commit.gpgsign=false", "commit", "-q", "-m", "test fixture",
        )

    def git(self, *args, cwd=None):
        return subprocess.run(
            ["git", *args], cwd=cwd or self.root, env=GIT_ENV, check=True,
            capture_output=True, text=True,
        )

    def worktree(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.git("worktree", "add", "--detach", str(path), "HEAD")
        return path

    def harness_worktree(self, trial="format-price-control-1"):
        return self.worktree(self.root / ".contexttest/worktrees/20261201T000000000Z-sample-abcd" / trial)


def sanitize(cwd, *flags):
    return subprocess.run([*SANITIZE, *flags], cwd=cwd, env=GIT_ENV, capture_output=True, text=True, check=False)


class TestSanitizeWorktree(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Repository(temporary.name)

    def assert_untouched(self, worktree):
        self.assertTrue((worktree / "README.md").is_file())
        self.assertTrue((worktree / "results/sample/report.json").is_file())
        self.assertTrue((worktree / "experiments/sample/contexttest.json").is_file())

    def test_harness_worktree_loses_the_answer_key_and_keeps_fixture_and_treatment(self):
        worktree = self.repo.harness_worktree()
        (worktree / "CLAUDE.md").write_text("treatment placed by the harness\n")
        result = sanitize(worktree)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("removed 4 answer-key path(s)", result.stdout)
        for gone in ("README.md", "results", "experiments/sample/CLAUDE.candidate.md",
                     "experiments/sample/contexttest.json"):
            self.assertFalse((worktree / gone).exists(), gone)
        self.assertTrue((worktree / "experiments/sample/fixture/task.py").is_file())
        self.assertEqual((worktree / "CLAUDE.md").read_text(), "treatment placed by the harness\n")
        self.assertTrue((self.repo.root / "README.md").is_file())
        # This documents the real limit: the Git object remains accessible.
        recovered = self.repo.git("show", "HEAD:README.md", cwd=worktree)
        self.assertEqual(recovered.stdout, "answer\n")

    def test_help_prints_usage_and_deletes_nothing(self):
        worktree = self.repo.harness_worktree()
        for flag in ("--help", "-h"):
            with self.subTest(flag=flag):
                result = sanitize(worktree, flag)
                self.assertEqual(result.returncode, 0)
                self.assertIn("usage: sanitize_worktree.py", result.stdout)
                self.assert_untouched(worktree)

    def test_unknown_argument_is_a_usage_error_and_deletes_nothing(self):
        worktree = self.repo.harness_worktree()
        result = sanitize(worktree, "--dry-run", "--no-such-flag")
        self.assertEqual(result.returncode, 2)
        self.assertIn("unrecognized arguments: --no-such-flag", result.stderr)
        self.assert_untouched(worktree)

    def test_dry_run_lists_and_deletes_nothing(self):
        worktree = self.repo.harness_worktree()
        result = sanitize(worktree, "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("would remove README.md", result.stdout)
        self.assertIn("would remove 4 answer-key path(s); nothing removed", result.stdout)
        self.assert_untouched(worktree)

    def test_verbose_names_each_removed_path(self):
        worktree = self.repo.harness_worktree()
        result = sanitize(worktree, "--verbose")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("removed results", result.stdout)

    def test_refuses_primary_checkout(self):
        result = sanitize(self.repo.root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("refusing to delete", result.stderr)
        self.assert_untouched(self.repo.root)

    def test_refuses_a_linked_worktree_contexttest_did_not_create(self):
        worktree = self.repo.worktree(self.repo.base / "my-feature-branch")
        result = sanitize(worktree)
        self.assertEqual(result.returncode, 1)
        self.assertIn("not a worktree that ContextTest created", result.stderr)
        self.assertIn("--allow-any-worktree", result.stderr)
        self.assert_untouched(worktree)
        accepted = sanitize(worktree, "--allow-any-worktree")
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertFalse((worktree / "README.md").exists())

    def test_refuses_to_delete_uncommitted_or_untracked_work(self):
        worktree = self.repo.harness_worktree()
        (worktree / "README.md").write_text("an edit that is not committed\n")
        (worktree / "results/new-experiment").mkdir()
        (worktree / "results/new-experiment/report.json").write_text("{}\n")
        result = sanitize(worktree)
        self.assertEqual(result.returncode, 1)
        self.assertIn("uncommitted or untracked work", result.stderr)
        self.assertIn("README.md", result.stderr)
        self.assertIn("results/new-experiment/report.json", result.stderr)
        self.assertEqual((worktree / "README.md").read_text(), "an edit that is not committed\n")
        self.assertTrue((worktree / "results/new-experiment/report.json").is_file())
        forced = sanitize(worktree, "--force")
        self.assertEqual(forced.returncode, 0, forced.stderr)
        self.assertFalse((worktree / "results").exists())

    def test_symlinked_parent_is_refused_before_any_deletion(self):
        worktree = self.repo.harness_worktree()
        outside = self.repo.base / "outside"
        outside.mkdir()
        external_answer = outside / "contexttest.json"
        external_answer.write_text("external evidence")
        linked_experiment = worktree / "experiments/external"
        linked_experiment.symlink_to(outside, target_is_directory=True)
        escaped = sanitize(worktree)
        self.assertEqual(escaped.returncode, 1)
        self.assertIn("escapes the worktree", escaped.stderr)
        self.assertEqual(external_answer.read_text(), "external evidence")
        self.assertTrue(
            (worktree / "README.md").is_file(), "preflight must finish before deleting any file"
        )
        linked_experiment.unlink()
        # A leaf symlink can be unlinked without touching its target.
        leaf = worktree / "experiments/sample/HYPOTHESIS.md"
        leaf.symlink_to(external_answer)
        accepted = sanitize(worktree, "--force")
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertFalse(leaf.exists() or leaf.is_symlink())
        self.assertEqual(external_answer.read_text(), "external evidence")


def answer_key_phrases():
    """Sentences of every candidate rule, and every value a hidden check expects."""
    phrases = set()
    for candidate in ROOT.glob("experiments/*/*.candidate.md"):
        phrases.update(re.findall(r"[A-Za-z][A-Za-z ,]{24,}", candidate.read_text(encoding="utf-8")))
    for config in ROOT.glob("experiments/*/contexttest.json"):
        for wanted in re.findall(r"want = \[([^\]]*)\]", config.read_text(encoding="utf-8")):
            phrases.update(re.findall(r"'([^']+)'", wanted))
    return {phrase.strip() for phrase in phrases if phrase.strip()}


def answer_key_quotes(content):
    text = " ".join(content.decode("utf-8", "replace").split())
    return sorted(phrase for phrase in answer_key_phrases() if phrase in text)


class TestAnswerKeyCoverage(unittest.TestCase):
    def test_the_answer_key_phrases_are_found_where_they_belong(self):
        phrases = answer_key_phrases()
        self.assertGreaterEqual(len(phrases), 6)
        candidate = next(ROOT.glob("experiments/*/CLAUDE.candidate.md")).read_bytes()
        self.assertTrue(answer_key_quotes(candidate))
        self.assertEqual(answer_key_quotes(b"def f():\n    return 1\n"), [])

    def test_nested_hidden_and_differently_cased_answer_keys_and_all_documents_go(self):
        answers = {
            "experiments/group/nested/contexttest.json": "{}",
            "experiments/.hidden/contexttest.json": "{}",
            "experiments/sample/CLAUDE.candidate.MD": "answer",
            "experiments/sample/README.md": "the expected output",
            "experiments/README.md": "index",
            "RESULTS.md": "results",
            "README.rst": "readme",
            "CORRECTIONS.md": "corrections",
            "CONTRIBUTING.md": "how to",
            "docs/methods.md": "the expected output",
            "assets/figure.svg": "<svg/>",
            "CITATION.cff": "cff",
        }
        kept = {
            "experiments/sample/fixture/README.md": "part of the task",
            "experiments/sample/fixture/contexttest.json": "part of the task",
        }
        with tempfile.TemporaryDirectory() as temporary:
            repo = Repository(temporary, {**answers, **kept})
            worktree = repo.harness_worktree()
            result = sanitize(worktree)
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in answers:
                self.assertFalse((worktree / name).exists(), name)
            for name in kept:
                self.assertTrue((worktree / name).is_file(), name)

    def test_a_sanitized_worktree_of_this_repository_holds_only_fixtures_tools_and_tests(self):
        # An allow-list: any new document that survives sanitizing fails here,
        # because an agent in either arm could read it.
        allowed = ("experiments/*/fixture/*", "tools/*", "tests/*", "LICENSE", ".gitignore",
                   ".gitattributes", ".git", "CLAUDE.md")
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary).resolve()
            source = base / "source"
            shutil.copytree(ROOT, source, ignore=shutil.ignore_patterns(
                ".git", ".contexttest", "__pycache__", "node_modules", ".report-draft-*"))
            repo = Repository.__new__(Repository)
            repo.base, repo.root = base, source
            repo.git("init", "-q")
            repo.git("add", "-A")
            repo.git("-c", "user.name=Test", "-c", "user.email=test@localhost",
                     "-c", "commit.gpgsign=false", "commit", "-q", "-m", "snapshot")
            worktree = repo.harness_worktree()
            (worktree / "CLAUDE.md").write_text("treatment placed by the harness\n")
            result = sanitize(worktree)
            self.assertEqual(result.returncode, 0, result.stderr)
            visible = sorted(
                path.relative_to(worktree).as_posix()
                for path in worktree.rglob("*") if path.is_file() or path.name == ".git"
            )
            leaks = [path for path in visible if not any(fnmatch.fnmatch(path, pattern) for pattern in allowed)]
            self.assertEqual(leaks, [], "visible to the agent after sanitizing")
            self.assertTrue(any(path.startswith("experiments/currency-format/fixture/") for path in visible))
            # What survives must not quote the answer key either: no sentence of a
            # candidate rule and no value a hidden check expects. Fixtures are the
            # task itself (one deliberately shows the format) and are exempt.
            quoted = [path for path in visible
                      if (worktree / path).is_file() and not fnmatch.fnmatch(path, "experiments/*/fixture/*")
                      and path != "CLAUDE.md" and answer_key_quotes((worktree / path).read_bytes())]
            self.assertEqual(quoted, [], "quotes a candidate rule or a hidden check's expected output")


if __name__ == "__main__":
    unittest.main()
