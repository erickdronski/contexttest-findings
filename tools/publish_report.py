"""Copy a contexttest report into results/, with this machine's paths removed.

A report is written for the person who ran it, so it carries absolute paths:
the repository root, each trial's worktree, the home directory, and the
mangled project key Claude Code derives from the repository path. None of that
is evidence, and all of it identifies the machine. This rewrites those paths
to stable placeholders, keeps every number and every line of agent output
otherwise intact by default, and regenerates the HTML from the scrubbed JSON.
Pass --omit-agent-transcripts to replace nonempty agent stdout and stderr in
every trial, in experiment, ablation and pooled reports alike, with a
disclosure, and to record the omission as "export": {"agentTranscripts":
"omitted"}. Assertion output and trial measurements are kept.
A new destination is required: rendering and path checks
finish in a temporary directory before either artifact is published.

    python3 tools/publish_report.py .contexttest/reports/<run>/report.json \\
        results/<experiment>/<date>/run-1

The HTML is rendered by ContextTest. By default npx downloads release v0.3.2
from GitHub and runs it (network required). Set CONTEXTTEST_CLI to use a local
checkout instead, e.g. CONTEXTTEST_CLI="node ../contexttest/src/cli.mjs".
"""

import argparse
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

# The renderer that produced every published report. Pinned, so a later
# ContextTest release cannot change what a re-export writes.
DEFAULT_CLI = "npx --yes github:erickdronski/contexttest#v0.3.2"
# Reports written before ContextTest 0.3.0 have no kind; they are experiments.
KNOWN_KINDS = ("experiment", "ablation", "aggregate")
TRANSCRIPT_STREAMS = ("stdout", "stderr")
OMITTED = "[Agent transcript omitted from public export]"


def repository_root():
    """The Git top level of the current directory: the paths that become <repo>."""
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=False)
    except FileNotFoundError as exc:
        raise ValueError("git was not found on PATH") from exc
    if out.returncode != 0:
        raise ValueError(
            "run this from inside the contexttest-findings checkout that produced the report "
            f"(no Git repository at {Path.cwd()})"
        )
    return out.stdout.strip()


def renderer_command():
    """The renderer from CONTEXTTEST_CLI, split like a shell line, or the pinned default."""
    value = os.environ.get("CONTEXTTEST_CLI", DEFAULT_CLI)
    try:
        cli = shlex.split(value)
    except ValueError as exc:
        raise ValueError(f"CONTEXTTEST_CLI is not a valid command line ({exc})") from exc
    if not cli:
        raise ValueError("CONTEXTTEST_CLI must name a renderer")
    return cli


def render(cli, target, verbose=False):
    """Run `<cli> report <target>`; its output is shown only on failure or with --verbose."""
    try:
        result = subprocess.run([*cli, "report", str(target)], capture_output=True, text=True, check=False)
    except FileNotFoundError as exc:
        raise ValueError(f"renderer not found: {cli[0]} (check CONTEXTTEST_CLI)") from exc
    except PermissionError as exc:
        raise ValueError(f"renderer {cli[0]} is not executable (check CONTEXTTEST_CLI)") from exc
    output = "\n".join(part for part in (result.stdout, result.stderr) if part).strip()
    if verbose and output:
        print(output)
    if result.returncode != 0:
        last = output.splitlines()[-1] if output else "no output"
        raise ValueError(
            f"renderer failed with exit status {result.returncode} ({last}); nothing was published"
        )
    if not (Path(target).parent / "report.html").is_file():
        raise ValueError("renderer exited 0 but wrote no report.html; nothing was published")


# Run ids and trial directory names are slugs; a path segment ends at the first
# character that cannot be part of one (a separator, quote, backslash or
# punctuation). Without these boundaries the scrubber swallowed the escaped
# newline or quote that followed a worktree path inside an agent transcript.
# A repository or home path ends where the next character could not continue a
# file name: "repo-backup" and "repo.old" are other paths, "repo." ends a sentence.
SLUG = r"[A-Za-z0-9_-]+"
PATH_END = r"(?![A-Za-z0-9_-]|\.[A-Za-z0-9_-])"
MIN_PATH_PARTS = 2


def _check_depth(label, value):
    if len([part for part in value.split("/") if part]) < MIN_PATH_PARTS:
        raise ValueError(
            f"{label} path {value or '/'!r} is too short to replace safely "
            "(it would match inside unrelated text); run from a deeper checkout"
        )


def scrubber(root, home=None):
    """Return a function that replaces this machine's paths in a string.

    The repository root becomes <repo>, a trial worktree <worktree>, Claude
    Code's project key for the repository <repo-key>, and the home directory
    ~. Each replacement matches only a whole path: a longer path that merely
    starts with the same characters (repo-backup, repo.old) is left alone, and
    the character after a path is never consumed. A repository path too short
    to replace safely (/ or /app) is refused; a home directory that short (a
    service account's HOME=/) identifies no one and is not replaced.
    """
    home = (os.path.expanduser("~") if home is None else home).rstrip("/")
    root = root.rstrip("/")
    _check_depth("repository", root)
    replace_home = len([part for part in home.split("/") if part]) >= MIN_PATH_PARTS
    worktree = re.compile(
        re.escape(root) + r"/\.contexttest/worktrees/" + SLUG + "/" + SLUG + r"(?![A-Za-z0-9_-])"
    )
    repo = re.compile(re.escape(root) + PATH_END)
    mangled = re.compile(
        r"(?<![A-Za-z0-9])"
        + re.escape(re.sub(r"[^A-Za-z0-9]", "-", root))
        + r"(?![A-Za-z0-9])"
    )
    user_home = re.compile(re.escape(home) + PATH_END)

    def scrub(text):
        text = worktree.sub("<worktree>", text)
        text = repo.sub("<repo>", text)
        text = mangled.sub("<repo-key>", text)
        return user_home.sub("~", text) if replace_home else text

    return scrub


def producing_root(report):
    """The checkout that produced a report, from where ContextTest wrote it.

    A fresh report records its own absolute path in artifacts.json, for
    example /Users/sam/findings/.contexttest/reports/<run>/report.json.
    """
    path = (report.get("artifacts") or {}).get("json") if isinstance(report.get("artifacts"), dict) else None
    found = re.match(r"^(/.+?)/\.contexttest/(?:reports|aggregates)/", path) if isinstance(path, str) else None
    return found.group(1) if found else None


def scrubbers(roots, home=None):
    """One scrub function for several repository roots, longest root first."""
    functions = [scrubber(root, home) for root in sorted(set(roots), key=len, reverse=True)]

    def scrub(text):
        for function in functions:
            text = function(text)
        return text

    return scrub


def _reject_duplicates(pairs):
    # json keeps the last of two equal keys silently; a report never has them.
    seen = set()
    for key, _ in pairs:
        if key in seen:
            raise ValueError(f"duplicate key {key!r}")
        seen.add(key)
    return dict(pairs)


def load_report(path):
    """Read a report file, naming the file in every error."""
    try:
        data = Path(path).read_bytes()
    except OSError as exc:
        raise ValueError(f"cannot read {path}: {exc.strerror or exc}") from exc
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(
            f"{path} is not UTF-8 (byte 0x{data[exc.start]:02x} at offset {exc.start})"
        ) from exc
    try:
        return json.loads(text, object_pairs_hook=_reject_duplicates)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"{path} is not valid JSON (line {exc.lineno}, column {exc.colno}: {exc.msg})"
        ) from exc
    except ValueError as exc:
        raise ValueError(
            f"{path} has a {exc}; refusing to guess which value is the evidence"
        ) from exc
    except RecursionError as exc:
        raise ValueError(f"{path} is nested too deeply to read") from exc


def _type_name(value):
    return {dict: "an object", list: "a list", str: "a string", bool: "a boolean",
            type(None): "null"}.get(type(value), "a number")


def validate_report(report, path):
    """Refuse anything that is not shaped like a ContextTest report."""
    def refuse(problem):
        raise ValueError(f"{path} is not a ContextTest report: {problem}")

    if not isinstance(report, dict):
        refuse(f"top level is {_type_name(report)}, expected an object")
    version = report.get("schemaVersion")
    if not isinstance(version, int) or isinstance(version, bool):
        refuse("it has no integer schemaVersion")
    kind = report.get("kind", "experiment")
    if kind not in KNOWN_KINDS:
        refuse(f"kind {kind!r} is not one of {', '.join(KNOWN_KINDS)}")
    field = "arms" if kind == "ablation" else "variants"
    groups = report.get(field)
    if not isinstance(groups, list):
        refuse(f"{field} is {_type_name(groups)}, expected a list")
    for index, group in enumerate(groups):
        if not isinstance(group, dict):
            refuse(f"{field}[{index}] is {_type_name(group)}, expected an object")
        trials = group.get("trials", [])
        if not isinstance(trials, list):
            refuse(f"{field}[{index}].trials is {_type_name(trials)}, expected a list")
        for number, trial in enumerate(trials):
            if not isinstance(trial, dict):
                refuse(f"{field}[{index}].trials[{number}] is {_type_name(trial)}, expected an object")
    return kind


def trial_lists(value):
    """Yield every list of trials in a report, wherever it sits.

    Experiment and pooled reports keep trials under variants, ablation reports
    under arms; walking the whole report covers every kind, including fields a
    later ContextTest version adds.
    """
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "trials" and isinstance(item, list):
                yield item
            yield from trial_lists(item)
    elif isinstance(value, list):
        for item in value:
            yield from trial_lists(item)


def omit_transcripts(report):
    """Replace every trial's agent stdout and stderr; refuse if any survives."""
    kind = report.get("kind", "experiment")
    if kind not in KNOWN_KINDS:
        raise ValueError(
            f"report kind {kind!r} is not one this tool knows ({', '.join(KNOWN_KINDS)}), "
            "so it cannot be sure every transcript is removed; nothing was published"
        )
    for trials in trial_lists(report):
        for trial in trials:
            if isinstance(trial, dict):
                for stream in TRANSCRIPT_STREAMS:
                    if trial.get(stream):
                        trial[stream] = OMITTED
    survivors = [
        trial
        for trials in trial_lists(report)
        for trial in trials
        if isinstance(trial, dict)
        and any(trial.get(stream) not in (None, "", OMITTED) for stream in TRANSCRIPT_STREAMS)
    ]
    if survivors:
        raise ValueError(
            f"{len(survivors)} trial transcript(s) survived --omit-agent-transcripts; nothing was published"
        )
    report["export"] = {**report.get("export", {}), "agentTranscripts": "omitted"}


def walk(value, scrub):
    if isinstance(value, str):
        return scrub(value)
    if isinstance(value, list):
        return [walk(item, scrub) for item in value]
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            clean_key = scrub(key)
            if clean_key in result:
                raise ValueError("path scrubbing would merge distinct report keys")
            result[clean_key] = walk(item, scrub)
        return result
    return value


EPILOG = f"""\
Run this from the root of the contexttest-findings checkout that produced the
report: the Git top level of the current directory is what gets replaced by
<repo>, and its trial worktrees by <worktree>.

environment:
  CONTEXTTEST_CLI   renderer command, split like a shell line; quote a path that
                    contains spaces, e.g.
                    CONTEXTTEST_CLI="node '/path with spaces/src/cli.mjs'"
                    default: {DEFAULT_CLI}
                    (npx downloads that ContextTest release from GitHub and runs it)

exit status:
  0    both files published
  1    nothing published; the message says why
  2    usage error
  130  interrupted (Ctrl-C); nothing published
  143  stopped by SIGTERM (129 by SIGHUP); nothing published
"""


def main(argv):
    parser = argparse.ArgumentParser(
        prog="publish_report.py",
        description="Publish a portable ContextTest report: replace this machine's paths, "
        "re-render the HTML, and write both files into a new directory.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("source", help="input report JSON")
    parser.add_argument("destination", type=Path, help="new directory for the public report")
    parser.add_argument(
        "--omit-agent-transcripts",
        action="store_true",
        help="replace every trial's agent stdout and stderr (any report kind) while "
        "preserving assertion output, and record the omission in the report",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="show the renderer's output")
    args = parser.parse_args(argv[1:])
    report = load_report(args.source)
    validate_report(report, args.source)
    root = repository_root()

    if args.omit_agent_transcripts:
        omit_transcripts(report)

    # Scrub the checkout that produced the report as well as this one, so a
    # report exported from another checkout does not keep its worktree paths.
    roots = [root] + ([producing_root(report)] if producing_root(report) else [])
    report = walk(report, scrubbers(roots))
    report["artifacts"] = {"json": "report.json", "html": "report.html"}

    destination = args.destination
    if destination.exists() or destination.is_symlink():
        raise ValueError(
            "destination already exists; choose a new directory to preserve published evidence"
        )
    serialized = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    assert_no_machine_paths(serialized, "report.json")
    cli = renderer_command()
    created = make_parents(destination.parent)
    staging = None
    published = False
    try:
        # Stage beside the destination so the final rename stays on one
        # filesystem and publishes both files at once.
        try:
            staging = Path(tempfile.mkdtemp(prefix=".report-draft-", dir=destination.parent))
        except PermissionError as exc:
            raise ValueError(f"cannot write in {destination.parent} (permission denied)") from exc
        target = staging / "report.json"
        target.write_text(serialized, encoding="utf-8")
        render(cli, target, args.verbose)
        for name in ("report.json", "report.html"):
            assert_no_machine_paths((staging / name).read_text(encoding="utf-8"), name)
        staging.rename(destination)
        published = True
    finally:
        if not published:
            if staging is not None:
                shutil.rmtree(staging, ignore_errors=True)
            for directory in reversed(created):
                try:
                    directory.rmdir()
                except OSError:
                    break
    print(f"publish_report: wrote {destination}/report.json and report.html")


def make_parents(directory):
    """Create directory and any missing parents; return the ones created, outermost first."""
    missing = []
    current = Path(directory)
    while not current.exists() and current != current.parent:
        missing.append(current)
        current = current.parent
    missing.reverse()
    if not current.is_dir():
        raise ValueError(f"cannot create {directory}: {current} is not a directory")
    try:
        for path in missing:
            path.mkdir()
    except PermissionError as exc:
        raise ValueError(f"cannot write in {Path(exc.filename).parent} (permission denied)") from exc
    return missing


# Home directories on macOS, Linux (including /var/home and WSL's /mnt/c/Users),
# Windows and WSL network paths, root's home, and ~user. A path is matched
# whether or not a slash follows the user name. Web URLs are skipped first, so
# https://api.github.com/users/<name> is not mistaken for a home directory.
HOME_PATHS = re.compile(
    r"/(?:[Uu]sers|home)/[^/\s\"'<>\\]+"
    r"|/root(?=[/\s\"'<>\\]|$)"
    r"|[A-Za-z]:[\\/]+[Uu]sers[\\/]+[^\\/\s\"'<>]+"
    r"|\\\\wsl(?:\$|\.localhost)\\"
    r"|(?<![\w/~])~[a-z_][\w.-]*/",
    re.MULTILINE,
)
# A local ContextTest path that the scrubber did not recognise, for example a
# report produced in another checkout.
LEFTOVER_PATHS = re.compile(r"/\.contexttest/(?:worktrees|reports)/")
WEB_URL = re.compile(r"https?://[^\s\"'<>\\]+")


def find_machine_path(text, home=None):
    """Return the first machine-specific path left in text, or None.

    This is a path check, not a general secret scanner: other absolute paths
    (/private/tmp/..., /Volumes/..., /srv/...) pass, so review a report before
    sharing it.
    """
    home = (os.path.expanduser("~") if home is None else home).rstrip("/")
    scanned = WEB_URL.sub(" ", text)
    found = HOME_PATHS.search(scanned) or LEFTOVER_PATHS.search(scanned)
    if found:
        return found.group(0)
    if len([part for part in home.split("/") if part]) >= MIN_PATH_PARTS and home in scanned:
        return home
    return None


def mask(path):
    """Hide most of the user name in a path quoted in an error message."""
    return re.sub(
        r"((?:[Uu]sers|home)[\\/]+|~)([^\\/\s\"'<>])[^\\/\s\"'<>]*",
        lambda m: m.group(1) + m.group(2) + "***",
        path,
    )


def assert_no_machine_paths(text, name):
    # Refuse foreign-machine homes instead of silently exporting a report that
    # was only scrubbed for the machine running this tool.
    found = find_machine_path(text)
    if found:
        raise ValueError(
            f"{name} still contains a machine path ({mask(found)!r}); refusing to publish. "
            "Run from the checkout that produced the report, or remove the path from the source."
        )


class Terminated(Exception):
    """SIGTERM or SIGHUP arrived; unwind so staging files are removed."""

    def __init__(self, signum):
        super().__init__(signum)
        self.signum = signum


def _terminate(signum, frame):
    raise Terminated(signum)


def run(argv):
    """Run the tool and return its exit status, printing one line on failure."""
    for name in ("SIGTERM", "SIGHUP"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), _terminate)
    try:
        main(argv)
        return 0
    except KeyboardInterrupt:
        print("publish_report: interrupted; nothing was published", file=sys.stderr)
        return 130
    except Terminated as stop:
        print(f"publish_report: stopped by signal {stop.signum}; nothing was published", file=sys.stderr)
        return 128 + stop.signum
    except RecursionError:
        print("publish_report: the report is nested too deeply to process; nothing was published",
              file=sys.stderr)
        return 1
    except (ValueError, OSError) as exc:
        print(f"publish_report: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(run(sys.argv))
