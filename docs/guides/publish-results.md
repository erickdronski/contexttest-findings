# Publish results

From a finished run to a published, verified result. The steps keep three
promises: published evidence is never edited, every number shown is computed
from the reports, and every batch attempted is on the record. The release steps
that follow a merge are in [RELEASING.md](../../RELEASING.md).

## 1. Export the report

Run the export from the root of the checkout that produced the report, into a
directory that does not exist yet:

```bash
python3 tools/publish_report.py .contexttest/reports/<run>/report.json results/<experiment>/<date>
```

Use `results/<experiment>/<date>/run-1` (and `run-2`) when a date has more than
one run, and pool them into `results/<experiment>/<date>/pooled` with
`contexttest aggregate`, then export the pooled report the same way. The date is
your local date. Add `--omit-agent-transcripts` when the transcripts contain
anything you would not publish; the omission is recorded in the report.

The tool replaces this machine's paths and refuses to publish a report that
still holds a home directory, but it is not a general secret scanner. Read the
JSON before committing it ([what it changes](../reference/data.md#what-publication-changed)).

## 2. Record and regenerate

```bash
python3 tools/verify_results.py --write-manifest    # adds the new files to results/SHA256SUMS
python3 tools/summarize_results.py --write           # index, figure, Pages page, generated blocks
```

Then, by hand:

- add every batch you attempted, including any that produced no valid
  observation, to [docs/run-log.md](../run-log.md);
- state any departure from the hypothesis on the experiment's page and in the
  README's limits;
- if a README sentence changes, add each number in it to
  `results/verification.json` as a claim template;
- if the result changes an earlier claim, add an entry to
  [CORRECTIONS.md](../../CORRECTIONS.md), and record user-visible changes under
  "Unreleased" in [CHANGELOG.md](../../CHANGELOG.md).

## 3. Verify and open the pull request

```bash
python3 -m unittest discover -s tests
python3 tools/verify_results.py
```

Both must pass. Open the pull request with the
[template](../../.github/pull_request_template.md) checklist filled in. CI runs the
same checks on three Python versions, re-exports every report with the pinned
renderer and requires identical bytes, and runs the reproduction block.
