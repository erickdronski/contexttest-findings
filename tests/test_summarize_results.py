"""tools/summarize_results.py: its numbers, its verdicts, and the files it keeps in step with the reports."""

import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools/summarize_results.py"
spec = importlib.util.spec_from_file_location("summarize_results", TOOL)
summarize = importlib.util.module_from_spec(spec)
spec.loader.exec_module(summarize)
IGNORED = shutil.ignore_patterns(".git", ".contexttest", "__pycache__", "node_modules", ".report-draft-*")
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}


def run(*args, root=None):
    command = [sys.executable, str(TOOL), *args] + (["--root", str(root)] if root else [])
    return subprocess.run(command, capture_output=True, text=True, env=ENV, check=False)


def words(text):
    return " ".join(text.replace("**", "").split())


def summary(successes, attempts, diff_lines):
    return {"successes": successes, "attempts": attempts, "medianDiffLines": diff_lines}


def fake_report(without, treated):
    report = SimpleNamespace(without=without, treated=treated)
    report.delta_points = summarize.half_up(
        (Fraction(treated["successes"], treated["attempts"]) - Fraction(without["successes"], without["attempts"])) * 100)
    return report


class TestNumbers(unittest.TestCase):
    def test_p_is_rounded_half_up_as_the_harness_prints_it(self):
        # Python's own rounding would print 0.062 for 0.0625 and disagree with every report.
        self.assertEqual(summarize.p3(0.0625), "0.063")
        self.assertEqual(summarize.p3(Fraction(1, 256)), "0.004")
        self.assertEqual(summarize.p3(0.015625000000000003), "0.016")
        self.assertEqual(summarize.p3(1), "1.000")

    def test_exact_sign_test(self):
        self.assertEqual(summarize.exact_p(0, 5), Fraction(1, 16))
        self.assertEqual(summarize.exact_p(0, 9), Fraction(1, 256))
        self.assertEqual(summarize.exact_p(1, 6), Fraction(2 * (1 + 7), 2 ** 7))
        self.assertEqual(summarize.exact_p(0, 0), 1)
        self.assertEqual(summarize.exact(Fraction(1, 64)), "0.015625")
        self.assertEqual(summarize.exact(Fraction(1)), "1")


class TestVerdicts(unittest.TestCase):
    def setUp(self):
        self.success_bar = {"criteria": [{"metric": "successDelta", "atLeast": 60}], "predicted": "met"}
        self.lines_bar = {"criteria": [{"metric": "medianDiffLinesReduction", "atLeast": "1/3", "barText": "a third"},
                                       {"metric": "successDelta", "atLeast": 40}], "predicted": "not met"}

    def test_met_and_missed_with_and_without_the_prediction(self):
        big = fake_report(summary(1, 10, 11), summary(10, 10, 11))
        small = fake_report(summary(5, 10, 11), summary(9, 10, 11))
        self.assertEqual(summarize.verdict(self.success_bar, big).phrase, "met, as predicted")
        self.assertEqual(summarize.verdict(self.success_bar, small).phrase, "missed, prediction failed")
        self.assertEqual(summarize.verdict({**self.success_bar, "predicted": "not met"}, big).phrase,
                         "met, prediction failed")
        self.assertIn("+90 points in success (bar: +60)", summarize.verdict(self.success_bar, big).detail)

    def test_a_third_fewer_lines_is_inclusive_and_29_percent_misses(self):
        missed = fake_report(summary(5, 5, 7), summary(5, 5, 5))
        exactly = fake_report(summary(5, 5, 9), summary(5, 5, 6))
        self.assertEqual(summarize.verdict(self.lines_bar, missed).phrase, "missed, as predicted")
        self.assertIn("29% fewer diff lines (bar: a third)", summarize.verdict(self.lines_bar, missed).detail)
        self.assertEqual(summarize.verdict(self.lines_bar, exactly).phrase, "met, prediction failed")

    def test_an_ungraded_criterion_never_counts_as_met(self):
        bar = {"criteria": [{"metric": "ungraded", "text": "something unmeasured"}], "predicted": "met"}
        result = summarize.verdict(bar, fake_report(summary(0, 5, 3), summary(5, 5, 3)))
        self.assertFalse(result.met)
        self.assertEqual(result.detail, "something unmeasured not graded")

    def test_each_bar_quotes_its_hypothesis_word_for_word(self):
        verdicts = json.loads((ROOT / "results/verdicts.json").read_text(encoding="utf-8"))["experiments"]
        names = sorted(p.name for p in (ROOT / "experiments").iterdir() if p.is_dir())
        self.assertEqual(sorted(verdicts), names)
        for name, entry in verdicts.items():
            with self.subTest(experiment=name):
                hypothesis = words((ROOT / "experiments" / name / "HYPOTHESIS.md").read_text(encoding="utf-8"))
                self.assertIn(words(entry["bar"]), hypothesis)
                for criterion in entry["criteria"]:
                    if criterion["metric"] == "successDelta":
                        self.assertIn(f"at least {criterion['atLeast']} percentage points", entry["bar"])
                    elif criterion["metric"] == "medianDiffLinesReduction":
                        self.assertIn(f"by at least {criterion['barText']}", entry["bar"])
                        self.assertEqual(criterion["atLeast"], {"a third": "1/3"}[criterion["barText"]])
                    else:
                        self.assertIn(criterion["text"], entry["bar"])


class TestGeneratedFiles(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "repo"
        shutil.copytree(ROOT, self.root, ignore=IGNORED)

    def test_the_committed_files_and_blocks_are_up_to_date(self):
        result = run("--check", root=ROOT)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_hand_edit_is_caught_and_write_restores_it(self):
        index = self.root / "results/README.md"
        index.write_text(index.read_text(encoding="utf-8").replace("| published |", "| published* |", 1), encoding="utf-8")
        figure = self.root / "assets/results-dark.svg"
        figure.write_text(figure.read_text(encoding="utf-8").replace("</svg>", "<!-- edited --></svg>"), encoding="utf-8")
        checked = run("--check", root=self.root)
        self.assertEqual(checked.returncode, 1)
        self.assertIn("results/README.md: differs", checked.stderr)
        self.assertIn("assets/results-dark.svg: differs", checked.stderr)
        written = run("--write", root=self.root)
        self.assertEqual(written.returncode, 0, written.stderr)
        self.assertEqual(run("--check", root=self.root).returncode, 0)

    def test_a_changed_report_makes_the_index_stale(self):
        path = self.root / "results/scope-discipline/2026-10-06/report.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["variants"][1]["summary"]["medianDiffLines"] = 1
        path.write_text(json.dumps(data), encoding="utf-8")
        checked = run("--check", root=self.root)
        self.assertEqual(checked.returncode, 1)
        self.assertIn("results/README.md: differs", checked.stderr)

    def test_generated_blocks_are_checked_and_refreshed_in_place(self):
        page = self.root / "docs/sample.md"
        page.parent.mkdir(exist_ok=True)
        page.write_text("# Sample\n\n<!-- begin generated: p-floor -->\nstale\n<!-- end generated: p-floor -->\n\nAfter.\n",
                        encoding="utf-8")
        checked = run("--check", root=self.root)
        self.assertEqual(checked.returncode, 1)
        self.assertIn("docs/sample.md: a generated block differs", checked.stderr)
        self.assertEqual(run("--write", root=self.root).returncode, 0)
        text = page.read_text(encoding="utf-8")
        self.assertIn("| 5 | 5–0 | 0.0625 | 0.063 |", text)
        self.assertTrue(text.startswith("# Sample\n\n<!-- begin generated: p-floor -->\n| Pairs"))
        self.assertTrue(text.endswith("<!-- end generated: p-floor -->\n\nAfter.\n"))

    def test_unknown_and_unbalanced_blocks_are_refused(self):
        page = self.root / "docs/sample.md"
        page.parent.mkdir(exist_ok=True)
        page.write_text("<!-- begin generated: no-such-block -->\nx\n<!-- end generated: no-such-block -->\n"
                        "<!-- begin generated: p-floor -->\n", encoding="utf-8")
        checked = run("--check", root=self.root)
        self.assertEqual(checked.returncode, 1)
        self.assertIn("unknown generated block 'no-such-block'", checked.stderr)
        self.assertIn("generated block 'p-floor' needs one begin and one end line", checked.stderr)
        before = page.read_text(encoding="utf-8")
        self.assertEqual(run("--write", root=self.root).returncode, 1)
        self.assertEqual(page.read_text(encoding="utf-8"), before, "a malformed file is left alone")

    def test_an_unreadable_report_is_one_line_not_a_traceback(self):
        (self.root / "results/scope-discipline/2026-10-06/report.json").write_text("{not json", encoding="utf-8")
        result = run(root=self.root)
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(len(result.stderr.strip().splitlines()), 1)
        self.assertTrue(result.stderr.startswith("summarize_results: results/scope-discipline/2026-10-06/report.json:"))

    def test_modes_are_exclusive(self):
        result = run("--wide", "--check")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not allowed with argument", result.stderr)


class TestWhatTheFilesShow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = summarize.Context(ROOT)
        cls.reports = sorted(Path(p).relative_to(ROOT).as_posix()
                             for p in glob.glob(str(ROOT / "results/**/report.json"), recursive=True))

    def test_the_brief_output_counts_every_live_run_once(self):
        live_runs = [p for p in self.reports if "-retracted/" not in p and "/pooled/" not in p]
        trials = sum(len([t for v in json.loads((ROOT / p).read_text(encoding="utf-8"))["variants"] for t in v["trials"]])
                     for p in live_runs)
        output = run().stdout
        self.assertIn(f"{trials} valid live trials in {len([p for p in self.reports if '-retracted/' not in p])} reports",
                      output)
        self.assertEqual(output.count(" retracted\n"), len([p for p in self.reports if "-retracted/" in p]))

    def test_the_results_index_links_every_report_once(self):
        text = (ROOT / "results/README.md").read_text(encoding="utf-8")
        for path in self.reports:
            relative = path[len("results/"):]
            with self.subTest(report=path):
                self.assertEqual(text.count(f"[JSON]({relative})"), 1)
                self.assertEqual(text.count(f"[HTML]({relative[:-len('report.json')]}report.html)"), 1)

    def test_the_figure_has_one_row_per_live_result_set_and_no_retracted_row(self):
        live = [s for s in self.ctx.sets if not s.retracted]
        for theme in ("light", "dark"):
            with self.subTest(theme=theme):
                svg = ElementTree.parse(ROOT / f"assets/results-{theme}.svg").getroot()
                filled = [c for c in svg.iter("{http://www.w3.org/2000/svg}circle")
                          if c.get("fill") == summarize.PALETTE[theme]["result"]]
                self.assertEqual(len(filled), len(live) + 1)  # one per row, plus the legend
                description = svg.find("{http://www.w3.org/2000/svg}desc").text
                for s in live:
                    self.assertIn(f"{s.experiment}, {s.main.agent_name()}", description)
                self.assertIn("Retracted results are not shown.", description)

    def test_the_pages_index_links_every_report_and_loads_nothing_external(self):
        class Collector(HTMLParser):
            def __init__(self):
                super().__init__()
                self.links, self.resources, self.scripts = [], [], 0

            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == "script":
                    self.scripts += 1
                if tag == "a":
                    self.links.append(attrs.get("href", ""))
                for name in ("src", "srcset"):
                    if name in attrs:
                        self.resources.append(attrs[name])
                if tag == "link":
                    self.resources.append(attrs.get("href", ""))

        page = (ROOT / "index.html").read_text(encoding="utf-8")
        collector = Collector()
        collector.feed(page)
        self.assertEqual(collector.scripts, 0)
        self.assertTrue(collector.resources)
        for resource in collector.resources:
            self.assertFalse(re.match(r"[a-z]+:", resource), f"external resource {resource}")
            self.assertTrue((ROOT / resource).is_file(), resource)
        for path in self.reports:
            with self.subTest(report=path):
                self.assertIn(path, collector.links)
                self.assertIn(path[: -len("report.json")] + "report.html", collector.links)
        self.assertEqual(page.count("Retracted · not evidence"), len([p for p in self.reports if "-retracted/" in p]))
        self.assertTrue((ROOT / ".nojekyll").is_file())


if __name__ == "__main__":
    unittest.main()
