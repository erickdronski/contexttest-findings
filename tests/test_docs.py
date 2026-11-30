"""The repository's documents: notices are where readers land, and the references match the code."""

import ast
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ("summarize_results", "verify_results", "publish_report", "sanitize_worktree", "check_reproduce_block")


def section(text, heading):
    """The text under a '## heading' up to the next '## ' heading."""
    start = text.index(f"\n## {heading}\n")
    end = text.find("\n## ", start + 1)
    return text[start: end if end != -1 else len(text)]


def tool_help(name):
    result = subprocess.run([sys.executable, str(ROOT / "tools" / f"{name}.py"), "--help"], capture_output=True,
                            text=True, env={**os.environ, "COLUMNS": "200", "PYTHONDONTWRITEBYTECODE": "1"},
                            check=True)
    return result.stdout


class TestDocuments(unittest.TestCase):
    def test_every_retracted_folder_says_so_where_github_shows_it(self):
        folders = sorted(p for p in (ROOT / "results").glob("*/*") if p.is_dir() and p.name.endswith("-retracted"))
        self.assertTrue(folders)
        for folder in folders:
            with self.subTest(folder=folder.relative_to(ROOT).as_posix()):
                notice = (folder / "README.md").read_text(encoding="utf-8")
                self.assertTrue(notice.startswith("> [!CAUTION]\n> **Retracted.**"))
                self.assertIn("[RETRACTED.md](RETRACTED.md)", notice)
                self.assertTrue((folder / "RETRACTED.md").is_file())


class TestToolsReference(unittest.TestCase):
    reference = (ROOT / "docs/reference/cli.md").read_text(encoding="utf-8")

    def test_every_option_of_every_tool_is_documented_and_nothing_else(self):
        for name in TOOLS:
            with self.subTest(tool=name):
                text = section(self.reference, f"{name}.py")
                help_options = set(re.findall(r"(?<![\w-])--[a-z][a-z-]+", tool_help(name))) - {"--help"}
                documented = set(re.findall(r"(?<![\w-])--[a-z][a-z-]+", text)) - {"--help"}
                self.assertEqual(sorted(help_options - documented), [], "options missing from docs/reference/cli.md")
                self.assertEqual(sorted(documented - help_options), [], "documented options the tool does not have")

    def test_every_exit_status_is_documented(self):
        for name in TOOLS:
            with self.subTest(tool=name):
                source = (ROOT / "tools" / f"{name}.py").read_text(encoding="utf-8")
                docstring = ast.get_docstring(ast.parse(source)) or ""
                stated = " ".join(part.split("xit status", 1)[1] for part in (tool_help(name), docstring)
                                  if "xit status" in part)
                codes = set(re.findall(r"(?<![\w.-])(\d{1,3})(?![\w.%-])", stated))
                self.assertTrue({"0", "1", "2"} <= codes, stated)
                documented = section(self.reference, f"{name}.py").split("Exit status:", 1)[1]
                for code in sorted(codes):
                    self.assertRegex(documented, rf"(?<![\w.]){code}(?![\w.])", f"exit status {code}")


if __name__ == "__main__":
    unittest.main()
