"""Archived talks keep their original sources and public links."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_pages as pages
import catalog


class ArchiveTest(unittest.TestCase):
    def test_archives_are_read_only_in_both_languages(self):
        for key in ("ascend-open-source-2026", "pytorch-day-china-2026"):
            self.assertIn(key, catalog.ARCHIVED)
            deck = pages.read_deck(catalog.DECKS / key)
            for lang, marker in (("zh", "已归档"), ("en", "Archived")):
                self.assertIn(marker, pages.index_content([deck], lang, lang))
                for notes in (True, False):
                    html = pages.outline_content(deck, lang, "example/talks", lang, notes)
                    self.assertIn(marker, html)
                    self.assertNotIn("/edit/", html)
                    self.assertIn('class="copy-outline"', html)
                    self.assertEqual(html.count('class="download"'), len(deck.editions))
                    self.assertIn(f'/main/decks/{key}/', html)

    def test_changes_to_archived_material_fail_before_packaging(self):
        key = "pytorch-day-china-2026"
        with tempfile.TemporaryDirectory() as tmp, patch.object(catalog, "DECKS", Path(tmp)):
            folder = Path(tmp) / key
            with self.assertRaisesRegex(ValueError, "Missing"):
                catalog.validate(key)
            folder.mkdir()
            # Use a temporary copy of one real entry to test every failure mode.
            digest = catalog.ARCHIVED[key]["README.md"]
            with patch.dict(catalog.ARCHIVED, {key: {"README.md": digest}}):
                path = folder / "README.md"
                path.write_bytes((catalog.ROOT / "decks" / key / path.name).read_bytes())
                catalog.check_archive(folder)
                extra = folder / "extra.pptx"
                extra.touch()
                with self.assertRaisesRegex(ValueError, "extra.pptx"):
                    catalog.validate(key)
                extra.unlink()
                path.write_text("changed")
                with self.assertRaisesRegex(ValueError, "read-only"):
                    pages.read_deck(folder)
                path.unlink()
                with self.assertRaisesRegex(ValueError, "README.md"):
                    catalog.validate(key)
