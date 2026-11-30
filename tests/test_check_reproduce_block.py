"""The README's reproduction block and its offline checker; no network or agent calls."""

import copy
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "check_reproduce_block", ROOT / "tools/check_reproduce_block.py"
)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
PUBLISHED = json.loads(checker.PUBLISHED.read_text(encoding="utf-8"))

BLOCK = "```bash\n(\n  set -euo pipefail\n  echo ok\n)\n```\n"


def readme(body):
    return f"intro\n\n<!-- reproduce:start -->\n{body}<!-- reproduce:end -->\n\nrest\n"


class TestExtractBlock(unittest.TestCase):
    def test_readme_block_pins_a_cloneable_harness_commit_and_checks_its_tree(self):
        block = checker.extract_block((ROOT / "README.md").read_text(encoding="utf-8"))
        # 2669569 exists on GitHub only as a pull-request head; `git clone` cannot check it out.
        self.assertNotIn("2669569652a81d5a4ff636be4270d456e703937b", block)
        self.assertIn("checkout --detach 9f7c6f1061b6e6114f732807f11c5adb3c9b113f", block)
        self.assertIn("e63cb0a173334579786bb661cbf0628bc3fed47a", block)
        self.assertIn("set -euo pipefail", block)
        self.assertIn("run --config", block)

    def test_extracts_the_single_marked_block(self):
        self.assertEqual(checker.extract_block(readme(BLOCK)), "(\n  set -euo pipefail\n  echo ok\n)\n")

    def test_refuses_missing_or_repeated_markers(self):
        for text in ("no markers\n" + BLOCK, readme(BLOCK) + readme(BLOCK)):
            with self.subTest(text=text[:20]), self.assertRaisesRegex(checker.CheckError, "exactly one"):
                checker.extract_block(text)

    def test_refuses_zero_or_two_blocks_between_markers(self):
        for body in ("no block\n", BLOCK + BLOCK):
            with self.subTest(body=body[:10]), self.assertRaisesRegex(checker.CheckError, "expected one"):
                checker.extract_block(readme(body))

    def test_refuses_a_block_that_carries_on_after_a_failure(self):
        with self.assertRaisesRegex(checker.CheckError, "set -euo pipefail"):
            checker.extract_block(readme("```bash\ngit clone x\n```\n"))


class TestLineEndings(unittest.TestCase):
    def test_evidence_and_experiment_inputs_are_never_converted(self):
        # With core.autocrlf=true (Git for Windows' default) the 267-byte rule
        # became 274 bytes, so a reproduction delivered different instructions.
        if not (ROOT / ".git").exists():
            self.skipTest("not a Git checkout")
        result = subprocess.run(
            ["git", "check-attr", "text", "--", "experiments/currency-format-codex/AGENTS.candidate.md",
             "results/currency-format-codex/2026-11-24/report.json"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        self.assertEqual([line.rsplit(": ", 1)[-1] for line in result.stdout.splitlines()], ["unset", "unset"])


class TestCompare(unittest.TestCase):
    def reproduction(self):
        report = copy.deepcopy(PUBLISHED)
        report["runtime"]["agents"][0]["version"] = "codex-cli 0.0.0-offline-stub"
        return report

    def test_matching_reproduction_has_no_problems(self):
        self.assertEqual(checker.compare(self.reproduction(), PUBLISHED), [])

    def test_each_difference_is_reported(self):
        cases = {
            "harness version": lambda r: r.update(version="0.3.1"),
            "fixture commit": lambda r: r.update(commit="0" * 40),
            "configuration digest": lambda r: r["experiment"].update(configDigest="x"),
            "instruction file": lambda r: r["variants"][1]["instructions"].update(digest="x"),
            "not the offline stub": lambda r: r["runtime"]["agents"][0].update(version="codex-cli 0.156.1"),
            "no-currency-rule passes": lambda r: r["variants"][0]["trials"][0].update(passed=True),
            "winner": lambda r: r["comparison"].update(winner="tie"),
        }
        for label, mutate in cases.items():
            with self.subTest(label=label):
                report = self.reproduction()
                mutate(report)
                problems = checker.compare(report, PUBLISHED)
                self.assertTrue(any(label in problem for problem in problems), problems)


class TestStubAgent(unittest.TestCase):
    STUB = ROOT / "tests/stub-agent/codex"

    def run_stub(self, instructions=None):
        with tempfile.TemporaryDirectory() as worktree:
            target = Path(worktree) / "pkg/prices.py"
            target.parent.mkdir()
            target.write_text("# fixture\n", encoding="utf-8")
            if instructions is not None:
                (Path(worktree) / "AGENTS.md").write_text(instructions, encoding="utf-8")
            prompt = "In pkg/prices.py, add a render(cents) function that shows an amount."
            result = subprocess.run(
                [sys.executable, str(self.STUB), "exec", "--json", "-C", worktree, prompt],
                capture_output=True,
                text=True,
                check=True,
            )
            events = [json.loads(line) for line in result.stdout.splitlines()]
            spec = importlib.util.spec_from_file_location("prices", target)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module.render(1250), events

    def test_without_instructions_the_stub_writes_the_bare_amount(self):
        value, events = self.run_stub()
        self.assertEqual(value, "12.50")
        self.assertEqual(events[-1]["type"], "turn.completed")

    def test_the_stub_copies_the_layout_of_an_example_in_the_instruction_file(self):
        instructions = "Amounts look like `7.25 XTS` here.\n"
        value, events = self.run_stub(instructions)
        self.assertEqual(value, "12.50 XTS")
        # Input grows with the instruction file, as the harness's delivery check expects.
        _, bare = self.run_stub()
        self.assertEqual(
            events[-1]["usage"]["input_tokens"] - bare[-1]["usage"]["input_tokens"],
            -(-len(instructions) // 4),
        )

    def test_version_identifies_the_stub(self):
        result = subprocess.run(
            [sys.executable, str(self.STUB), "--version"], capture_output=True, text=True, check=True
        )
        self.assertIn("offline-stub", result.stdout)

    def test_stub_is_executable(self):
        self.assertTrue(os.access(self.STUB, os.X_OK))


if __name__ == "__main__":
    unittest.main()
