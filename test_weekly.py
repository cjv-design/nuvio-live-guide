from datetime import date, timedelta
import unittest
from unittest.mock import patch
from care import read
from weekly_build import build_layout, build_folder, candidates, friday


class WeeklySelection(unittest.TestCase):
    def test_cutover(self):
        friday_a = date(2026, 12, 11)
        for n in range(7):
            self.assertEqual(friday(friday_a + timedelta(days=n)), friday_a)
        self.assertEqual(friday(friday_a + timedelta(days=7)), date(2026, 12, 18))

    def test_year(self):
        specs = read("picks.json")
        manifest, collections = build_layout(specs)
        self.assertEqual(len(manifest["catalogs"]), 13)
        self.assertEqual([len(c["folders"]) for c in collections], [8, 5])
        self.assertEqual(sum(s["size"] for s in specs), 67)
        for spec in specs:
            self.assertGreaterEqual(len(spec["pool"]), 2*spec["size"])
            previous = []
            for week in range(54):
                sequence = list(candidates(spec, date(2026,12,11) + timedelta(weeks=week)))
                self.assertEqual(set(sequence),set(spec["pool"]))
                self.assertEqual(len(sequence),len(set(sequence)))
                self.assertNotEqual(previous,sequence[:spec["size"]])
                previous = sequence[:spec["size"]]

    def test_skip_bad_image_and_previous_week(self):
        spec = {"type":"movie","id":"pick-test","title":"Demo","size":1,"pool":["a","b","c"]}
        with patch("weekly_build.match", side_effect=lambda e,k: (dict(id=e,poster=e),None)), \
             patch("weekly_build.check_image", side_effect=lambda p: "error" if p=="b" else ""):
            row = build_folder(spec, set(), {"a"}, date(2026,12,11), {})
        self.assertEqual(row["metas"][0]["id"], "c")
