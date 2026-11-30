"""Run the README's "Reproduce it" block end to end with an offline stub agent.

The block between the `<!-- reproduce:start` and `<!-- reproduce:end -->` markers
in README.md is run as written, by `bash -e -o pipefail`, in a new empty
directory, so any failing command fails the check even if the block itself
would carry on. The block must also stop on its own (`set -euo pipefail`),
because readers paste it into a shell. The only change to the environment is
the PATH: tests/stub-agent/ comes first, so the `codex` the harness calls is
the offline stub, which answers without a network call or a model. Everything else is real: both clones from GitHub, the pinned checkouts,
the harness tree check, `doctor`, the setup command, the hidden check, and the
report.

The check passes when the block exits 0 and its report shows the published
November 24 configuration was reproduced: the same harness version, fixture
commit, configuration digest and instruction digest, the stub as the agent,
five trials per arm, and a hidden check that separates the arms (the stub
follows a format only when an instruction file in its worktree quotes one).

    python3 tools/check_reproduce_block.py            # needs git, bash, Node.js 20.11+, network
    python3 tools/check_reproduce_block.py --print    # show the block that would run

Exit status: 0 the block ran and the report matches; 1 it did not (the message
says why); 2 usage error.
"""

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUB_DIR = ROOT / "tests" / "stub-agent"
PUBLISHED = ROOT / "results" / "currency-format-codex" / "2026-11-24" / "report.json"
START = re.compile(r"^<!-- reproduce:start\b.*-->\s*$", re.MULTILINE)
END = re.compile(r"^<!-- reproduce:end -->\s*$", re.MULTILINE)
FENCE = re.compile(r"^```bash\n(.*?)^```\s*$", re.MULTILINE | re.DOTALL)


class CheckError(Exception):
    """The block did not run, or its report differs from the published run."""


def extract_block(text):
    """Return the single bash block between the reproduce markers."""
    starts = START.findall(text)
    ends = END.findall(text)
    if len(starts) != 1 or len(ends) != 1:
        raise CheckError(
            "README.md must contain exactly one '<!-- reproduce:start' and one "
            f"'<!-- reproduce:end -->' marker (found {len(starts)} and {len(ends)})"
        )
    start = START.search(text).end()
    end = END.search(text).start()
    if end < start:
        raise CheckError("the reproduce:end marker comes before reproduce:start")
    blocks = FENCE.findall(text[start:end])
    if len(blocks) != 1:
        raise CheckError(
            f"expected one ```bash block between the reproduce markers, found {len(blocks)}"
        )
    if not re.search(r"^\s*set -euo pipefail\s*$", blocks[0], re.MULTILINE):
        raise CheckError(
            "the reproduce block must stop at the first failing command: add 'set -euo pipefail'"
        )
    return blocks[0]


def run_block(block, workdir, timeout):
    env = dict(os.environ)
    env["PATH"] = str(STUB_DIR) + os.pathsep + env.get("PATH", "")
    # A user's Git configuration (URL rewrites, hooks, signing) must not change
    # what is cloned and checked out.
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env.pop("CONTEXTTEST_CLI", None)
    script = Path(workdir) / "reproduce.sh"
    script.write_text(block, encoding="utf-8")
    try:
        result = subprocess.run(
            ["bash", "-e", "-o", "pipefail", str(script)],
            cwd=workdir,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise CheckError(f"the block did not finish within {timeout} seconds") from exc
    return result


def find_report(workdir):
    found = glob.glob(os.path.join(workdir, "*", ".contexttest", "reports", "*", "report.json"))
    if len(found) != 1:
        raise CheckError(f"expected one report written by the block, found {len(found)}")
    with open(found[0], encoding="utf-8") as handle:
        return found[0], json.load(handle)


def compare(report, published):
    """Return a list of differences between the reproduction and the published run."""
    problems = []

    def expect(label, got, want):
        if got != want:
            problems.append(f"{label} is {got!r}, expected {want!r}")

    expect("harness version", report.get("version"), published["version"])
    expect("fixture commit", report.get("commit"), published["commit"])
    expect(
        "configuration digest",
        report.get("experiment", {}).get("configDigest"),
        published["experiment"]["configDigest"],
    )
    names = [variant.get("name") for variant in report.get("variants", [])]
    expect("arms", names, [variant["name"] for variant in published["variants"]])
    if len(names) != 2:
        return problems
    control, treated = report["variants"]
    expect(
        "instruction file",
        treated.get("instructions"),
        published["variants"][1]["instructions"],
    )
    agents = report.get("runtime", {}).get("agents", [])
    version = agents[0].get("version") if agents else None
    if not version or "offline-stub" not in version:
        problems.append(f"the agent was {version!r}, not the offline stub")
    attempts = published["experiment"]["attemptsPerVariant"]
    for variant, want in ((control, 0), (treated, attempts)):
        trials = variant.get("trials", [])
        expect(f"{variant['name']} trials", len(trials), attempts)
        expect(f"{variant['name']} passes", sum(bool(t.get("passed")) for t in trials), want)
    expect("winner", report.get("comparison", {}).get("winner"), "candidate")
    return problems


def main(argv):
    parser = argparse.ArgumentParser(
        description="Run the README's reproduction block with an offline stub agent.",
        epilog="Needs git, bash, Node.js 20.11 or later and network access to GitHub. "
        "Makes no model call.",
    )
    parser.add_argument("--readme", type=Path, default=ROOT / "README.md")
    parser.add_argument("--print", action="store_true", help="print the block and exit")
    parser.add_argument("--keep", action="store_true", help="keep the working directory")
    parser.add_argument("--timeout", type=int, default=900, help="seconds (default 900)")
    args = parser.parse_args(argv[1:])

    block = extract_block(args.readme.read_text(encoding="utf-8"))
    if args.print:
        print(block, end="")
        return 0
    for tool in ("bash", "git", "node"):
        if shutil.which(tool) is None:
            raise CheckError(f"{tool} was not found on PATH")
    with open(PUBLISHED, encoding="utf-8") as handle:
        published = json.load(handle)
    workdir = tempfile.mkdtemp(prefix="contexttest-reproduce-")
    try:
        result = run_block(block, workdir, args.timeout)
        if result.returncode != 0:
            tail = "\n".join((result.stdout + result.stderr).strip().splitlines()[-15:])
            raise CheckError(f"the block exited {result.returncode}; last output:\n{tail}")
        path, report = find_report(workdir)
        problems = compare(report, published)
        if problems:
            raise CheckError("the reproduction differs from the published run: " + "; ".join(problems))
        print(
            "check_reproduce_block: the README block ran end to end; "
            f"harness {report['version']}, configDigest {report['experiment']['configDigest'][:12]}, "
            f"instruction digest {report['variants'][1]['instructions']['digest'][:12]}, "
            "arms separated by the hidden check"
        )
        if args.keep:
            print(f"check_reproduce_block: kept {workdir} (report: {path})")
        return 0
    finally:
        if not args.keep:
            shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except (CheckError, OSError) as exc:
        sys.exit(f"check_reproduce_block: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
