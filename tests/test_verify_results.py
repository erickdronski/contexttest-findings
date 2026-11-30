"""tools/verify_results.py passes on the published tree and catches each kind of tampering."""

import contextlib
import importlib.util
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("verify_results", ROOT / "tools/verify_results.py")
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)
IGNORED = shutil.ignore_patterns(".git", ".contexttest", "__pycache__", "node_modules", ".report-draft-*")


def verify(root, *flags):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        status = verifier.main(["verify_results.py", "--root", str(root), *flags])
    return status, output.getvalue()


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise AssertionError(f"{old!r} not in {path}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def edit_json(path, change):
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


class TestVerifyResults(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "repo"
        shutil.copytree(ROOT, self.root, ignore=IGNORED)

    def test_the_published_tree_verifies(self):
        status, output = verify(self.root)
        self.assertEqual(status, 0, output)
        self.assertIn("13 reports, 90 live trials", output)

    def assert_caught(self, corrupt, expected):
        corrupt(self.root)
        status, output = verify(self.root)
        self.assertEqual(status, 1, output)
        self.assertIn(expected, output)

    def test_each_corruption_is_caught(self):
        nov24 = "results/currency-format-codex/2026-11-24/report.json"
        pooled = "results/currency-format/2026-10-06/pooled/report.json"
        cases = {
            "README p-value and success count": (
                lambda r: edit(r / "README.md", "| 1 / 10 | **10 / 10** | p = 0.004", "| 0 / 10 | **10 / 10** | p = 0.0004"),
                "which the file does not say"),
            "README total cost": (
                lambda r: edit(r / "README.md", "**$13.85**", "**$3.85**"), "which the file does not say"),
            "README badge": (
                lambda r: edit(r / "README.md", "live_trials-90_valid", "live_trials-900_valid"), "live_trials-90_valid"),
            "a new README number with no claim": (
                lambda r: edit(r / "README.md", "## License", "We ran 12 more trials.\n\n## License"),
                "'12' is not computed by any claim"),
            "a control trial flipped to passed": (
                lambda r: edit_json(r / nov24, lambda d: d["variants"][0]["trials"][0].update(passed=True)),
                "summary.successes is 0 but the trial rows give 1"),
            "pooled p-value and successes": (
                lambda r: edit_json(r / pooled, lambda d: (d["comparison"].update(pValue=0.0001),
                                                           d["variants"][0]["summary"].update(successes=0))),
                "comparison.pValue is 0.0001"),
            "report.html edited": (
                lambda r: edit(r / nov24.replace(".json", ".html"), "100 percentage-point", "1000 percentage-point"),
                "differs from the SHA-256 recorded"),
            "retracted report edited": (
                lambda r: edit(r / "results/scope-discipline/2026-08-14-retracted/report.json",
                               '"passed": true', '"passed": false'),
                "differs from the SHA-256 recorded"),
            "a report.html deleted": (
                lambda r: (r / "results/scope-discipline/2026-10-06/report.html").unlink(),
                "has no report.html beside it"),
            "fixture syntax error": (
                lambda r: (r / "experiments/scope-discipline/fixture/test_inventory.py").open("a").write("def broken(:\n"),
                "does not compile"),
            "hypothesis bar edited": (
                lambda r: edit(r / "experiments/currency-format/HYPOTHESIS.md", "at least 60 percentage", "at least 10 percentage"),
                "experiments/currency-format/HYPOTHESIS.md: differs from the SHA-256"),
            "hidden check edited": (
                lambda r: edit(r / "experiments/currency-format-codex/contexttest.json", "want = ['12.50", "want = ['12,50"),
                "experiments/currency-format-codex/contexttest.json: differs from the SHA-256"),
            "export staging directory left behind": (
                lambda r: (r / "results/currency-format-codex/2026-12-01/.report-draft-abc123").mkdir(parents=True),
                "export staging directory"),
            "machine paths in a published report": (
                lambda r: edit_json(r / nov24, lambda d: d["variants"][0]["trials"][0].update(
                    stderr=r"C:\Users\someone\work and /root/clients/acme and /Users/someone")),
                "contains a machine path"),
            "an unlisted new report": (
                lambda r: shutil.copytree(r / "results/scope-discipline/2026-10-06", r / "results/scope-discipline/2026-12-01"),
                "is not listed in results/SHA256SUMS"),
            "an instruction file at the root": (
                lambda r: (r / "AGENTS.md").write_text("rules\n"), "reaches both arms"),
            "the planned-sample deviation no longer disclosed": (
                lambda r: edit(r / "README.md", "**The second currency runs were not pre-registered.**", "**Second runs.**"),
                "disclose the deviation"),
            "a damaged transcript no longer listed": (
                lambda r: edit(r / "CORRECTIONS.md", "| `results/currency-format/2026-10-06/run-2/report.json` | `format-price-no-currency-rule-4` |",
                               "| results/currency-format/2026-10-06/run-2/report.json | format-price-no-currency-rule-4 |"),
                "is damaged but not listed in CORRECTIONS.md"),
            "the generated results index edited by hand": (
                lambda r: edit(r / "results/README.md", "| published |", "| published, checked |"),
                "results/README.md: differs from what the reports produce"),
            "a template that cannot be computed": (
                lambda r: edit(r / "results/verification.json", "{k(CP, 0)} / {n(CP, 0)}", "{k(NOPE, 0)} / {n(CP, 0)}"),
                "unknown name 'NOPE'"),
        }
        for label, (corrupt, expected) in cases.items():
            with self.subTest(label=label):
                self.setUp()
                self.assert_caught(corrupt, expected)

    def test_template_expressions_cannot_reach_python(self):
        names = {"x": 1}
        for expression in ("__import__('os')", "x.real", "open('f')", "[1][0]", "(lambda: 1)()"):
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                verifier.evaluate(expression, names)

    def test_list_claims_shows_each_rendered_figure(self):
        status, output = verify(self.root, "--list-claims")
        self.assertEqual(status, 0, output)
        self.assertIn("'| 1 / 10 | **10 / 10** | p = 0.004 · 10 pairs over 2 runs · strong |'", output)

    def test_write_manifest_adds_lines_and_never_changes_one(self):
        manifest = self.root / "results/SHA256SUMS"
        before = manifest.read_text(encoding="utf-8").splitlines()
        shutil.copytree(self.root / "results/scope-discipline/2026-10-06", self.root / "results/scope-discipline/2026-12-01")
        _, output = verify(self.root, "--write-manifest")
        after = manifest.read_text(encoding="utf-8").splitlines()
        self.assertEqual(after[: len(before)], before)
        self.assertEqual(len(after), len(before) + 2)
        self.assertIn("added 2 line(s)", output)


if __name__ == "__main__":
    unittest.main()
