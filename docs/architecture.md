# How the repository works

This repository holds experiments and their results, not a tool. The harness,
ContextTest, lives in [its own repository](https://github.com/erickdronski/contexttest)
and is pinned by tag. What lives here is the evidence and five small
standard-library tools that publish it, protect it and check it.

## From experiment to published result

```text
experiments/<name>/            hypothesis, config, rule, fixture     (merged before any trial)
        │
        │  contexttest run        each trial in a fresh worktree:
        │                         place the rule → tools/sanitize_worktree.py → agent → assertions
        ▼
.contexttest/reports/<run>/    report.json, report.html              (local, ignored by Git)
        │
        │  tools/publish_report.py   replace machine paths, re-render, publish both files at once
        ▼
results/<name>/<date>/         report.json, report.html              (never edited again)
        │
        │  tools/summarize_results.py --write
        ▼
results/README.md, assets/results-*.svg, index.html, generated blocks in the README and docs
        │
        │  tools/verify_results.py   (CI, every push and pull request)
        ▼
every number recomputed from the trial rows; evidence hashes, fixtures and documents checked
```

## The tools

| Tool | Why it exists |
|---|---|
| `sanitize_worktree.py` | Without it, the control arm could open the candidate file, the hidden check or the README, and receive the treatment anyway. It deletes files, so it refuses to run anywhere but a worktree ContextTest created. |
| `publish_report.py` | A report written by the harness carries the experimenter's paths. Publishing must remove them without changing a single measurement, and must never overwrite published evidence. |
| `summarize_results.py` | A number typed by hand into a table can drift from its report. Every table, figure and page that shows results is generated from the reports instead. |
| `verify_results.py` | A research repository is only as good as the check that its evidence is intact. It recomputes what the harness computed and fails on any difference. |
| `check_reproduce_block.py` | The README's reproduction command is the first thing a skeptical reader runs. It is run in CI, end to end, so it keeps working. |

All five run on Python 3.9 or later with the standard library only, so checking
the results needs no install. They share one rule for errors: one line, prefixed
with the tool's name, and an exit status a script can test.

## What CI runs

| Job | What it proves |
|---|---|
| `tests (<os>, Python <version>)` | The tools' unit tests pass on Ubuntu (Python 3.9, 3.12, 3.14) and macOS (3.12, 3.14), including under Python 3.9's old parser; `verify_results.py` passes. |
| `lint (ruff)` | The tools and tests pass ruff's default rules for Python 3.9. |
| `README reproduction block runs end to end with an offline stub agent` | The README block runs from an empty directory; every live report is a byte-for-byte fixed point of the export with the pinned renderer; this commit's experiment and setup command run under the pinned harness. |

The job names are stable so that they can be required status checks on `main`
([RELEASING.md](../RELEASING.md#repository-settings)).

## Design decisions

- **No instruction file at the root.** Trials run in worktrees of this
  repository, so a root `AGENTS.md` or `CLAUDE.md` would reach both arms of every
  experiment. Contributor guidance lives in `CONTRIBUTING.md`, which the
  sanitizer removes.
- **Every document is part of the answer key.** The sanitizer removes every
  document, not a list of known ones, and a test fails if any file other than
  fixtures, `tools/`, `tests/` and `LICENSE` survives, or if a surviving file
  quotes a rule or a hidden check's expected output.
- **Published evidence is append-only.** New results add directories and
  manifest lines; corrections add entries to `CORRECTIONS.md`. Nothing under
  `results/` that is listed in `results/SHA256SUMS` is ever changed.
- **Pinned reproductions use the pinned tools.** A reproduction checks out the
  registration commit `af742fc`, so it runs that commit's sanitizer and fixtures,
  not today's. Changes to the tools here cannot change what a published run did.
