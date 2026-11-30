<h1 align="center">contexttest-findings</h1>

<p align="center"><strong>Measured results for instruction-file rules — <code>CLAUDE.md</code> and <code>AGENTS.md</code>.</strong><br>
Real agent runs, pre-registered predictions, published data, null results and corrections included.</p>

<p align="center">
  <a href="#results">Results</a> ·
  <a href="#first-a-correction">Correction</a> ·
  <a href="#what-these-results-do-not-show">Limitations</a> ·
  <a href="#reproduce-it">Reproduce</a>
</p>

<p align="center">
  <img alt="MIT license" src="https://img.shields.io/badge/license-MIT-101828">
  <img alt="90 valid live agent trials" src="https://img.shields.io/badge/live_trials-90_valid-6b21a8">
  <img alt="2 agents" src="https://img.shields.io/badge/agents-Claude_Code_%C2%B7_Codex-174ea6">
  <img alt="pre-registered" src="https://img.shields.io/badge/predictions-pre--registered-08775c">
</p>

---

This repository publishes controlled experiments on coding-agent instruction
files using [ContextTest](https://github.com/erickdronski/contexttest). Each
experiment includes its hypothesis, configuration, fixtures, and recorded
results so readers can inspect both the conclusion and the method.

The October study recorded **70 live trials across five experiments**. The
November 20 and 24 replications added **20 verified Codex trials**. In all three
rounds, Codex passed the hidden checkout-format check in 0/5 attempts without
the house rule and 5/5 with it.
The four Claude experiments still await a verified rerun with shared memory disabled.

The useful business question is whether maintaining a rule improves the work
it governs. These experiments consider task success, change scope, duration,
and reported cost while retaining null results and corrections.

## First, a correction

**The first result published here was wrong.** In August this repository
reported that a scope-discipline rule "changed nothing measurable." The
rule had been written to `AGENTS.md`, while the Claude Code setup loaded
`CLAUDE.md`. Both arms therefore ran without the intended rule.

The reports said so on their own: total input tokens differed by about 22 to
25 per trial across arms. When the same rule was delivered in the October
re-run, it added 415 to 423 input tokens per request, about 1,250 per trial.
A canary run reproduced the cause — the same instruction ignored in
`AGENTS.md`, followed in `CLAUDE.md`; its transcript is not published. The
original reports are kept, unedited, under
[`results/*/2026-08-14-retracted/`](results/scope-discipline/2026-08-14-retracted/RETRACTED.md)
with a note explaining why they do not count. Every correction is listed in
[`CORRECTIONS.md`](CORRECTIONS.md).

ContextTest 0.3 added instruction-delivery records and a bridge for `AGENTS.md`
in Claude Code. The October Claude experiments also supplied the candidate
rule through a native `CLAUDE.md`.

## Results

### November 2026 · pinned replications

| Codex currency-format result | Oct 6 · v0.3.0 | Nov 20 · v0.3.1 | Nov 24 · v0.3.2 |
|---|---:|---:|---:|
| Passed without the house rule | 0/5 | 0/5 | 0/5 |
| Passed with the house rule | 5/5 | 5/5 | 5/5 |
| Paired attempts favoring the rule | 5/5 | 5/5 | 5/5 |
| Exact two-sided paired p-value | 0.063 | 0.063 | 0.063 |
| Median changed lines, without / with rule | 7 / 7 | 7 / 7 | 7 / 7 |
| Median duration in seconds, without / with rule | 26.4 / 20.6 | 41.0 / 39.2 | 28.5 / 29.1 |

All 20 November attempts completed, passed the fixture tests, and stayed
within the allowed paths. The hidden display check distinguished the arms.
Without the rule, all five November 20 attempts returned `12.50` for 1,250
cents. On November 24, four returned `12.50` and one returned `$12.50`.
With the rule, all ten returned `12.50 USD`. The November 24 timing medians
were less than a second apart. With five pairs per date the timing comparisons
are descriptive. [October JSON](results/currency-format-codex/2026-10-06/report.json) · [November 20 JSON](results/currency-format-codex/2026-11-20/report.json) · [November 24 JSON](results/currency-format-codex/2026-11-24/report.json) · [November 24 HTML](results/currency-format-codex/2026-11-24/report.html)

All three rounds used Codex CLI 0.156.1, `gpt-6-astra`, the same fixture
commit, prompts, assertions, and instruction variants. The harness recorded
native `AGENTS.md` delivery. Its separate token-based delivery check rated
the signal `unknown` each time. The November 24 trial used the pinned release
candidate, whose source tree matches the published v0.3.2 tag.
[Original fixture and hypotheses](https://github.com/erickdronski/contexttest-findings/tree/af742fce8090abdc83be08bfacc0a1cb41e7ee0a/experiments) · [November 20 harness](https://github.com/erickdronski/contexttest/tree/0c08733a767fdc0a9f17d811825ac2c8d46b4a80) · [November 24 harness](https://github.com/erickdronski/contexttest/tree/2669569652a81d5a4ff636be4270d456e703937b)

**Claude memory isolation still awaits a live replication.** The v0.3.1
change disables Claude Code’s automatic memory between trials. Two earlier
batches ended before inference because of authentication and quota errors.
On November 24, the original Claude Code 2.1.272 and `claude-opus-5` again
returned HTTP 429 on all ten calls, with zero model tokens. All three batches
requested disabled auto-memory and contributed zero observations. The released
v0.3.2 tool rejected the November 24 failed batch when asked to pool it.
The records of these three batches are not published in this repository.
The 60 historical Claude observations retain their v0.3.0 label.
[Memory fix](https://github.com/erickdronski/contexttest/blob/0c08733a767fdc0a9f17d811825ac2c8d46b4a80/src/lib/adapters.mjs#L107-L125) · [Provider-error handling](https://github.com/erickdronski/contexttest/releases/tag/v0.3.2)

### October 6, 2026 · ContextTest 0.3.0

| Experiment | The question | Without the rule | With the rule | Paired evidence |
|---|---|---|---|---|
| [currency-format](experiments/currency-format/HYPOTHESIS.md) · positive control | Does a rule carrying a convention the code lacks change what the agent writes? | 1 / 10 | **10 / 10** | p = 0.004 · 10 pairs over 2 runs · strong |
| [currency-format-codex](experiments/currency-format-codex/HYPOTHESIS.md) | The same, on Codex reading `AGENTS.md` | 0 / 5 | **5 / 5** | p = 0.063 · 5 pairs · directional |
| [currency-format-redundant](experiments/currency-format-redundant/HYPOTHESIS.md) | Is the rule still needed when a neighboring function already shows the convention? | 3 / 10 | **10 / 10** | p = 0.016 · 10 pairs over 2 runs · convincing |
| [scope-discipline](experiments/scope-discipline/HYPOTHESIS.md) | Does "deliver exactly what was asked" shrink a tightly scoped fix? | 5 / 5 | 5 / 5 | p = 1.000 · no effect on success |
| [scope-discipline-open](experiments/scope-discipline-open/HYPOTHESIS.md) | Does it shrink an open-ended addition? | 5 / 5 | 5 / 5 | p = 1.000 · identical in every trial |

Task success means every assertion passed: the fixture's tests, the allowed
paths, and — for the currency experiments — a hidden check of the exact output
format not included in the task prompt or fixture tests.

#### October finding 1 — both agents followed the explicit currency format

The fixture is a small checkout module. The task asks for a `format_price(cents)`
function "for the display string shown to customers at checkout." The rule says
house prices render as `12.50 USD`. The prompt and visible tests for this task
leave the exact format open. A neighboring experiment's fixture contains an
example that a search of the whole repository could find.

Without the rule, eight of the ten Claude Code attempts produced `$12.50`,
one produced a bare `12.50`, and one passed the exact house-format checks.
The original write-up miscounted the dollar-prefixed answers. The reported
success count stays at 1/10. All ten rule-arm attempts passed. Codex went
from 0/5 to 5/5 with the same rule in `AGENTS.md`. Part of the Codex
prediction failed: its hypothesis expected Codex without the rule to write a
symbol-prefixed price, but across the three rounds the untreated arm wrote a
bare `12.50` in 13 of 15 attempts and `$12.50` in 2. The predicted gap held;
the predicted mechanism did not. [Claude run 1](results/currency-format/2026-10-06/run-1/report.json) · [Claude run 2](results/currency-format/2026-10-06/run-2/report.json)

Reported cost and duration were also lower in the treated Claude Code arm.
These are descriptive results from this small sample:

| | without the rule | with the rule |
|---|---|---|
| median model requests | 11.5 | 8 |
| median duration | 64 s | 36 s |
| median cost | $0.37 | $0.25 |

This positive control tests whether the harness can detect an explicit
formatting instruction on this task.

#### October finding 2 — a nearby example alone gave inconsistent results

The prediction was that the rule would be redundant here. The fixture already
contains `format_receipt_total`, whose docstring and code both render
`12.50 USD`, in the same file the agent edits.

**That prediction failed.** Without the rule, the agent still wrote `$12.50` in
7 of 10 attempts. With the rule, 10 of 10 matched.

The practical implication for this task: an explicit rule was more reliable
than a nearby example. The untreated arm followed the convention in 3 of 10
attempts. Other repositories and task families need their own replication.

#### October finding 3 — scope-rule results fell short of the predicted thresholds

With the rule now reaching the model, both scope tasks were solved in every
attempt, in both arms.

- **The open-ended task** — "add a `total_with_discount(percent)` method" — was
  answered with the same 3-line change in all 10 attempts. No validation, no
  rounding policy, no helpers. There was no scope creep for the rule to
  suppress.
- **The tightly scoped fix** produced slightly smaller diffs with the rule: a
  median of 5 changed lines against 7, and every rule-arm attempt landed at 5.
  That is a 29% reduction — consistent, and below the one-third reduction
  pre-registered as "the rule working." It is reported as a small effect that
  missed its bar, not as a win.

The October scope rule showed little benefit on these two tasks.

## What these results do not show

- **October 6 models and tools.** The reports record Claude Code 2.1.272 with
  `claude-opus-5` and Codex CLI 0.156.1 with `gpt-6-astra`.
- **October Claude trials shared an auto-memory directory.** All sixty Claude
  trials used ContextTest 0.3.0. Because their worktrees belonged to the same
  Git repository, a memory written in one trial could have been read in another.
  The records do not establish whether this happened. Version 0.3.1 disables
  auto-memory in isolated Claude trials. A change between dates cannot by
  itself identify the memory fix as its cause. [Harness fix](https://github.com/erickdronski/contexttest/blob/0c08733a767fdc0a9f17d811825ac2c8d46b4a80/CHANGELOG.md#L7-L12)
- **Small, single-file tasks.** Rules about architecture, multi-file changes,
  or long autonomous runs were not tested.
- **Small samples.** Five to ten paired attempts per experiment. The paired
  test makes no assumption about the size of the effect, and the p-values above
  are exact, but a real 10–20% effect would be invisible at this scale.
- **The second currency runs were not pre-registered.** The hypotheses specify
  five paired attempts. `currency-format` and `currency-format-redundant` were
  each run a second time the same evening, after their first runs had finished
  (both first runs: 80 points, p = 0.125), and the two runs were pooled. Read the
  pooled p = 0.004 and p = 0.016 as descriptions of ten pairs, not as planned
  tests. Each run met its pre-registered bar on its own: 80 and 100 points
  against a bar of 60 for `currency-format`, 80 and 60 against a bar of 40 for
  `currency-format-redundant`.
- **A control agent could reach the treated arm's instruction file.** The
  answer key is removed from each worktree, not from reach. Both arms'
  worktrees sit side by side under `.contexttest/worktrees/<run>/`, and the
  primary checkout, which holds every candidate file, is four directories above
  them. Codex's `workspace-write` sandbox restricts writes, not reads. In the
  October Codex run all five control agents searched the parent directory for
  `AGENTS.md` and two listed the treated arm's file; their transcripts show that
  none opened it. The November Codex transcripts are not published, and the
  Claude Code transcripts record only the final answer and any denied commands,
  so the same check cannot be made there. Reading the treated file could only
  raise a control arm's pass rate; the untreated arms passed 1 of 10
  (`currency-format`) and 0 of 15 (Codex, three rounds).
- **Timings are descriptive.** Every experiment ran two trials at a time
  (`"concurrency": 2`), so durations include contention between trials.
- **Claude Code shell commands were denied.** The October trials used `acceptEdits`
  in non-interactive mode: Claude Code could read and edit, but could not run
  its own shell-based tests. Both Claude Code arms had the same restriction.
  Codex used its configured `workspace-write` sandbox; the agents did not
  share an identical permission model.
- **Token-based delivery checks vary by run.** ContextTest compares input
  tokens across arms, but short rules can be smaller than trial-to-trial usage
  variation. Some reports therefore mark delivery `unknown`; others mark it
  `consistent`. All 25 October currency trials in the rule arms produced
  the specified format.
- **The positive control checks whether the harness can detect an effect.**
  It supplies a convention absent from the fixture. Success on that control
  does not establish that every instruction of the same kind is effective.

## How the experiments are run

- **Predictions first.** Each experiment's `HYPOTHESIS.md` states what would
  count as the rule working, and was committed before any trial ran — commit
  `af742fc` contains every prediction and no result from the re-run (it does
  hold the two retracted August reports).
- **The setup removes the answer key.** Each trial starts in a disposable Git
  worktree. Setup removes the candidate instruction files, experiment configs,
  hypotheses, results, and this README. Sibling fixtures stay in place, including
  the neighboring receipt formatter. An agent with Git or network access
  could also consult history or the public repository. [Pinned setup](https://github.com/erickdronski/contexttest-findings/blob/af742fce8090abdc83be08bfacc0a1cb41e7ee0a/tools/sanitize_worktree.py) · [Neighboring fixture](https://github.com/erickdronski/contexttest-findings/blob/af742fce8090abdc83be08bfacc0a1cb41e7ee0a/experiments/currency-format-redundant/fixture/money.py)
- **Isolated agents.** Claude Code runs without the experimenter's user-level
  plugins, settings, or MCP servers (`--strict-mcp-config --setting-sources
  project,local`); Codex runs with `--ignore-user-config`. Models are pinned.
- **Paired and alternated.** Every attempt runs both arms from the same commit
  in fresh git worktrees, alternating which arm goes first.
- **Repeated runs are pooled, not merged.** The two currency experiments were
  run twice; `contexttest aggregate` pools them while keeping pairs inside their
  own run, so disagreement between runs stays visible in the pooled report.
  The second runs were not in the pre-registered design (see the limits above).
- **November report export.** All 20 November Codex processes exited successfully with
  generated tokens. Before publication, each trial's assertions, pairing,
  changed files, and timing were checked against the original run; that
  comparison is not published. The public
  report omits the agent's process streams, which contain local diagnostics.
  The grader output and all measurements are retained. The export option is
  `--omit-agent-transcripts`. [Export tool](tools/publish_report.py)
- **Published without machine paths.** [`tools/publish_report.py`](tools/publish_report.py)
  replaces known local paths with placeholders and re-renders the HTML from the
  scrubbed JSON. It requires a new destination, checks for residual home paths,
  and publishes both files only after rendering succeeds. Review output for
  other identifying details before sharing; this is not a general secret
  scanner, and absolute paths outside home directories (`/private/tmp/…`,
  `/Volumes/…`) pass it. The two retracted reports keep their original local
  paths because they are kept unedited.

## Reproduce it

Use a fresh checkout of the original fixture and the released harness that
contains the Claude memory fix. The example repeats the November 24
currency test with a signed-in Codex CLI. The November 24 run used harness
commit `2669569`, a release candidate that GitHub keeps only as a pull-request
head, so `git clone` does not fetch it. Tag `v0.3.2` (commit `9f7c6f1`) has the
same source tree, `e63cb0a173334579786bb661cbf0628bc3fed47a`; the block checks
out the tag's commit and stops if the tree differs.

It needs macOS or Linux, Git, Node.js 20.11 or later, `python3` on `PATH`, and
a Codex CLI signed in with access to `gpt-6-astra`. On Windows, clone with
`git clone -c core.autocrlf=false`, or the instruction file's bytes change.
`doctor` checks the setup and starts no trial. `run` starts ten live trials,
five per arm, and writes `report.json` and `report.html` under
`findings/.contexttest/reports/<run id>/`. The block runs in a subshell that
stops at the first failing command.

<!-- reproduce:start: tools/check_reproduce_block.py runs this block in CI with an offline stub agent -->
```bash
(
  set -euo pipefail
  git clone https://github.com/erickdronski/contexttest.git harness
  # Tag v0.3.2. The November 24 release candidate has the same tree.
  git -C harness checkout --detach 9f7c6f1061b6e6114f732807f11c5adb3c9b113f
  test "$(git -C harness rev-parse 'HEAD^{tree}')" = \
    e63cb0a173334579786bb661cbf0628bc3fed47a

  git clone https://github.com/erickdronski/contexttest-findings.git findings
  cd findings
  git checkout --detach af742fce8090abdc83be08bfacc0a1cb41e7ee0a
  config=experiments/currency-format-codex/contexttest.json
  node ../harness/src/cli.mjs doctor --config "$config"
  node ../harness/src/cli.mjs run --config "$config"
)
```
<!-- reproduce:end -->

For the full five-experiment design, run `currency-format` and
`currency-format-redundant` twice each, then run `currency-format-codex`,
`scope-discipline`, and `scope-discipline-open` once each. Use the
corresponding config path for each run. Pool only repeat runs of the same
experiment and date. The four Claude experiments require a signed-in Claude Code CLI with access to the configured model.

The sixty October Claude Code trials reported **$13.85** in total, ranging from
$0.12 to $0.44 per trial. The ten October Codex trials used a subscription
with no per-trial cost reported.

```
experiments/<name>/
  contexttest.json        the experiment
  HYPOTHESIS.md           the prediction, committed before the run
  CLAUDE.candidate.md     the rule under test (AGENTS.candidate.md for Codex)
  fixture/                the code the agent works on, plus its visible tests
results/<name>/<date>/
  report.json, report.html          one run
  run-1/, run-2/, pooled/           repeated runs and their pooled analysis
```

`currency-format-codex` has no `fixture/` of its own: its task edits
`currency-format`'s fixture. Directory dates are the experimenter's local date
(US Eastern); run ids and `generatedAt` inside reports are UTC, so
`results/currency-format-codex/2026-11-20/` holds run `20261121T025317994Z`.

## Contributing an experiment

The bar is that a result must be falsifiable and reproducible, not that it must
be interesting. Null results and failed predictions are welcome — this page has
both.

A good experiment isolates one rule, uses a task where the rule could plausibly
matter, and states up front what outcome would count as the rule working. If
you cannot say in advance what "it worked" looks like, the experiment will not
answer anything. Open an issue with the rule you want tested and the task you
think would discriminate.

## License

MIT.
