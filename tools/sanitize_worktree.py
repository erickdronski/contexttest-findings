"""Remove the answer key from a trial worktree before the agent starts.

Every experiment runs inside a checkout of this repository. Without this step
the agent could open the candidate instruction file, the assertion commands in
an experiment config, a hypothesis note, or the README's discussion of what was
expected — and the arm that is supposed to run without instructions would
quietly receive the treatment anyway.

contexttest runs this as a setup command: after the variant's instruction file
is placed at the repository root, and before the baseline snapshot, so nothing
removed here counts as a change the agent made. The instruction file under test
is never touched, because it lives at the root and none of the paths below
match it. This removes ordinary file access, not Git-history access: an agent
with Git or network access can still recover committed material. Both arms'
worktrees sit side by side under .contexttest/worktrees/<run>/, and the primary
checkout is four directories above them; an agent that reads outside its own
worktree can reach both. It is not a security boundary or proof of blinded
treatment.

It deletes files, so it refuses to run anywhere but a worktree ContextTest
created (<repository>/.contexttest/worktrees/<run>/<trial>) unless
--allow-any-worktree is given, and it refuses to delete answer-key paths that
hold uncommitted changes or untracked files unless --force is given. Run with
--dry-run to see what would be removed.

Exit status: 0 removed (or listed with --dry-run); 1 refused or failed, nothing
removed; 2 usage error.
"""

import argparse
import glob
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Every document in the repository can describe what an experiment expects, so
# every document goes: the README and the other root documents (including ones
# not written yet), results, docs, assets and workflow files. Only the fixtures,
# tools/, tests/, LICENSE and Git metadata remain for the agent.
ANSWER_KEY = [
    "README*",
    "CHANGELOG.md",
    "CORRECTIONS.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "SUPPORT.md",
    "CODE_OF_CONDUCT.md",
    "CITATION.cff",
    "RELEASING.md",
    "RESULTS*",
    "index.html",
    ".nojekyll",
    "docs",
    "assets",
    "results",
    ".github",
    "experiments/*/contexttest.json",
    "experiments/*/*.candidate.md",
    "experiments/*/HYPOTHESIS.md",
    "experiments/README*",
    "experiments/*/README*",
]
# Anywhere under experiments/ outside a fixture, at any depth, in hidden
# directories and in any letter case.
EXPERIMENT_FILE_NAMES = ("contexttest.json", "hypothesis.md")
EXPERIMENT_FILE_SUFFIXES = (".candidate.md",)


class Refusal(Exception):
    """Nothing was deleted; the message says why."""


def git(*args):
    try:
        result = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
    except FileNotFoundError as exc:
        raise Refusal("git was not found on PATH; refusing to delete files") from exc
    if result.returncode != 0:
        detail = result.stderr.strip().splitlines()[-1:] or ["no output"]
        raise Refusal(f"git {args[0]} failed ({detail[0]}); refusing to delete files")
    return result.stdout


def require_linked_worktree(allow_any_worktree=False):
    root = Path.cwd().resolve()
    if not (root / ".git").is_file():
        raise Refusal(
            "run only at the root of a disposable linked git worktree; refusing to delete files here"
        )
    top, git_dir, common_dir = git(
        "rev-parse", "--show-toplevel", "--absolute-git-dir", "--git-common-dir"
    ).strip().splitlines()
    common = Path(common_dir)
    if not common.is_absolute():
        common = root / common
    common = common.resolve()
    if Path(top).resolve() != root or Path(git_dir).resolve() == common:
        raise Refusal(
            "run only in a disposable linked git worktree; primary checkouts and submodules are not supported"
        )
    if not allow_any_worktree:
        expected_base = common.parent / ".contexttest" / "worktrees"
        if common.name != ".git" or root.parent.parent != expected_base.resolve():
            raise Refusal(
                f"{root} is not a worktree that ContextTest created "
                f"({common.parent}/.contexttest/worktrees/<run>/<trial>); refusing to delete "
                "files. Pass --allow-any-worktree for a disposable worktree elsewhere."
            )
    return root


def is_experiment_answer(name):
    lowered = name.lower()
    return lowered in EXPERIMENT_FILE_NAMES or lowered.endswith(EXPERIMENT_FILE_SUFFIXES)


def nested_experiment_answers():
    """Answer-key files deeper in experiments/ than the one-level patterns reach."""
    found = []
    for directory, subdirectories, files in os.walk("experiments"):
        depth = len(Path(directory).parts)
        if depth == 2:
            subdirectories[:] = [d for d in subdirectories if d != "fixture"]
        found.extend(Path(directory, name) for name in files if is_experiment_answer(name))
    return found


def answer_key_paths(root):
    paths = [Path(path) for pattern in ANSWER_KEY for path in sorted(glob.glob(pattern))]
    paths += [path for path in nested_experiment_answers() if path not in paths]
    # Check every parent before deleting anything. glob follows intermediate
    # directory symlinks, while a leaf symlink itself can safely be unlinked.
    for path in paths:
        parent = path.parent.resolve()
        if parent != root and root not in parent.parents:
            raise Refusal(
                f"answer-key path escapes the worktree through its parent: {path}; refusing to delete files"
            )
    return paths


def unsaved_work(paths):
    """Answer-key paths with uncommitted changes or untracked files."""
    if not paths:
        return []
    output = git(
        "status", "--porcelain=v1", "--untracked-files=all", "-z", "--", *map(str, paths)
    )
    return sorted({entry[3:] for entry in output.split("\0") if entry})


def remove(paths):
    for path in paths:
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink()


def main(argv):
    parser = argparse.ArgumentParser(
        prog="sanitize_worktree.py",
        description="Remove the answer key (README, results, experiment configs, "
        "hypotheses and candidate instruction files) from a ContextTest trial worktree.",
        epilog="Run from the root of the worktree. Exit status: 0 removed or listed, "
        "1 refused or failed (nothing removed), 2 usage error.",
    )
    parser.add_argument("--dry-run", action="store_true", help="list what would be removed and remove nothing")
    parser.add_argument("-v", "--verbose", action="store_true", help="print each removed path")
    parser.add_argument(
        "--allow-any-worktree",
        action="store_true",
        help="accept a linked worktree outside <repository>/.contexttest/worktrees/",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="remove answer-key paths even if they hold uncommitted or untracked work",
    )
    args = parser.parse_args(argv[1:])

    root = require_linked_worktree(args.allow_any_worktree)
    paths = answer_key_paths(root)
    dirty = unsaved_work(paths)
    if dirty and not args.force:
        shown = ", ".join(dirty[:5]) + (f" and {len(dirty) - 5} more" if len(dirty) > 5 else "")
        raise Refusal(
            f"answer-key paths hold uncommitted or untracked work that would be lost: {shown}; "
            "refusing to delete files. Commit it, or pass --force."
        )
    if args.dry_run:
        for path in paths:
            print(f"would remove {path}")
        print(f"sanitize_worktree: would remove {len(paths)} answer-key path(s); nothing removed")
        return 0
    remove(paths)
    if args.verbose:
        for path in paths:
            print(f"removed {path}")
    print(f"sanitize_worktree: removed {len(paths)} answer-key path(s)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except (Refusal, OSError) as exc:
        sys.exit(f"sanitize_worktree: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
