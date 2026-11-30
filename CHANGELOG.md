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
- `tools/publish_report.py`'s default renderer is now pinned to ContextTest
  v0.3.2 (`npx --yes github:erickdronski/contexttest#v0.3.2`), the release that
  rendered the published reports, instead of whatever the harness's default
  branch held on the day of the export. Re-exports stay byte-identical when a
  later ContextTest release changes its HTML. Migration: to render with another
  version, set `CONTEXTTEST_CLI`, for example
  `CONTEXTTEST_CLI="node ../contexttest/src/cli.mjs"`.

- `tools/publish_report.py` now exits 130 after Ctrl-C and 128 plus the signal
  number after SIGTERM or SIGHUP, printing one line, where before the process
  was killed by the signal (a parent saw a negative return code, a shell the
  same 130, 143 or 129). With `--omit-agent-transcripts` the published JSON has
  a new top-level `export` field. Migration: a caller that checks for a
  negative return code should check for 130, 143 or 129; a strict JSON schema
  should allow `export`.

### Fixed

- The "Reproduce it" block in the README failed at its second command on a fresh
  clone (`fatal: unable to read tree (2669569…)`, exit 128): the pinned harness
  commit exists on GitHub only as a pull-request head. The block now checks out
  tag `v0.3.2`'s commit `9f7c6f1`, which has the same source tree, verifies the
  tree hash, and stops at the first failing command.
- `tools/publish_report.py` corrupted agent transcripts: its pattern for a trial
  worktree path also consumed the characters after the path (an escaped
  newline, a backslash, `:`, `,`, `)`), and its repository and home
  replacements had no boundary, so `<repo>-backup` or `/Users/samantha` were
  rewritten too. Sixteen published October transcripts were altered; they are
  listed, with the effect on results (none), in `CORRECTIONS.md`. Replacements
  now match whole paths only, and a repository path with fewer than two
  components (`/app`) is refused instead of being replaced inside unrelated
  text. A home directory that short (`HOME=/`) is left unreplaced instead of
  producing a misleading "machine home path" refusal.
- `tools/sanitize_worktree.py` ignored its arguments, so `--help`, `--dry-run`
  or a typo deleted the answer-key files of any linked worktree it was run in,
  including a developer's own worktree with uncommitted or untracked work. It
  now parses its arguments: `--help` prints usage, unknown arguments exit 2,
  and nothing is deleted in either case.
- `tools/publish_report.py --omit-agent-transcripts` looked for trials only
  under `variants`, so for an ablation report (trials under `arms`) it omitted
  nothing and still exited 0. It now replaces the transcripts of every trial in
  any report kind, checks that none survived, and refuses a report kind it does
  not know rather than guessing.
- `tools/publish_report.py` crashed with a Python traceback on input that was
  valid JSON but not a report (a list, a string, `"variants": null`, variants
  holding strings), on deeply nested input and on Ctrl-C. It now checks the
  report's shape before doing anything and prints one line naming the file and
  the problem, for example `input.json is not a ContextTest report: top level
  is a list, expected an object`. Invalid JSON, non-UTF-8 input and unreadable
  files are reported the same way; a key repeated in one object is refused
  instead of silently keeping the last value. Ctrl-C prints one line and exits
  130 with nothing published.
- The check that refuses to publish a report containing a home directory
  missed common forms: `/Users/alice` with no trailing slash, `/home/bob` before
  a space, `HOME="/Users/carol"`, `/root/...`, lowercase `/users/...`, `~ivan/`
  and WSL paths. It now finds all of them, and also refuses leftover
  `/.contexttest/worktrees/` or `/.contexttest/reports/` paths. Web URLs such as
  `https://api.github.com/users/<name>` are not mistaken for homes. CI uses the
  same function instead of a weaker copy of the pattern.
- `tools/sanitize_worktree.py` removed only the README, results, `.github` and
  one level of experiment files, so a nested or hidden experiment config, a
  `CLAUDE.candidate.MD`, `RESULTS.md`, `README.rst`, and any future `docs/`,
  experiment page or root document stayed visible to the agent in both arms.
  It now removes every root document (including ones not written yet:
  `CONTRIBUTING.md`, `SECURITY.md`, `SUPPORT.md`, `CODE_OF_CONDUCT.md`,
  `CITATION.cff`, `RELEASING.md`, `docs/`, `assets/`, Pages files), experiment
  pages, and answer-key files at any depth under `experiments/` outside a
  fixture, in any letter case. A test sanitizes a worktree of this repository
  and fails if anything other than fixtures, `tools/`, `tests/`, `LICENSE` and
  Git metadata remains; it replaces CI's deny-list shell check.
- Nothing checked what the files left in a trial worktree say. `tools/` and
  `tests/` stay visible to the agent in both arms, so a tool, test or stub that
  quoted the house format or a sentence of a candidate rule would hand the
  control arm the treatment. The sanitizer test now fails if any surviving file
  outside a fixture contains a sentence of a candidate rule or a value a hidden
  check expects. Fixtures are exempt: they are the task, and one deliberately
  shows the format.
- A report exported from a different checkout than the one that produced it
  kept the producing checkout's worktree paths (only the current directory's
  repository was scrubbed) and was published with exit 0. The export tool now
  also scrubs the producing checkout, read from the report's own
  `artifacts.json` path, and refuses any `/.contexttest/worktrees/` path it
  still cannot place.
- An export stopped by SIGTERM or SIGHUP left its `.report-draft-*` staging
  directory beside the destination, inside `results/`, where `git add` would
  commit it; a failed export also left behind the parent directories it had
  created. Both signals now unwind the export (exit status 128 plus the signal
  number, nothing published), failures remove the directories the run created,
  and `.gitignore` ignores `.report-draft-*/`.
- The test suite failed for contributors whose Git configuration signs commits
  (the sanitizer test inherited it) and with `HOME=/` (four export tests). Test
  repositories now ignore the global and system Git configuration, and export
  tests fix the home directory. The tests also no longer use the parenthesised
  multi-item `with` statement, which Python documents only from 3.10.

### Changed

- The README states three limits of the method it did not state before: the
  second runs of `currency-format` and `currency-format-redundant` were added
  after the first results and are not in the pre-registered design (so the
  pooled p-values describe ten pairs rather than test a plan); a control agent
  could reach the treated arm's instruction file in the sibling worktree (two
  October Codex control agents listed it, none opened it); and timings include
  contention from two concurrent trials. It also names the part of the Codex
  prediction that failed (untreated Codex mostly wrote a bare `12.50`, not a
  symbol-prefixed price).
- README corrections, each logged in `CORRECTIONS.md` where it changes a
  published claim: the token cost of a delivered rule is the measured 415 to 423
  per request, not the estimated 120; three statements without a published
  record say so; the "Harness fix" link highlights the memory-fix lines
  (`#L7-L12`); commit `af742fc` holds no result "from the re-run" (it holds the
  retracted August reports); one p-value convention (three decimals); the
  layout notes that `currency-format-codex` reuses `currency-format`'s fixture
  and that directory dates are US Eastern while report timestamps are UTC; the
  retracted reports keep their local paths because they are unedited; the
  unsourced word "popular" is gone.
- `tools/publish_report.py` errors now say what to do: outside a Git checkout,
  `git` missing, an unparseable `CONTEXTTEST_CLI`, a renderer that is missing,
  fails (with its last line of output) or writes no HTML, a destination under a
  file, and an unwritable parent each get one line instead of a raw subprocess
  error or a `[Errno 2]` naming a deleted staging file. The renderer's own
  output is captured and shown only on failure or with the new `--verbose`, so
  a successful run no longer starts with a line naming the staging directory.
  `--help` documents `CONTEXTTEST_CLI` (and how to quote a path with spaces),
  the default renderer download, the working-directory rule and the exit
  statuses.
- `tools/publish_report.py --help` lists exit statuses 143 and 129 (stopped
  by SIGTERM or SIGHUP), which it already returned.
- A refused export now names the offending path, with the user name masked
  (`'/Users/a***'`), instead of only saying that one exists.
- CI pins every action to a commit SHA of a current release
  (`actions/checkout` v7.0.1, `actions/setup-python` v7.1.0, `actions/setup-node`
  v7.1.0), which removes the Node 20 deprecation warning on every run; runs the
  tests and the verifier on Python 3.9, 3.12 and 3.14 on Ubuntu and macOS (3.9
  on Ubuntu only, where setup-python offers it), including a run under Python
  3.9's old parser; lints `tools/` and `tests/` with ruff 0.17.5; sets timeouts
  and cancels superseded pull-request runs. Dependabot keeps the action pins
  current. Job names are stable so they can be required status checks on
  `main`.

### Added

- `CORRECTIONS.md`: the dated record of corrections to published claims and
  data, starting with the transcript erratum above, the November 20 miscount
  correction and the October 6 retraction. A test checks that exactly the
  listed transcripts, and no others, are damaged.
- `tools/verify_results.py` recomputes every published figure from the raw
  trial rows and fails on any change: every summary, Wilson interval, pairing
  table, p-value, evidence label and verdict; every pooled row against its
  source runs; and every figure in the README, each declared in
  `results/verification.json` as a template computed from the reports (a
  number in the README's prose that no template produces fails too). It also
  checks a SHA-256 manifest of all published evidence (`results/SHA256SUMS`:
  reports, hypotheses, configs, candidate files, fixtures), machine paths,
  leftover export staging directories, the experiment layout, that each
  fixture fails before any change with its recorded error, that no instruction
  file sits at the repository root, that a sample larger than a hypothesis
  planned is disclosed, that exactly the transcripts in `CORRECTIONS.md` are
  damaged, and that no control-arm transcript contains the treated arm's
  instruction text. `--fixed-point --renderer CMD` also re-exports every live
  report and requires identical bytes. CI runs both; the inline checks in the
  workflow file are replaced by it, so they can be run locally.
- `tests/test_verify_results.py` applies nineteen kinds of tampering to a copy
  of the repository (edited README figures, a flipped trial, an edited pooled
  p-value, edited HTML, an edited retracted report, a deleted report, a broken
  fixture, an edited hypothesis or hidden check, a staging directory, machine
  paths, an unlisted report, a root instruction file, an undisclosed deviation,
  an unlisted damaged transcript) and requires each to fail verification.
- `tools/summarize_results.py` prints one line per result set (`--wide`: one per
  report, with Wilson intervals, versions and exact p) and regenerates every file
  that shows the results: `results/README.md`, an index of all thirteen reports
  with intervals, exact p-values, evidence labels, provenance and links to each
  JSON and HTML file, retracted reports labelled; the results figure
  (`assets/results-light.svg`, `assets/results-dark.svg`), a dot plot of task
  success with 95% intervals sized for a phone; and `index.html` with
  `.nojekyll`, a self-contained page that links every report, so the HTML reports
  can be opened with one click once GitHub Pages serves the repository (until
  then, the index says to download a report or open `index.html` from a clone).
  It also refreshes generated blocks, marked
  `<!-- begin generated: NAME -->`, in the README, experiment pages and docs.
  `--check` exits 1 when any of these differs from what the reports produce;
  `tools/verify_results.py` runs the same check in CI and treats numbers inside
  a generated block as computed.
- `docs/`: `methods.md` (design, arm order and concurrency, isolation, what
  sanitizing removes and cannot, grading, pre-registration with the commands
  that check it, how to read p-values, intervals and the evidence labels
  *anecdotal*, *early*, *directional*, *convincing* and *strong*, pooling, the
  delivery check, the deviation from the registered plan, and every threat to
  validity); `run-log.md` (every published run in the order it was written,
  generated, and every attempt without a published report, labelled as such);
  `reference/data.md` (layout, naming, the report fields used here, what
  publication changed, integrity); `reference/cli.md` (every option, variable
  and exit status of the five tools; a test fails when it and the tools' help
  disagree); `reference/glossary.md`; `architecture.md`; `getting-started.md`;
  `faq.md`; and guides to propose, replicate and publish an experiment. Their
  figures are claims in `results/verification.json` or generated blocks, so CI
  checks them.
- `results/verdicts.json` restates each experiment's registered bar (quoted word
  for word from its `HYPOTHESIS.md`, which a test checks) so the indexes can say
  whether a result met its bar and whether that was predicted. A criterion that
  no assertion measured (unrequested validation in `scope-discipline-open`) is
  shown as not graded and never counts as met.
- `assets/contexttest-findings-mark.svg`, the repository's mark from the family
  standard, unchanged.
- `tools/check_reproduce_block.py` runs the README's reproduction block end to
  end in an empty directory with an offline stub agent (`tests/stub-agent/codex`)
  and checks that the report matches the published November 24 configuration.
  CI runs it in a new `reproduce` job.
- CI runs this commit's `currency-format-codex` experiment under the pinned
  harness with the offline stub agent, so the sanitizer is exercised in a real
  ContextTest trial worktree.
- `tools/sanitize_worktree.py --dry-run` lists what would be removed and
  removes nothing; `--verbose` prints each removed path.
- `--omit-agent-transcripts` records the omission in the published JSON as
  `"export": {"agentTranscripts": "omitted"}`, so a reader does not have to
  infer it from the placeholder text.
- `.gitattributes` marks `results/**` and `experiments/**` as never converted,
  so a checkout with `core.autocrlf=true` (Git for Windows' default) keeps the
  published bytes; before, the 267-byte rule became 274 bytes. The pinned
  `af742fc` checkout has no attributes file, so the README tells Windows users
  to clone with `-c core.autocrlf=false`.
- Each retracted results folder has a `README.md` holding only a caution notice,
  which GitHub shows under the file list: the reports there are kept for the
  record, are not evidence, and should be read after `RETRACTED.md`. Before, the
  folder view showed three file names and the retracted HTML reports read like
  any other result. The reports and the existing text of `RETRACTED.md` are
  unchanged; a test checks that every `-retracted` folder has the notice.
- A dated addendum at the end of each `RETRACTED.md` (the original text is
  unchanged) states the August setup (ContextTest 0.2.0, three attempts, no
  setup command, no recorded isolation, no pinned model), the measured token
  cost of the delivered rule against the estimate in the note, and why the
  retracted JSON keeps local paths.
