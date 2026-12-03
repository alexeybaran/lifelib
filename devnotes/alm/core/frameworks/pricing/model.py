"""The pricing model (PREM-1): the FW-1 framework model (for the BEL-based price) plus

* ``Path[s].Pricing[p, k]``, derived from the core's ``Run``: opening at node 0 with net value
  p + K0 in the opening book's mix, configuration k's strategy, to the configuration's horizon;
* Path Cells ``prem_k0(k)`` (K0 = capital ratio x the liability value at the opening),
  ``prem_case(p, k)`` (one projection summarised: S_T, peak borrowing; the item released),
  ``prem_resid(p, k)`` (the target's residual, ``targets.residual``), ``prem_solve(k)``
  (``solverlib.root`` on [lo, hi] x LV(0), or ``solverlib.root_affine`` from two premiums with
  the third-evaluation check);
* one collect declaration for both layers: per path, the SBA solves of ``sba_keys`` and the
  pricing solves of ``prem_keys``.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field, replace

from almcore.portfoliolib import RunSpec, Scaled, MergePolicy, StrategySpec

from ..bermuda import model as FM
from . import targets as TG

BASE_PATH = 0            # the core's deterministic base path


@dataclass(frozen=True)
class PricingConfig:
    """One calibration: the strategy of the projection, the capital ratio, the target
    ('npv' | 'margin' | 'irr') with its rates, the solver ('root' | 'affine'), the bracket
    (relative to LV(0)) and the tolerance (currency units)."""
    name: str = 'hold/npv'
    strategy: StrategySpec = field(default_factory=lambda: StrategySpec('none'))
    capital: float = 0.05
    target: str = 'npv'
    hurdle: float = 0.10
    rate: float = 0.08
    margin: float = 0.05
    solver: str = 'root'
    lo: float = 0.5
    hi: float = 1.5
    x0: float = 1.0
    x1: float = 1.1
    xtol: float = 1e-6
    valuation: str = 'selective'
    horizon: int = 0

    def __post_init__(self):
        if self.target not in TG.TARGETS:
            raise ValueError(f'target must be one of {TG.TARGETS}')
        if self.solver not in ('root', 'affine'):
            raise ValueError("solver must be 'root' or 'affine'")

    def with_(self, **kw):
        return replace(self, **kw)


def run_spec(cfg, p, K0, T):
    H = int(cfg.horizon or T)
    amt = float(p) + float(K0)
    if not amt > 0:
        raise ValueError(f'premium + capital must be > 0, not {amt!r}')
    return RunSpec(horizon=H, opening=Scaled(amount=amt), strategy=cfg.strategy,
                   valuation=cfg.valuation, report_months=(H - 1,), merge=MergePolicy(threshold=12),
                   label=f'pricing {cfg.name}')


# ------------------------------------------------------------------ Cells added to Path

def prem_k0(k):
    return float(prem_configs[k].capital) * float(liab_value(-1))


def prem_case(p, k):
    """(S_T, peak borrowing, end value) of the projection with premium p; released."""
    cfg = prem_configs[k]
    R = Pricing[p, k]
    last = R.last()
    peak = max(R.shortfall(t) for t in range(R.v0(), last + 1))
    end = float(R.value(last))
    if last not in closes:          # review m1: never drop the liabilities still owed
        raise ValueError(f'pricing: the liability value is needed at close {last} (the '
                         f'horizon of configuration {k}); build with it among the closes')
    lend = float(liab_value(last))
    try:
        del Pricing[p, k]
    except TypeError:            # a Direct item (inspection): kept
        pass
    return (end - lend, float(peak), end)


def prem_resid(p, k):
    cfg = prem_configs[k]
    S_T = prem_case(p, k)[0]
    H = int(cfg.horizon or horizon)
    return prmt.residual(cfg.target, p, prem_k0(k), S_T, H, hurdle=cfg.hurdle, rate=cfg.rate,
                         margin=cfg.margin)


def prem_solve(k):
    """{'x', 'fx', 'status', 'evaluations', 'lo', 'hi', 'solver'} of configuration k."""
    cfg = prem_configs[k]
    L0 = float(liab_value(-1))
    if cfg.solver == 'affine':
        r = slv.root_affine(lambda pp: prem_resid(pp, k), cfg.x0 * L0, cfg.x1 * L0, check=True)
    else:
        r = slv.root(lambda pp: prem_resid(pp, k), cfg.lo * L0, cfg.hi * L0, xtol=cfg.xtol)
    x, fx, status, n, lo, hi = r.as_tuple()
    return {'x': x, 'fx': fx, 'status': status, 'evaluations': n, 'lo': lo, 'hi': hi,
            'solver': cfg.solver, 'k0': prem_k0(k), 'lv0': L0}


def _outputs():
    sba = {k_: sba_solve(k_) for k_ in sba_keys}
    prem = {k_: prem_solve(k_) for k_ in prem_keys}
    return {'individual': {'sba': sba, 'prem': prem, 'liab0': sba_b0(), 'v0': sba_v0()},
            'sum': {'trials': sum(r['trials'] for r in sba.values()),
                    'evaluations': sum(r['evaluations'] for r in prem.values())}}


def _pricing_key(p, k):
    return None


def _pricing_run_spec():
    return prm.run_spec(P.prem_configs[k], p, P.prem_k0(k), horizon)


# ------------------------------------------------------------------ build

def extend(m, configs):
    from model import build as core_build
    from almcore import solverlib
    configs = tuple(configs)
    for c in configs:
        if not isinstance(c, PricingConfig):
            raise TypeError('configs are PricingConfig')
    me = sys.modules[__name__]
    core_build.derive_run(m, 'Pricing', _pricing_key, _pricing_run_spec, refs=dict(prm=me),
                          trial_id='lambda: p')
    P = m.Path
    P.prm = me
    P.prmt = TG
    P.slv = solverlib
    P.prem_configs = configs
    P.prem_keys = ()
    for f in (prem_k0, prem_case, prem_resid, prem_solve):
        P.new_cells(f.__name__, f)
    P.set_collect(over={'s': 'path_ids'}, outputs=_outputs)
    return m


def build_model(T, *, pricing=(), sba=None, xtol=1.0, **core_kw):
    """FW-1's model (``sba``: its TrialConfigs) + the pricing layer (``pricing``)."""
    cl = core_kw.get('closes')
    cl = set(cl) if cl is not None else {12 * d - 1 for d in range(0, (T - 1) // 12 + 1)}
    core_kw['closes'] = tuple(sorted(cl | {int(c.horizon) - 1 for c in pricing if c.horizon}))
    m = FM.build_model(T, configs=sba, xtol=xtol, **core_kw)
    return extend(m, pricing)


def solve(m, keys, path=BASE_PATH):
    """Calibrate configurations ``keys`` on ``path`` through collect (trials released)."""
    m.Path.path_ids = (path,)
    m.Path.sba_keys = ()
    m.Path.prem_keys = tuple(keys)
    res = m.Path.collect()
    x = res.individual[path]
    prem = x.prem if hasattr(x, 'prem') else x['prem']
    return {int(k): dict(v) for k, v in prem.items()}
