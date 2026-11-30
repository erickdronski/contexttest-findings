# Glossary

One name for each thing, used the same way in every document here.

**Answer key.** Anything in the repository that tells an agent what an
experiment expects: candidate files, configs (with their hidden checks),
hypotheses, results and documentation. Removed from each trial worktree by
[sanitizing](#sanitizing).

**Arm.** One of the two conditions of an experiment: *without the rule* (no
instruction file) or *with the rule* (the candidate file in place). The reports
call each arm a variant and name it after the rule, for example
`no-currency-rule` and `currency-rule`.

**Attempt.** One trial of each arm on the same task; attempts are numbered 1 to
5 within a run.

**Bar.** What the experiment's `HYPOTHESIS.md` said, before any trial, would
count as the rule working, for example "with-rule success exceeds no-rule success
by at least 60 percentage points". Also called the registered bar. Quoted in
[`results/verdicts.json`](../../results/verdicts.json).

**Candidate file.** The file holding the rule under test,
`experiments/<name>/CLAUDE.candidate.md` (or `AGENTS.candidate.md` for Codex).
The harness copies it to the instruction file in the treated arm's worktree.

**Correction.** A change to a published claim, logged with its date, reason and
effect in [CORRECTIONS.md](../../CORRECTIONS.md). An **erratum** records damage
to published data that is kept as published.

**Delivery check.** ContextTest's comparison of input tokens across arms,
asking whether the instruction file reached the agent
([methods](../methods.md#the-delivery-check)).

**Discordant pair.** A pair in which one arm passed and the other failed. The
p-value uses only these.

**Evidence label.** ContextTest's word for the weight of a comparison:
*anecdotal*, *early*, *directional*, *convincing* or *strong*, from the number of
pairs and p ([methods](../methods.md#reading-the-numbers)).

**Experiment.** One directory under `experiments/`: one rule, one task, one
fixture, one hypothesis. Its name, such as `currency-format`, is used
everywhere for it.

**Fixture.** The small codebase the agent edits, with the tests it can read:
`experiments/<name>/fixture/`.

**Harness.** ContextTest, the tool that creates the worktrees, runs the agents,
grades the trials and writes the reports.

**Hidden format check.** The assertion in the currency experiments that calls
`format_price` on three amounts and requires the exact house format. It is
stored only in the experiment config, which is removed from the worktree, so the
agent cannot read it.

**Instruction file.** The file an agent reads for project guidance at the
start of a session: `CLAUDE.md` for Claude Code, `AGENTS.md` for Codex.

**Pair.** The two arms' trials for the same task and attempt.

**Pooled report.** A report that combines two runs of the same experiment and
configuration, keeping each pair inside its own run (`pooled/report.json`).

**Positive control.** An experiment built so that an effect should exist:
`currency-format`, whose rule carries a convention found nowhere else in its
fixture. It shows the harness can detect an effect.

**Result set.** One experiment on one date: its pooled report where that date
has two runs, otherwise its single report.

**Retraction.** The withdrawal of a published result. Its reports stay, unedited,
in a directory ending in `-retracted`.

**Round.** One run of `currency-format-codex`: on 6 October, 20 November and 24
November 2026.

**Rule.** The instruction under test. *The currency rule* states the house
price format, `12.50 USD`, and is shared by the three currency experiments. *The
scope rule* asks for exactly what was requested and nothing more, and is shared
by the two scope experiments.

**Run.** One invocation of `contexttest run`: every attempt of both arms, and
one report.

**Sanitizing.** Removing the answer key from a trial worktree with
`tools/sanitize_worktree.py` before the agent starts.

**Task success.** A trial in which every assertion passed. The share of
attempts that succeeded is the arm's pass rate.

**Verdict.** Whether a result met its bar, and whether that is what the
hypothesis predicted, as computed by `tools/summarize_results.py`.

**Worktree.** A Git working tree linked to this repository. Each trial gets a
fresh one under `.contexttest/worktrees/<run>/<trial>`.
