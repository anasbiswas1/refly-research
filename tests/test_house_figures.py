"""The manuscript figures draw with no overlapping labels, lettering of 8 pt or more and the committed numbers."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import house_figures as H  # noqa: E402


class HouseFigures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.made, cls.record = H.make_all()

    def test_every_figure_drawn(self):
        self.assertEqual(set(self.made), set(H.ORDER))
        for name, data in self.made.items():
            self.assertTrue(data["png"].startswith(b"\x89PNG"), name)
            self.assertTrue(data["pdf"].startswith(b"%PDF"), name)

    def test_lettering_and_overlaps(self):
        self.assertFalse({k: v for k, v in H.OVERLAPS.items() if v})
        for name, v in self.record["lettering"]["sizes"].items():
            self.assertGreaterEqual(v["smallest_pt"], 8.0, name)

    def test_png_is_600_dpi_at_text_width(self):
        import struct
        for name, data in self.made.items():
            width = struct.unpack(">I", data["png"][16:20])[0]
            self.assertEqual(width, round(H.WIDTH * H.DPI), name)

    def test_numbers_match_the_reports(self):
        import pandas as pd
        pairs = self.record["pairs"]
        self.assertEqual({v["total"] for v in pairs.values()}, {432})
        self.assertEqual({v["worse"] for v in pairs.values()}, {0})
        b = pd.read_csv(H.C.REPORTS / "09_sensitivity" / "budget.csv")
        self.assertEqual(self.record["budget_net"], int(b["net_on_unlimited_matches"].sum()))
        g = self.record["groups"]
        self.assertEqual(len(g["group"]), g["kstar"])
        f4 = self.record["farm4"]
        self.assertEqual((f4["new_processed"], f4["new_unused"]), (3, 8))


if __name__ == "__main__":
    unittest.main()
