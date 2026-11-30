"""Published agent transcripts are intact, except the trials listed in CORRECTIONS.md."""

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("verify_results", ROOT / "tools/verify_results.py")
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)


class TestPublishedTranscripts(unittest.TestCase):
    def setUp(self):
        self.reports = verifier.load_reports(ROOT, verifier.Failures())

    def test_corrections_lists_the_sixteen_damaged_transcripts(self):
        self.assertEqual(len(verifier.documented_damage(ROOT)), 16)

    def test_only_the_documented_transcripts_are_damaged(self):
        # A newly damaged transcript, or a repaired one still listed, fails here.
        self.assertEqual(verifier.observed_damage(ROOT, self.reports), verifier.documented_damage(ROOT))

    def test_the_damage_is_what_the_old_scrubber_did(self):
        damaged = verifier.observed_damage(ROOT, self.reports)
        self.assertEqual(sum(1 for path, _ in damaged if "currency-format-codex" in path), 10)
        self.assertEqual(sum(1 for path, _ in damaged if path.startswith("results/currency-format/")), 6)


if __name__ == "__main__":
    unittest.main()
