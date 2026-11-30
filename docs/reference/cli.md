# Tools reference

Every command in `tools/`, with each option, environment variable and exit
status. All five are standard-library Python, run with Python 3.9 or later, and
are called as `python3 tools/<name>.py`. Each prints its messages prefixed with
its own name, sends errors to standard error, and never prints a Python
traceback for an expected failure. `--help` prints the same information.

| Tool | Job | Network | Changes files |
|---|---|---|---|
| [`summarize_results.py`](#summarize_resultspy) | print the results; regenerate the index, figure and Pages page | no | only with `--write` |
| [`verify_results.py`](#verify_resultspy) | recompute every published figure and check the evidence | no (yes with `--fixed-point`) | only with `--write-manifest` |
| [`publish_report.py`](#publish_reportpy) | copy a report into `results/` without this machine's paths | yes, unless `CONTEXTTEST_CLI` is a local renderer | creates one new directory |
| [`sanitize_worktree.py`](#sanitize_worktreepy) | remove the answer key from a trial worktree | no | deletes files, in a trial worktree only |
| [`check_reproduce_block.py`](#check_reproduce_blockpy) | run the README's reproduction block with an offline stub agent | yes | works in a temporary directory |

## summarize_results.py

Reads the committed reports and `results/verdicts.json`, and prints one line per
result set: the experiment, the local date, successes without and with the rule,
p to three decimals, and the verdict against the registered bar.

```bash
python3 tools/summarize_results.py [--root ROOT] [--wide | --write | --check]
```

| Option | Effect |
|---|---|
| `--wide` | one line per report, with agent, model, harness, Wilson 95% intervals, the difference, exact p and the evidence label |
| `--write` | regenerate `results/README.md`, `assets/results-light.svg`, `assets/results-dark.svg`, `index.html`, `.nojekyll` and every generated block |
| `--check` | change nothing; exit 1 and name each generated file or block that differs from what the reports produce |
| `--root ROOT` | the repository to read (default: the checkout the tool is in) |

A generated block is the text between a line
`<!-- begin generated: NAME -->` and a line `<!-- end generated: NAME -->` in
`README.md`, `experiments/*/README.md` or `docs/**/*.md`. The tool replaces the
text between the two lines and leaves the rest of the file alone. Block names:
`results-index`, `summary-output`, `p-floor`, `run-log`, and per experiment
`runs:NAME`, `bar:NAME`, `rule:NAME`, `task:NAME`, `grading:NAME`, and
`outputs:NAME` for an experiment with a hidden format check. An unknown name, or
a begin line without its end line, is an error and the file is not written.

Exit status: 0 success; 1 a generated file or block is out of date (--check), or
a report cannot be read; 2 usage error.

## verify_results.py

Recomputes every published figure from the raw trial rows and checks that the
evidence is unchanged. CI runs it on every push and pull request; run it before
publishing. Its docstring lists the checks; in short:

1. every report parses and has its HTML beside it;
2. every summary, interval, pairing table, p-value, label and verdict in a
   report recomputes from its trials;
3. every pooled report's trials are exactly its runs' trials;
4. every number in the documents listed in `results/verification.json` is
   computed from the reports by a claim template there, or listed as unchecked
   with a reason;
5. `results/SHA256SUMS` matches every evidence file and lists all of them;
6. no live report holds a machine path, and no export staging directory exists;
7. every experiment is well formed, every fixture fails before any change with
   its recorded error, and no instruction file sits at the repository root;
8. every recorded instruction digest matches its candidate file;
9. a sample larger than planned is disclosed;
10. exactly the transcripts listed in `CORRECTIONS.md` are damaged, and no
    control-arm transcript contains the treated arm's instruction text;
11. every generated file and block matches `summarize_results.py`.

```bash
python3 tools/verify_results.py [--root ROOT] [--list-claims] [--write-manifest]
python3 tools/verify_results.py --fixed-point --renderer "node ../contexttest/src/cli.mjs"
```

| Option | Effect |
|---|---|
| `--list-claims` | also print every claim template with the text it renders to |
| `--fixed-point` | also re-export every live report with `publish_report.py` and require identical bytes (needs `--renderer`, Node.js and the pinned ContextTest harness) |
| `--renderer RENDERER` | the renderer command for `--fixed-point`, written as `CONTEXTTEST_CLI` takes it |
| `--write-manifest` | append lines for evidence files missing from `results/SHA256SUMS`, never changing an existing line, then verify |
| `--root ROOT` | the repository to check (default: the checkout the tool is in) |

Each failure is one line, `FAIL <file>: <what is wrong>`, and the last line
counts reports, live trials, claims and failures.

Exit status: 0 every check passed; 1 at least one failed; 2 usage error.

## publish_report.py

Copies a ContextTest report into `results/` with this machine's paths replaced
by placeholders ([what changes](data.md#what-publication-changed)), re-renders
the HTML from the scrubbed JSON, and publishes both files into a new directory
only after rendering and every check succeeded.

```bash
python3 tools/publish_report.py [--omit-agent-transcripts] [-v] SOURCE DESTINATION
```

| Argument or option | Effect |
|---|---|
| `SOURCE` | the report JSON the harness wrote, usually `.contexttest/reports/<run>/report.json` |
| `DESTINATION` | a directory that does not exist yet, such as `results/<experiment>/<date>` |
| `--omit-agent-transcripts` | replace every trial's agent `stdout` and `stderr`, in any report kind, with `[Agent transcript omitted from public export]`, keep assertion output and measurements, and record `"export": {"agentTranscripts": "omitted"}` |
| `-v`, `--verbose` | show the renderer's output, which is otherwise shown only when it fails |

Run it from the root of the checkout that produced the report: the Git top level
of the current directory becomes `<repo>`. It also scrubs the producing
checkout named in the report's own `artifacts.json` path.

| Environment | Effect |
|---|---|
| `CONTEXTTEST_CLI` | the renderer command, split like a shell line, so a path with spaces needs inner quotes: `CONTEXTTEST_CLI="node '/path with spaces/src/cli.mjs'"`. Default: `npx --yes github:erickdronski/contexttest#v0.3.2`, which downloads that release from GitHub and runs it. |

It refuses, with one line and nothing published, when: the destination exists;
the input is not valid UTF-8 JSON, repeats a key, or is not a ContextTest report
of a known kind (`experiment`, `ablation`, `aggregate`); the repository path is
too short to replace safely (`/` or `/app`); a home directory or a
`/.contexttest/worktrees/` path survives scrubbing (the message masks the user
name); `git` or the renderer is missing; or the renderer fails or writes no
HTML. It is not a general secret scanner: absolute paths outside home
directories, such as `/private/tmp/…` or `/Volumes/…`, pass it, so review a
report before publishing.

Exit status: 0 both files published; 1 nothing published, and the message says
why; 2 usage error; 130 interrupted (Ctrl-C); 143 stopped by SIGTERM (129 by
SIGHUP). After any failure no staging directory or created parent directory is
left behind.

## sanitize_worktree.py

Removes the answer key from a trial worktree before the agent starts. Each
experiment runs it as its setup command; you do not run it by hand. It removes
every root document (README, changelog, corrections, contributing guide,
security and support files, citation file, release notes, Pages files),
`docs/`, `assets/`, `results/` and `.github/`, and every experiment config,
hypothesis, page and candidate file at any depth under `experiments/` outside a
fixture, in any letter case. The instruction file the harness placed at the root
is never touched. It removes ordinary file access, not Git history or network
access ([methods](../methods.md#removing-the-answer-key)).

```bash
python3 tools/sanitize_worktree.py [--dry-run] [-v] [--allow-any-worktree] [--force]
```

| Option | Effect |
|---|---|
| `--dry-run` | list what would be removed and remove nothing |
| `-v`, `--verbose` | print each removed path |
| `--allow-any-worktree` | accept a linked worktree outside `<repository>/.contexttest/worktrees/<run>/<trial>` |
| `--force` | remove answer-key paths even when they hold uncommitted or untracked work |

It refuses, deleting nothing, in a primary checkout, a submodule, any directory
that is not a linked worktree, a linked worktree ContextTest did not create
(unless `--allow-any-worktree`), when an answer-key path holds uncommitted or
untracked work (unless `--force`), and when any path would reach outside the
worktree through a symbolic link.

Exit status: 0 removed (or listed with --dry-run); 1 refused or failed, nothing
removed; 2 usage error.

## check_reproduce_block.py

Runs the README's "Re-run an experiment" block, the bash block between the
`<!-- reproduce:start` and `<!-- reproduce:end -->` lines, in a new empty
directory with `tests/stub-agent/` first on `PATH`, so the `codex` the harness
calls is an offline stub that answers without a model. Both clones, the pinned
checkouts, the tree check, `doctor`, the setup command, the hidden check and the
report are real. It passes when the block exits 0 and the report matches the
published November 24 configuration: harness version, fixture commit,
configuration digest, instruction digest, five trials per arm, and a hidden check
that separates the arms.

```bash
python3 tools/check_reproduce_block.py [--print] [--keep] [--timeout SECONDS] [--readme README]
```

| Option | Effect |
|---|---|
| `--print` | print the block that would run, and exit |
| `--keep` | keep the temporary working directory |
| `--timeout SECONDS` | stop the block after this many seconds (default 900) |
| `--readme README` | read the block from another file |

It needs Git, bash, Node.js 20.11 or later and network access to GitHub, and
makes no model call.

Exit status: 0 the block ran and the report matches; 1 it did not (the message
says why); 2 usage error.
