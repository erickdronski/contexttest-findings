"""Check every published result against its own raw trial rows.

Offline, standard library only, Python 3.9 or later. CI runs it on every push
and pull request; run it locally before publishing:

    python3 tools/verify_results.py                  # every check below
    python3 tools/verify_results.py --list-claims    # each README figure and what it is computed from
    python3 tools/verify_results.py --fixed-point --renderer "node ../contexttest/src/cli.mjs"

What it checks, each failure printed as one line (`FAIL <file>: <what>`):

1. Every results/**/report.json parses, is a ContextTest report of a known
   kind, and has its report.html beside it.
2. Every summary, Wilson interval, pairing table, p-value, evidence label and
   verdict in an experiment report recomputes from its trial rows, and each
   trial's pass/fail agrees with its assertions.
3. Every pooled report's trial rows are its source runs' rows, its per-run
   rows equal those reports, and its pooled figures recompute.
4. Every figure in README.md comes from the reports. results/verification.json
   lists each figure as a template whose {expression} parts are computed from
   the trial rows (see "Claims" below); a template that no longer appears in
   the README fails, and so does any number in the README's prose that no
   template produces and that is not listed as unchecked with a reason.
5. results/SHA256SUMS lists every published report, hypothesis, experiment
   config, candidate instruction file and fixture file with its SHA-256, and
   every file matches. Published evidence is never edited, so a line in it
   never changes; new evidence adds lines.
6. No live report carries a machine path, and no export staging directory
   (.report-draft-*) exists anywhere.
7. Every experiment directory is one level below experiments/ and holds a
   config with exactly one treated variant whose source is a *.candidate.md
   file, a pinned model, the sanitizer as its setup command, and a
   HYPOTHESIS.md; every fixture file compiles and every fixture's tests fail
   before any change, with the error recorded in results/verification.json.
   No instruction file sits at the repository root, where it would reach both
   arms of every experiment.
8. Every recorded instruction digest equals the candidate file's SHA-256.
9. An experiment run more times than its hypothesis planned has its deviation
   disclosed in the README (text recorded in results/verification.json).
10. Exactly the agent transcripts listed in CORRECTIONS.md show the old export
    scrubber's damage, and no published control-arm transcript contains the
    treated arm's instruction text.
11. Every file and block that tools/summarize_results.py generates (the
    results index, the figure, the Pages index, and the generated blocks in the
    README, the experiment pages and docs/) matches a fresh run, so no table or
    figure can drift from the reports. A generated block counts as computed for
    check 4.
12. With --fixed-point: re-exporting each live report with
    tools/publish_report.py and the given renderer reproduces both files byte
    for byte (needs Node.js and the pinned ContextTest harness).

Claims: results/verification.json maps a file to "checked" templates and
"unchecked" literals. In a template, {expression} is computed and the rest is
literal text, for example "| {k(C, 0)} / {n(C, 0)} |" with C bound in "let" to
"currency-format/2026-10-06/pooled". Expressions may use numbers, strings,
names bound in "let", + - * /, and the functions in CLAIM_FUNCTIONS below; the
--list-claims output shows every template with its rendered text. An unchecked
literal (a date, a version string of another project, a commit hash) needs a
"why". Numbers in fenced code blocks, HTML comments, URLs, link targets and
generated blocks (check 11) are not scanned.

Exit status: 0 every check passed; 1 at least one failed; 2 usage error.
"""

import argparse
import ast
import fnmatch
import glob
import hashlib
import importlib.util
import json
import math
import os
import py_compile
import re
import shlex
import statistics
import subprocess
import sys
import tempfile
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
DEFAULT_ROOT = TOOLS.parent
TOLERANCE = 1e-9
ROOT_INSTRUCTION_FILES = (
    "AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "CLAUDE.local.md", "GEMINI.md",
    ".cursorrules", ".cursor", ".windsurfrules", ".github/copilot-instructions.md",
)
MANIFEST_PATTERNS = (
    "results/**/report.json",
    "results/**/report.html",
    "experiments/*/HYPOTHESIS.md",
    "experiments/*/contexttest.json",
    "experiments/*/*.candidate.md",
    "experiments/*/fixture/**",
)
NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
                "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
                "eighteen", "nineteen")
TENS_WORDS = ("twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December")


def load_tool(name):
    """Import a sibling tool by path, so this works under `python -I` too."""
    spec = importlib.util.spec_from_file_location(name, TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Failures:
    def __init__(self):
        self.items = []

    def check(self, ok, where, message):
        if not ok:
            self.items.append(f"FAIL {where}: {message}")
        return ok


# ---- statistics, as ContextTest computes them ---------------------------------

def median(values):
    values = sorted(v for v in values if isinstance(v, (int, float)) and math.isfinite(v))
    return statistics.median(values) if values else None


def mean(values):
    return sum(values) / len(values) if values else None


def wilson(successes, total, z=1.96):
    if not total:
        return [0, 0]
    p = successes / total
    denominator = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denominator
    margin = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total) / denominator
    return [max(0, center - margin), min(1, center + margin)]


def exact_p(left_wins, right_wins):
    discordant = left_wins + right_wins
    if not discordant:
        return 1
    tail = sum(math.comb(discordant, k) for k in range(min(left_wins, right_wins) + 1))
    return min(1, 2 * tail / 2 ** discordant)


def signal_for(attempts, p_value):
    if attempts < 3:
        return "anecdotal"
    if attempts < 5:
        return "early"
    if p_value is not None and p_value <= 0.01:
        return "strong"
    if p_value is not None and p_value <= 0.05:
        return "convincing"
    return "directional"


def summarize(trials):
    successes = sum(1 for t in trials if t["passed"])
    usage = [t.get("usage") or {} for t in trials]
    return {
        "attempts": len(trials),
        "successes": successes,
        "passRate": successes / len(trials) if trials else 0,
        "passRateInterval": wilson(successes, len(trials)),
        "medianDurationMs": median([t.get("durationMs") for t in trials]),
        "medianCostUsd": median([u.get("costUsd") for u in usage]),
        "medianDiffLines": median([(t.get("diff") or {}).get("total") for t in trials]),
        "medianChangedFiles": median([len(t["files"]) if isinstance(t.get("files"), list) else None for t in trials]),
        "meanAssertionScore": mean([t["score"] for t in trials if isinstance(t.get("score"), (int, float))]),
        "medianInputTokens": median([u.get("inputTokens") for u in usage]),
        "medianOutputTokens": median([u.get("outputTokens") for u in usage]),
    }


def pair_key(trial):
    return (trial.get("source", ""), trial.get("task"), trial.get("attempt"))


def pairing(left, right):
    right_by_key = {pair_key(t): t for t in right}
    counts = {"leftWins": 0, "rightWins": 0, "bothPass": 0, "bothFail": 0}
    pairs = 0
    for trial in left:
        other = right_by_key.get(pair_key(trial))
        if other is None:
            continue
        pairs += 1
        if trial["passed"] and other["passed"]:
            counts["bothPass"] += 1
        elif trial["passed"]:
            counts["leftWins"] += 1
        elif other["passed"]:
            counts["rightWins"] += 1
        else:
            counts["bothFail"] += 1
    counts["pairs"] = pairs
    counts["discordant"] = counts["leftWins"] + counts["rightWins"]
    counts["pValue"] = exact_p(counts["leftWins"], counts["rightWins"])
    return counts


def compare(left, right, paired, delivery_status):
    pass_delta = right["passRate"] - left["passRate"]
    score_delta = (right["meanAssertionScore"] or 0) - (left["meanAssertionScore"] or 0)
    winner, basis = "tie", None
    if abs(pass_delta) >= 0.1:
        winner, basis = ("candidate" if pass_delta > 0 else "baseline"), "success"
    elif abs(score_delta) >= 0.05:
        winner, basis = ("candidate" if score_delta > 0 else "baseline"), "adherence"
    elif left["passRate"] == right["passRate"] and left["medianDurationMs"] and right["medianDurationMs"]:
        change = (right["medianDurationMs"] - left["medianDurationMs"]) / left["medianDurationMs"]
        if abs(change) >= 0.15:
            winner, basis = ("candidate" if change < 0 else "baseline"), "duration"
    attempts = min(left["attempts"], right["attempts"])
    p_value = paired["pValue"]
    signal = "doubtful" if delivery_status == "doubtful" else signal_for(attempts, p_value)
    return {
        "winner": winner, "basis": basis, "passRateDelta": pass_delta,
        "assertionScoreDelta": score_delta, "signal": signal, "minimumAttempts": attempts,
        "pValue": p_value, "statisticallySignificant": p_value <= 0.05,
    }


def same(a, b):
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= TOLERANCE
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


# ---- the repository's reports -------------------------------------------------

class Report:
    def __init__(self, root, path):
        self.path = path                                   # results/.../report.json
        self.key = path[len("results/"):-len("/report.json")]  # currency-format/2026-10-06/pooled
        with open(root / path, encoding="utf-8") as handle:
            self.data = json.load(handle)
        self.retracted = "-retracted/" in path
        self.kind = self.data.get("kind", "experiment") if isinstance(self.data, dict) else None

    @property
    def live(self):
        return not self.retracted

    @property
    def run(self):
        """A live single run (not pooled, not retracted)."""
        return self.live and self.kind == "experiment"

    def arm(self, index):
        return self.data["variants"][index]

    def trials(self, index=None):
        arms = self.data["variants"] if index is None else [self.arm(index)]
        return [t for arm in arms for t in arm["trials"]]

    @property
    def provider(self):
        return (self.data.get("agent") or {}).get("provider")


def load_reports(root, failures):
    reports = {}
    for path in sorted(glob.glob(str(root / "results/**/report.json"), recursive=True)):
        relative = Path(path).relative_to(root).as_posix()
        try:
            report = Report(root, relative)
        except (OSError, ValueError) as exc:
            failures.check(False, relative, f"does not parse ({exc})")
            continue
        data = report.data
        ok = failures.check(isinstance(data, dict), relative, "is not a JSON object")
        ok = ok and failures.check(
            isinstance(data.get("schemaVersion"), int) and not isinstance(data.get("schemaVersion"), bool),
            relative, "has no integer schemaVersion")
        ok = ok and failures.check(
            report.kind in ("experiment", "aggregate") and ("kind" in data or report.retracted),
            relative, f"has kind {data.get('kind')!r}; expected experiment or aggregate")
        ok = ok and failures.check(
            isinstance(data.get("variants"), list) and len(data["variants"]) == 2
            and all(isinstance(v, dict) and isinstance(v.get("trials"), list) for v in data["variants"]),
            relative, "does not have two variants with trial lists")
        failures.check((root / relative).with_name("report.html").is_file(), relative, "has no report.html beside it")
        if ok:
            reports[report.key] = report
    failures.check(bool(reports), "results/", "no reports found")
    return reports


def verify_experiment(report, failures):
    where = report.path
    variants = report.data["variants"]
    for arm in variants:
        for trial in arm["trials"]:
            label = f"{arm['name']} attempt {trial.get('attempt')}"
            assertions = trial.get("assertions")
            if isinstance(assertions, list) and assertions:
                passes = sum(1 for a in assertions if a.get("pass"))
                failures.check(trial["passed"] == (passes == len(assertions)), where,
                               f"{label} says passed={trial['passed']} but {passes} of {len(assertions)} assertions passed")
                failures.check(same(trial.get("score"), passes / len(assertions)), where,
                               f"{label} score {trial.get('score')} disagrees with its assertions")
            failures.check(trial.get("variant", arm["name"]) == arm["name"], where, f"{label} names another variant")
        mine = summarize(arm["trials"])
        for key, value in mine.items():
            stored = arm.get("summary", {}).get(key)
            failures.check(same(stored, value), where,
                           f"{arm['name']}.summary.{key} is {stored!r} but the trial rows give {value!r}")
    left, right = (summarize(v["trials"]) for v in variants)
    paired = pairing(variants[0]["trials"], variants[1]["trials"])
    comparison = report.data.get("comparison", {})
    for key, value in paired.items():
        stored = (comparison.get("paired") or {}).get(key)
        failures.check(same(stored, value), where, f"comparison.paired.{key} is {stored!r} but the trial rows give {value!r}")
    expected = compare(left, right, paired, comparison.get("treatmentDelivery"))
    for key, value in expected.items():
        failures.check(same(comparison.get(key), value), where,
                       f"comparison.{key} is {comparison.get(key)!r} but the trial rows give {value!r}")


def verify_pooled(report, reports, failures):
    where = report.path
    data = report.data
    sources = data.get("sources") or []
    failures.check(len(sources) >= 2, where, "pools fewer than two runs")
    for index, arm in enumerate(data["variants"]):
        rows = []
        for source in sources:
            key = str(source.get("report", ""))[len("results/"):-len("/report.json")]
            run = reports.get(key)
            if not failures.check(run is not None and run.run, where, f"source {source.get('report')!r} is not a published run"):
                continue
            rows.extend((source.get("runId"), t) for t in run.arm(index)["trials"])
        pooled = arm["trials"]
        fields = ("task", "variant", "passed", "score", "durationMs", "files", "diff", "usage")
        matches = len(rows) == len(pooled) and all(
            row.get("source") == run_id and row.get("sourceAttempt") == trial.get("attempt")
            and all(row.get(f) == trial.get(f) for f in fields)
            for (run_id, trial), row in zip(rows, pooled))
        failures.check(matches, where, f"{arm['name']} trial rows are not exactly the rows of its source runs")
    for source in sources:
        key = str(source.get("report", ""))[len("results/"):-len("/report.json")]
        run = reports.get(key)
        if run is None or not run.run:
            continue
        failures.check(source.get("runId") == run.data.get("runId"), where, f"source runId differs from {run.path}")
        failures.check(source.get("configDigest") == run.data["experiment"].get("configDigest"), where,
                       f"source configDigest differs from {run.path}")
        for index, row in enumerate(source.get("variants") or []):
            failures.check(same(row.get("summary"), run.arm(index).get("summary")), where,
                           f"source row for {run.path} {row.get('name')} differs from that report's summary")
        for key_name in ("winner", "pValue", "signal", "passRateDelta"):
            failures.check(same((source.get("comparison") or {}).get(key_name), run.data["comparison"].get(key_name)),
                           where, f"source row for {run.path} comparison.{key_name} differs from that report")
    verify_experiment(report, failures)


# ---- claims: every README figure is computed ----------------------------------

def hidden_outputs(trial):
    """The values a failed hidden check printed (`got [...], want [...]`), or None."""
    for assertion in trial.get("assertions") or []:
        text = " ".join(str(assertion.get(k) or "") for k in ("stderr", "stdout", "message"))
        found = re.search(r"got (\[.*?\]), want", text)
        if found:
            return ast.literal_eval(found.group(1))
    return None


class ClaimContext:
    """The functions a claim template may call, bound to the published reports."""

    def __init__(self, reports, root=None):
        self.reports = reports
        self.root = root

    def report(self, key):
        if key not in self.reports:
            raise ValueError(f"no published report {key!r}")
        return self.reports[key]

    def runs(self, pattern):
        """Live single-run reports whose key matches a glob pattern."""
        found = [r for k, r in sorted(self.reports.items()) if r.run and fnmatch.fnmatchcase(k, pattern)]
        if not found:
            raise ValueError(f"no published run matches {pattern!r}")
        return found

    def functions(self):
        R = self.report
        def summary(key, arm, name):
            return R(key).arm(arm)["summary"][name]

        def trials_of(pattern, arm=None):
            return [t for r in self.runs(pattern) for t in r.trials(arm)]

        def field(trial, path):
            if path == "usage.total":  # every input token a trial sent, cached or not
                usage = trial.get("usage") or {}
                if "totalInputTokens" in usage:
                    return usage["totalInputTokens"]
                return (usage.get("inputTokens") or 0) + (usage.get("cachedInputTokens") or 0)
            value = trial
            for part in path.split("."):
                value = value.get(part) if isinstance(value, dict) else None
            return len(value) if isinstance(value, list) else value

        def agree(*values):
            if any(value != values[0] for value in values):
                raise ValueError(f"values that should agree differ: {values}")
            return values[0]

        def date_of(key):
            return R(key).key.split("/")[1][:10]

        def bar(project):
            hypothesis = (self.root / "experiments" / project / "HYPOTHESIS.md").read_text(encoding="utf-8")
            found = re.search(r"at least (\d+) percentage points", hypothesis)
            if not found:
                raise ValueError(f"experiments/{project}/HYPOTHESIS.md states no percentage-point bar")
            return int(found.group(1))

        def assertion_passed(trial, label):
            return any(a.get("pass") for a in trial.get("assertions") or []
                       if any(label in str(a.get(key) or "") for key in ("type", "label", "message")))

        def p3(value):
            return str(Decimal(str(value)).quantize(Decimal("0.001"), ROUND_HALF_UP))

        def fixed(value, places):
            return str(Decimal(str(value)).quantize(Decimal(1).scaleb(-int(places)), ROUND_HALF_UP))

        def num(value):
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            return f"{value:,}" if isinstance(value, int) else str(value)

        def word(value):
            value = int(value)
            if 0 <= value < len(NUMBER_WORDS):
                return NUMBER_WORDS[value]
            if 20 <= value < 100:
                tens, ones = divmod(value, 10)
                return TENS_WORDS[tens - 2] + ("-" + NUMBER_WORDS[ones] if ones else "")
            return num(value)

        def about(value, step):
            return int(Decimal(str(value / step)).quantize(Decimal(1), ROUND_HALF_UP)) * step

        return {
            # one report, one arm (0 = without the rule, 1 = with it)
            "k": lambda key, arm: summary(key, arm, "successes"),
            "n": lambda key, arm: summary(key, arm, "attempts"),
            "median": lambda key, arm, path: median([field(t, path) for t in R(key).trials(arm)]),
            "p": lambda key: R(key).data["comparison"]["pValue"],
            "signal": lambda key: R(key).data["comparison"]["signal"],
            "delta": lambda key: round(R(key).data["comparison"]["passRateDelta"] * 100),
            "pairs": lambda key: R(key).data["comparison"]["paired"]["pairs"],
            "wins": lambda key: R(key).data["comparison"]["paired"]["rightWins"],
            "runs": lambda key: len(R(key).data["sources"]),
            "harness": lambda key: R(key).data["version"],
            "delivery": lambda key: R(key).data["comparison"].get("treatmentDelivery"),
            "delivered_tokens": lambda key: R(key).data["comparison"]["deliveryCheck"]["observedTokens"],
            "expected_tokens": lambda key: R(key).data["comparison"]["deliveryCheck"]["expectedTokens"],
            "instruction_bytes": lambda key: R(key).arm(1)["instructions"]["bytes"],
            "agent_version": lambda key: re.search(r"\d+\.\d+\.\d+", R(key).data["runtime"]["agents"][0]["version"]).group(0),
            "model": lambda key: R(key).data["agent"]["model"],
            "commit": lambda key, length: R(key).data["commit"][:int(length)],
            "run_id": lambda key: R(key).data["runId"],
            "run_started": lambda key: R(key).data["runId"].split("-")[0],
            "started": lambda key: "{}:{}:{}".format(*re.findall(r"T(\d\d)(\d\d)(\d\d)", R(key).data["runId"])[0]),
            "fact": lambda key, path: field(R(key).data, path),
            "date": date_of,
            "day": lambda key: int(date_of(key)[8:10]),
            "month": lambda key: MONTHS[int(date_of(key)[5:7]) - 1],
            "mon": lambda key: MONTHS[int(date_of(key)[5:7]) - 1][:3],
            "year": lambda key: date_of(key)[:4],
            "bar": bar,
            # across every live run whose key matches a glob pattern; arm is 0, 1 or -1 (both)
            "trials": lambda pattern, arm=-1: len(trials_of(pattern, None if arm == -1 else arm)),
            "passes": lambda pattern, arm: sum(1 for t in trials_of(pattern, arm) if t["passed"]),
            "wrote": lambda pattern, arm, value: sum(
                1 for t in trials_of(pattern, arm) if (hidden_outputs(t) or [None])[0] == value),
            "where": lambda pattern, arm, path, value: sum(
                1 for t in trials_of(pattern, None if arm == -1 else arm) if field(t, path) == value),
            "assertion_passes": lambda pattern, label: sum(
                1 for t in trials_of(pattern) if assertion_passed(t, label)),
            "total": lambda pattern, path: sum(field(t, path) or 0 for t in trials_of(pattern)),
            "lowest": lambda pattern, path: min(field(t, path) for t in trials_of(pattern) if field(t, path) is not None),
            "highest": lambda pattern, path: max(field(t, path) for t in trials_of(pattern) if field(t, path) is not None),
            "versions": lambda pattern: ",".join(sorted({r.data["version"] for r in self.runs(pattern)})),
            "only": lambda pattern, arm, path: agree(*[field(t, path) for t in trials_of(pattern, None if arm == -1 else arm)]),
            "same_fact": lambda pattern, path: agree(*[field(r.data, path) for r in self.runs(pattern)]),
            "claude": lambda pattern: sum(len(r.trials()) for r in self.runs(pattern) if r.provider == "claude"),
            "providers": lambda pattern: len({r.provider for r in self.runs(pattern)}),
            "experiments": lambda pattern: len({r.data["project"] for r in self.runs(pattern)}),
            "agree": agree, "about": about,
            # formatting
            "p3": p3, "fixed": fixed, "num": num, "word": word,
            "seconds": lambda ms: ms / 1000,
            "pct": lambda value: round(value * 100),
            "abs": abs, "round": lambda value, places=0: round(value, int(places)),
        }


CLAIM_FUNCTIONS = tuple(ClaimContext({}).functions())


OPERATORS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b,
             ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b}


def evaluate(expression, names):
    """Evaluate a claim expression: literals, names, + - * /, and plain calls.

    The expression is interpreted node by node; nothing else (attributes,
    subscripts, keywords, imports) is accepted, so a template cannot run code.
    """
    def value(node):
        if isinstance(node, ast.Expression):
            return value(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float, str)):
            return node.value
        if isinstance(node, ast.Name):
            if node.id not in names:
                raise ValueError(f"unknown name {node.id!r}")
            return names[node.id]
        if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](value(node.left), value(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -value(node.operand)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            function = value(node.func)
            if not callable(function):
                raise ValueError(f"{node.func.id!r} is not a claim function")
            return function(*[value(arg) for arg in node.args])
        raise ValueError(f"{type(node).__name__} is not allowed in a claim expression")

    return value(ast.parse(expression, mode="eval"))


TEMPLATE_PART = re.compile(r"\{\{|\}\}|\{([^{}]+)\}")


def render(template, names):
    """Return the rendered text and the (start, end) spans that were computed."""
    out, spans, last = [], [], 0
    for match in TEMPLATE_PART.finditer(template):
        out.append(template[last:match.start()])
        if match.group(1) is None:
            out.append(match.group(0)[0])
        else:
            value = evaluate(match.group(1).strip(), names)
            text = names["num"](value) if isinstance(value, (int, float)) else str(value)
            start = sum(map(len, out))
            out.append(text)
            spans.append((start, start + len(text)))
        last = match.end()
    out.append(template[last:])
    return "".join(out), spans


NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)*")
SKIPPED = re.compile(
    r"^```.*?^```[ \t]*$|<!--.*?-->|https?://[^\s)\"'<>]+|\]\([^)\s]*\)|(?:href|src)=\"[^\"]*\"",
    re.MULTILINE | re.DOTALL,
)


def verify_claims(root, reports, spec, failures, listing=None):
    summarizer = load_tool("summarize_results")
    context = ClaimContext(reports, root)
    functions = context.functions()
    for name, claims in sorted((spec.get("claims") or {}).items()):
        path = root / name
        if not failures.check(path.is_file(), name, "is listed in results/verification.json but does not exist"):
            continue
        text = path.read_text(encoding="utf-8")
        names = dict(functions)
        for alias, value in (claims.get("let") or {}).items():
            names[alias] = value
        covered = [False] * len(text)
        for template in claims.get("checked") or []:
            try:
                rendered, spans = render(template, names)
            except (ArithmeticError, AttributeError, LookupError, TypeError, ValueError) as exc:
                # A template that cannot be computed is a failure, not a crash.
                failures.check(False, name, f"claim {template!r} cannot be computed ({exc})")
                continue
            if listing is not None:
                listing.append((name, template, rendered))
            starts = [m.start() for m in re.finditer(re.escape(rendered), text)]
            if not failures.check(bool(starts), name,
                                  f"the reports give {rendered!r} (from {template!r}), which the file does not say"):
                continue
            for start in starts:
                for a, b in spans:
                    for i in range(start + a, start + b):
                        covered[i] = True
        for entry in claims.get("unchecked") or []:
            literal, why = entry.get("text", ""), entry.get("why", "")
            failures.check(bool(why), name, f"unchecked text {literal!r} gives no reason")
            starts = [m.start() for m in re.finditer(re.escape(literal), text)] if literal else []
            failures.check(bool(starts), name, f"unchecked text {literal!r} no longer appears; remove it")
            for start in starts:
                for i in range(start, start + len(literal)):
                    covered[i] = True
        skipped = [False] * len(text)
        for match in SKIPPED.finditer(text):
            for i in range(match.start(), match.end()):
                skipped[i] = True
        # Generated blocks are computed from the reports; check 11 compares them.
        for start, end in summarizer.block_spans(text):
            for i in range(start, end):
                skipped[i] = True
        for match in NUMBER.finditer(text):
            if skipped[match.start()]:
                continue
            digits = [i for i in range(match.start(), match.end()) if text[i].isdigit()]
            if not all(covered[i] for i in digits):
                line = text.count("\n", 0, match.start()) + 1
                failures.check(False, f"{name}:{line}",
                               f"{match.group(0)!r} is not computed by any claim in results/verification.json "
                               "(add a checked template, or an unchecked entry with a reason)")


# ---- evidence integrity --------------------------------------------------------

def manifest_files(root):
    found = set()
    for pattern in MANIFEST_PATTERNS:
        for path in glob.glob(str(root / pattern), recursive=True):
            if os.path.isfile(path) and "__pycache__" not in path:
                found.add(Path(path).relative_to(root).as_posix())
    return sorted(found)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_manifest(root, failures):
    manifest = root / "results/SHA256SUMS"
    if not failures.check(manifest.is_file(), "results/SHA256SUMS", "is missing (run with --write-manifest once)"):
        return
    listed = {}
    for number, line in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
        found = re.fullmatch(r"([0-9a-f]{64})  (\S.*)", line)
        if failures.check(bool(found), f"results/SHA256SUMS:{number}", "is not '<sha256>  <path>'"):
            listed[found.group(2)] = found.group(1)
    for path, digest in sorted(listed.items()):
        target = root / path
        if failures.check(target.is_file(), "results/SHA256SUMS", f"lists {path}, which does not exist"):
            failures.check(sha256(target) == digest, path, "differs from the SHA-256 recorded in results/SHA256SUMS")
    for path in manifest_files(root):
        failures.check(path in listed, path, "is published evidence but is not listed in results/SHA256SUMS")


def write_manifest(root):
    """Append lines for evidence files the manifest does not list yet; never change a line."""
    manifest = root / "results/SHA256SUMS"
    lines = manifest.read_text(encoding="utf-8").splitlines() if manifest.is_file() else []
    listed = {line.split("  ", 1)[1] for line in lines if "  " in line}
    added = [f"{sha256(root / path)}  {path}" for path in manifest_files(root) if path not in listed]
    manifest.write_text("\n".join(lines + added) + "\n", encoding="utf-8")
    return len(added)


def verify_experiments(root, reports, spec, failures):
    sanitize = load_tool("sanitize_worktree")
    for item in ROOT_INSTRUCTION_FILES:
        failures.check(not (root / item).exists(), item,
                       "an instruction file at the repository root reaches both arms of every experiment")
    for config_path in sorted(glob.glob(str(root / "experiments/**/contexttest.json"), recursive=True)):
        relative = Path(config_path).relative_to(root).as_posix()
        failures.check(len(Path(relative).parts) == 3, relative,
                       "experiment configs live exactly one level below experiments/")
    expected_failures = spec.get("fixtures") or {}
    names = sorted(p.name for p in (root / "experiments").iterdir() if p.is_dir())
    failures.check(bool(names), "experiments/", "no experiments")
    for name in names:
        where = f"experiments/{name}"
        directory = root / where
        config_file = directory / "contexttest.json"
        if not failures.check(config_file.is_file(), where, "has no contexttest.json"):
            continue
        try:
            config = json.loads(config_file.read_text(encoding="utf-8"))
        except ValueError as exc:
            failures.check(False, f"{where}/contexttest.json", f"does not parse ({exc})")
            continue
        failures.check((directory / "HYPOTHESIS.md").is_file(), where, "has no HYPOTHESIS.md")
        treated = [v for v in config.get("variants", []) if not v.get("disabled")]
        if failures.check(len(treated) == 1, where, f"has {len(treated)} treated variants; expected exactly one"):
            source = str(treated[0].get("source", ""))
            failures.check((directory / source).is_file(), where, f"treated variant source {source!r} is missing")
            failures.check(sanitize.is_experiment_answer(Path(source).name) and source.lower().endswith(".candidate.md"),
                           where, f"treated variant source {source!r} is not a *.candidate.md file the sanitizer removes")
        failures.check(bool((config.get("agent") or {}).get("model")), where, "does not pin a model")
        setup = (config.get("setup") or {}).get("commands") or []
        failures.check(["python3", "tools/sanitize_worktree.py"] in setup, where,
                       "does not run tools/sanitize_worktree.py as a setup command")
    for fixture in sorted(glob.glob(str(root / "experiments/*/fixture"))):
        relative = Path(fixture).relative_to(root).as_posix()
        for source in sorted(glob.glob(os.path.join(fixture, "**/*.py"), recursive=True)):
            try:
                with tempfile.TemporaryDirectory() as scratch:
                    py_compile.compile(source, cfile=os.path.join(scratch, "x.pyc"), doraise=True)
            except py_compile.PyCompileError as exc:
                failures.check(False, Path(source).relative_to(root).as_posix(), f"does not compile ({exc.msg})")
        result = subprocess.run(
            [sys.executable, "-B", "-m", "unittest", "discover", "-s", fixture, "-t", fixture],
            capture_output=True, text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, check=False,
        )
        failures.check(result.returncode != 0, relative, "tests pass before any change; the task would be a no-op")
        expected = expected_failures.get(relative)
        if failures.check(bool(expected), relative, "has no expected failure recorded in results/verification.json"):
            failures.check(expected in result.stderr, relative,
                           f"tests fail, but not with {expected!r} (the fixture changed or is broken)")
    for report in reports.values():
        if not report.run:
            continue
        instructions = report.arm(1).get("instructions") or {}
        source = root / "experiments" / report.data["project"] / str(instructions.get("source"))
        if failures.check(source.is_file(), report.path, f"records instruction source {source.name}, which is missing"):
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            failures.check(digest == instructions.get("digest"), report.path,
                           f"recorded instruction digest does not match {source.relative_to(root)}")
    planned_words = {word: index for index, word in enumerate(NUMBER_WORDS)}
    by_project = {}
    for report in reports.values():
        if report.run:
            by_project.setdefault(report.data["project"], []).append(report)
    for project, runs in sorted(by_project.items()):
        hypothesis = root / "experiments" / project / "HYPOTHESIS.md"
        found = re.search(r"\b(\w+) paired attempts", hypothesis.read_text(encoding="utf-8")) if hypothesis.is_file() else None
        planned = planned_words.get(found.group(1).lower()) if found else None
        for date in sorted({r.key.split("/")[1] for r in runs}):
            done = [r for r in runs if r.key.split("/")[1] == date]
            pairs = sum(r.data["experiment"]["attemptsPerVariant"] for r in done)
            if planned is None or pairs == planned:
                continue
            disclosure = (spec.get("deviations") or {}).get(project)
            disclosed = bool(disclosure) and disclosure.get("text", "") in (root / disclosure.get("file", "README.md")).read_text(encoding="utf-8")
            failures.check(disclosed, f"experiments/{project}/HYPOTHESIS.md",
                           f"plans {planned} pairs but {pairs} were run on {date}; disclose the deviation "
                           "and record its text under deviations in results/verification.json")


def verify_paths_and_drafts(root, reports, failures):
    publisher = load_tool("publish_report")
    for report in reports.values():
        if report.retracted:
            continue
        for name in ("report.json", "report.html"):
            path = (root / report.path).with_name(name)
            if not path.is_file():
                continue  # reported by load_reports
            found = publisher.find_machine_path(path.read_text(encoding="utf-8"), home="/")
            failures.check(found is None, path.relative_to(root).as_posix(),
                           f"contains a machine path ({publisher.mask(found or '')!r}); publish with tools/publish_report.py")
    for directory, subdirectories, _ in os.walk(root):
        subdirectories[:] = [d for d in subdirectories if d not in (".git", "node_modules", ".contexttest")]
        for name in subdirectories:
            if name.startswith(".report-draft-"):
                failures.check(False, Path(directory, name).relative_to(root).as_posix(),
                               "is an export staging directory left by an interrupted export")


DAMAGE_ROW = re.compile(r"^\| `(results/[^`]+/report\.json)` \| `([^`]+)` \| [^|]+ \|$", re.MULTILINE)


def documented_damage(root):
    corrections = root / "CORRECTIONS.md"
    return set(DAMAGE_ROW.findall(corrections.read_text(encoding="utf-8"))) if corrections.is_file() else set()


def observed_damage(root, reports):
    """(report, trial id) pairs whose transcript shows the old scrubber's damage."""
    experiments = sorted(p.name for p in (root / "experiments").iterdir() if p.is_dir())
    # The old scrubber ate "\nexperiments" after a worktree path in Codex output,
    # and the backslash before a closing quote in Claude Code's JSON output.
    eaten = re.compile(r"<worktree>/(?:" + "|".join(map(re.escape, experiments)) + r")/")
    found = set()
    for report in reports.values():
        if not report.run:
            continue
        for trial in report.trials():
            stdout = trial.get("stdout") or ""
            if not stdout or stdout.startswith("[Agent transcript omitted"):
                continue
            if report.provider == "claude":
                try:
                    json.loads(stdout)
                except ValueError:
                    found.add((report.path, trial["id"]))
            elif eaten.search(stdout):
                found.add((report.path, trial["id"]))
    return found


def verify_transcripts(root, reports, failures):
    documented, observed = documented_damage(root), observed_damage(root, reports)
    for report, trial in sorted(observed - documented):
        failures.check(False, report, f"transcript of {trial} is damaged but not listed in CORRECTIONS.md")
    for report, trial in sorted(documented - observed):
        failures.check(False, "CORRECTIONS.md", f"lists {trial} in {report} as damaged, but its transcript is intact")
    for report in reports.values():
        if not report.run:
            continue
        candidate = root / "experiments" / report.data["project"] / str(report.arm(1)["instructions"].get("source"))
        if not candidate.is_file():
            continue
        phrases = re.findall(r"[A-Za-z][A-Za-z ,]{24,}", candidate.read_text(encoding="utf-8"))
        for trial in report.arm(0)["trials"]:
            transcript = (trial.get("stdout") or "").replace("\\n", " ").replace("\n", " ")
            leaked = [phrase for phrase in phrases if phrase in transcript]
            failures.check(not leaked, report.path,
                           f"control trial {trial.get('id')} shows the treated arm's instruction text ({leaked[:1]})")


def verify_generated(root, failures):
    summarizer = load_tool("summarize_results")
    try:
        problems = summarizer.stale(root)
    except summarizer.ReportError as exc:
        problems = [str(exc)]
    for problem in problems:
        where, _, message = problem.partition(": ")
        failures.check(False, where, message)


def verify_fixed_point(root, reports, renderer, failures):
    for report in sorted(reports.values(), key=lambda r: r.path):
        if report.retracted:
            continue
        with tempfile.TemporaryDirectory() as scratch:
            destination = Path(scratch) / "out"
            result = subprocess.run(
                [sys.executable, str(TOOLS / "publish_report.py"), report.path, str(destination)],
                cwd=root, capture_output=True, text=True, env={**os.environ, "CONTEXTTEST_CLI": renderer}, check=False,
            )
            if not failures.check(result.returncode == 0, report.path,
                                  f"re-export failed: {result.stderr.strip().splitlines()[-1:] or result.returncode}"):
                continue
            for name in ("report.json", "report.html"):
                published = (root / report.path).with_name(name)
                failures.check(published.is_file() and published.read_bytes() == (destination / name).read_bytes(),
                               published.relative_to(root).as_posix(),
                               "differs from a fresh export of its JSON with the pinned renderer")


def main(argv):
    parser = argparse.ArgumentParser(
        prog="verify_results.py",
        description="Recompute every published figure from the raw trial rows and check the evidence is unchanged.",
        epilog="Exit status: 0 every check passed, 1 at least one failed, 2 usage error.",
    )
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="repository root (default: this checkout)")
    parser.add_argument("--list-claims", action="store_true", help="print each claim template and its rendered text")
    parser.add_argument("--fixed-point", action="store_true", help="also re-export every live report and compare bytes")
    parser.add_argument("--renderer", help="renderer command for --fixed-point, as CONTEXTTEST_CLI takes it")
    parser.add_argument("--write-manifest", action="store_true",
                        help="append evidence files missing from results/SHA256SUMS, then verify")
    args = parser.parse_args(argv[1:])
    if args.fixed_point and not args.renderer:
        parser.error("--fixed-point needs --renderer")
    if args.renderer:
        shlex.split(args.renderer)
    root = args.root.resolve()
    failures = Failures()
    spec_path = root / "results/verification.json"
    spec = {}
    if failures.check(spec_path.is_file(), "results/verification.json", "is missing"):
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
    if args.write_manifest:
        print(f"verify_results: added {write_manifest(root)} line(s) to results/SHA256SUMS")
    reports = load_reports(root, failures)
    for report in reports.values():
        if report.kind == "aggregate":
            verify_pooled(report, reports, failures)
        else:
            verify_experiment(report, failures)
    listing = [] if args.list_claims else None
    verify_claims(root, reports, spec, failures, listing)
    verify_manifest(root, failures)
    verify_experiments(root, reports, spec, failures)
    verify_paths_and_drafts(root, reports, failures)
    verify_transcripts(root, reports, failures)
    verify_generated(root, failures)
    if args.fixed_point:
        verify_fixed_point(root, reports, args.renderer, failures)
    if listing is not None:
        for name, template, rendered in listing:
            print(f"{name}: {rendered!r}  <-  {template}")
    for item in failures.items:
        print(item)
    live = sum(len(r.trials()) for r in reports.values() if r.run)
    claims = sum(len(c.get("checked") or []) for c in (spec.get("claims") or {}).values())
    print(f"verify_results: {len(reports)} reports, {live} live trials, {claims} claims, "
          f"{len(failures.items)} failure(s)")
    return 1 if failures.items else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except KeyboardInterrupt:
        sys.exit(130)
