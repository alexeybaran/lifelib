"""Export (and optionally compile) the W1 model: T = 600, 5,000-unit opening book, ~1,000
candidates per annual decision, two currencies.  usage: python bench/w1_build.py DIR [compile]"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.append(str(HERE.parent))
import almcore_path  # noqa: E402
almcore_path.setup()

import numpy as np  # noqa: E402

from almcore.mandate import Limit  # noqa: E402
from almcore.portfoliolib import RunSpec, StrategySpec, MergePolicy  # noqa: E402
from model import compile as cmp, export, prepare_books as pb  # noqa: E402

T = 600
N_OPEN = 5000
N_ISSUERS = 36
W1 = (('sale_mode', 'pro_rata'), ('buy_names', 200), ('rest_tenor', (230, 361)), ('rebalance', False), ('kr_tol_rel', 1.0e6),
      # owner (2026-12-03): no turnover cap; trading is charged its bid-offer (bidoffer_mult)
      ('limits', (Limit('issuer', 'issuer', max_share=0.02, exempt=('UST', 'BUND')),
                  Limit('rating', 'rating', per_key=(('BBB', 0.0, 0.30), ('A', 0.0, 0.50))))))


def specs():
    off = MergePolicy()          # runs 0-2: no merging (as measured before the default changed)
    return {0: RunSpec(horizon=T, strategy=StrategySpec('rule', W1), merge=off, label='W1 rule, all'),
            # selective valuation keeps its purpose: the operating cash's base is held from
            # the latest decision (the default 'current' would value the book every month)
            1: RunSpec(horizon=T, strategy=StrategySpec('rule', W1 + (('operating_base', 'decision'),)),
                       valuation='selective',
                       merge=off, label='W1 rule, selective'),
            2: RunSpec(horizon=T, strategy=StrategySpec('mandate', W1), merge=off, label='W1 mandate'),
            3: RunSpec(horizon=T, strategy=StrategySpec('rule', W1),
                       merge=MergePolicy(at_decisions=True), label='W1 rule, merged'),
            # owner (2026-12-02): the LP annually, reinvestment in its SAA monthly
            4: RunSpec(horizon=T, strategy=StrategySpec('mandate', W1 + (('between', 'reinvest'),)),
                       merge=MergePolicy(threshold=12), label='W1 LP annually + monthly reinvestment'),
            # owner (2026-12-03): the bid-offer penalty at multipliers 0 and 5 (1 = runs 2, 4);
            # the rule (runs 0, 1, 3) does not read the multiplier
            5: RunSpec(horizon=T, strategy=StrategySpec('mandate', W1 + (('bidoffer_mult', 0.0),)),
                       merge=off, label='W1 mandate, bid-offer x0'),
            6: RunSpec(horizon=T, strategy=StrategySpec('mandate', W1 + (('bidoffer_mult', 5.0),)),
                       merge=off, label='W1 mandate, bid-offer x5'),
            7: RunSpec(horizon=T, strategy=StrategySpec('mandate', W1 + (('between', 'reinvest'),
                                                                         ('bidoffer_mult', 0.0))),
                       merge=MergePolicy(threshold=12), label='W1 LP + reinvestment, bid-offer x0'),
            8: RunSpec(horizon=T, strategy=StrategySpec('mandate', W1 + (('between', 'reinvest'),
                                                                         ('bidoffer_mult', 5.0))),
                       merge=MergePolicy(threshold=12), label='W1 LP + reinvestment, bid-offer x5'),
            # fourth round (b): the rule with key-rate rebalancing on (band 5%): by swaps
            # (default) and by bond sales (the earlier rule)
            9: RunSpec(horizon=T, strategy=StrategySpec('rule', W1 + (('rebalance', True),
                                                                      ('kr_tol_rel', 0.05))),
                       merge=off, label='W1 rule, key rates by swaps'),
            10: RunSpec(horizon=T, strategy=StrategySpec('rule', W1 + (('rebalance', True),
                                                                       ('kr_tol_rel', 0.05),
                                                                       ('kr_rebalance', 'bonds'))),
                        merge=off, label='W1 rule, key rates by bond sales'),
            # fourth round (d): LP + monthly reinvestment in the decision's own purchases
            11: RunSpec(horizon=T, strategy=StrategySpec('mandate', W1 + (('between', 'reinvest'),
                                                                          ('reinvest_source',
                                                                           'decision'))),
                        merge=MergePolicy(threshold=12),
                        label="W1 LP + reinvestment in the decision's purchases"),
            12: RunSpec(horizon=T, strategy=StrategySpec('mandate', W1 + (('between', 'reinvest'),
                                                                          ('reinvest_source',
                                                                           'hybrid'))),
                        merge=MergePolicy(threshold=12),
                        label='W1 LP + reinvestment hybrid'),
            # fifth review F5: run 4 under the reinvestment target's other variants
            13: RunSpec(horizon=T, strategy=StrategySpec('mandate', W1 + (('between', 'reinvest'),
                                                                          ('reinvest_target',
                                                                           'current'))),
                        merge=MergePolicy(threshold=12),
                        label="W1 LP + reinvestment, target 'current'"),
            14: RunSpec(horizon=T, strategy=StrategySpec('mandate', W1 + (('between', 'reinvest'),
                                                                          ('reinvest_target',
                                                                           'at_next_decision'))),
                        merge=MergePolicy(threshold=12),
                        label="W1 LP + reinvestment, target 'at_next_decision'")}


def _explicit_saa(out):
    """Runs measured with the SAA source before 'hybrid' became the default (owner,
    2026-12-03) keep it explicitly: runs 4, 7, 8, 13, 14 ('saa'), 11 ('decision'), 12 ('hybrid')."""
    from dataclasses import replace
    for r, sp in out.items():
        p = dict(sp.strategy.params)
        if p.get('between') == 'reinvest' and 'reinvest_source' not in p:
            out[r] = replace(sp, strategy=replace(sp.strategy, params=sp.strategy.params
                                                  + (('reinvest_source', 'saa'),)))
    return out


def kw():
    book = pb.get_book(N_OPEN)
    # annual decisions: the supplier hands expectations and risk at yearly nodes
    return dict(opening_book=book, opening_weights=np.ones(book.npkg),
                templates=pb.get_templates(T, N_ISSUERS), specs=_explicit_saa(specs()),
                supplier=dict(node_every=12))


if __name__ == '__main__':
    folder = sys.argv[1]
    if len(sys.argv) > 2 and sys.argv[2] == 'compile':
        # trace 72 months (decisions at 11..71, funding sales, merges): the full 600-month trace
        # held ~6 GB and was killed for memory while gcc ran
        sys.exit(cmp.compile_model(folder, T, **kw()))
    print('export s', export.export(folder, T, **kw()))
