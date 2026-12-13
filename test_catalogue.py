"""Offline regression tests. Only in-memory copies are modified."""
from contextlib import redirect_stdout
import io
import unittest
import care


class Catalogue(unittest.TestCase):
    def setUp(self):
        self.manifest = care.read("manifest.json")
        self.collections = care.read("Live_Favourites.json")
        self.rows = {s["id"]: care.read("catalog/tv/" + s["id"] + ".json")
                     for s in self.manifest["catalogs"]}
        self.first = next(iter(self.rows.values()))["metas"]

    def check(self):
        with redirect_stdout(io.StringIO()):
            return care.validate_rows(self.manifest, self.collections, self.rows)

    def test_working(self):
        self.assertEqual(len(self.check()), sum(map(len, care.read("live-index.json").values())))

    def test_empty(self):
        self.first.clear()
        self.assertRaisesRegex(ValueError, "Empty list", self.check)

    def test_lost_id(self):
        self.first.pop()
        self.assertRaisesRegex(ValueError, "Missing or changed", self.check)

    def test_duplicate(self):
        self.first[0]["id"] = self.first[1]["id"]
        self.assertRaisesRegex(ValueError, "Duplicate ID", self.check)

    def test_missing_row(self):
        self.rows.popitem()
        self.assertRaisesRegex(ValueError, "catalogue files", self.check)

    def test_source(self):
        self.collections[0]["folders"][0]["sources"][0]["addonId"] = "other"
        self.assertRaisesRegex(ValueError, "Unmatched", self.check)

    def test_art(self):
        self.first[0]["poster"] = ""
        self.assertRaisesRegex(ValueError, "Invalid artwork", self.check)

    def test_extra_fields(self):
        self.first[0]["extra"] = "unexpected"
        self.assertRaisesRegex(ValueError, "Unexpected metadata", self.check)


if __name__ == "__main__":
    unittest.main()
