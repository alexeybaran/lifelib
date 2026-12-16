import unittest

from paired import summary


class PairTests(unittest.TestCase):
    def test_proportional_blocks(self):
        rows = [dict(cs=dict(seconds=2 * t, policies=100), jl=dict(seconds=t, policies=100),
                     order=["cs", "jl"] if t % 2 else ["jl", "cs"]) for t in (1, 4, 3, 2)]
        result = summary(rows)
        self.assertEqual(result["paired95"], [2., 2.])
        self.assertEqual(result["cs_over_jl_seconds"], 2.)
        self.assertEqual(result["cs"]["policies_s"], 20.)
        self.assertEqual(result["jl"]["policies_s"], 40.)
        self.assertEqual(result["first_half"], result["jl_first"])
