"""The valuation market of the benchmarks: test curves at book_gen.AS_OF, daily fixings."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
import cases  # noqa: E402
from book_gen import AS_OF  # noqa: E402


def market():
    return cases.make_market(AS_OF, cases.zeros_at(AS_OF, 0.002, -0.001))[0]
