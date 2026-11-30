# Getting started

Check the published results yourself, cheapest step first. The first three steps
need Python 3.9 or later and nothing else: no agent, no account, no network
after the clone.

## 1. Clone and print the results

```bash
git clone https://github.com/erickdronski/contexttest-findings.git
cd contexttest-findings
python3 tools/summarize_results.py
```

Each line is one experiment on one date: successes without and with the rule,
the exact p-value rounded to three decimals, and whether the result met the bar
its hypothesis set before any trial ran. The output is shown in the README under
"Check it yourself", and CI fails if the two ever differ. `--wide` prints one line
per report with intervals and versions.

## 2. Open a report

Every run has a self-contained HTML report. Open `index.html` in a browser; it
links all of them, with the figure from the README:

```bash
open index.html            # xdg-open on Linux
```

Each report shows the comparison, the measured outcomes with 95% intervals, and
every trial with its assertions. The JSON beside it holds the same data
([fields](reference/data.md#report-fields-this-repository-relies-on)).

## 3. Recompute every figure

```bash
python3 tools/verify_results.py
```

It recomputes every summary, interval, pairing table and p-value in every
report from its trial rows, checks every number in the README against the
reports, checks the SHA-256 of every evidence file, and confirms that each
fixture's tests fail before any change. The last line counts what it checked and
should end in `0 failure(s)`. `--list-claims` shows each README number with the
expression that computes it.

## 4. Run the reproduction offline

With Node.js 20.11 or later and network access to GitHub, this runs the
README's reproduction block end to end: real clones at the pinned commits, the
real harness and hidden check, and an offline stub in place of the model.

```bash
python3 tools/check_reproduce_block.py
```

The stub writes the format only when an instruction file in its worktree quotes
one, so the report shows the arms separating; it proves the pipeline, not the
agent.

## 5. Run it live

Replace the stub with a signed-in Codex CLI and run the same block from the
README by hand: [replicate an experiment](guides/replicate-an-experiment.md).

Next: read [the methods](methods.md) to see how the numbers are produced, and
[what the results do not show](../README.md#what-these-results-do-not-show).
