# Propose an experiment

From an idea to a hypothesis that is committed before any trial runs. The bar is
that a result must be falsifiable and reproducible, not that it must be
interesting; null results and failed predictions are published like any other.

## 1. Open a proposal

Use the [experiment proposal form](https://github.com/erickdronski/contexttest-findings/issues/new?template=propose-experiment.yml).
It asks for:

- **the rule, word for word**, as it would appear in `CLAUDE.md` or `AGENTS.md`;
- **the agent** and the instruction file it reads;
- **the task prompt**, word for word;
- **how it is graded**: the tests the agent can read, and any check it cannot;
- **what would count as the rule working**, as a number;
- **your prediction**, and why this task can tell the two arms apart.

A good experiment isolates one rule and uses a task where that rule could
plausibly change the result. If you cannot say in advance what "it worked"
looks like, the experiment will not answer anything.

## 2. Build the experiment directory

One pull request adds `experiments/<name>/` and nothing else:

```text
experiments/<name>/
  contexttest.json        agent, pinned model, five attempts, the task and its assertions
  HYPOTHESIS.md           role, prediction, bar, and what would falsify the harness
  CLAUDE.candidate.md     the rule (AGENTS.candidate.md for Codex)
  fixture/                the code the agent edits, with its visible tests
  README.md               the experiment's page, from an existing page as a template
```

Copy an existing experiment and change it. The config must:

- pin `agent.model` and set `"isolate": true`;
- run `["python3", "tools/sanitize_worktree.py"]` as its setup command;
- have exactly one treated variant, whose `source` is the candidate file;
- keep any check the agent must not see in the config's assertions, never in the
  fixture.

The fixture's own tests must fail before any change, for the right reason. Add
the expected error to `fixtures` in `results/verification.json`, and the
experiment's bar to `results/verdicts.json`, quoted word for word from
`HYPOTHESIS.md` (that file lives under `results/`, which the sanitizer
removes before a trial).

Then run, without any agent:

```bash
python3 -m unittest discover -s tests
python3 tools/verify_results.py --write-manifest   # appends the new evidence files
python3 tools/summarize_results.py --write          # refreshes the experiment page blocks
python3 tools/verify_results.py
```

## 3. Merge before any trial

The pull request is reviewed and merged before the first trial. Its merge commit
is the registration: the hypothesis, the bar and the hidden check are fixed in
public history, and every report the experiment produces records that commit.
After it merges, `HYPOTHESIS.md`, the config, the candidate file and the fixture
never change. A correction to any of them is a new experiment.

Next: [replicate or run it](replicate-an-experiment.md), then
[publish the results](publish-results.md).
