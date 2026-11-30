# Changelog

Notable changes to this repository's tools, checks and documentation. The
format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Published results are never edited; corrections to published claims or data are
recorded in `CORRECTIONS.md`.

## [Unreleased]

### Fixed

- The "Reproduce it" block in the README failed at its second command on a fresh
  clone (`fatal: unable to read tree (2669569…)`, exit 128): the pinned harness
  commit exists on GitHub only as a pull-request head. The block now checks out
  tag `v0.3.2`'s commit `9f7c6f1`, which has the same source tree, verifies the
  tree hash, and stops at the first failing command.

### Added

- `tools/check_reproduce_block.py` runs the README's reproduction block end to
  end in an empty directory with an offline stub agent (`tests/stub-agent/codex`)
  and checks that the report matches the published November 24 configuration.
  CI runs it in a new `reproduce` job.
