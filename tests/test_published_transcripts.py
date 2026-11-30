"""Published agent transcripts are intact, except the trials listed in CORRECTIONS.md."""

import glob
import json
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROW = re.compile(r"^\| `(results/[^`]+/report\.json)` \| `([^`]+)` \| [^|]+ \|$", re.MULTILINE)


def documented_damage():
    return set(ROW.findall((ROOT / "CORRECTIONS.md").read_text(encoding="utf-8")))


def observed_damage():
    """(report, trial id) pairs whose transcript shows the old scrubber's damage."""
    experiments = {name for name in os.listdir(ROOT / "experiments")}
    # The old scrubber ate "\nexperiments" after a worktree path, leaving
    # "<worktree>/<experiment name>/..." where the agent saw "experiments/<name>/...".
    eaten = re.compile(r"<worktree>/(" + "|".join(map(re.escape, sorted(experiments))) + r")/")
    found = set()
    for path in sorted(glob.glob(str(ROOT / "results/**/report.json"), recursive=True)):
        relative = Path(path).relative_to(ROOT).as_posix()
        if "-retracted/" in relative:
            continue
        report = json.loads(Path(path).read_text(encoding="utf-8"))
        provider = (report.get("agent") or {}).get("provider")
        for variant in report.get("variants", []):
            for trial in variant.get("trials", []):
                stdout = trial.get("stdout") or ""
                if not stdout or stdout.startswith("[Agent transcript omitted"):
                    continue
                if provider == "claude":
                    try:
                        json.loads(stdout)
                    except ValueError:
                        found.add((relative, trial["id"]))
                elif eaten.search(stdout):
                    found.add((relative, trial["id"]))
    return found


class TestPublishedTranscripts(unittest.TestCase):
    def test_corrections_lists_the_sixteen_damaged_transcripts(self):
        self.assertEqual(len(documented_damage()), 16)

    def test_only_the_documented_transcripts_are_damaged(self):
        # A newly damaged transcript, or a repaired one still listed, fails here.
        self.assertEqual(observed_damage(), documented_damage())


if __name__ == "__main__":
    unittest.main()
