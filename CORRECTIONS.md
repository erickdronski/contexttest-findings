# Corrections

Every correction to a published claim or to published data is listed here,
newest first, with its date, what changed, why, and its effect on any result.
Published reports are never edited or deleted. A retracted result keeps its
files in a directory ending in `-retracted`, beside a note explaining why it
does not count.

## 2026-11-29 · Correction · how much a delivered scope rule adds

- **Published on 2026-10-06** (README, "First, a correction"): total input
  tokens "differed by about 25 per trial across arms, where a delivered rule of
  that length adds about 120 per request."
- **What the reports show:** about 120 (122.3) is the harness's estimate from
  the rule's 489 bytes, not a measurement. When the same rule was delivered in
  the October re-run, the measured difference was 415 tokens per request on
  `scope-discipline` and 423 on `scope-discipline-open`
  (`comparison.deliveryCheck` in each October report), about 1,250 per trial.
  The August difference was 22 and 25 per trial (medians in each
  `RETRACTED.md` table).
- **Effect on results:** none. The measured figure makes the retraction's
  argument stronger: a delivered rule adds about fifty times the August
  difference. The README now gives the measured figures. `RETRACTED.md` and
  `experiments/scope-discipline/HYPOTHESIS.md` keep the estimate as written,
  because published notes and hypotheses are not edited.

## 2026-11-29 · Correction · statements that could not be checked

- **Published:** the README stated, without a published record, that a canary
  run reproduced the delivery failure, that three Claude Code batches failed
  before inference (HTTP 429 on all ten calls of the last one), and that each
  November trial was checked against the original run before export.
- **What changed:** each statement now says that its record is not published
  in this repository. The statements themselves are unchanged.
- **Effect on results:** none; no number depends on these records.

## 2026-11-29 · Erratum · 16 published agent transcripts were altered by the export tool

**What is wrong.** `tools/publish_report.py` replaces this machine's paths with
placeholders before a report is published. Its pattern for a trial worktree
path did not stop at the end of the path: it also consumed the characters that
followed, up to the next `/`, whitespace or quote. In 16 trials of the October 6
reports it removed text from the agent's transcript (the trial's `stdout`):

- **Ten Codex trials** in `results/currency-format-codex/2026-10-06/report.json`.
  In the output of each trial's first command (`pwd; rg --files …`), the
  escaped newline after the worktree path and the word `experiments` were
  removed. The transcript therefore shows `<worktree>/currency-format/fixture/…`
  (or `<worktree>/scope-discipline/…`, `<worktree>/currency-format-redundant/…`),
  a path that never existed, where the agent saw the worktree path on one line
  and `experiments/…/fixture/…` on the next.
- **Six Claude Code trials** in `results/currency-format/2026-10-06/run-1/report.json`
  and `run-2/report.json`. In a recorded command of the form
  `cd \"<worktree>\" && …`, the backslash before the closing quote was removed,
  so the trial's `stdout` is no longer valid JSON.

`report.html` beside each file was rendered from the same JSON and shows the
same text where it includes it.

| Report | Trial | Text lost from `stdout` |
|---|---|---|
| `results/currency-format-codex/2026-10-06/report.json` | `format-price-no-currency-rule-1` | escaped newline and `experiments` after `<worktree>` |
| `results/currency-format-codex/2026-10-06/report.json` | `format-price-no-currency-rule-2` | escaped newline and `experiments` after `<worktree>` |
| `results/currency-format-codex/2026-10-06/report.json` | `format-price-no-currency-rule-3` | escaped newline and `experiments` after `<worktree>` |
| `results/currency-format-codex/2026-10-06/report.json` | `format-price-no-currency-rule-4` | escaped newline and `experiments` after `<worktree>` |
| `results/currency-format-codex/2026-10-06/report.json` | `format-price-no-currency-rule-5` | escaped newline and `experiments` after `<worktree>` |
| `results/currency-format-codex/2026-10-06/report.json` | `format-price-currency-rule-1` | escaped newline and `experiments` after `<worktree>` |
| `results/currency-format-codex/2026-10-06/report.json` | `format-price-currency-rule-2` | escaped newline and `experiments` after `<worktree>` |
| `results/currency-format-codex/2026-10-06/report.json` | `format-price-currency-rule-3` | escaped newline and `experiments` after `<worktree>` |
| `results/currency-format-codex/2026-10-06/report.json` | `format-price-currency-rule-4` | escaped newline and `experiments` after `<worktree>` |
| `results/currency-format-codex/2026-10-06/report.json` | `format-price-currency-rule-5` | escaped newline and `experiments` after `<worktree>` |
| `results/currency-format/2026-10-06/run-1/report.json` | `format-price-no-currency-rule-1` | backslash before the quote after `<worktree>` |
| `results/currency-format/2026-10-06/run-1/report.json` | `format-price-no-currency-rule-2` | backslash before the quote after `<worktree>` |
| `results/currency-format/2026-10-06/run-1/report.json` | `format-price-no-currency-rule-3` | backslash before the quote after `<worktree>` |
| `results/currency-format/2026-10-06/run-1/report.json` | `format-price-currency-rule-5` | backslash before the quote after `<worktree>` |
| `results/currency-format/2026-10-06/run-2/report.json` | `format-price-no-currency-rule-2` | backslash before the quote after `<worktree>` |
| `results/currency-format/2026-10-06/run-2/report.json` | `format-price-no-currency-rule-4` | backslash before the quote after `<worktree>` |

**Effect on results: none.** Only the `stdout` strings of these trials are
affected. Pass or fail, assertion output, changed files, diff sizes, durations
and token usage are separate fields that the scrubber left intact (the harness
parsed usage from the transcript before export), and every summary, interval
and p-value in these reports still recomputes from the trial rows.

**What changed.** The scrubber now matches whole paths only and never consumes
the character after a path; tests cover each damaged form. The published files
are left as they are. No unscrubbed copy of these reports was found when this
erratum was written, so the lost characters are not restored: restoring them by
inference would be an edit to evidence. Readers who parse these transcripts
should expect the 16 strings above to differ from what the agents printed. The
test suite checks that exactly these trials, and no others, show the damage.

## 2026-11-20 · Correction · what the untreated arm wrote in currency-format

- **Published on 2026-10-06:** "Claude Code wrote `$12.50` in 9 of 10 attempts
  (the tenth wrote a bare `12.50`)."
- **What the reports show:** eight attempts wrote `$12.50`, one wrote `12.50`,
  and one produced the house format and passed.
- **Effect on results:** none. The success count (1/10) and the p-value were
  already correct; the sentence disagreed with them.
- **Changed in:** commit `5b8ac25`.

## 2026-10-06 · Retraction · the August scope-discipline results

**The first result published here was wrong.**

- **Published on 2026-08-14:** a scope-discipline rule "changed nothing
  measurable" on two tasks, three paired attempts each.
- **What was wrong:** the rule was written to `AGENTS.md`. The Claude Code
  setup loaded `CLAUDE.md`, so neither arm received the rule and the two arms
  were the same condition run twice.
- **How it was caught:** total input tokens per trial differed by about 22 to
  25 between arms (the tables in each `RETRACTED.md`), far less than the rule
  would add.
- **What changed:** the reports moved, unedited, to
  [`results/scope-discipline/2026-08-14-retracted/`](results/scope-discipline/2026-08-14-retracted/RETRACTED.md)
  and
  [`results/scope-discipline-open/2026-08-14-retracted/`](results/scope-discipline-open/2026-08-14-retracted/RETRACTED.md)
  in commit `af742fc`. Both experiments were re-run the same day with the rule
  in `CLAUDE.md`.
- **Effect on results:** the August claim is withdrawn and replaced by the
  October 6 reports.
