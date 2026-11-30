# Retracted — the treatment was never delivered

These reports were published on 2026-08-14 as a null result for a
scope-discipline rule. They are kept for the record, not as evidence.

The rule was written to `AGENTS.md`. Claude Code does not load `AGENTS.md` — it
loads `CLAUDE.md` — so neither arm received the rule, and the two arms were the
same experiment run twice. A tie was the only possible outcome.

The reports themselves show it. Each trial's total input tokens (uncached +
cache creation + cache read, across its three requests):

| arm | attempt 1 | attempt 2 | attempt 3 |
|---|---|---|---|
| no-scope-rule | 51,200 | 51,200 | 51,771 |
| scope-rule | 51,222 | 51,222 | 51,228 |

A delivered rule of this length adds roughly 120 tokens to every request, about
360 per trial. The observed difference is about 22 tokens per trial — the size
of a file listing, not of the rule.

The same check was reproduced on 2026-10-06 with Claude Code 2.1.272: a canary
instruction in `AGENTS.md` was ignored; the identical instruction in `CLAUDE.md`
was followed.

The experiment was re-run with the rule delivered through `CLAUDE.md`. See
`../2026-10-06/` and the README.

## Addendum, 2026-11-29

The text above is unchanged. Three facts it did not state:

- **The August setup.** These runs used ContextTest 0.2.0 with three attempts
  per arm, no setup command (`setupCommands` is 0, so nothing was removed from
  the agent's worktree), no recorded isolation from user-level settings (the
  report's `agent` has no `isolate` field), and no pinned model (`agent.model` is null; the transcripts record `claude-opus-4-6[1m]`).
  The October re-run changed all of these as well as the instruction file.
- **The token estimate.** "Roughly 120 tokens to every request" is the
  harness's estimate from the rule's size. When the same rule was delivered in
  October it added 415 input tokens per request (`comparison.deliveryCheck`
  in `../2026-10-06/report.json`), about 1,250 per trial; the August
  difference was about 22 per trial. See `CORRECTIONS.md`.
- **Machine paths.** `report.json` here keeps the local paths it was written
  with, because the file is kept unedited.
