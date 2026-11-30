# Questions

## Should I put a rule like this in my repository?

These experiments say what happened on one small task for each rule, with two
agents at specific versions. They suggest that a rule carrying a convention the
code does not show is worth writing down, and that a general "keep changes
minimal" rule may add little when the task already says so. Test your own rules
on your own tasks; [ContextTest](https://github.com/erickdronski/contexttest)
is the harness used here.

## Why only five pairs per experiment?

Five pairs detect a large effect, which is what an instruction worth keeping
should produce, at a cost of minutes and a few dollars per experiment. They
cannot detect a small one. With five pairs the smallest possible two-sided p is
0.0625, reached only when every pair favours the same arm, so a five-pair result
can be at most *directional* ([reading the numbers](methods.md#reading-the-numbers)).

## Why are two experiments ten pairs?

`currency-format` and `currency-format-redundant` were each run a second time
the same evening and pooled. The second runs were not in the registered plan;
each run met its bar on its own. See
[deviations](methods.md#deviations-from-the-registered-plan).

## Does Claude Code read `AGENTS.md`?

Not the version used here. The first result published in this repository wrote
the scope rule to `AGENTS.md`, Claude Code read only `CLAUDE.md`, and neither arm
received the rule; that result is retracted
([CORRECTIONS.md](../CORRECTIONS.md)). ContextTest 0.3 records how instructions
were delivered and can bridge `AGENTS.md` into `CLAUDE.md`.

## Could the agent have seen the answer?

It could not read the hidden format check or the candidate files in its own
worktree: the setup removes them. It could reach them by other routes: Git
history, the network, the other arm's worktree beside its own, and the primary
checkout. The published transcripts show no control agent opening the treated
arm's file, and a check fails if one ever does, but not every transcript is
published. See
[removing the answer key](methods.md#removing-the-answer-key).

## Why not fix the retracted reports, or the damaged transcripts?

A published report is evidence of what was run and recorded. Editing it, even to
correct it, would make every other report less trustworthy. Retracted reports
stay as they were, beside a note; damaged transcripts stay as published, with an
erratum listing each one. `results/SHA256SUMS` and CI make the rule enforceable.

## Why does the treated arm sometimes say `unknown` delivery?

The currency rule is short, so the tokens it adds are smaller than the
variation between trials, and the token check cannot tell. The behaviour can:
every treated currency attempt produced the specified format
([the delivery check](methods.md#the-delivery-check)).

## Why is there no `AGENTS.md` or `CLAUDE.md` in this repository?

Every trial runs in a worktree of this repository. A root instruction file would
reach both arms of every experiment, including the arm that is supposed to have
none. CI fails if one appears. Guidance for contributors is in
[CONTRIBUTING.md](../CONTRIBUTING.md).

## How do I report an error?

Use the [error report form](https://github.com/erickdronski/contexttest-findings/issues/new?template=report-error.yml).
Confirmed errors are corrected and logged in [CORRECTIONS.md](../CORRECTIONS.md).
