import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from bench import summarize_rows
from controls import verify_values


class BenchmarkChecks(unittest.TestCase):
    def pairs(self, ratios):
        return [dict(pair=i, order="AB" if i % 2 else "BA", valid=True,
                     manifest_sha256="frozen", control=dict(seconds=ratio, policies=6),
                     candidate=dict(seconds=1.0, policies=6)) for i, ratio in enumerate(ratios)]

    def test_confirmed_uses_ratios_of_whole_pairs(self):
        result = summarize_rows(self.pairs([1.0] * 19 + [.5]), True, "frozen")
        self.assertEqual(result["status"], "confirmed")
        self.assertEqual(result["median_ratio"], 1.0)
        self.assertEqual(result["at_or_above_target"], 19)
        self.assertEqual(result["valid_pairs"], 20)
        json.dumps(result, allow_nan=False)

    def test_below_target_and_provisional_are_distinct(self):
        rows = self.pairs([.65] * 20)
        self.assertEqual(summarize_rows(rows, True, "frozen")["status"], "below target")
        self.assertEqual(summarize_rows(rows[:-1], True, "frozen")["status"], "provisional")
        self.assertEqual(summarize_rows(rows, False, "frozen")["status"], "provisional")

    def test_stale_pair_and_invalid_attempt_remain_visible(self):
        rows = self.pairs([1.0, .8])
        rows[1]["manifest_sha256"] = "old"
        rows.append(dict(pair=2, valid=False, order="AB"))
        result = summarize_rows(rows, True, "frozen")
        self.assertEqual(result["valid_pairs"], 1)
        self.assertEqual(result["attempts"], 3)

    def test_exact_zeros_and_binary_width(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "values.bin"
            truth = np.array([[[0., 1.5]]])
            truth.astype("<f4").tofile(path)
            with self.assertRaisesRegex(ValueError, "Wrong FP64 output size"):
                verify_values(path, truth)
            np.array([[[1e-14, 1.5]]], dtype="<f8").tofile(path)
            with self.assertRaisesRegex(ValueError, "wrong values"):
                verify_values(path, truth)
            truth.astype("<f8").tofile(path)
            self.assertEqual(verify_values(path, truth)["values"], 2)


if __name__ == "__main__":
    unittest.main()
