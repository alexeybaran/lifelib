"""The ABS-3 test fixture: the core model with the ABS supplier, T = 48, and the runs the tests
read (live modelx; ``build(rt='export')`` / the parity script use the same specs exported or
compiled).

Paths: 0 (the deterministic path) and the core's stress path ``STRESS_ID`` (= path 0 up to
node 29; from node 30 on every curve is shocked by the core's ``STRESS_PATH``: USD -150 bp,
EUR -100 bp, EUR +8 %, spreads +50 bp): the no-look-ahead pair.

Book: the core's opening book (units x 25,000) and four opening ABS deals of 150 loans each
(about 10 % of the positions' value, 2.3 % per deal: under the 3 % issuer limit); new deals of
100 loans issued at nodes 12, 24 and 36 (offered at the decisions of 11, 23 and 35).
Liabilities: the core's run-off annuity (``liabilities='annuity'``: the product model's
liabilities are not what this package tests and cost minutes live).
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import abs3_path  # noqa: E402,F401

import numpy as np  # noqa: E402

from almcore.mandate import Limit  # noqa: E402
from almcore.portfoliolib import (RunSpec, StrategySpec, Position, Haircuts,  # noqa: E402
                                  HaircutRule, FromRun)
from model import build as core_build, universe as U, views  # noqa: E402
from absmodel import build as B  # noqa: E402

sys.setrecursionlimit(100_000)

T = 48
STRESS = core_build.STRESS_ID
FWD = views.forward_id(0, 12)
FWD1 = views.forward_id(1, 12)          # the forward view of G2++ path 1 from node 12
OPENING = tuple((-(k + 1), 150, 11 + k, (1.0, 1.0, 0.99, 0.97)) for k in range(4))
OFFERS = (11, 23, 35)
ABS_UNITS = np.array([2.5e4, 2.2e4, 8.0e3, 5.0e3])      # per deal: A1, A2, M, B (face)
LP = StrategySpec('mandate')
RULE = StrategySpec('rule')
ONLY_ABS = (('eligible', (('sector', ('SPV',)),)),)


def book():
    ob = U.opening_book()
    return ob, U.opening_weights() * 25000.0


def position(enc_abs=0.0, cash=1.0e5):
    ob, w = book()
    n = len(OPENING) * 4
    units = np.tile(ABS_UNITS, len(OPENING))
    enc = np.zeros(n)
    enc[0::4] = enc_abs * units[0::4]
    return Position(books=((0, ob), (-1, 'supplier')), units=(w, units),
                    encumbered=(np.zeros(len(w)), enc), cash=(('USD', cash),))


HC = Haircuts((HaircutRule('receipts', 'rating', 'BBB', 0.10),
               HaircutRule('sales', 'sector', 'SPV', 0.02)))
SECTOR_CAP = (('limits', (Limit('issuer', 'issuer', max_share=0.03, exempt=('UST', 'BUND')),
                          Limit('sector', 'sector', per_key=(('SPV', 0.0, 0.05),)))),)


def specs():
    return {
        0: RunSpec(horizon=T, opening=position(), label='rule, ABS held, ABS offered'),
        1: RunSpec(horizon=T, opening=position(), strategy=LP, label='LP, ABS held, ABS offered'),
        2: RunSpec(horizon=T, opening=position(cash=3.0e6), strategy=StrategySpec('mandate', ONLY_ABS),
                   label='LP, cash to invest, only ABS eligible'),
        3: RunSpec(horizon=T, opening=position(cash=3.0e6), strategy=StrategySpec('rule', ONLY_ABS),
                   label='rule, cash to invest, only ABS eligible'),
        4: RunSpec(horizon=T, opening=position(enc_abs=0.6), haircuts=HC,
                   label='rule, 60% of the A1 units encumbered, haircuts'),
        5: RunSpec(horizon=T, opening=position(cash=3.0e6),
                   strategy=StrategySpec('mandate', ONLY_ABS + SECTOR_CAP),
                   label='LP, only ABS eligible, ABS (sector SPV) at most 5%'),
        6: RunSpec(horizon=T, opening=position(), strategy=StrategySpec('none', (('buffer_method', 'none'),)),
                   label='hold'),
        7: RunSpec(horizon=T, v0=12, opening=FromRun(0, 0, 11), label='forward view from node 12'),
        8: RunSpec(horizon=T, v0=12, opening=FromRun(1, 6, 11),
                   strategy=StrategySpec('none', (('buffer_method', 'none'),)),
                   label='hold, forward view of path 1 from node 12 (run on FWD1)'),
    }


def build(**kw):
    sp = specs()
    return B.build_model(horizon=T, specs=sp, flow_candidates=True, liabilities='annuity',
                         deals=B.make_deals(T, opening=OPENING, offers=OFFERS, n_new=100), **kw)
