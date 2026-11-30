# Contributing

This repository publishes controlled experiments on coding-agent instruction
files. A result must be falsifiable and reproducible; it does not have to be
interesting. Null results, failed predictions and replications that disagree
are published like any other.

## Ways to contribute

- **Propose an experiment:** a rule, a task that could tell the arms apart, and
  what would count as the rule working.
  [Form](https://github.com/erickdronski/contexttest-findings/issues/new?template=propose-experiment.yml) ·
  [guide](docs/guides/propose-an-experiment.md)
- **Submit a replication** of a published experiment.
  [Form](https://github.com/erickdronski/contexttest-findings/issues/new?template=replication.yml) ·
  [guide](docs/guides/replicate-an-experiment.md)
- **Report an error** in a published claim or number.
  [Form](https://github.com/erickdronski/contexttest-findings/issues/new?template=report-error.yml)
- **Fix a tool or a document.** Open an issue first for anything larger than a
  typo, using the
  [tool bug form](https://github.com/erickdronski/contexttest-findings/issues/new?template=tool-bug.yml)
  for a defect in `tools/`.

Questions about running ContextTest itself belong in
[the harness's repository](https://github.com/erickdronski/contexttest).

## Rules that protect the experiments

Every trial runs in a worktree of this repository, so some ordinary repository
habits would change the experiments. These rules are checked in CI where they
can be.

1. **No instruction file at the root.** A root `AGENTS.md`, `CLAUDE.md`,
   `GEMINI.md`, `.cursorrules`, `.cursor/` or `.github/copilot-instructions.md`
   would reach both arms of every experiment, including the arm that is supposed
   to have none. Guidance for people and agents working on this repository is
   this file. `tools/verify_results.py` fails if one appears.
2. **Every document is part of the answer key.** A new document can describe
   what an experiment expects, so `tools/sanitize_worktree.py` removes it from
   trial worktrees. A new root file or directory that is not a fixture, a tool
   or a test must be added to its `ANSWER_KEY` in the same pull request; the
   sanitizer test fails otherwise. Nothing in `tools/` or `tests/` may quote a
   candidate rule or a hidden check's expected value; a test checks that too.
3. **Registered material never changes.** After an experiment's registration
   pull request merges, its `HYPOTHESIS.md`, `contexttest.json`, candidate file
   and fixture are fixed. A change is a new experiment.
4. **Published evidence is never edited or deleted.** That covers every
   `report.json` and `report.html` under `results/` and the existing text of
   each `RETRACTED.md` (a dated addendum at the end is allowed).
   `results/SHA256SUMS` lists every evidence file; a line in it never changes.
   A correction is a new entry in [CORRECTIONS.md](CORRECTIONS.md).
5. **Experiment directories are never renamed or moved.** Task prompts,
   assertions and published reports name them.
6. **History is never rewritten.** Commit `af742fc` is the registration of the
   published experiments and the base of every published trial.
7. **No number is typed by hand.** Each number in the README, an experiment
   page, `docs/methods.md`, `docs/run-log.md` or the replication guide is a claim
   template in `results/verification.json`, computed from the reports, or a
   generated block that `tools/summarize_results.py --write` fills. CI fails on
   any number that is neither.
8. **The tools stay small.** Standard library only, Python 3.9 or later, one
   line per error, a documented exit status.

## Running an experiment: two pull requests

1. **Registration.** One pull request adds `experiments/<name>/`: the config,
   `HYPOTHESIS.md`, the candidate file, the fixture and the experiment's page. It
   merges before the first trial. The hypothesis states the experiment's role,
   its prediction, a numeric bar for "the rule works", and what would falsify the
   harness rather than the rule. See
   [propose an experiment](docs/guides/propose-an-experiment.md).
2. **Results.** A second pull request adds `results/<name>/<date>/`, exported
   with `tools/publish_report.py`, with the regenerated index and figure, the
   run-log entries, and any deviation from the plan stated on the experiment's
   page and in the README. See [publish results](docs/guides/publish-results.md).

### Log every batch

Every batch of trials you start goes into [docs/run-log.md](docs/run-log.md),
including batches that stopped before the model ran, with the reason. A result
that leaves out failed batches cannot be read correctly.

## Checks to run before opening a pull request

```bash
python3 -m unittest discover -s tests          # the tools' tests
python3 tools/verify_results.py                # every published figure, the evidence, the documents
python3 tools/summarize_results.py --check     # generated tables, figure and page are current
```

CI also lints `tools/` and `tests/` with ruff 0.17.5 (`ruff check --target-version
py39 tools tests tests/stub-agent/codex`), runs the tests on Python 3.9, 3.12 and
3.14, re-exports every report with the pinned renderer, and runs the README's
reproduction block with an offline stub agent. None of it needs an API key.

Record each user-visible change under "Unreleased" in
[CHANGELOG.md](CHANGELOG.md). Commit messages start with an imperative subject
line, and the body says what was wrong and what changed.

## License

By contributing you agree that your contribution is licensed under the
repository's [MIT license](LICENSE), which covers its code, data and text.
Participation is governed by the [code of conduct](CODE_OF_CONDUCT.md).
