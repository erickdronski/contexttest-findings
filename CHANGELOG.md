# Changelog

Notable changes to this repository's tools, checks and documentation. The
format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Published results are never edited; corrections to published claims or data are
recorded in `CORRECTIONS.md`.

## [Unreleased]

### Breaking

- `tools/sanitize_worktree.py` now refuses to run in a linked worktree that
  ContextTest did not create (anywhere other than
  `<repository>/.contexttest/worktrees/<run>/<trial>`), and refuses to delete
  answer-key paths that hold uncommitted or untracked work. Experiments are
  unaffected: the harness creates its worktrees in that place and they are
  clean. Migration: to sanitize a disposable worktree elsewhere, pass
  `--allow-any-worktree`; to discard work in answer-key paths, pass `--force`.
  Exit status 2 now means a usage error (an unknown argument).

### Fixed

- `tools/sanitize_worktree.py` ignored its arguments, so `--help`, `--dry-run`
  or a typo deleted the answer-key files of any linked worktree it was run in,
  including a developer's own worktree with uncommitted or untracked work. It
  now parses its arguments: `--help` prints usage, unknown arguments exit 2,
  and nothing is deleted in either case.

- The "Reproduce it" block in the README failed at its second command on a fresh
  clone (`fatal: unable to read tree (2669569…)`, exit 128): the pinned harness
  commit exists on GitHub only as a pull-request head. The block now checks out
  tag `v0.3.2`'s commit `9f7c6f1`, which has the same source tree, verifies the
  tree hash, and stops at the first failing command.

### Added

- `tools/sanitize_worktree.py --dry-run` lists what would be removed and
  removes nothing; `--verbose` prints each removed path.
- CI runs this commit's `currency-format-codex` experiment under the pinned
  harness with the offline stub agent, so the sanitizer is exercised in a real
  ContextTest trial worktree.

- `tools/check_reproduce_block.py` runs the README's reproduction block end to
  end in an empty directory with an offline stub agent (`tests/stub-agent/codex`)
  and checks that the report matches the published November 24 configuration.
  CI runs it in a new `reproduce` job.
