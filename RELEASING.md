# Releasing results

A release is a dated tag, `results-<local date>` with an optional scope such as
`-codex`, on the `main` commit that merged a results pull request, and a GitHub
release with the report files attached. Releases are what readers cite, so a
tag never moves and its files never change.

## Steps

1. The experiment's registration pull request merged before its first trial
   ([CONTRIBUTING.md](CONTRIBUTING.md#running-an-experiment-two-pull-requests)).
2. Run it with the pinned harness and export each report with
   `tools/publish_report.py` ([publish results](docs/guides/publish-results.md)).
3. Run `python3 tools/verify_results.py --write-manifest` and
   `python3 tools/summarize_results.py --write`, add the run-log entries, and open
   the results pull request. Every required check must pass before it merges.
4. Tag the merge commit and push the tag:
   `git tag -a results-<date>[-<scope>] -m "<title>"`.
5. Create the release from the tag with the template below, attach every new
   `report.json` and `report.html`, and check that each attached file's SHA-256
   equals its line in `results/SHA256SUMS`.
6. Update `version` and `date-released` in [CITATION.cff](CITATION.cff) and add a
   section for the tag to [CHANGELOG.md](CHANGELOG.md).

## Release notes template

```markdown
Title: Results <YYYY-MM-DD> · <experiment> on <agent> (<first run | replication N>)

**Result.** <successes without and with the rule, difference in points, exact p, pairs>.

**Against the registered bar.** <bar, quoted> → <met | missed>; prediction <held | failed>.

**Pinned.** Fixture commit <sha>. ContextTest <tag>. <agent CLI and version>, <model>.

**Excluded.** <batches that produced no valid observation, with the reason, or "none">.

**Limits.** <two lines, and a link to "What these results do not show">.

**Files.** report.html and report.json for each run are attached and are byte-identical
to results/<path>/ at this tag (see results/SHA256SUMS).
```

Use the experiment's directory name in the title, never another name for it.

## Repository settings

These settings protect the evidence and are applied by the repository owner on
GitHub; they are recorded here so a reader can compare them with what is set.

**Ruleset for `main`** (branch, default branch):

- block deletion and non-fast-forward pushes;
- require a pull request before merging (no approvals required for a single
  maintainer), so every change runs CI before it lands;
- require these status checks to pass, which are the jobs in
  `.github/workflows/ci.yml` (a test fails if the list and the workflow
  disagree):

<!-- required-checks:start -->
- `tests (ubuntu-24.04, Python 3.9)`
- `tests (ubuntu-24.04, Python 3.12)`
- `tests (ubuntu-24.04, Python 3.14)`
- `tests (macos-latest, Python 3.12)`
- `tests (macos-latest, Python 3.14)`
- `lint (ruff)`
- `README reproduction block runs end to end with an offline stub agent`
<!-- required-checks:end -->

**Ruleset for tags `refs/tags/results-*`:** block deletion, updates and
non-fast-forward pushes, so a cited release cannot move.

**GitHub Pages:** deploy from the `main` branch, root folder. `index.html` (the
results page) and `.nojekyll` are already in the repository; once Pages serves
them, set the repository's homepage to the Pages address and link it from the
README's "Check it yourself".

**Labels** used by the issue forms: `experiment-proposal`, `replication`,
`correction`, `bug`.

**About box.** Description: "Pre-registered A/B experiments on whether CLAUDE.md
and AGENTS.md rules change what coding agents write. Real Claude Code and Codex
runs, every report published, including a failed prediction and a retraction."
Topics: `agents-md`, `claude-code`, `claude-md`, `codex`, `coding-agents`,
`ai-agents`, `evaluation`, `llm-evaluation`, `experiments`,
`reproducible-research`, `preregistration`, `replication`, `null-results`,
`ab-testing`.

## Existing releases to bring in line

The three releases published before this file existed do not all follow it:

- `results-2026-11-24-codex` is titled "Codex checkout-format replication"; the
  experiment is `currency-format-codex`, so the title should use that name.
- `results-2026-10-06` and `results-2026-11-20-codex` have no files attached.
  Attach each report of those dates (`results/*/2026-10-06/**` and
  `results/currency-format-codex/2026-11-20/`) from the tagged commit, after
  checking each file's SHA-256 against `results/SHA256SUMS`.

Editing a release's title and assets does not change its tag or the files in the
repository.
