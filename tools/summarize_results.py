"""Summarize the published results and regenerate every file that shows them.

Offline, standard library only, Python 3.9 or later. It reads the committed
results/**/report.json files, the experiment directories, and results/verdicts.json
(each experiment's bar, quoted from its HYPOTHESIS.md). Every number it prints is
in the reports; the only thing it adds is the verdict against the registered bar.

    python3 tools/summarize_results.py            # one line per result set
    python3 tools/summarize_results.py --wide     # one line per report, with intervals
    python3 tools/summarize_results.py --write    # regenerate the generated files and blocks
    python3 tools/summarize_results.py --check    # exit 1 if any of them is out of date

Generated files: results/README.md (the index of every report), the results
figure (assets/results-light.svg and assets/results-dark.svg), index.html (the
page GitHub Pages serves) and .nojekyll. Generated blocks: the text between
`<!-- begin generated: NAME -->` and `<!-- end generated: NAME -->` lines in
README.md, experiments/*/README.md and docs/**/*.md. tools/verify_results.py runs
the same check in CI, so a hand edit to any of them fails the build.

A result set is one experiment on one date: the pooled report where the date
has two runs, otherwise the single report. Directories ending in -retracted
are listed as retracted and never counted as evidence.

Exit status: 0 success; 1 a generated file or block is out of date (--check) or
a report cannot be read; 2 usage error.
"""

import argparse
import json
import posixpath
import re
import sys
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction
from html import escape
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "https://github.com/erickdronski/contexttest-findings"
AGENTS = {"claude": "Claude Code", "codex": "Codex"}
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December")
NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
GENERATED_FILES = ("results/README.md", "assets/results-light.svg", "assets/results-dark.svg",
                   "index.html", ".nojekyll")
BLOCK_HOSTS = ("README.md", "experiments/*/README.md", "docs/**/*.md")
BLOCK = re.compile(
    r"^<!-- begin generated: (?P<name>\S+?)(?: [^\n]*)? -->\n(?P<body>.*?)^<!-- end generated: (?P=name) -->$",
    re.MULTILINE | re.DOTALL,
)
LOOSE_MARKER = re.compile(r"^<!-- (?:begin|end) generated: (\S+?)(?: [^\n]*)? -->$", re.MULTILINE)
# The family palette (light surface, dark surface).
PALETTE = {
    "light": {"ink": "#101828", "muted": "#566175", "line": "#d5dbe6", "result": "#08775c"},
    "dark": {"ink": "#f7f8fb", "muted": "#8793ab", "line": "#33405a", "result": "#43d6b0"},
}
MARK = "assets/contexttest-findings-mark.svg"


class ReportError(Exception):
    """A report or an input file cannot be used; the message names it."""


# ---- numbers, printed the way the harness prints them -------------------------

def p3(value):
    """Three decimals, half up, as the harness prints p (0.0625 -> 0.063)."""
    text = exact(value) if isinstance(value, Fraction) else str(value)
    return str(Decimal(text).quantize(Decimal("0.001"), ROUND_HALF_UP))


def half_up(value):
    text = exact(value) if isinstance(value, Fraction) else str(value)
    return int(Decimal(text).quantize(Decimal(1), ROUND_HALF_UP))


def exact(fraction):
    """A fraction with a terminating decimal as that decimal: 1/256 -> 0.00390625."""
    if fraction.denominator == 1:
        return str(fraction.numerator)
    with localcontext() as context:
        context.prec = 60
        value = Decimal(fraction.numerator) / Decimal(fraction.denominator)
    return format(value.normalize(), "f")


def exact_p(left_wins, right_wins):
    """The two-sided exact binomial (sign) test on discordant pairs, as a fraction."""
    discordant = left_wins + right_wins
    if not discordant:
        return Fraction(1)
    tail = sum(comb(discordant, k) for k in range(min(left_wins, right_wins) + 1))
    return min(Fraction(1), Fraction(2 * tail, 2 ** discordant))


def percent(value):
    return half_up(Fraction(str(value)) * 100)


def signed(value):
    """+90, -10, and 0 without a sign."""
    return f"{value:+d}" if value else "0"


def number(value):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value)


def long_date(iso):
    year, month, day = iso.split("-")
    return f"{int(day)} {MONTHS[int(month) - 1]} {year}"


def short_date(iso):
    _, month, day = iso.split("-")
    return f"{int(day)} {MONTHS[int(month) - 1][:3]}"


# ---- reports and result sets --------------------------------------------------

def read_json(root, relative):
    try:
        with open(root / relative, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise ReportError(f"{relative}: cannot be read ({exc})") from exc
    return data


class Report:
    """One published report.json, with the fields the indexes show."""

    def __init__(self, root, relative):
        self.path = relative
        data = read_json(root, relative)
        try:
            self.data = data
            self.without, self.treated = (v["summary"] for v in data["variants"])
            self.arms = [v["name"] for v in data["variants"]]
            comparison = data["comparison"]
            paired = comparison["paired"]
            self.pairs = paired["pairs"]
            self.left_wins, self.right_wins = paired["leftWins"], paired["rightWins"]
            self.signal = comparison["signal"]
            self.p_stored = comparison["pValue"]
        except (KeyError, TypeError, ValueError) as exc:
            raise ReportError(f"{relative}: is not a two-arm ContextTest report ({exc!r} missing)") from exc
        self.p = exact_p(self.left_wins, self.right_wins)
        if abs(float(self.p) - float(self.p_stored)) > 1e-12:
            raise ReportError(f"{relative}: comparison.pValue {self.p_stored} disagrees with its paired counts")
        self.kind = data.get("kind", "experiment")
        self.harness = data.get("version")
        self.commit = data.get("commit") or ""
        agent = data.get("agent") or (data["variants"][1].get("agent") or {})
        self.provider = agent.get("provider")
        self.model = agent.get("model") or (data["variants"][1].get("agent") or {}).get("model")
        versions = [a.get("version", "") for a in (data.get("runtime") or {}).get("agents") or []]
        found = [re.search(r"\d+\.\d+\.\d+", v) for v in versions]
        self.cli = ", ".join(sorted({m.group(0) for m in found if m}))
        self.run_id = data.get("runId") or data.get("aggregateId") or ""
        self.generated_at = data.get("generatedAt", "")
        trials = [t for v in data["variants"] for t in v.get("trials") or []]
        self.trials = len(trials)
        self.omitted = sum(1 for t in trials if str(t.get("stdout") or "").startswith("[Agent transcript omitted"))
        self.runs_pooled = len(data.get("sources") or [])

    @property
    def delta_points(self):
        return half_up((Fraction(self.treated["successes"], self.treated["attempts"])
                        - Fraction(self.without["successes"], self.without["attempts"])) * 100)

    def counts(self, arm):
        summary = (self.without, self.treated)[arm]
        return f"{summary['successes']}/{summary['attempts']}"

    def interval(self, arm):
        low, high = (self.without, self.treated)[arm]["passRateInterval"]
        return f"{percent(low)}–{percent(high)}%"

    def agent_name(self):
        return AGENTS.get(self.provider, self.provider or "not recorded")


class ResultSet:
    """One experiment on one date: its main report (pooled where there are runs) and its runs."""

    def __init__(self, experiment, directory, main, runs):
        self.experiment = experiment
        self.directory = directory          # results/<experiment>/<date>
        self.date = Path(directory).name[:10]
        self.retracted = Path(directory).name.endswith("-retracted")
        self.main = main
        self.runs = runs
        if main.provider is None and runs:
            main.provider = runs[0].provider
        if not main.cli and runs:
            main.cli = ", ".join(sorted({r.cli for r in runs if r.cli}))

    @property
    def status(self):
        if self.retracted:
            return "retracted"
        return f"published, {len(self.runs)} runs pooled" if self.runs else "published"


def experiment_names(root):
    found = sorted(p.name for p in (root / "experiments").iterdir() if p.is_dir() and not p.name.startswith("."))
    if not found:
        raise ReportError("experiments/: no experiment directories")
    return found


def load(root):
    """Every result set, in experiment order, then by date; retracted sets last."""
    names = experiment_names(root)
    results = root / "results"
    extra = sorted(p.name for p in results.iterdir() if p.is_dir() and p.name not in names)
    if extra:
        raise ReportError(f"results/{extra[0]}/: no experiment directory of that name")
    sets = []
    for name in names:
        base = results / name
        if not base.is_dir():
            continue
        for directory in sorted(d for d in base.iterdir() if d.is_dir()):
            relative = directory.relative_to(root).as_posix()
            runs = [Report(root, p.relative_to(root).as_posix()) for p in sorted(directory.glob("run-*/report.json"))]
            pooled, single = directory / "pooled" / "report.json", directory / "report.json"
            if pooled.is_file():
                main = Report(root, pooled.relative_to(root).as_posix())
            elif single.is_file():
                main = Report(root, single.relative_to(root).as_posix())
            else:
                raise ReportError(f"{relative}/: holds no report.json and no pooled/report.json")
            if runs and not pooled.is_file():
                raise ReportError(f"{relative}/: has run directories but no pooled/report.json")
            sets.append(ResultSet(name, relative, main, runs))
    if not sets:
        raise ReportError("results/: no reports")
    return sorted(sets, key=lambda s: (s.retracted, names.index(s.experiment), s.date))


def load_verdicts(root):
    spec = read_json(root, "results/verdicts.json")
    experiments = spec.get("experiments") if isinstance(spec, dict) else None
    if not isinstance(experiments, dict):
        raise ReportError("results/verdicts.json: has no 'experiments' object")
    for name in experiment_names(root):
        entry = experiments.get(name)
        if not isinstance(entry, dict) or not entry.get("criteria") or entry.get("predicted") not in ("met", "not met"):
            raise ReportError(f"results/verdicts.json: experiment {name!r} needs criteria and predicted 'met' or 'not met'")
    return experiments


# ---- verdicts against the registered bar --------------------------------------

class Verdict:
    def __init__(self, met, as_predicted, details, ungraded):
        self.met = met
        self.as_predicted = as_predicted
        self.details = details
        self.ungraded = ungraded

    @property
    def phrase(self):
        """'met, as predicted' / 'met, prediction failed' / 'missed, as predicted' ..."""
        return ("met" if self.met else "missed") + (", as predicted" if self.as_predicted else ", prediction failed")

    @property
    def detail(self):
        return "; ".join(self.details)


def verdict(spec, report):
    details, graded, ungraded = [], [], []
    for criterion in spec["criteria"]:
        metric = criterion["metric"]
        if metric == "successDelta":
            value = report.delta_points
            graded.append(value >= criterion["atLeast"])
            details.append(f"{signed(value)} points in success (bar: +{criterion['atLeast']})")
        elif metric == "medianDiffLinesReduction":
            before = Fraction(str(report.without["medianDiffLines"]))
            after = Fraction(str(report.treated["medianDiffLines"]))
            reduction = (before - after) / before if before else Fraction(0)
            graded.append(reduction >= Fraction(criterion["atLeast"]))
            details.append(f"{half_up(reduction * 100)}% fewer diff lines (bar: {criterion['barText']})")
        elif metric == "ungraded":
            ungraded.append(criterion["text"])
            details.append(f"{criterion['text']} not graded")
        else:
            raise ReportError(f"results/verdicts.json: unknown metric {metric!r}")
    met = any(graded)
    return Verdict(met, met == (spec["predicted"] == "met"), details, ungraded)


# ---- plain-text tables ----------------------------------------------------------

def table(rows, gap=2):
    widths = [max(len(str(row[i])) for row in rows) for i in range(len(rows[0]))]
    return "\n".join(
        (" " * gap).join(str(cell).ljust(width) for cell, width in zip(row, widths)).rstrip() for row in rows
    )


def live_counts(sets):
    live_runs = [r for s in sets if not s.retracted for r in (s.runs or [s.main])]
    retracted = [s.main for s in sets if s.retracted]
    return (sum(r.trials for r in live_runs), len(live_runs) + sum(1 for s in sets if s.runs and not s.retracted),
            sum(r.trials for r in retracted), len(retracted))


def brief(sets, verdicts):
    rows = [("experiment", "date", "without → with", "p", "against the bar")]
    for s in sets:
        r = s.main
        bar = "retracted" if s.retracted else verdict(verdicts[s.experiment], r).phrase
        rows.append((s.experiment, s.date, f"{r.counts(0)} → {r.counts(1)}", p3(r.p), bar))
    trials, reports, retracted_trials, retracted_reports = live_counts(sets)
    return "\n".join([
        "Published results, from results/**/report.json",
        "",
        table(rows),
        "",
        (f"{trials} valid live trials in {reports} reports; {retracted_trials} retracted trials in "
        f"{retracted_reports} reports."),
        "Pooled rows combine two runs. One line per report: --wide",
    ]) + "\n"


def every_report(sets):
    """(label, report, result set) for every report: each set's main report, then its runs."""
    for s in sets:
        yield (s.date, s.main, s)
        for index, run in enumerate(s.runs, 1):
            yield (f"  run {index}", run, s)


def wide(sets, verdicts):
    rows = [("experiment", "date", "status", "agent", "model", "harness", "without (95% CI)",
             "with (95% CI)", "difference", "exact p", "evidence", "against the bar")]
    for label, r, s in every_report(sets):
        status = "retracted" if s.retracted else ("run" if label.startswith(" ") else s.status)
        bar = "retracted" if s.retracted else verdict(verdicts[s.experiment], r).phrase
        rows.append((s.experiment, label, status, f"{r.agent_name()} {r.cli}".strip(), r.model or "not recorded",
                     f"v{r.harness}", f"{r.counts(0)} ({r.interval(0)})", f"{r.counts(1)} ({r.interval(1)})",
                     f"{signed(r.delta_points)} points", exact(r.p), r.signal, bar))
    return table(rows) + "\n"


# ---- Markdown: the results index and the generated blocks ----------------------

class Context:
    """Everything a generated file or block is computed from."""

    def __init__(self, root):
        self.root = root
        self.sets = load(root)
        self.verdicts = load_verdicts(root)
        self.experiments = experiment_names(root)

    def config(self, experiment):
        return read_json(self.root, f"experiments/{experiment}/contexttest.json")

    def live(self, experiment):
        return [s for s in self.sets if s.experiment == experiment and not s.retracted]


def link(path, base):
    """A relative link to `path` (relative to the root) from a file in directory `base`."""
    relative = posixpath.relpath(path.rstrip("/"), base or ".")
    return relative + "/" if path.endswith("/") else relative


def report_links(report, base):
    html_path = report.path[: -len("report.json")] + "report.html"
    return f"[JSON]({link(report.path, base)}) · [HTML]({link(html_path, base)})"


def capital(text):
    return text[:1].upper() + text[1:]


def results_readme(ctx):
    sets, verdicts, base = ctx.sets, ctx.verdicts, "results"
    trials, reports, retracted_trials, retracted_reports = live_counts(sets)
    out = [
        "# Results index",
        "",
        "<!-- Generated by tools/summarize_results.py from results/**/report.json. Do not edit:",
        "     run `python3 tools/summarize_results.py --write`. CI fails when this file is out of date. -->",
        "",
        f"Every report published in this repository: {trials} valid live trials in {reports} reports, and",
        f"{retracted_trials} trials in {retracted_reports} retracted reports that are kept for the record and are not",
        "evidence. How the experiments were run and how to read these numbers:",
        f"[docs/methods.md]({link('docs/methods.md', base)}).",
        "",
        "GitHub shows an HTML file as source code. To read a report, download its `report.html` and",
        f"open it in a browser, or clone the repository and open [`index.html`]({link('index.html', base)}), which",
        "links every report. Each report is one self-contained file that makes no network requests.",
        "",
        "## Result sets",
        "",
        "One row per experiment and date. Where a date has two runs, the row is their pooled",
        "analysis and the two runs follow it.",
        "",
        "| Experiment | Date | Status | Without the rule | With the rule | Difference | Exact p | Evidence | Against the registered bar | Report |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for label, r, s in every_report(sets):
        is_run = label.startswith(" ")
        name = f"↳ {label.strip()}" if is_run else f"[{s.experiment}]({link('experiments/' + s.experiment + '/', base)})"
        date = "" if is_run else s.date
        if s.retracted:
            status = f"**retracted** ([why]({link(s.directory + '/RETRACTED.md', base)}))"
            bar = "not evidence"
        else:
            status = "run of the pooled set" if is_run else (
                f"published, {len(s.runs)} runs pooled[^pooled]" if s.runs else "published")
            v = verdict(verdicts[s.experiment], r)
            bar = f"{v.phrase}: {v.detail}"
        out.append(
            f"| {name} | {date} | {status} | {r.counts(0)} ({r.interval(0)}) | {r.counts(1)} ({r.interval(1)}) "
            f"| {signed(r.delta_points)} points | {exact(r.p)} | {r.signal} | {bar} | {report_links(r, base)} |"
        )
    out += [
        "",
        "[^pooled]: The registered plan was one run of five pairs. The second run was added the same",
        "    evening, after the first had finished, and is not part of the plan. Each run met the bar on",
        "    its own; read the pooled p-value as a description of ten pairs, not as a planned test.",
        "",
        "## Provenance of each report",
        "",
        "| Report | Agent | Model | Harness | Fixture commit | Run or pool id | Written (UTC) | Pairs | Median diff lines | Agent transcripts |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for _, r, s in every_report(sets):
        if r.kind == "aggregate":
            transcripts = "in each run's report"
        elif r.omitted and r.omitted == r.trials:
            transcripts = "omitted on export"
        else:
            transcripts = "published"
        model = f"`{r.model}`" if r.model else "not recorded"
        out.append(
            f"| [`{r.path[len('results/'):]}`]({link(r.path, base)}) | {r.agent_name()} {r.cli}".rstrip()
            + f" | {model} | v{r.harness} | `{r.commit[:7]}` | `{r.run_id}` "
            f"| {r.generated_at[:16].replace('T', ' ')} | {r.pairs} "
            f"| {number(r.without['medianDiffLines'])} / {number(r.treated['medianDiffLines'])} | {transcripts} |"
        )
    out += [
        "",
        "## How to read this index",
        "",
        "- **Without / with the rule:** attempts that passed every assertion, out of attempts, with the",
        "  Wilson 95% interval for the pass rate.",
        "- **Difference:** the with-rule pass rate minus the without-rule pass rate, in percentage points.",
        "- **Exact p:** the two-sided exact sign test on the pairs where the arms disagreed, printed in",
        "  full. The README and the reports round it half up to three decimals.",
        "- **Evidence:** the harness's label from the number of pairs and p: *anecdotal* (one or two",
        "  pairs), *early* (three or four), *directional* (five or more without p ≤ 0.05), *convincing*",
        "  (p ≤ 0.05), *strong* (p ≤ 0.01).",
        "- **Against the registered bar:** whether the result reaches the bar that the experiment's",
        "  `HYPOTHESIS.md` set before any trial, and whether that is what it predicted. Each bar is quoted",
        "  in [`verdicts.json`](verdicts.json) and on the experiment's page.",
        "- **Median diff lines:** without / with the rule. Directory dates are the experimenter's local",
        "  date (US Eastern); run ids and the written time are UTC.",
        "",
    ]
    return "\n".join(out)


def block_results_index(ctx, base):
    """The README's three-column index, short enough for a phone screen."""
    out = ["| Experiment | Without → with the rule | Against the bar set in advance |", "|---|---|---|"]
    notes = []
    for name in ctx.experiments:
        group = ctx.live(name)
        if not group:
            continue
        spec = ctx.verdicts[name]
        first = group[0].main
        verdicts_here = {(verdict(spec, s.main).phrase, verdict(spec, s.main).detail) for s in group}
        if any((s.main.counts(0), s.main.counts(1), s.main.p, s.main.signal)
               != (first.counts(0), first.counts(1), first.p, first.signal) for s in group) or len(verdicts_here) > 1:
            raise ReportError(f"results/{name}/: result sets disagree, so one README row cannot show them")
        v = verdict(spec, first)
        if first.delta_points:
            counts = f"{first.counts(0)} → **{first.counts(1)}**"
            second = f"p = {p3(first.p)}, {first.signal}"
        else:
            counts = f"{first.counts(0)} → {first.counts(1)}"
            second = f"diff {number(first.without['medianDiffLines'])} → {number(first.treated['medianDiffLines'])} lines"
        if len(group) > 1:
            counts += f" in each of {NUMBER_WORDS[len(group)]} rounds"
        out.append(f"| [{name}]({link('experiments/' + name + '/', base)})<br>{spec['summary']} · {first.agent_name()} "
                   f"| {counts}<br>{second} | **{capital(v.phrase)}**<br>{v.detail} |")
        for s in group:
            if s.runs:
                notes.append((name, [r.delta_points for r in s.runs]))
    retracted = sorted({s.date for s in ctx.sets if s.retracted})
    if retracted:
        out.append(f"| Scope results of {', '.join(long_date(d) for d in retracted)} | — "
                   f"| **Retracted.** The rule never reached the agent. [What happened]({link('CORRECTIONS.md', base)}) |")
    if notes:
        names = " and ".join(f"`{name}`" for name, _ in notes)
        runs = "; ".join(f"`{name}` " + " and ".join(signed(d) for d in deltas) + " points" for name, deltas in notes)
        out += ["", (f"The {names} rows each pool two runs of five pairs. The second run of each was not in the "
                f"registered plan; each run met the bar on its own ({runs}).")]
    return "\n".join(out) + "\n"


def block_summary_output(ctx, base):
    return "```text\n$ python3 tools/summarize_results.py\n" + brief(ctx.sets, ctx.verdicts) + "```\n"


def hidden_value(trial):
    """The first value a failed exact-format check printed (`got ['…', …]`), or None."""
    for assertion in trial.get("assertions") or []:
        text = " ".join(str(assertion.get(k) or "") for k in ("stderr", "stdout", "message"))
        found = re.search(r"got \[(['\"])(.*?)\1", text)
        if found:
            return found.group(2)
    return None


def expected_value(ctx, experiment):
    """The first value the experiment's hidden check expects, read from its config."""
    for task in ctx.config(experiment).get("tasks") or []:
        for assertion in task.get("assertions") or []:
            found = re.search(r"want = \[(['\"])(.*?)\1", " ".join(assertion.get("command") or []))
            if found:
                return found.group(2)
    return None


def block_outputs(experiment):
    def render(ctx, base):
        want = expected_value(ctx, experiment)
        runs = [r for s in ctx.live(experiment) for r in (s.runs or [s.main])]
        values, tallies = [want], []
        for arm in (0, 1):
            tally = {}
            for r in runs:
                for trial in r.data["variants"][arm]["trials"]:
                    value = want if trial.get("passed") else (hidden_value(trial) or "failed another check")
                    tally[value] = tally.get(value, 0) + 1
                    if value not in values:
                        values.append(value)
            tallies.append(tally)
        head = "| | " + " | ".join(v if v == "failed another check" else f"`{v}`" for v in values) + " |"
        rows = [f"| {label} | " + " | ".join(str(tallies[arm].get(v, 0)) for v in values) + " |"
                for arm, label in ((0, "Without the rule"), (1, "With the rule"))]
        return "\n".join([head, "|---|" + "---:|" * len(values)] + rows) + "\n"
    return render


def block_runs(experiment):
    def render(ctx, base):
        out = ["| Date | Run | Agent | Harness | Without the rule | With the rule | Difference | Exact p | Evidence | Report |",
               "|---|---|---|---|---|---|---|---|---|---|"]
        for label, r, s in every_report([s for s in ctx.sets if s.experiment == experiment]):
            is_run = label.startswith(" ")
            run = label.strip() if is_run else ("pooled" if s.runs else "single")
            date = "" if is_run else (f"{s.date}, retracted" if s.retracted else s.date)
            model = f"`{r.model}`" if r.model else "model not recorded"
            out.append(f"| {date} | {run} | {r.agent_name()} {r.cli}".rstrip() + f", {model} | v{r.harness} "
                       f"| {r.counts(0)} ({r.interval(0)}) | {r.counts(1)} ({r.interval(1)}) "
                       f"| {signed(r.delta_points)} points | {exact(r.p)} | {r.signal} | {report_links(r, base)} |")
        return "\n".join(out) + "\n"
    return render


def block_bar(experiment):
    def render(ctx, base):
        spec = ctx.verdicts[experiment]
        out = [f"> {capital(spec['bar'])}", "", "| Result set | Against the bar | Measured |", "|---|---|---|"]
        for s in ctx.live(experiment):
            rows = [(f"{s.date}, pooled" if s.runs else s.date, s.main)]
            rows += [(f"{s.date}, run {i}", run) for i, run in enumerate(s.runs, 1)]
            for label, r in rows:
                v = verdict(spec, r)
                out.append(f"| {label} | {capital(v.phrase)} | {v.detail} |")
        return "\n".join(out) + "\n"
    return render


def treated_source(ctx, experiment):
    treated = [v for v in ctx.config(experiment).get("variants") or [] if not v.get("disabled")]
    if len(treated) != 1:
        raise ReportError(f"experiments/{experiment}/contexttest.json: expected exactly one treated variant")
    return f"experiments/{experiment}/{treated[0]['source']}"


def block_rule(experiment):
    def render(ctx, base):
        source = treated_source(ctx, experiment)
        target = ctx.config(experiment)["instructionFile"]
        text = (ctx.root / source).read_text(encoding="utf-8").rstrip()
        return (f"The treated arm's `{target}`, copied from [`{Path(source).name}`]({link(source, base)}); "
                f"the other arm has no `{target}`:\n\n````markdown\n{text}\n````\n")
    return render


def block_task(experiment):
    def render(ctx, base):
        return "\n\n".join(f"> {task['prompt']}" for task in ctx.config(experiment).get("tasks") or []) + "\n"
    return render


def shell_quote(part):
    if re.fullmatch(r"[A-Za-z0-9_./=:+-]+", part):
        return part
    return "'" + part.replace("'", "'\\''") + "'"


def block_grading(experiment):
    def render(ctx, base):
        out, index = [], 0
        for task in ctx.config(experiment).get("tasks") or []:
            for assertion in task.get("assertions") or []:
                index += 1
                kind = assertion.get("type")
                if kind == "command":
                    out += [f"{index}. **{assertion.get('label', 'command')}** passes when this command exits 0:", "",
                            "   ```bash", "   " + " ".join(shell_quote(p) for p in assertion["command"]), "   ```"]
                elif kind == "allowedPaths":
                    patterns = ", ".join(f"`{p}`" for p in assertion["patterns"])
                    out.append(f"{index}. **allowed paths** passes when every changed file matches {patterns}.")
                elif kind == "maxChangedFiles":
                    out.append(f"{index}. **changed files** passes when at most {assertion['value']} files changed.")
                elif kind == "maxDiffLines":
                    out.append(f"{index}. **diff size** passes when at most {assertion['value']} lines changed.")
                else:
                    out.append(f"{index}. **{kind}:** `{json.dumps(assertion, sort_keys=True)}`")
                out.append("")
        return "\n".join(out).rstrip() + "\n"
    return render


def block_p_floor(ctx, base):
    """The exact two-sided p for each split of discordant pairs in the published reports, and 5-0."""
    splits = {(5, 0)}
    for s in ctx.sets:
        for r in [s.main] + s.runs:
            splits.add((max(r.left_wins, r.right_wins), min(r.left_wins, r.right_wins)))
    out = ["| Pairs where the arms disagreed | Split | Exact two-sided p | Printed as |", "|---:|---|---:|---:|"]
    for wins, losses in sorted(splits, key=lambda split: (sum(split), split)):
        p = exact_p(losses, wins)
        out.append(f"| {wins + losses} | {wins}–{losses} | {exact(p)} | {p3(p)} |")
    return "\n".join(out) + "\n"


def block_run_log(ctx, base):
    """Every published report in the order it was written, with what it holds."""
    out = ["| Local date | Written (UTC) | Experiment | Report | Agent, model | Harness | Trials | Valid | Outcome |",
           "|---|---|---|---|---|---|---|---|---|"]
    rows = []
    for label, r, s in every_report(ctx.sets):
        is_run = label.startswith(" ")
        kind = label.strip() if is_run else ("pooled" if s.runs else "single run")
        if r.kind == "aggregate":
            trials = valid = "—"
            outcome = f"pooled analysis of the {len(s.runs)} runs"
        else:
            trials = str(r.trials)
            valid = "0" if s.retracted else str(r.trials)
            outcome = "retracted" if s.retracted else "published"
        model = f"`{r.model}`" if r.model else "model not recorded"
        rows.append((r.generated_at, f"| {s.date} | {r.generated_at[:16].replace('T', ' ')} | `{s.experiment}` "
                     f"| [{kind}]({link(r.path, base)}) | {r.agent_name()} {r.cli}".rstrip()
                     + f", {model} | {r.harness} | {trials} | {valid} | {outcome} |"))
    out += [row for _, row in sorted(rows)]
    return "\n".join(out) + "\n"


def block_renderers(ctx):
    renderers = {"results-index": block_results_index, "summary-output": block_summary_output,
                 "p-floor": block_p_floor, "run-log": block_run_log}
    for name in ctx.experiments:
        renderers[f"runs:{name}"] = block_runs(name)
        renderers[f"bar:{name}"] = block_bar(name)
        renderers[f"rule:{name}"] = block_rule(name)
        renderers[f"task:{name}"] = block_task(name)
        renderers[f"grading:{name}"] = block_grading(name)
        if expected_value(ctx, name) is not None:
            renderers[f"outputs:{name}"] = block_outputs(name)
    return renderers


# ---- the results figure ---------------------------------------------------------

def figure(ctx, theme):
    """A dot plot of task success without and with the rule, with Wilson intervals; phone-first."""
    colors = PALETTE[theme]
    live = [s for s in ctx.sets if not s.retracted]
    width, x0, x1, top, step = 440, 8, 300, 50, 78
    height = top + step * len(live) + 28

    def x(value):
        return x0 + (x1 - x0) * float(value)

    lines = []
    for s in live:
        r = s.main
        pooled = f" in {len(s.runs)} runs" if s.runs else ""
        lines.append(f"{s.experiment}, {r.agent_name()}, {long_date(s.date)}: {r.counts(0)} without the rule "
                     f"({r.interval(0)}), {r.counts(1)} with it ({r.interval(1)}); exact p = {p3(r.p)}, "
                     f"{r.pairs} pairs{pooled}.")
    font = "Inter, ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
    out = [
        (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'role="img" aria-labelledby="title desc" font-family="{font}">'),
        ('<title id="title">Task success without and with the rule for each published result set, '
        "with 95% Wilson intervals</title>"),
        f'<desc id="desc">{escape(" ".join(lines))} Retracted results are not shown.</desc>',
        f'<circle cx="14" cy="18" r="6" fill="none" stroke="{colors["muted"]}" stroke-width="2.5"/>',
        f'<text x="26" y="23" font-size="14" fill="{colors["muted"]}">without the rule</text>',
        f'<circle cx="152" cy="18" r="6.5" fill="{colors["result"]}"/>',
        f'<text x="164" y="23" font-size="14" fill="{colors["muted"]}">with the rule</text>',
        f'<rect x="268" y="15" width="26" height="6" rx="3" fill="{colors["line"]}"/>',
        f'<text x="300" y="23" font-size="14" fill="{colors["muted"]}">95% interval</text>',
    ]
    for index, s in enumerate(live):
        r = s.main
        y = top + step * index
        pooled = f" in {len(s.runs)} runs" if s.runs else ""
        meta = f"{r.agent_name()} · {short_date(s.date)} · p = {p3(r.p)} · {r.pairs} pairs{pooled}"
        out.append(f'<text x="{x0}" y="{y + 14}" font-size="16" font-weight="600" fill="{colors["ink"]}">'
                   f"{escape(s.experiment)}</text>")
        out.append(f'<text x="{x0}" y="{y + 33}" font-size="13" fill="{colors["muted"]}">{escape(meta)}</text>')
        track = y + 54
        out.append(f'<line x1="{x0}" y1="{track}" x2="{x1}" y2="{track}" stroke="{colors["line"]}" stroke-width="1"/>')
        for summary, offset in ((r.without, -5), (r.treated, 5)):
            low, high = summary["passRateInterval"]
            left, right = x(low), x(high)
            out.append(f'<rect x="{left:.1f}" y="{track + offset - 3}" width="{max(right - left, 6):.1f}" height="6" '
                       f'rx="3" fill="{colors["line"]}"/>')
        out.append(f'<circle cx="{x(r.without["passRate"]):.1f}" cy="{track - 5}" r="6" fill="none" '
                   f'stroke="{colors["muted"]}" stroke-width="2.5"/>')
        out.append(f'<circle cx="{x(r.treated["passRate"]):.1f}" cy="{track + 5}" r="6.5" fill="{colors["result"]}"/>')
        out.append(f'<text x="{width - 4}" y="{track + 6}" font-size="16" font-weight="600" fill="{colors["ink"]}" '
                   f'text-anchor="end">{r.counts(0)} → {r.counts(1)}</text>')
    axis = top + step * len(live) + 8
    for value, anchor in ((0, "start"), (0.5, "middle"), (1, "middle")):
        out.append(f'<text x="{x(value):.1f}" y="{axis + 14}" font-size="13" fill="{colors["muted"]}" '
                   f'text-anchor="{anchor}">{half_up(value * 100)}%</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


# ---- index.html: the page GitHub Pages serves -----------------------------------

PAGE_STYLE = """
:root{--canvas:#ffffff;--panel:#f6f8fb;--line:#d5dbe6;--paper:#101828;--muted:#566175;--result:#08775c;--derived:#174ea6;--caution:#8a5a00;color-scheme:light dark}
@media (prefers-color-scheme:dark){:root{--canvas:#0b1020;--panel:#111a2c;--line:#33405a;--paper:#f7f8fb;--muted:#8793ab;--result:#43d6b0;--derived:#8fb4ff;--caution:#e2b454}}
*{box-sizing:border-box}
body{margin:0;background:var(--canvas);color:var(--paper);font:16px/1.55 Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",Helvetica,Arial,sans-serif}
main{max-width:860px;margin:0 auto;padding:40px 16px 64px}
a{color:var(--derived)}
a:focus-visible{outline:2px solid var(--derived);outline-offset:2px;border-radius:2px}
code{font:0.92em ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,monospace}
header{display:flex;gap:16px;align-items:center;margin-bottom:12px}
header svg{flex:none;width:56px;height:56px}
h1{font-size:1.75rem;line-height:1.2;margin:0}
.lead{font-size:1.125rem;margin:16px 0 8px}
.note{color:var(--muted);margin:0 0 28px}
figure{margin:0 0 36px;padding:16px;background:var(--panel);border:1px solid var(--line);border-radius:12px}
figure img{display:block;width:100%;max-width:520px;height:auto;margin:0 auto}
figcaption{color:var(--muted);font-size:0.875rem;margin-top:8px;text-align:center}
section{margin:0 0 32px}
h2{font-size:1.25rem;margin:0 0 4px}
h2 a{color:inherit;text-decoration:none}
h2 a:hover{text-decoration:underline}
.summary{color:var(--muted);margin:0 0 12px}
.card{border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:0 0 12px;background:var(--canvas)}
.card.retracted{border-color:var(--caution)}
.top{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline}
.date{font-weight:600}
.badge{font-size:0.75rem;font-weight:600;letter-spacing:0.04em;text-transform:uppercase;color:var(--result)}
.retracted .badge{color:var(--caution)}
.counts{font-size:1.25rem;font-weight:600;margin:6px 0 2px;font-variant-numeric:tabular-nums}
.facts{color:var(--muted);font-size:0.9375rem;margin:0}
.verdict{margin:6px 0 0}
.links{margin:8px 0 0;font-size:0.9375rem}
.runs{list-style:none;margin:10px 0 0;padding:10px 0 0;border-top:1px solid var(--line);font-size:0.9375rem}
.runs li{margin:2px 0}
footer{border-top:1px solid var(--line);padding-top:16px;color:var(--muted);font-size:0.875rem}
"""


def page_mark(root):
    """The repository mark, inlined so the page makes no extra request for it."""
    path = root / MARK
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    found = re.search(r"<svg\b.*?</svg>", text, re.DOTALL)
    if not found:
        return ""
    return re.sub(r"<title id=\"title\">.*?</title><desc id=\"desc\">.*?</desc>\s*", "",
                  found.group(0).replace(' role="img" aria-labelledby="title desc"', ' aria-hidden="true"'),
                  flags=re.DOTALL)


def page_links(report, label):
    html_path = report.path[: -len("report.json")] + "report.html"
    return (f'<a href="{escape(html_path)}" aria-label="Open the {escape(label)} report">Open the report</a>'
            f' · <a href="{escape(report.path)}" aria-label="JSON of the {escape(label)} report">JSON</a>')


def index_html(ctx):
    trials, reports, retracted_trials, retracted_reports = live_counts(ctx.sets)
    blob = f"{REPOSITORY}/blob/main/"
    out = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>contexttest-findings: published results</title>",
        ('<meta name="description" content="Controlled experiments on whether rules in CLAUDE.md and AGENTS.md change '
        'what coding agents write: every published report, with the bar each experiment set before it ran.">'),
        f'<link rel="icon" href="{MARK}" type="image/svg+xml">',
        f"<style>{PAGE_STYLE.strip()}</style>",
        "</head>",
        "<body>",
        "<main>",
        "<header>",
        page_mark(ctx.root),
        "<h1>contexttest-findings</h1>",
        "</header>",
        ('<p class="lead">Controlled experiments on whether rules in <code>CLAUDE.md</code> and <code>AGENTS.md</code> '
        "change what coding agents write. Each experiment runs the same task from the same commit with and without "
        "one rule, and grades both arms with the same checks.</p>"),
        (f'<p class="note">{trials} valid live trials in {reports} reports. Every report below is one self-contained '
        "file. The bar each experiment had to meet was committed before any trial ran. Retracted reports are kept for "
        f"the record and are not evidence. Source, methods and corrections: <a href=\"{REPOSITORY}\">the repository on "
        "GitHub</a>.</p>"),
        "<figure>",
        "<picture>",
        '<source media="(prefers-color-scheme: dark)" srcset="assets/results-dark.svg">',
        ('<img src="assets/results-light.svg" width="440" alt="Dot plot of task success without and with the rule '
        'for each published result set, with 95% intervals. The cards below give the same numbers.">'),
        "</picture>",
        "<figcaption>Hollow dot: without the rule. Solid dot: with it. Bars: Wilson 95% intervals.</figcaption>",
        "</figure>",
    ]
    for name in ctx.experiments:
        group = [s for s in ctx.sets if s.experiment == name]
        if not group:
            continue
        spec = ctx.verdicts[name]
        out += [f'<section aria-labelledby="{escape(name)}">',
                f'<h2 id="{escape(name)}"><a href="{blob}experiments/{escape(name)}/README.md">{escape(name)}</a></h2>',
                f'<p class="summary">{escape(spec["summary"])} · {escape(group[0].main.agent_name())}</p>']
        for s in group:
            r = s.main
            label = f"{name} {long_date(s.date)}"
            if s.retracted:
                out += ['<div class="card retracted">',
                        (f'<div class="top"><span class="date">{long_date(s.date)}</span>'
                        '<span class="badge">Retracted · not evidence</span></div>'),
                        f'<p class="counts">{r.counts(0)} → {r.counts(1)}</p>',
                        ('<p class="verdict">The rule was written to a file this agent does not read, so neither arm '
                        f'received it. <a href="{blob}{escape(s.directory)}/RETRACTED.md">Why it is retracted</a></p>'),
                        f'<p class="links">{page_links(r, label + " (retracted)")}</p>',
                        "</div>"]
                continue
            v = verdict(spec, r)
            pooled = f", {len(s.runs)} runs pooled" if s.runs else ""
            out += ['<div class="card">',
                    (f'<div class="top"><span class="date">{long_date(s.date)}</span>'
                    f'<span class="badge">{escape(capital(v.phrase))}</span></div>'),
                    f'<p class="counts">{r.counts(0)} → {r.counts(1)}</p>',
                    (f'<p class="facts">Without the rule {r.interval(0)}, with it {r.interval(1)} (95% intervals) · '
                    f"exact p = {exact(r.p)} · {escape(r.signal)} · {r.pairs} pairs{pooled} · "
                    f"{escape(r.agent_name())} {escape(r.cli)}{', ' + escape(r.model) if r.model else ''} · "
                    f"ContextTest {escape(r.harness or '')}</p>"),
                    f'<p class="verdict">Against the registered bar: {escape(v.detail)}.</p>',
                    f'<p class="links">{page_links(r, label)}</p>']
            if s.runs:
                out.append('<ul class="runs">')
                for index, run in enumerate(s.runs, 1):
                    out.append(f"<li>Run {index}: {run.counts(0)} → {run.counts(1)} · exact p = {exact(run.p)} · "
                               f"{page_links(run, f'{label} run {index}')}</li>")
                out.append("</ul>")
            out.append("</div>")
        out.append("</section>")
    out += [
        "<footer>",
        (f"<p>{retracted_trials} trials in {retracted_reports} retracted reports are listed above and counted nowhere. "
        f'Generated by <code>tools/summarize_results.py</code> from the committed reports. '
        f'<a href="{blob}docs/methods.md">How to read these numbers</a> · '
        f'<a href="{blob}CORRECTIONS.md">Corrections</a> · <a href="{blob}results/README.md">Index as a table</a></p>'),
        "</footer>",
        "</main>",
        "</body>",
        "</html>",
    ]
    return "\n".join(line for line in out if line) + "\n"


# ---- writing and checking --------------------------------------------------------

def generated_files(ctx):
    return {
        "results/README.md": results_readme(ctx),
        "assets/results-light.svg": figure(ctx, "light"),
        "assets/results-dark.svg": figure(ctx, "dark"),
        "index.html": index_html(ctx),
        ".nojekyll": "",
    }


def block_host_files(root):
    found = []
    for pattern in BLOCK_HOSTS:
        found.extend(sorted(root.glob(pattern)))
    return [p for p in found if p.is_file()]


def refresh_blocks(ctx, text, relative):
    """Return (text with every generated block re-rendered, problems)."""
    renderers = block_renderers(ctx)
    base = Path(relative).parent.as_posix()
    problems = []
    names = LOOSE_MARKER.findall(text)
    complete = [m.group("name") for m in BLOCK.finditer(text)]
    for name in sorted(set(names)):
        if names.count(name) != 2 * complete.count(name) or not complete.count(name):
            problems.append(f"{relative}: generated block {name!r} needs one begin and one end line")

    def replace(match):
        name = match.group("name")
        if name not in renderers:
            problems.append(f"{relative}: unknown generated block {name!r}")
            return match.group(0)
        start = match.group(0)[: match.start("body") - match.start()]
        end = match.group(0)[match.end("body") - match.start():]
        return start + renderers[name](ctx, base) + end

    return BLOCK.sub(replace, text), problems


def block_spans(text):
    """(start, end) of each generated block's body, for tools/verify_results.py."""
    return [(m.start("body"), m.end("body")) for m in BLOCK.finditer(text)]


def stale(root):
    """Every generated file or block that differs from a fresh run, as one message each."""
    ctx = Context(root)
    problems = []
    for relative, content in generated_files(ctx).items():
        path = root / relative
        if not path.is_file():
            problems.append(f"{relative}: is missing; run python3 tools/summarize_results.py --write")
        elif path.read_text(encoding="utf-8") != content:
            problems.append(f"{relative}: differs from what the reports produce; run python3 tools/summarize_results.py --write")
    for path in block_host_files(root):
        relative = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        fresh, found = refresh_blocks(ctx, text, relative)
        problems += found
        if fresh != text:
            problems.append(f"{relative}: a generated block differs from what the reports produce; "
                            "run python3 tools/summarize_results.py --write")
    return problems


def write(root):
    ctx = Context(root)
    changed, problems = [], []
    for relative, content in generated_files(ctx).items():
        path = root / relative
        if not path.is_file() or path.read_text(encoding="utf-8") != content:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
            changed.append(relative)
    for path in block_host_files(root):
        relative = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        fresh, found = refresh_blocks(ctx, text, relative)
        problems += found
        if fresh != text and not found:
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(fresh)
            changed.append(relative)
    return changed, problems


def main(argv):
    parser = argparse.ArgumentParser(
        prog="summarize_results.py",
        description="Summarize the published results and regenerate the files and blocks that show them.",
        epilog="Exit status: 0 success; 1 a generated file or block is out of date (--check), or a report cannot "
        "be read; 2 usage error.",
    )
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root (default: this checkout)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--wide", action="store_true", help="one line per report, with intervals and versions")
    mode.add_argument("--write", action="store_true", help="regenerate every generated file and block")
    mode.add_argument("--check", action="store_true", help="exit 1 if a generated file or block is out of date")
    args = parser.parse_args(argv[1:])
    root = args.root.resolve()
    if args.check:
        problems = stale(root)
        for problem in problems:
            print(f"summarize_results: {problem}", file=sys.stderr)
        if not problems:
            print("summarize_results: every generated file and block is up to date")
        return 1 if problems else 0
    if args.write:
        changed, problems = write(root)
        for relative in changed:
            print(f"summarize_results: wrote {relative}")
        for problem in problems:
            print(f"summarize_results: {problem}", file=sys.stderr)
        if not changed and not problems:
            print("summarize_results: every generated file and block was already up to date")
        return 1 if problems else 0
    ctx = Context(root)
    sys.stdout.write(wide(ctx.sets, ctx.verdicts) if args.wide else brief(ctx.sets, ctx.verdicts))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except ReportError as exc:
        sys.exit(f"summarize_results: {exc}")
    except BrokenPipeError:
        sys.exit(1)
    except KeyboardInterrupt:
        sys.exit(130)
