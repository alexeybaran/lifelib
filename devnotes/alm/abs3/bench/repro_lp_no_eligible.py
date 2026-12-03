"""Reproducer (core, no ABS): an optimiser decision with no eligible candidate raises inside
the mandate layer instead of deciding on the held units alone (sales, hedges or nothing).
Found by ABS-3: tranches only eligible, at a decision where no deal is offered.

usage: python bench/repro_lp_no_eligible.py      -> prints the exception, exit 1 while it raises"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import abs3_path  # noqa: E402,F401

from almcore.portfoliolib import RunSpec, StrategySpec  # noqa: E402
from model import build  # noqa: E402

T = 24
spec = RunSpec(horizon=T, strategy=StrategySpec('mandate', (('eligible', (('sector', ('SPV',)),)),)))
m = build.build_model(horizon=T, specs={0: spec}, liabilities='annuity')   # no supplier rows offered
R = m.Path[0].Run[0]
try:
    print(R.decision(11)['plan'].status)
except Exception as e:                       # noqa: BLE001
    print('raises:', type(e).__name__, [x for x in str(e).splitlines() if 'Error' in x][:2])
    sys.exit(1)
