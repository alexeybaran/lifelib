"""The mandate is plain data.  Every field maps to a named row group (or an objective term) in
``problem.build``; a user overrides a field with ``dataclasses.replace`` or, in a model, with a
Cell that returns the field (see portfolio/strategy.py)."""
from dataclasses import dataclass, field, replace

INF = float('inf')


@dataclass(frozen=True)
class Limit:
    """Group limit on the value of cash instruments (and packages) as a share of invested
    assets, per key of a unit attribute.  Row group name ``limit.<name>``."""
    name: str                     # e.g. 'issuer'
    attr: str                     # unit attribute: 'issuer' | 'rating' | 'sector' | 'ccy'
    max_share: float = INF        # default for every key
    min_share: float = 0.0
    per_key: tuple = ()           # ((key, min_share, max_share), ...) overrides
    exempt: tuple = ()            # keys without a limit (e.g. government issuers)


DEFAULT_LIMITS = (
    Limit('issuer', 'issuer', max_share=0.03, exempt=(0, 1)),            # govts exempt
    Limit('rating', 'rating', per_key=((3, 0.0, 0.25), (2, 0.0, 0.45))),  # BBB <= 25%, A <= 45%
    Limit('sector', 'sector', max_share=0.25, exempt=(0,)),
    Limit('ccy', 'ccy', per_key=((0, 0.40, 1.0),)),                       # USD >= 40%
)


@dataclass(frozen=True)
class Mandate:
    name: str = 'default'
    # --- interest-rate risk: post-trade asset key-rate DV01 - liability DV01, per currency x key
    kr_match: bool = True
    kr_tol_rel: float = 0.05          # hard band |gap| <= tol_rel |L| + tol_abs (scaled units)
    kr_tol_abs: float = 50.0          # scaled units: 1e4 x reporting per bp (~ value x duration)
    kr_penalty: float = 1e-4          # objective per scaled unit of gap inside the band
    # --- liquidity
    ladder_buffer: float = 0.10       # cum. receipts + cash >= (1 + buffer) x cum. outflows
    ladder_buckets: int = 10          # constrain the first n buckets
    ladder_by_ccy: bool = True
    min_cash_share: float = 0.005     # reporting cash net of the VM buffer, share of assets
    vm_stress_bp: float = 150.0       # parallel shock for the variation-margin buffer
    vm_buffer: str = 'net'            # 'net' across netting sets (owner, 2026-12-02) | 'gross'
    # --- limits
    limits: tuple = DEFAULT_LIMITS
    fx_exposure_max: float = 0.02     # |net FX exposure| per foreign currency, share of assets
    deriv_notional_max: float = 1.0   # gross derivative notional, share of assets
    turnover_max: float = 0.25        # cash-instrument value traded, share of assets
    # --- trading
    allow_sales: bool = True
    sell_granularity: str = 'unit'    # 'unit' | 'bucket': pro-rata sale of (ccy, rating,
                                      # 2-year maturity band) groups; derivatives per unit
    allow_derivatives: bool = True
    fx_conversion: bool = True
    fx_cost: float = 0.0003
    # --- objective: costs + kr penalty - carry_weight x spread carry (+ tie-break)
    cost_weight: float = 1.0
    carry_weight: float = 1.0
    tiebreak: str = 'perturb'         # 'perturb' | 'lex' | 'none'
    tiebreak_eps: float = 1e-6        # per unit bought; bound on the objective it can cost
    # --- subset selection (MILP or round-and-repair)
    max_new_names: int = 0            # 0 = no cardinality limit
    lots: bool = False
    min_ticket: bool = False
    # --- infeasibility: penalty per unit of violation, by row-group prefix
    relax_penalty: tuple = (('cash', 1e6), ('kr', 1.0), ('ladder', 10.0), ('limit', 100.0),
                            ('fxexp', 100.0), ('mincash', 1000.0), ('vm', 1000.0),
                            ('turnover', 10.0), ('notional', 100.0))


def default_mandate(**kw):
    return replace(Mandate(), **kw)
