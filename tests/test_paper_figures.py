"""The manuscript figures match the recorded example and are 600 dpi at full page width."""
import sys
import unittest
from io import BytesIO
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PIL import Image
import paper_figures as F


class PaperFigures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = F.example_case()

    def check_image(self, data):
        im = Image.open(BytesIO(data["png"]))
        self.assertEqual(im.size[0], round(F.WIDTH * F.DPI))
        self.assertAlmostEqual(im.info["dpi"][0], F.DPI, delta=0.01)
        self.assertTrue(data["pdf"].startswith(b"%PDF"))

    def test_example(self):
        need = self.case["need"]
        # The one-trip sets printed as equations (7) and (8) of the manuscript.
        self.assertEqual(need[15]["single"], [13, 15, 37, 38, 39, 41, 43])
        self.assertEqual(need[63]["single"], [28, 29, 30, 48, 49, 50, 52, 53, 54])
        self.assertFalse(set(need[15]["single"]) & set(need[63]["single"]))
        self.assertEqual(self.case["flown"], (15, 52))
        self.assertIn((15, 52), self.case["routes"])
        common = set.intersection(*(set(v["single"]) for v in need.values()))
        self.assertEqual(common, set())

    def test_figures(self):
        self.check_image(F.framework())
        self.check_image(F.flight_test(self.case))
        plan, counts = F.farm_plan(self.case)
        self.check_image(plan)
        self.assertEqual(counts, dict(new_processed=3, new_unused=8, mission=2, historic=2))
        pairs, total = F.pairs()
        self.check_image(pairs)
        self.assertEqual(total, 432)
        budget, net = F.budget()
        self.check_image(budget)
        self.assertEqual(net, 1089)


if __name__ == "__main__":
    unittest.main()
