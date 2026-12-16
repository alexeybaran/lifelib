import json
import unittest

import score


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.weights = json.loads((score.HERE / "freeze.json").read_text())["weights"]

    def test_missing_is_open(self):
        rows = list(score.rubric({}, "C", "test"))
        for category, cap in zip(score.CATEGORIES, score.DEFAULT, strict=True):
            self.assertEqual(sum(r["high"] for r in rows if r["category"] == category), cap)
        table = list(score.sensitivities(rows, self.weights, score.gates({}, "C")))
        self.assertEqual([r["high"] for r in table[:3]], [100, 95, 92])
        self.assertFalse(any(r["low"] for r in table))

    def test_safety(self):
        results = {("P", "V-start", "recursive"): {"status": "unsafe"}}
        self.assertEqual(score.gates(results, "P")["Q1"], "unsafe")
        self.assertEqual(score.gates(results, "J")["Q1"], "unverified")

    def test_all_members(self):
        results = {("J", case, mode): {"status": "pass"}
                   for case in score.DIRECTIONS for mode in score.MODES}
        self.assertEqual(score.family(results, "J", score.DIRECTIONS), "verified")
        results["J", "M-forward", "cpu"]["status"] = "refused"
        self.assertEqual(score.family(results, "J", score.DIRECTIONS), "unsupported")

    def test_duplicate(self):
        row = dict(route="C", case="M-forward", mode="cpu", status="pass")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            score.index([row, row])

    def test_tie(self):
        self.assertEqual(score.ratio(6, 2, 2), 6)

    def test_slower_costs_points(self):
        self.assertEqual(score.ratio(4, 2, 8), 1)
        self.assertEqual(score.ratio(4, 2, .5), 4)

    def test_switch(self):
        def difference(scenario):
            return score.weighted((0, 0, 15, -20, 0, 0), self.weights[scenario])
        self.assertGreater(difference("Frequent"), 0)
        self.assertLess(difference("Batch"), 0)


if __name__ == "__main__":
    unittest.main()
