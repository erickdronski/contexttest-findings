## What this changes or publishes

## Checklist

- [ ] `python3 -m unittest discover -s tests` and `python3 tools/verify_results.py` pass
- [ ] No published report, hypothesis, experiment config, candidate file, fixture or existing `RETRACTED.md` text is modified or deleted
- [ ] No instruction file (`AGENTS.md`, `CLAUDE.md` or similar) is added at the repository root
- [ ] Any new root document or directory is added to `ANSWER_KEY` in `tools/sanitize_worktree.py`
- [ ] Every new number in the README, an experiment page or a checked document is a claim in `results/verification.json` or a generated block
- [ ] User-visible changes are recorded under "Unreleased" in `CHANGELOG.md`

## For results

- [ ] The hypothesis and config merged before the first trial: <!-- link the registration commit -->
- [ ] Reports were exported with `tools/publish_report.py` into new directories
- [ ] `docs/run-log.md` lists every batch, including batches that produced no valid observation
- [ ] Deviations from the registered plan are stated on the experiment's page and in the README
- [ ] A change to an earlier claim has an entry in `CORRECTIONS.md`
