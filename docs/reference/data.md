# Data reference

Where everything is, what the published files contain, and what changed when a
report was published.

## Repository layout

```text
experiments/<name>/
  README.md               the experiment's page: question, rule, task, grading, runs
  HYPOTHESIS.md           the prediction and its bar, committed before any trial
  contexttest.json        the experiment: agent, model, task prompt, assertions
  CLAUDE.candidate.md     the rule under test (AGENTS.candidate.md for Codex)
  fixture/                the code the agent edits, and the tests it can read
results/
  README.md               the index of every report (generated)
  verdicts.json           each registered bar in a form the tools compute
  verification.json       what tools/verify_results.py checks in the documents
  SHA256SUMS              the SHA-256 of every published evidence file
  <name>/<date>/
    report.json           one run: every trial, its assertions and measurements
    report.html           the same report, rendered by ContextTest
    run-1/, run-2/        the runs of a date that was run twice
    pooled/               their pooled analysis
  <name>/<date>-retracted/
    README.md, RETRACTED.md   why these reports are not evidence
    report.json, report.html  the original reports, unedited
tools/                    the export, sanitizing, verification and summary tools
tests/                    their tests, and the offline stub agent
docs/                     methods, references, guides and the run log
assets/                   the mark and the results figure (generated)
index.html, .nojekyll     the page GitHub Pages serves (generated)
```

`currency-format-codex` has no `fixture/` of its own: its task edits
`experiments/currency-format/fixture/`.

## Naming

- **Experiment directories** are named for the experiment and never renamed:
  each task prompt, assertion and published report names them.
- **Result directories** are the experimenter's local date (US Eastern). Run
  ids, `generatedAt` and every timestamp inside a report are UTC, so
  `results/currency-format-codex/2026-11-20/` holds run
  `20261121T025317994Z-currency-format-codex-811d`.
- **`run-1/` and `run-2/`** appear only where a date was run twice; the
  directory then holds `pooled/` instead of a report of its own.
- **`-retracted`** marks a date whose results are withdrawn. The directory keeps
  its reports, unedited, beside a note explaining why.

## Report fields this repository relies on

The full format is ContextTest's
([docs/REPORTS.md at v0.3.2](https://github.com/erickdronski/contexttest/blob/v0.3.2/docs/REPORTS.md)).
The indexes, the README and `tools/verify_results.py` read these fields:

| Field | Meaning |
|---|---|
| `kind` | `experiment` for a run, `aggregate` for a pooled report; absent in the August reports, which predate it |
| `version` | ContextTest version that ran the experiment |
| `commit` | the commit every trial started from |
| `runId`, `aggregateId`, `generatedAt` | identity and time of the report (UTC) |
| `agent.provider`, `agent.model` | `claude` or `codex`, and the pinned model |
| `runtime.agents[].version` | the agent CLI version that was installed |
| `experiment.attemptsPerVariant`, `experiment.concurrency`, `experiment.order`, `experiment.configDigest` | pairs per run, trials at once, arm order, and the SHA-256 of the config |
| `variants[].instructions` | the instruction file each arm received: source, bytes, SHA-256 |
| `variants[].invocation` | the agent's exact command line |
| `variants[].summary` | `attempts`, `successes`, `passRate`, `passRateInterval` (Wilson 95%), medians of duration, cost, diff lines, changed files and tokens |
| `variants[].trials[]` | each trial: `passed`, `assertions` (with their output), `files`, `diff`, `usage`, `durationMs`, `exitCode`, `stdout`, `stderr` |
| `comparison.paired` | `pairs`, `leftWins`, `rightWins`, `bothPass`, `bothFail`, `discordant`, `pValue` |
| `comparison.passRateDelta`, `pValue`, `signal`, `winner` | the comparison the report headline states |
| `comparison.treatmentDelivery`, `comparison.deliveryCheck` | the token-based delivery check ([methods](../methods.md#the-delivery-check)) |
| `sources`, `heterogeneity` | in a pooled report: each run's own result, and whether the runs agree |

Index 0 of `variants` is always the arm without the rule, and index 1 the arm
with it.

## What publication changed

Every live report was copied into `results/` with
[`tools/publish_report.py`](cli.md#publish_reportpy), which rewrites this
machine's paths and nothing else:

| Placeholder | Replaced |
|---|---|
| `<worktree>` | a trial's worktree, `<repository>/.contexttest/worktrees/<run>/<trial>` |
| `<repo>` | the repository checkout that produced the report |
| `<repo-key>` | the repository path as Claude Code mangles it into a project key |
| `~` | the home directory |

The HTML is then re-rendered from the scrubbed JSON with ContextTest v0.3.2,
and CI re-exports every live report and requires identical bytes.

- **Agent transcripts.** The November 20 and 24 Codex reports were exported
  with `--omit-agent-transcripts`: each trial's `stdout` and `stderr` say
  `[Agent transcript omitted from public export]`, while assertion output and
  every measurement are kept. They predate the `export` field that the tool now
  adds to record the omission. The October reports keep their transcripts.
- **Sixteen October transcripts** were altered by an earlier version of the
  path scrubber. They are listed, with the effect on results (none), in
  [CORRECTIONS.md](../../CORRECTIONS.md); a test checks that exactly those, and
  no others, show the damage.
- **The retracted reports** keep the local paths they were written with,
  because they are kept unedited.

## Integrity

`results/SHA256SUMS` lists the SHA-256 of every report, hypothesis, experiment
config, candidate file and fixture file. Published evidence is never edited, so
a line in it never changes; new evidence adds lines. To check a downloaded copy:

```bash
shasum -a 256 -c results/SHA256SUMS      # sha256sum -c on Linux
```

`tools/verify_results.py` checks the same manifest and fails on any file that
differs or is missing from it. `.gitattributes` marks `results/**` and
`experiments/**` as never converted, so a Windows checkout keeps the bytes.

## Reading a report

Open `report.html` in a browser; it is one file with no network requests.
GitHub shows HTML as source, so download it first, or open
[`index.html`](../../index.html) from a clone, which links every report. Two
display limits of the published HTML, which comes from ContextTest's renderer
and is not edited here:

- In both pooled reports the "Source runs" table is wider than a 1280-pixel
  window; scroll it sideways to see the per-run results and p-values.
- The headline is ContextTest's slogan, not the experiment's question, and the
  pages have a light theme only.
