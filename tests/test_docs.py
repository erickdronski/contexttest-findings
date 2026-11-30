"""The repository's documents: notices are where readers land."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestDocuments(unittest.TestCase):
    def test_every_retracted_folder_says_so_where_github_shows_it(self):
        folders = sorted(p for p in (ROOT / "results").glob("*/*") if p.is_dir() and p.name.endswith("-retracted"))
        self.assertTrue(folders)
        for folder in folders:
            with self.subTest(folder=folder.relative_to(ROOT).as_posix()):
                notice = (folder / "README.md").read_text(encoding="utf-8")
                self.assertTrue(notice.startswith("> [!CAUTION]\n> **Retracted.**"))
                self.assertIn("[RETRACTED.md](RETRACTED.md)", notice)
                self.assertTrue((folder / "RETRACTED.md").is_file())


if __name__ == "__main__":
    unittest.main()
