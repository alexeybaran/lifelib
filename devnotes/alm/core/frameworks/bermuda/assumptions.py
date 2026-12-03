"""Bermuda SBA assumptions of the funding trial (FW-1): framework data, each passed to the core
through one of its generic mechanisms (INTERFACES.md §8).  Sources are R1's
(``research/R1-bermuda-ebs-requirements.md``: S1 = Prudential Standard Rules Sch. XXV, S3 =
BSCR Instructions Handbook, S8 = the BMA D&D workbook); **[assumed]** marks a choice of this
layer that no source prescribes.

| Assumption | Value here | Core mechanism | Source |
|---|---|---|---|
| Paths | the nine prescribed shifts, every currency at once, spreads not shifted | ``views.shifted_views`` (``frameworks.bermuda_sba``) | S1 ¶28(7)-(8), S5 |
| Control variable | the opening portfolio scaled (``Scaled(amount=b)``); or the opening portfolio as it is plus cash b - V0 | ``RunSpec.opening`` | owner's decision 2026-12-01 ("proportional scaling accepted for now"); S1 ¶28(37)(d) allows other assignments |
| Requirement | the least b with no borrowing in any month and the terminal condition | the run's ``shortfall(t)``, ``value``; ``solverlib.least_feasible`` | S1 ¶28(10), ¶28(34)(d)-(e); "least" and "monthly" are the model's [R1 §2: I] |
| BEL | the largest requirement over the nine paths | ``aggregate.reduce(..., 'max')`` | S1 ¶28(10)(c); S3 D29.11 |
| Default and downgrade costs | cumulative 1 - (1 - c_k)^k, c_k = EL + CoD of the senior-unsecured table by rating and year (flat after 20); on receipts and on sale proceeds; initial assets by projection year, purchases by year since purchase; government (UST, BUND, rating GOV) zero | ``Haircuts`` (rate schedule by holding period, clock 'run') | S1 ¶28(22)-(23); S3 E10.3-10.4, E10.18, E10.20; S8 (data/dd_sr_unsecured.csv) |
| Downgrade phase-in | not applied: full CoD (the BMA allows early adoption) | -- | S8 "Instructions" C **[assumed: full]** |
| D&D on the t0 value and purchase prices | none | haircuts act only on receipts and sales | S3 E10.5 |
| Sales | only to meet cash shortfalls (operating cash 0, no buffer, no ladder pre-sales); priority order (LLSBA code '1') or pro rata ('P') | strategy kind 'llsba' (``bermuda_sba``); params ``operating_cash``, ``buffer_method``, ``ladder_buffer`` | S1 ¶28(34)(a); S4 ¶32 |
| Rebalancing sales | kept as the core rule's (group limits) | strategy param ``rebalance`` | S1 ¶28(34)(b) |
| Reinvestment | the core's rule / mandate at annual decisions in the candidate template, investment-grade only, no new derivatives | strategy param ``eligible`` (rating in GOV, AA, A, BBB) | S1 ¶28(12)-(15), ¶28(33); S3 E8 (derivatives must be approved) **[assumed: none bought]** |
| Transaction costs | the core's bid-offer by rating on every purchase and sale | strategy params ``bond_half_spread`` | S1 ¶28(30)-(32); S3 E11 |
| Spreads | the core's ``SpreadView('auto')`` graded to long-term levels over 120 months, in-force and reinvestment alike | ``Scenarios.spread_view`` | S3 E12.3 (grading); levels **[assumed]** |
| Discount role | the liabilities' value (bracket start, the terminal condition) on the market risk-free curve ``USD.OIS`` | ``liab_disc_role`` | S3 E9.1-9.2 |
| Borrowing tolerance | a month fails when its shortfall exceeds ``cash_tol_rel`` x b (1e-9 x b) | -- | **[assumed]**: round-off only (the funding rule restores cash to exactly 0) |
| Terminal condition | net value after the last month >= the liability value then owed (0 after run-off) | ``Run.value``, ``Liabilities.value`` | S1 ¶28(10); R1 §2 "full run-off" [I] |
| Inner strategy | 'rule' (the core's rule as kind 'llsba'), 'exact' (the mandate LP, solved cold), 'fast' (warm) | ``StrategySpec`` | LLSBA codes '1', 'P', 'O' (S4 ¶32) |

Not modelled (listed in REPORT): the per-asset spread adjustment calibrated to market value
(E9.5), limited-basis assets and their 10% / 0.5% caps (¶28(16)), LTIC, lapse cost, the
downgrade phase-in by vintage, fungible blocks beyond one block.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field, replace
from pathlib import Path

from almcore.portfoliolib import HaircutRule, Haircuts, StrategySpec

DATA = Path(__file__).resolve().parent / 'data'
RATINGS_DD = ('AAA', 'AA', 'A', 'BBB', 'BB', 'B', 'CCC', 'CC/C')
ZERO_COST_ISSUERS = ('UST', 'BUND')          # local-currency government, AA- or better (E10.20)
HORIZON_YEARS = 60                            # schedule length (flat c_20 after year 20)


def dd_table(path=None):
    """{(component, year): {rating: annual cost (fraction)}} from the BMA table."""
    rows = {}
    with open(path or DATA / 'dd_sr_unsecured.csv') as f:
        lines = [ln for ln in f if not ln.startswith('#')]
    for r in csv.DictReader(lines):
        rows[(r['component'], int(r['year']))] = {k: float(r[k]) / 100.0 for k in RATINGS_DD}
    return rows


def dd_cumulative(rating, years=HORIZON_YEARS, table=None, downgrade=1.0):
    """Cumulative D&D haircut of a cash flow in year k = 1 .. years: 1 - (1 - c_k)^k, with
    c_k = EL_k + downgrade x CoD_k (annualised, the year-20 rate after year 20) -- the BMA's
    example: BBB year 2, c = 0.31%: 0.62% (S8 "Simplified Example")."""
    t = table or dd_table()
    out = []
    for k in range(1, years + 1):
        y = min(k, 20)
        c = t[('EL', y)][rating] + downgrade * t[('CoD', y)][rating]
        out.append(1.0 - (1.0 - c) ** k)
    return tuple(out)


def dd_haircuts(ratings=('AAA', 'AA', 'A', 'BBB'), downgrade=1.0, years=HORIZON_YEARS):
    """The D&D costs as the core's haircut rules: one rule per rating, on receipts and on sale
    proceeds, a schedule by year held (``period_months=12``), initial assets by projection
    year (``clock='run'``).  Government issuers (rating 'GOV') match no rule: zero cost."""
    t = dd_table()
    rules = []
    for r in ratings:
        sch = dd_cumulative(r, years, t, downgrade)
        rules.append(HaircutRule('receipts', 'rating', r, sch, period_months=12))
        rules.append(HaircutRule('sales', 'rating', r, sch, period_months=12))
    return Haircuts(tuple(rules), clock='run')


# the strategy parameters every SBA trial overrides (sales only for shortfalls; no buffer)
# (operating_base 'decision': with no operating cash its base is never needed, and 'current'
# would value the whole book every month under selective valuation)
SBA_PARAMS = (('operating_cash', 0.0), ('min_cash', 0.0), ('operating_base', 'decision'),
              ('buffer_method', 'none'),
              ('ladder_buffer', -1.0), ('between', 'fund'),
              ('eligible', (('rating', ('GOV', 'AA', 'A', 'BBB')),)))

INNER = ('rule', 'exact', 'fast')


def inner_strategy(kind, base=(), llsba_code='1'):
    """The trial's strategy: 'rule' (kind 'llsba' -- the core's rule, sale order by LLSBA
    code), 'exact' / 'fast' (the mandate LP, cold / warm).  ``base``: the business's own
    strategy parameters (e.g. W1's), overridden by ``SBA_PARAMS``."""
    p = dict(base)
    p.update(dict(SBA_PARAMS))
    if kind == 'rule':
        p['llsba_code'] = llsba_code
        p.pop('sale_mode', None)            # the LLSBA code sets it
        return StrategySpec('llsba', tuple(p.items()))
    if kind in ('exact', 'fast'):
        p['reproducibility'] = kind
        return StrategySpec('mandate', tuple(p.items()))
    raise ValueError(f'inner strategy must be one of {INNER}, not {kind!r}')


@dataclass(frozen=True)
class TrialConfig:
    """One configuration of the funding trial: control ('scale' | 'cash' | 'position': the
    explicit book ``position`` = (LegBook, weights) scaled to b -- the compile's trace twins use a
    small one), the inner
    strategy, haircuts, valuation mode, horizon (None: the model's), cohort merging, the
    borrowing tolerance (``cash_tol_rel`` x b: a month end below -that fails; the funding rule
    restores cash to exactly 0, so round-off must not count) and the terminal condition ('runoff': net value >= the liability
    value then owed; 'none': no-borrowing only)."""
    name: str = 'rule'
    control: str = 'scale'
    strategy: StrategySpec = field(default_factory=lambda: inner_strategy('rule'))
    haircuts: object = None
    valuation: str = 'selective'
    horizon: int = 0
    merge_threshold: int = 12
    cash_tol_rel: float = 1e-9
    terminal: str = 'runoff'
    position: object = None

    def __post_init__(self):
        if self.control not in ('scale', 'cash', 'position'):
            raise ValueError("control must be 'scale', 'cash' or 'position'")
        if (self.control == 'position') != (self.position is not None):
            raise ValueError("control 'position' needs position=(book, weights), and only it")
        if self.terminal not in ('runoff', 'none'):
            raise ValueError("terminal must be 'runoff' or 'none'")

    def with_(self, **kw):
        return replace(self, **kw)


def no_decisions(base=()):
    """Decision level 3 (orchestrator / owner, 2026-12-03): no decision in the trial -- the
    book held, cash accumulating, the funding rule selling for shortfalls (kind 'none')."""
    p = dict(base)
    p.update(dict(SBA_PARAMS))
    for k in ('llsba_code', 'reproducibility'):
        p.pop(k, None)
    return StrategySpec('none', tuple(p.items()))


def default_configs(base=(), haircuts=True, levels=False):
    """The three inner strategies (scaled opening), the framework's D&D haircuts; with
    ``levels`` a fourth: no decisions in the trials (``no_decisions``)."""
    hc = dd_haircuts() if haircuts else None
    out = tuple(TrialConfig(name=k, strategy=inner_strategy(k, base), haircuts=hc)
                for k in INNER)
    if levels:
        out += (TrialConfig(name='none', strategy=no_decisions(base), haircuts=hc),)
    return out
