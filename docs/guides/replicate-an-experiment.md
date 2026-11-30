# Replicate an experiment

Re-run a published experiment from its registration commit with the released
harness, and compare your result with the published one.

## What you need

- macOS or Linux, Git, Node.js 20.11 or later, and `python3` on `PATH` (the
  setup command calls it by that name).
- For Codex: a Codex CLI signed in with access to `gpt-6-astra`. The published
  runs used Codex CLI 0.156.1.
- For Claude Code: a Claude Code CLI signed in with access to `claude-opus-5`.
  The published runs used Claude Code 2.1.272.
- On Windows, clone with `git clone -c core.autocrlf=false`, or the instruction
  file's bytes change and the run no longer matches the published configuration.

Agent CLI versions are recorded in each report, not pinned. `doctor` does not
compare your version with the published one, so note yours.

## One experiment

The README's "Re-run an experiment" block repeats the November 24
`currency-format-codex` round. It clones the harness at tag `v0.3.2`, checks the
tree hash, clones this repository at the registration commit `af742fc`, runs
`doctor` (which starts no trial) and then `run`, which starts ten live trials,
five per arm. CI runs the same block on every push with an offline stub in place
of Codex, so the block itself is known to work.

A run takes a few minutes. The report is written to
`findings/.contexttest/reports/<run id>/report.json` and `report.html`. Compare
the two counts and the p-value with the published report, and check that the
report's `experiment.configDigest` and `variants[1].instructions.digest` equal
the published ones; if they differ, you ran a different configuration.

## The full design

To repeat every published result, from the same checkout:

| Experiment | Runs | Agent |
|---|---|---|
| `currency-format` | two, then pool them | Claude Code |
| `currency-format-redundant` | two, then pool them | Claude Code |
| `currency-format-codex` | one | Codex |
| `scope-discipline` | one | Claude Code |
| `scope-discipline-open` | one | Claude Code |

```bash
node ../harness/src/cli.mjs run --config experiments/<name>/contexttest.json
node ../harness/src/cli.mjs aggregate .contexttest/reports/<run 1>/report.json .contexttest/reports/<run 2>/report.json
```

Pool only runs of the same experiment and configuration; the harness refuses
anything else. Remember that the registered design is one run of five pairs;
the second runs are a deviation ([methods](../methods.md#deviations-from-the-registered-plan)).

The sixty October Claude Code trials reported **$13.85** in total, from $0.12 to
$0.44 per trial. The ten October Codex trials ran on a subscription and report no
cost. Costs today depend on the provider's prices.

Use ContextTest v0.3.2 or later for Claude Code: from v0.3.1 it disables Claude
Code's automatic memory between trials, which the October runs (v0.3.0) did not.

## Submit a replication

Export your report with [`tools/publish_report.py`](../reference/cli.md#publish_reportpy)
into a new directory, review it for anything private, and open a
[replication form](https://github.com/erickdronski/contexttest-findings/issues/new?template=replication.yml)
with the counts, the versions you used, what differed from the published run,
and a link to the exported `report.json`. A replication that disagrees with a
published result is published too.
