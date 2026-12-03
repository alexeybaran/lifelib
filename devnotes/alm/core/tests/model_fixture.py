"""One exported test model with every run variant the model tests read (T = 36).

Runs on one path share the path's market, liabilities and opening-book unit economics, so a
variant costs only its own recursion.  Built once per session under ~/alm_build/core1/test36
(rebuilt when the model sources change)."""
import hashlib
from dataclasses import replace
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
import almcore_path  # noqa: E402
almcore_path.setup()

import numpy as np  # noqa: E402

from almcore.mandate import Limit  # noqa: E402
from almcore.portfoliolib import (RunSpec, StrategySpec, MergePolicy, Scaled, FromRun,  # noqa: E402
                                  Position, Haircuts, HaircutRule)
from model import build, export, universe as U, views  # noqa: E402

T = 36
FWD = views.forward_id(0, 12)
RULE = StrategySpec('rule')
LP = StrategySpec('mandate')
NO_BUF = (('buffer_method', 'none'),)
LEAN = (('ladder_buffer', -1.0), ('operating_cash', 0.0))
HC = Haircuts((HaircutRule('receipts', 'rating', 'BBB', 0.10),
               HaircutRule('sales', '*', '*', 0.02, max_months_held=12),
               HaircutRule('sales', 'rating', 'BBB', 0.05)))


def lp_after_first(trial, k, as_of):
    """A selection policy (a predicate, importable so that the export can pickle it): the
    rule at a run's first decision, the optimiser after it."""
    return k >= 1


def position():
    """An explicit opening position: the opening book (units, 30% of the government bonds
    encumbered), a supplied flow book (two ABS tranches), cash in both currencies."""
    ob = U.opening_book()
    w = U.opening_weights() * 25000.0
    enc = np.zeros(ob.npkg)
    gov = [p for p, c in enumerate(ob.contracts) if c.get('rating') == 'GOV' and c['type'] == 'BOND']
    enc[gov] = 0.3 * w[gov]
    return ob, w, enc


SPECS = {
    0: RunSpec(horizon=T, label='rule'),
    1: RunSpec(horizon=T, strategy=LP, label='mandate'),
    2: RunSpec(horizon=T, valuation='selective', label='rule, selective valuation'),
    35: RunSpec(horizon=T, valuation='selective',
                strategy=StrategySpec('rule', (('operating_base', 'decision'),)),
                label='rule, selective valuation, operating-cash base held from the decision'),
    3: RunSpec(horizon=T, decision_every=6, merge=MergePolicy(at_decisions=True), label='merge'),
    4: RunSpec(horizon=T, decision_every=6, label='no merge, decisions every 6 months'),
    5: RunSpec(horizon=T, strategy=StrategySpec('none', NO_BUF), label='hold, no buffer'),
    # 6-8: the buffer reserved for margin calls between decisions (setting buffer_use='margin')
    6: RunSpec(horizon=T, strategy=StrategySpec('none', (('buffer_use', 'margin'),
                                                          ('buffer_method', 'stress'))),
               label='hold, stress buffer (net), reserved'),
    7: RunSpec(horizon=T, strategy=StrategySpec('none', (('buffer_mode', 'gross'), ('buffer_use', 'margin'),
                                                          ('buffer_method', 'stress'))),
               label='hold, gross, reserved'),
    8: RunSpec(horizon=T, strategy=StrategySpec('none', (('buffer_method', 'linear'), ('buffer_mult', 1.5),
                                                          ('buffer_use', 'margin'))),
               label='hold, linear x1.5, reserved'),
    9: RunSpec(horizon=T, strategy=StrategySpec('rule', (('eligible', (('rating', ('GOV', 'AA', 'A')),)),)),
               label='rule, no BBB'),
    10: RunSpec(horizon=T, strategy=StrategySpec('mandate', (('eligible', (('rating', ('GOV', 'AA', 'A')),)),)),
                label='mandate, no BBB'),
    11: RunSpec(horizon=T, strategy=StrategySpec('mandate', (('sell_granularity', 'unit'),)),
                label='mandate, per-unit sells'),
    12: RunSpec(horizon=T, strategy=StrategySpec('rule', (('sale_mode', 'pro_rata'),)), label='pro rata'),
    # sale haircuts need sales: the rule's earlier key-rate rebalancing by bond sales
    # (fourth round: the default closes key-rate gaps with swaps)
    13: RunSpec(horizon=T, haircuts=HC, strategy=StrategySpec('rule', (('kr_rebalance', 'bonds'),)),
                label='haircuts'),
    14: RunSpec(horizon=T, v0=12, opening=FromRun(0, 0, 11), label='forward view from node 12'),
    17: RunSpec(horizon=T, strategy=StrategySpec('mandate', (('use_optimiser', 'first_of_trial'),)),
                label='optimiser at the first decision, rule after'),
    19: RunSpec(horizon=T, strategy=StrategySpec('rule', (('use_optimiser', lp_after_first),)),
                label='rule at the first decision, optimiser after (a predicate)'),
    24: RunSpec(horizon=T, strategy=StrategySpec('rule', (('operating_cash', 0.70),)),
                label='rule, operating cash 70% of the portfolio'),
    25: RunSpec(horizon=T, strategy=StrategySpec('mandate', (('operating_cash', 0.70),)),
                label='mandate, operating cash 70% of the portfolio'),
    26: RunSpec(horizon=T, strategy=StrategySpec('llsba', (('llsba_code', 'P'),)),
                label="a framework's strategy kind (registered): the rule, LLSBA code P"),
    18: RunSpec(horizon=T, strategy=StrategySpec('mandate', (('reproducibility', 'exact'),)),
                label='mandate, exact reproducibility'),
    16: RunSpec(horizon=T, strategy=StrategySpec('mandate', (('eligible', (('sector', ('SPV', 'DERIV')),)),)),
                label='mandate, only supplied tranches eligible'),
    15: RunSpec(horizon=T, opening='position', label='explicit position'),
    # monthly reinvestment in the SAA between decisions (owner, 2026-12-02)
    29: RunSpec(horizon=T, strategy=StrategySpec('rule', (('between', 'reinvest'),)),
                label='rule annually, reinvestment monthly'),
    30: RunSpec(horizon=T, strategy=StrategySpec('mandate', (('between', 'reinvest'),)),
                label='LP annually, reinvestment monthly'),
    31: RunSpec(horizon=T, strategy=StrategySpec('rule', (('between', 'reinvest'),
                                                          ('reinvest_issuers', 2),
                                                          # monthly cohorts to merge: the earlier
                                                          # target (fourth review M2 reserves more)
                                                          ('reinvest_target', 'current'))),
                merge=MergePolicy(threshold=3), label='reinvestment over 2 issuers, merged above 3'),
    32: RunSpec(horizon=T, strategy=StrategySpec('rule', (('between', 'reinvest'),
                                                          ('reinvest_issuers', 2),
                                                          # monthly cohorts to merge: the earlier
                                                          # target (fourth review M2 reserves more)
                                                          ('reinvest_target', 'current'))),
                label='reinvestment over 2 issuers, not merged'),
    # third review m7: an issuer limit with no exemption -- reinvestment clips leave cash
    38: RunSpec(horizon=T, strategy=StrategySpec('rule', (('between', 'reinvest'),
                                                          ('limits', (Limit('issuer', 'issuer',
                                                                            max_share=0.03),)))),
                label='rule + reinvestment, issuer limit 3% without exemption'),
    # the optional turnover cap (owner, 2026-12-03: none by default), linear form
    39: RunSpec(horizon=T, strategy=StrategySpec('rule', (('turnover_max', 0.25),)),
                label='rule, turnover cap 25% (setting)'),
    40: RunSpec(horizon=T, strategy=StrategySpec('mandate', (('turnover_max', 0.25),)),
                label='LP, turnover cap 25% (setting)'),
    # fourth round (d): monthly reinvestment in the latest decision's own purchases
    41: RunSpec(horizon=T, strategy=StrategySpec('rule', (('between', 'reinvest'),
                                                          ('reinvest_source', 'decision'))),
                label="rule annually, reinvestment in the decision's purchases"),
    42: RunSpec(horizon=T, strategy=StrategySpec('mandate', (('between', 'reinvest'),
                                                             ('reinvest_source', 'decision'))),
                label="LP annually, reinvestment in the decision's purchases"),
    43: RunSpec(horizon=T, strategy=StrategySpec('rule', (('between', 'reinvest'),
                                                          ('reinvest_source', 'hybrid'))),
                label="rule annually, reinvestment hybrid (decision's purchases, then SAA)"),
    44: RunSpec(horizon=T, strategy=StrategySpec('mandate', (('between', 'reinvest'),
                                                             ('reinvest_source', 'hybrid'))),
                label="LP annually, reinvestment hybrid (decision's purchases, then SAA)"),
    # fifth review F5: the reinvestment target's three variants, rule and LP annually (29 / 30
    # are 'next_decision')
    46: RunSpec(horizon=T, strategy=StrategySpec('rule', (('between', 'reinvest'),
                                                          ('reinvest_target', 'current'))),
                label="rule annually, reinvestment target 'current'"),
    47: RunSpec(horizon=T, strategy=StrategySpec('rule', (('between', 'reinvest'),
                                                          ('reinvest_target', 'at_next_decision'))),
                label="rule annually, reinvestment target 'at_next_decision'"),
    48: RunSpec(horizon=T, strategy=StrategySpec('mandate', (('between', 'reinvest'),
                                                             ('reinvest_target', 'current'))),
                label="LP annually, reinvestment target 'current'"),
    49: RunSpec(horizon=T, strategy=StrategySpec('mandate', (('between', 'reinvest'),
                                                             ('reinvest_target', 'at_next_decision'))),
                label="LP annually, reinvestment target 'at_next_decision'"),
    # fifth review F2: the reviewer's 6-monthly case (his run 62: at month 15 the LP's
    # reinvestment bought 76k, the decision at 17 sold 53k of it for a forced need of 685),
    # by target and by source
    62: RunSpec(horizon=T, decision_every=6,
                strategy=StrategySpec('mandate', (('between', 'reinvest'),)),
                label="LP every 6 months, reinvestment target 'next_decision', source 'saa'"),
    63: RunSpec(horizon=T, decision_every=6,
                strategy=StrategySpec('mandate', (('between', 'reinvest'),
                                                  ('reinvest_target', 'current'))),
                label="LP every 6 months, reinvestment target 'current'"),
    64: RunSpec(horizon=T, decision_every=6,
                strategy=StrategySpec('mandate', (('between', 'reinvest'),
                                                  ('reinvest_target', 'at_next_decision'))),
                label="LP every 6 months, reinvestment target 'at_next_decision'"),
    65: RunSpec(horizon=T, decision_every=6,
                strategy=StrategySpec('mandate', (('between', 'reinvest'),
                                                  ('reinvest_source', 'decision'))),
                label="LP every 6 months, reinvestment source 'decision'"),
    66: RunSpec(horizon=T, decision_every=6,
                strategy=StrategySpec('mandate', (('between', 'reinvest'),
                                                  ('reinvest_source', 'hybrid'))),
                label="LP every 6 months, reinvestment source 'hybrid'"),
    # fifth review F8: run 29 with its limits given by integer codes (rating BBB = 4, A = 3;
    # the fixed issuers UST = 0, BUND = 1): the same plans and the same breaches
    67: RunSpec(horizon=T, strategy=StrategySpec('rule', (
                ('between', 'reinvest'),
                ('limits', (Limit('issuer', 'issuer', max_share=0.03, exempt=(0, 1)),
                            Limit('rating', 'rating', per_key=((4, 0.0, 0.25), (3, 0.0, 0.50))),
                            Limit('ccy', 'ccy', per_key=((0, 0.40, 1.0),)))))),
                label='run 29 with limits by integer codes'),
    # eighth check: a strategy written outside the core (tests/example_strategy.py)
    68: RunSpec(horizon=T, strategy=StrategySpec('equal_weight'),
                label='equal weight (example strategy outside the core)'),
    # ninth check: strategies outside the core that buy derivatives (par swaps)
    69: RunSpec(horizon=T, strategy=StrategySpec('barbell'), label='barbell (outside the core)'),
    70: RunSpec(horizon=T, strategy=StrategySpec('barbell_swap', (('hedge_share', 1.0),)),
                label='barbell + par-swap overlay (outside the core)'),
    22: RunSpec(horizon=T, opening=Scaled(amount=2.0e6, cash=1.0e5), label='funding trial b = 2e6'),
    23: RunSpec(horizon=T, strategy=StrategySpec('none', (('operating_cash', 1.00),
                                                          ('buffer_method', 'none'))),
                label='hold, a binding cash floor (operating cash 100% of the assets; a test device)'),
}


STRESS_UP_ID = 9002
STRESS_DEC_ID = 9003          # the down stress seen at the close of decision month 23
STRESS_DEC_MONTH = 24
STRESS_MID_ID = 9004          # the down stress between the decisions of 11 and 23
STRESS_MID_MONTH = 16


SBA_FIRST = 2000


def views_():
    """A second stressed path (rates up, EUR down) registered as a view: id 9002; the nine
    Bermuda SBA paths from node 0 of path 0 (framework data on the core's shifted-set
    mechanism): ids 2000..2008."""
    import functools
    from frameworks import bermuda_sba
    v = {STRESS_UP_ID: functools.partial(_stressed_up),
         STRESS_DEC_ID: functools.partial(_stressed_at_decision),
         STRESS_MID_ID: functools.partial(_stressed_mid)}
    bermuda_sba.register(v, SBA_FIRST, 0, 0, T)
    return v


def _stressed_at_decision(sc):
    from almcore.scenariolib import derived
    return derived.stressed(sc.det_set(), U.STRESS_PATH, STRESS_DEC_MONTH), 0


def _stressed_mid(sc):
    from almcore.scenariolib import derived
    return derived.stressed(sc.det_set(), U.STRESS_PATH, STRESS_MID_MONTH), 0


def _stressed_up(sc):
    from almcore.scenariolib import derived
    return derived.stressed(sc.det_set(), U.STRESS_PATH_UP, sc.stress_month), 0


def hedged_position():
    """The opening book plus a large USD payer swap (20y, CPTY2): a stress that lowers rates
    triggers a margin call far larger than the month's other cash flows."""
    from almcore.assetlib import books
    ob = U.opening_book()
    sw = books.prepare([U.irs('USD', U.serial(2024, 11, 15), 20, 0.040, True, 'CPTY2')],
                       U.conventions())
    return Position(books=((0, ob), (-3, sw)), units=(U.opening_weights() * 25000.0,
                                                      np.array([4.0e6])))


def specs():
    out = dict(SPECS)
    hp = hedged_position()
    for r in (5, 6, 7, 8):
        out[r] = RunSpec(horizon=T, opening=hp, strategy=SPECS[r].strategy, label=SPECS[r].label)
    # the hedged position under the rule and the mandate without a margin buffer: a margin
    # call in a decision month must be funded (review finding 1)
    # buffer use between decisions (owner: option B 'cash' the default; 'margin' reserved)
    # (fifth review F1b: the rule now unwinds a held swap whose risk runs against a key-rate
    # gap -- here the 4M payer at month 11 -- so these two test devices of the buffer's use
    # hold their key rates as they are: no key-rate band, the payer kept)
    KEEP = (('kr_tol_rel', 1.0e6),)
    out[27] = RunSpec(horizon=T, opening=hp, strategy=StrategySpec('rule', (('buffer_use', 'cash'),
                                                                        ('buffer_method', 'stress'))
                                                                + KEEP),
                      label='hedged, rule, stress buffer used as cash (B)')
    out[28] = RunSpec(horizon=T, opening=hp, strategy=StrategySpec('rule', (('buffer_use', 'margin'),
                                                                        ('buffer_method', 'stress'))
                                                                + KEEP),
                      label='hedged, rule, stress buffer reserved for margin')
    # fourth review m1: funding after a decision selling packages whose derivative part gains
    # under the worst stress -- asset swaps (bond + payer IRS: a gain when rates rise) with a
    # receiver swap that makes rates-up the worst stress; the decision holds ('none') and a
    # 50% operating cash forces the funding rule to sell the asset swaps
    ob = U.opening_book()
    asw = np.array([c.get('family') == 'ASSET_SWAP' for c in ob.contracts], float)
    from almcore.assetlib import books as _bk
    rcv = _bk.prepare([U.irs('USD', U.serial(2024, 11, 15), 10, 0.040, False, 'CPTY1')],
                      U.conventions())
    out[45] = RunSpec(horizon=T, opening=Position(books=((0, ob), (-3, rcv)),
                                                  units=(U.opening_weights() * asw * 4.0e5,
                                                         np.array([1.5e6])),
                                                  cash=(('USD', 2.0e5),)),
                      strategy=StrategySpec('none', (('operating_cash', 0.50),)),
                      label='asset swaps sold for funding, receiver swap: package gains removed')
    # the payer swap alone, the default (forward) buffer: settlements against margin (test iii)
    out[33] = RunSpec(horizon=T, opening=Position(books=((-3, hp.books[1][1]),),
                                                  units=(hp.units[1],)),
                      strategy=StrategySpec('none'), label='the payer swap alone, forward buffer')
    # a tenth of the swap, only the stress under which it gains: the gain offsets the cash flows
    out[34] = RunSpec(horizon=T, opening=Position(books=((-3, hp.books[1][1]),),
                                                  units=(0.1 * hp.units[1],)),
                      strategy=StrategySpec('none', (('stresses', ('stress_up',)),)),
                      label='the payer swap alone, gaining stress only')
    # the hedged book under a pure EUR FX stress: a EUR CSA's call (second review N7)
    out[36] = RunSpec(horizon=T, opening=hp, strategy=StrategySpec('none', (('stresses', ('fx:EUR',)),)),
                      label='hedged, no trades, EUR FX stress only')
    # the LP with the linear margin estimate inside the cash-flow bracket (post-trade columns)
    out[37] = RunSpec(horizon=T, opening=hp,
                      strategy=StrategySpec('mandate', (('buffer_margin', 'linear'),)),
                      label='hedged, LP, bracket with the linear margin estimate')
    out[20] = RunSpec(horizon=T, opening=hp, strategy=StrategySpec('rule', NO_BUF),
                      label='hedged, rule, no buffer')
    out[21] = RunSpec(horizon=T, opening=hp, strategy=StrategySpec('mandate', NO_BUF),
                      label='hedged, mandate, no buffer')
    ob, w, enc = position()
    out[15] = RunSpec(horizon=T, opening=Position(books=((0, ob), (-2, 'supplier')),
                                                  units=(w, np.array([1.0e5, 4.0e4])),
                                                  encumbered=(enc, np.zeros(2)),
                                                  cash=(('USD', 1.0e5), ('EUR', 2.0e4))),
                      strategy=StrategySpec('rule', (('min_cash', 2.0e5),)),
                      label='explicit position, encumbered')
    return _explicit_saa(out)


def _explicit_saa(out):
    """Runs reinvesting monthly that were measured with the SAA source (the default until the
    owner's decision of 2026-12-03, now 'hybrid') keep it explicitly, so the tables that compare
    the sources and targets stay as they were."""
    for r, sp in out.items():
        p = dict(sp.strategy.params)
        if p.get('between') == 'reinvest' and 'reinvest_source' not in p:
            out[r] = replace(sp, strategy=replace(sp.strategy, params=sp.strategy.params
                                                  + (('reinvest_source', 'saa'),)))
    return out


def _tag():
    h = hashlib.sha1()
    for f in (sorted((ROOT / 'model').glob('*.py')) + sorted((ROOT / 'almcore').rglob('*.py'))
              + sorted((ROOT / 'frameworks').glob('*.py'))
              + [HERE / 'model_fixture.py', HERE / 'example_strategy.py']):
        h.update(f.read_bytes())
    return h.hexdigest()[:10]


def get():
    folder = almcore_path.ROOT / 'test36'
    stamp = folder / 'tag.txt'
    pkg = 'core_test_model'
    from frameworks import bermuda_sba
    import example_strategy
    if not (stamp.exists() and stamp.read_text() == _tag() and (folder / pkg).exists()):
        export.export(folder, T, package=pkg, specs=specs(), views_=views_(),
                      templates=U.template_books(T, every=6), closes=range(-1, T, 6),
                      supplier=dict(offer_months=(11, 23), cpr_beta=4.0),
                      flow_candidates=True,
                      strategies={**bermuda_sba.STRATEGIES, **example_strategy.STRATEGIES})
        stamp.write_text(_tag())
    return export.load(folder, pkg)
