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
SKIP_PARTS = {".git", ".contexttest", "node_modules", "fixture"}
FENCE = re.compile(r"^(```|~~~).*?^\1[^\n]*$", re.MULTILINE | re.DOTALL)
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)|!\[[^\]]*\]\(([^)\s]+)\)|(?:href|src|srcset)=\"([^\"]+)\"")


def documents():
    return sorted(p for p in ROOT.rglob("*.md") if not SKIP_PARTS & set(p.relative_to(ROOT).parts))


def slug(heading):
    """GitHub's anchor for a heading: lower case, punctuation dropped, spaces to hyphens."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading.strip())
    text = re.sub(r"`|\*\*|\*|<[^>]+>", "", text).lower()
    return re.sub(r"[^\w\- ]", "", text, flags=re.UNICODE).replace(" ", "-")


def anchors(path):
    text = FENCE.sub("", path.read_text(encoding="utf-8"))
    found, seen = set(), {}
    for heading in re.findall(r"^#{1,6} (.+?)\s*#*$", text, re.MULTILINE):
        base = slug(heading)
        count = seen.get(base, 0)
        found.add(base if count == 0 else f"{base}-{count}")
        seen[base] = count + 1
    found.update(re.findall(r"<a (?:id|name)=\"([^\"]+)\"", text))
    return found


def links(path):
    text = COMMENT.sub("", FENCE.sub("", path.read_text(encoding="utf-8")))
    for match in LINK.finditer(text):
        target = next(group for group in match.groups() if group)
        if not re.match(r"[a-z][a-z0-9+.-]*:", target) and not target.startswith("#^"):
            yield target


def required_checks_from_workflow():
    """The status check names the CI workflow produces, read from its text."""
    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    names = []
    for job in re.split(r"\n  (?=[a-z][\w-]*:\n)", workflow.split("\njobs:\n", 1)[1]):
        name = re.search(r"^    name: (.+)$", job, re.MULTILINE).group(1).strip()
        if "${{ matrix." not in name:
            names.append(name)
            continue
        oses = re.findall(r"[\w.-]+", re.search(r"^\s+os: \[(.*)\]$", job, re.MULTILINE).group(1))
        pythons = re.findall(r"[\d.]+", re.search(r"^\s+python: \[(.*)\]$", job, re.MULTILINE).group(1))
        excluded = set(re.findall(r"- os: ([\w.-]+)\n\s+python: \"([\d.]+)\"", job))
        for os_name in oses:
            for python in pythons:
                if (os_name, python) not in excluded:
                    names.append(name.replace("${{ matrix.os }}", os_name).replace("${{ matrix.python }}", python))
    return names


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
    def test_every_relative_link_and_anchor_resolves(self):
        broken = []
        for path in documents():
            for target in links(path):
                location, _, anchor = target.partition("#")
                resolved = (path.parent / location).resolve() if location else path
                where = f"{path.relative_to(ROOT)} -> {target}"
                if not resolved.exists():
                    broken.append(f"{where}: no such file")
                elif anchor and resolved.suffix == ".md" and anchor not in anchors(resolved):
                    broken.append(f"{where}: no heading with that anchor")
        self.assertEqual(broken, [])

    def test_the_anchor_rule_matches_github(self):
        self.assertEqual(slug("What these results do not show"), "what-these-results-do-not-show")
        self.assertEqual(slug("`publish_report.py`"), "publish_reportpy")
        self.assertEqual(slug("Running an experiment: two pull requests"), "running-an-experiment-two-pull-requests")

    def test_the_documented_required_checks_are_the_ci_jobs(self):
        releasing = (ROOT / "RELEASING.md").read_text(encoding="utf-8")
        listed = re.findall(r"^- `(.+)`$", releasing.split("<!-- required-checks:start -->")[1]
                            .split("<!-- required-checks:end -->")[0], re.MULTILINE)
        self.assertEqual(listed, required_checks_from_workflow())

    def test_the_citation_names_the_latest_results(self):
        citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        dates = sorted(p.name[:10] for p in (ROOT / "results").glob("*/*") if p.is_dir() and "-retracted" not in p.name)
        released = re.search(r'^date-released: "(\d{4}-\d\d-\d\d)"$', citation, re.MULTILINE).group(1)
        version = re.search(r'^version: "(.+)"$', citation, re.MULTILINE).group(1)
        self.assertEqual(released, dates[-1])
        self.assertTrue(version.startswith(f"results-{released}"))

    def test_each_issue_form_has_the_fields_github_needs(self):
        forms = sorted((ROOT / ".github/ISSUE_TEMPLATE").glob("*.yml"))
        self.assertIn("config.yml", [form.name for form in forms])
        for form in forms:
            if form.name == "config.yml":
                continue
            with self.subTest(form=form.name):
                text = form.read_text(encoding="utf-8")
                for key in ("name:", "description:", "labels:", "body:"):
                    self.assertRegex(text, rf"(?m)^{key}")
                self.assertNotIn("\t", text)
                self.assertIn(f"template={form.name}", (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
                              + (ROOT / "SUPPORT.md").read_text(encoding="utf-8"))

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
