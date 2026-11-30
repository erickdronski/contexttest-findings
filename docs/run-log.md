# Run log

Every batch of trials attempted for this repository, including the ones that
produced no valid observation. A batch that never reached the model is
excluded from every result, and is listed here so that the exclusion can be
seen.

## Runs with a published report

Generated from the reports, in the order they were written. Local dates are US
Eastern, the experimenter's time zone; the time each report was written is UTC,
which can fall on the next day. A retracted run's trials
are not valid observations. A pooled report adds no trials of its own.

<!-- begin generated: run-log -->
| Local date | Written (UTC) | Experiment | Report | Agent, model | Harness | Trials | Valid | Outcome |
|---|---|---|---|---|---|---|---|---|
| 2026-08-14 | 2026-08-14 15:24 | `scope-discipline` | [single run](../results/scope-discipline/2026-08-14-retracted/report.json) | Claude Code, model not recorded | 0.2.0 | 6 | 0 | retracted |
| 2026-08-14 | 2026-08-14 15:25 | `scope-discipline-open` | [single run](../results/scope-discipline-open/2026-08-14-retracted/report.json) | Claude Code, model not recorded | 0.2.0 | 6 | 0 | retracted |
| 2026-10-06 | 2026-10-06 22:12 | `currency-format` | [run 1](../results/currency-format/2026-10-06/run-1/report.json) | Claude Code 2.1.272, `claude-opus-5` | 0.3.0 | 10 | 10 | published |
| 2026-10-06 | 2026-10-06 22:15 | `currency-format-redundant` | [run 1](../results/currency-format-redundant/2026-10-06/run-1/report.json) | Claude Code 2.1.272, `claude-opus-5` | 0.3.0 | 10 | 10 | published |
| 2026-10-06 | 2026-10-06 22:17 | `scope-discipline` | [single run](../results/scope-discipline/2026-10-06/report.json) | Claude Code 2.1.272, `claude-opus-5` | 0.3.0 | 10 | 10 | published |
| 2026-10-06 | 2026-10-06 22:18 | `scope-discipline-open` | [single run](../results/scope-discipline-open/2026-10-06/report.json) | Claude Code 2.1.272, `claude-opus-5` | 0.3.0 | 10 | 10 | published |
| 2026-10-06 | 2026-10-06 22:26 | `currency-format` | [run 2](../results/currency-format/2026-10-06/run-2/report.json) | Claude Code 2.1.272, `claude-opus-5` | 0.3.0 | 10 | 10 | published |
| 2026-10-06 | 2026-10-06 22:30 | `currency-format-redundant` | [run 2](../results/currency-format-redundant/2026-10-06/run-2/report.json) | Claude Code 2.1.272, `claude-opus-5` | 0.3.0 | 10 | 10 | published |
| 2026-10-06 | 2026-10-06 22:32 | `currency-format-codex` | [single run](../results/currency-format-codex/2026-10-06/report.json) | Codex 0.156.1, `gpt-6-astra` | 0.3.0 | 10 | 10 | published |
| 2026-10-06 | 2026-10-06 22:33 | `currency-format` | [pooled](../results/currency-format/2026-10-06/pooled/report.json) | Claude Code 2.1.272, `claude-opus-5` | 0.3.0 | — | — | pooled analysis of the 2 runs |
| 2026-10-06 | 2026-10-06 22:33 | `currency-format-redundant` | [pooled](../results/currency-format-redundant/2026-10-06/pooled/report.json) | Claude Code 2.1.272, `claude-opus-5` | 0.3.0 | — | — | pooled analysis of the 2 runs |
| 2026-11-20 | 2026-11-21 02:57 | `currency-format-codex` | [single run](../results/currency-format-codex/2026-11-20/report.json) | Codex 0.156.1, `gpt-6-astra` | 0.3.1 | 10 | 10 | published |
| 2026-11-24 | 2026-11-24 22:45 | `currency-format-codex` | [single run](../results/currency-format-codex/2026-11-24/report.json) | Codex 0.156.1, `gpt-6-astra` | 0.3.2 | 10 | 10 | published |
<!-- end generated: run-log -->

## Attempts without a published report

These attempts are described from the experimenter's records, which are not
published in this repository. The statements cannot be checked here; each is
labelled so.

| Local date | What was attempted | Agent, model | Harness | Outcome | Record |
|---|---|---|---|---|---|
| 2026-10-06 | A canary: the same instruction placed in `AGENTS.md`, then in `CLAUDE.md` | Claude Code 2.1.272 | not recorded | Ignored in `AGENTS.md`, followed in `CLAUDE.md`, which confirmed why the August rule never reached the agent. | not published |
| 2026-11-20 | `currency-format`, to re-run the October Claude Code trials with automatic memory disabled | Claude Code, `claude-opus-5` | ContextTest 0.3.1 | All ten invocations exited before inference with an authentication failure. No valid observation. | not published |
| 2026-11-20 | The same batch, retried with the original CLI | Claude Code 2.1.272, `claude-opus-5` | ContextTest 0.3.1 | The provider returned its usage limit (HTTP 429) on all ten invocations, before inference. No valid observation. | not published |
| 2026-11-24 | The same batch again | Claude Code 2.1.272, `claude-opus-5` | ContextTest 0.3.1 | HTTP 429 on all ten invocations, zero model tokens. No valid observation. | not published |
| 2026-11-24 | Pooling that failed batch with ContextTest v0.3.2 | — | ContextTest 0.3.2 | The tool refused to pool it. | not published |

All three Claude Code batches requested disabled automatic memory. None produced
a model token, so they contribute no observation and appear in no result. The
sixty October Claude Code trials therefore keep their ContextTest 0.3.0 label
and the limit that goes with it ([methods](methods.md#isolation)).

Before the November reports were exported, each trial's assertions, pairing,
changed files and timing were checked against the original run. That comparison
is not published either.

## Adding to this log

Every batch goes here, whether or not it produced a report:
[CONTRIBUTING.md](../CONTRIBUTING.md#log-every-batch).
