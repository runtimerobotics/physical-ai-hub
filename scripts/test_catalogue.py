"""Regression tests for product catalogue rendering and validation."""
import unittest
from unittest.mock import patch
import build_catalogue as c

class CatalogueTest(unittest.TestCase):
    def test_schema(self):
        self.assertEqual(c.verify(), [])
        ids = [r["id"] for g in c.GROUPS for r in c.load(g)]
        self.assertEqual(len(ids), len(set(ids)))

    def test_cards(self):
        for group in c.GROUPS:
            markup, count = c.cards(group)
            self.assertEqual(count, len(c.load(group)))
            self.assertEqual(markup.count('class="directory-card catalog-card"'), count)
            for row in c.load(group):
                self.assertIn(c.path_for(row), markup)
            self.assertIn('Documentation ↗', markup)
            self.assertIn('Tutorial ↗', markup)

    def test_illustrations(self):
        for group in c.GROUPS:
            self.assertTrue((c.ROOT / "assets/catalogue" / (group + ".webp")).is_file())
            _, ids = c.ART[group]
            for row in c.load(group):
                if row["id"] in ids:
                    art = c.illustration(group, row)
                    self.assertIn("AI-generated illustration", art)
                    self.assertIn("not an official product photo", art)
                else:
                    self.assertNotIn("official product photo", c.illustration(group, row))
        self.assertEqual(c.illustration("sensors", {"id": "future-model"}), "")
        self.assertEqual(c.illustration("compute", {"id": "nxp-frdm-imx95", "category": "Single-board computer"}), "")
        for pid in c.PHOTOS:
            self.assertTrue((c.ROOT / "assets/catalogue/photos" / (pid + ".webp")).is_file())
            photo = c.illustration("compute", {"id": pid, "name": pid, "maker": "Maker"})
            self.assertIn("Product photo: Maker", photo)
            self.assertNotIn("AI-generated", photo)
        self.assertIn("not this exact product", c.illustration("sensors", {"id": "future-lidar", "category": "3D LiDAR"}))

    def test_invalid_record(self):
        invalid = {"id":"Not Valid", "name":"x", "maker":"x", "category":"x", "summary":"s",
                   "checked":"2026-02-31", "links":[{"label":"Product","url":"http://x"}],
                   "specs":[]}
        with patch.object(c, "load", return_value=[invalid]):
            self.assertTrue(c.verify())

if __name__ == "__main__":
    unittest.main()
