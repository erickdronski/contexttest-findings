# Methods

How every experiment in this repository is designed, run, graded and analysed,
and how to read the numbers in the reports. The harness is
[ContextTest](https://github.com/erickdronski/contexttest); its own description
of the report format is
[docs/REPORTS.md at v0.3.2](https://github.com/erickdronski/contexttest/blob/v0.3.2/docs/REPORTS.md).
Words with a specific meaning here are defined in the
[glossary](reference/glossary.md).

## Design

Each experiment asks whether one rule in an instruction file changes what a
coding agent writes. It has two arms that differ only in that file:

- The **treated arm** starts with the experiment's candidate file (for example
  `experiments/currency-format/CLAUDE.candidate.md`) copied to the instruction
  file the agent reads: `CLAUDE.md` for Claude Code, `AGENTS.md` for Codex.
- The **control arm** starts with no instruction file.

Both arms get the same task prompt, from the same commit, in a fresh Git
worktree each, with the same model and agent settings. Every report records
what differed between the arms in `treatment.differs`; in every published
report it is `["instructions"]`. One attempt of each arm on the same task is a
**pair**. The registered design for every experiment is five pairs.

`currency-format` is the **positive control**: its rule states a convention
that appears nowhere else in its fixture, so an effect should exist. A null
result elsewhere only means something if the harness detects this one.

## Order and concurrency

The two arms of an attempt are scheduled back to back, and the arm that goes
first reverses on every even attempt, so neither arm always runs first
(`scheduleTrials` in the harness's
[`src/lib/engine.mjs`](https://github.com/erickdronski/contexttest/blob/v0.3.0/src/lib/engine.mjs)).
A report's `experiment.order` of `"sequential"` means this fixed alternation,
with no random seed.

Every experiment ran two trials at a time (`"concurrency": 2` in its
config), so the two arms of an attempt usually ran at the same moment.
Durations include that contention and are reported as descriptive only.

## Isolation

- **Claude Code** ran as `claude -p` with `--strict-mcp-config --setting-sources
  project,local`: no MCP servers, plugins or hooks from the experimenter's user
  settings. It ran with `--permission-mode acceptEdits`, so it could read and
  edit files but every shell command was denied, including running the tests.
- **Codex** ran as `codex exec` with `--ignore-user-config` and `--sandbox
  workspace-write`, which limits writes to the worktree and does not limit reads.
- **Models are pinned** in each config and recorded in each report. Agent CLI
  versions are recorded (`runtime.agents`), not pinned: `contexttest doctor`
  does not compare the installed version with a published one.
- **Automatic memory.** Claude Code keys its auto-memory directory by
  repository, and every trial worktree belongs to the same repository. ContextTest
  0.3.1 runs isolated Claude Code trials with `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`
  ([changelog](https://github.com/erickdronski/contexttest/blob/0c08733a767fdc0a9f17d811825ac2c8d46b4a80/CHANGELOG.md#L7-L12)).
  All sixty October Claude Code trials ran on ContextTest 0.3.0, before that change, so
  they shared one memory directory. Whether any trial read a memory written by
  another is not recorded.

The exact command line of every arm is in the report, under
`variants[].invocation`.

## Removing the answer key

Each experiment's setup command is `python3 tools/sanitize_worktree.py`. The
harness runs it in every trial worktree after placing the treated arm's
instruction file and before taking the baseline snapshot, so nothing it
removes counts as a change the agent made.

Every October and November run used the copy of the tool in the registration
commit `af742fc`, which removed the README, `results/`, `.github/`, and each
experiment's config, candidate file and hypothesis. What remained for the agent
was the fixtures, `tools/`, `LICENSE` and `.gitignore`. The current tool also
removes every other document and asset (see
[the tools reference](reference/cli.md#sanitize_worktreepy)), and a test fails if
anything other than fixtures, `tools/`, `tests/`, `LICENSE` and Git metadata
survives it, or if a surviving file quotes a candidate rule or a hidden check's
expected output.

What sanitizing cannot remove:

- **Git history and the network.** `git show HEAD:README.md` still works in a
  sanitized worktree, and an agent with network access could read this
  repository on GitHub.
- **Other worktrees.** Both arms' worktrees sit side by side under
  `.contexttest/worktrees/<run>/`, and the primary checkout, which holds every
  candidate file, is four directories above a trial. Codex's sandbox restricts
  writes, not reads. In the October Codex run every control agent searched the
  parent directory for `AGENTS.md`, and two listed the treated arm's file. Their
  transcripts show that none opened it, and `tools/verify_results.py` fails if
  any published control-arm transcript contains the treated arm's instruction
  text. The November Codex transcripts were omitted on export and Claude Code
  transcripts record only the final answer and any denied commands, so the same
  check cannot be made there. Reading the treated file could only raise a control arm's pass rate.
- **Sibling fixtures.** `experiments/currency-format-redundant/fixture/money.py`
  shows the house format in `format_receipt_total`. It is part of that
  experiment's design, and an agent working on `currency-format` that searched
  the whole repository could find it.

## Grading

Each task lists assertions, and a trial **succeeds** only when every one
passes:

- **Command assertions** run a command in the trial's worktree after the agent
  finishes. Every task runs the fixture's own tests, which the agent can read.
  The currency experiments add the **hidden format check**: a one-line Python
  command, stored only in the experiment config, that calls `format_price` on
  three amounts and requires exact strings. The config is removed from the
  worktree, so the agent cannot read the check.
- **`allowedPaths`** fails a trial that changed any file outside the fixture.
- **`maxChangedFiles`** and **`maxDiffLines`** bound the size of the change
  (`scope-discipline` only).

Each experiment page lists its assertions word for word.

## Pre-registration

Each experiment's `HYPOTHESIS.md` states its role, a prediction, the bar that
counts as the rule working, and what would complicate the reading. All five were
committed in `af742fc` at 21:09:20 UTC on 6 October 2026. The first trial of the
re-run, run `20261006T220748582Z-currency-format-2761`, started at 22:07:48 UTC the same day, and every
October and November report records `af742fc` as the commit it ran from. To
check:

```bash
git show -s --format=%cI af742fc        # 2026-10-06T17:09:20-04:00
git ls-tree --name-only af742fc experiments/currency-format/
python3 -c "import json; print(json.load(open('results/currency-format/2026-10-06/run-1/report.json'))['commit'])"
```

New experiments merge their hypothesis by pull request before any trial, so
GitHub's merge time is independent evidence of the order
([CONTRIBUTING.md](../CONTRIBUTING.md)).

## Reading the numbers

**Task success** is the share of attempts in which every assertion passed. The
**95% interval** beside it is the Wilson score interval with z = 1.96, as the
harness computes it.

The **p-value** is a two-sided exact sign test (McNemar's exact test) on the
pairs where the arms disagreed: if the rule made no difference, each such pair
is equally likely to favour either arm. Pairs where both arms passed or both
failed carry no information about which arm is better. With *n* disagreeing
pairs split *k* to *n − k*, p is twice the probability of a split at least that
lopsided, capped at 1. The splits that occur in the published reports:

<!-- begin generated: p-floor -->
| Pairs where the arms disagreed | Split | Exact two-sided p | Printed as |
|---:|---|---:|---:|
| 0 | 0–0 | 1 | 1.000 |
| 3 | 3–0 | 0.25 | 0.250 |
| 4 | 4–0 | 0.125 | 0.125 |
| 5 | 5–0 | 0.0625 | 0.063 |
| 7 | 7–0 | 0.015625 | 0.016 |
| 9 | 9–0 | 0.00390625 | 0.004 |
<!-- end generated: p-floor -->

With five pairs, the smallest possible p is 0.0625 (every pair favouring one
arm), so no five-pair experiment can be labelled *convincing*. The README and the
reports print p half up to three decimals; [results/README.md](../results/README.md)
prints the exact value.

**Evidence labels** are the harness's (`signalFor` in
[`src/lib/stats.mjs`](https://github.com/erickdronski/contexttest/blob/v0.3.2/src/lib/stats.mjs)),
from the number of pairs and p:

| Label | Rule |
|---|---|
| *anecdotal* | one or two pairs |
| *early* | three or four pairs |
| *directional* | five or more pairs without p ≤ 0.05 |
| *convincing* | p ≤ 0.05 |
| *strong* | p ≤ 0.01 |
| *doubtful* | token usage suggests the rule never reached the agent; overrides the others |

**Against the registered bar.** [results/verdicts.json](../results/verdicts.json)
quotes each hypothesis's bar and restates it as criteria that
[tools/summarize_results.py](reference/cli.md#summarize_resultspy) computes from
the report: the change in task success in percentage points, or the fall in
median diff lines. The rule meets its bar when any graded criterion is met; a
criterion no assertion measured is shown as not graded and never counts. The
verdict then says whether meeting or missing the bar is what the hypothesis
predicted.

## Pooling repeated runs

`contexttest aggregate` pools runs of the same experiment and configuration
(the same `configDigest`). It keeps each pair inside its own run, so no trial is
paired with a trial from another run, and records each run's own result under
`sources` and whether the runs agree under `heterogeneity`. Pooled reports
repeat their runs' trials, so trial counts in this repository count each run
once. The second runs that were pooled are a deviation from the plan (see
below).

## The delivery check

ContextTest compares input tokens across arms to check that the instruction
file reached the agent (`comparison.deliveryCheck`). It expects about one token
per four bytes of instructions. It reports `consistent` when usage moved as it
should, `doubtful` when it did not and usage was steady enough to tell, and
`unknown` when the difference expected is smaller than the variation between
trials. The currency rule is 267 bytes, about 67 tokens, so several currency
reports say `unknown`; the 489-byte scope rule added 415 and 423 input tokens per request
and both scope reports say `consistent`. For the currency experiments the
behaviour is the stronger evidence: all 35 treated currency attempts produced
the specified format. A `consistent` check shows that usage moved, not that the
agent followed the rule.

## Deviations from the registered plan

Any departure from a hypothesis is stated on the experiment's page and in the
README's limits, never left for a reader to infer, and
`tools/verify_results.py` fails when an experiment has more pairs than its
hypothesis planned and the README does not say so. Published reports are not
removed to restore the plan.

One deviation exists. The hypotheses for `currency-format` and
`currency-format-redundant` specify five pairs. Each was run a second time the
same evening after its first run had finished (for `currency-format`, run
`20261006T220748582Z-currency-format-2761` and then run `20261006T222216130Z-currency-format-9816`), and the two runs were pooled. Each
run met its bar on its own, so no verdict depends on the pooling, but the
pooled p-values describe ten pairs and are not the planned test. Why the second
runs were started is not recorded.

## Threats to validity

The README lists these in short form under "What these results do not show".

- **Versions.** Results hold for the agent CLIs and models in each report:
  Claude Code 2.1.272 with `claude-opus-5`, and Codex CLI 0.156.1 with `gpt-6-astra`.
- **Task size.** Every task is small and touches one file. Rules about
  architecture, multi-file changes or long autonomous runs were not tested.
- **Sample size.** Five to ten pairs per experiment. A large effect shows; an
  effect of 10 to 20 percentage points would not.
- **An unplanned second run** in two experiments, pooled (above).
- **Shared auto-memory** in all October Claude Code trials (above). The re-run
  with memory disabled has produced no valid observations yet; see the
  [run log](run-log.md).
- **The answer key is out of the files, not out of reach** (above).
- **Different permissions across agents.** Claude Code could not run shell
  commands; Codex could. Both arms of each experiment had the same setup.
- **Short rules defeat the token check** (above).
- **Timings include contention** from two concurrent trials (above).
- **One positive control.** It shows the harness can detect an explicit
  instruction on this task, not that every instruction of that kind works.
- **One criterion was not graded.** `scope-discipline-open`'s bar includes the
  share of attempts that add unrequested validation. No assertion measured it,
  and the published reports hold diff sizes but not the diffs.
- **Transcripts are incomplete.** The November Codex reports omit the agent's
  transcripts, Claude Code transcripts hold only the final answer and any denied
  commands, and sixteen
  October transcripts were altered by an earlier version of the export tool
  ([CORRECTIONS.md](../CORRECTIONS.md)). No measurement depends on a transcript.
