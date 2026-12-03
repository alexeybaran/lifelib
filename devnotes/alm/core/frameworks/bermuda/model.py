"""The Bermuda SBA framework model (FW-1): the core model plus

* the nine prescribed paths, registered as path ids ``first_id .. first_id + 8`` (call 1:
  ``frameworks.bermuda_sba.register`` on the core's ``views.shifted_views``);
* a funding trial Space ``Path[s].Trial[b, k]``, derived from the core's ``Run`` (call 2:
  ``build.derive_run``) -- trial configuration k (``Path.sba_configs[k]``: control, inner
  strategy, haircuts) opening at value b at node 0;
* Cells of ``Path`` (the framework's, added to its build): ``sba_v0()`` the opening book's
  value, ``sba_b0()`` the liability value at the opening (the bracket's start; call 3),
  ``sba_trial(b, k)`` one trial run to its end, summarised and **released** (``del
  Trial[b, k]``: memory bounded in the number of trials), ``sba_solve(k)`` the funding solve
  of the path (call 4: ``solverlib.least_feasible`` via ``solve.funding_solve``);
* ``Path.collect()`` over the nine path ids returning each path's solve (call 5); the BEL is
  the largest requirement (``bel``).

Nothing here is imported by ``almcore`` or ``model``.
"""
from __future__ import annotations

import hashlib
import math
import time

import numpy as np

from almcore.portfoliolib import RunSpec, Scaled, MergePolicy, Position

from .. import bermuda_sba
from . import solve as fws
from .assumptions import CANDIDATE_MODES_AVAILABLE, TrialConfig, default_configs

FIRST_ID = 2000
N_PATHS = len(bermuda_sba.SBA_SCENARIOS)
PATH_NAMES = tuple(n for n, _, _ in bermuda_sba.SBA_SCENARIOS)


# ------------------------------------------------------------------ plain functions (Cells call)

def trial_spec(cfg, b, v0_value, T):
    """The RunSpec of trial (b, cfg): opening at node 0 with net value b -- the opening book
    scaled to b ('scale'), or the opening book as it is plus cash b - V0 ('cash')."""
    H = int(cfg.horizon or T)
    if not b > 0:
        raise ValueError(f'a funding trial needs b > 0, not {b!r}')
    if cfg.control == 'scale':
        op = Scaled(amount=float(b))
    elif cfg.control == 'cash':
        op = Scaled(amount=float(b), cash=float(b) - float(v0_value))
    else:                                   # an explicit book, its units scaled to value b
        book, w = cfg.position[:2]
        # an optional third element: opening cash by currency as multiples of b (the
        # compile's funding twin opens short of cash so that the funding rule sells)
        cash = tuple((c, float(a) * float(b)) for c, a in
                     (cfg.position[2] if len(cfg.position) > 2 else ()))
        op = Position(books=((0, book),),
                      units=(np.asarray(w, float) * (float(b) / float(v0_value)),), cash=cash)
    return RunSpec(horizon=H, opening=op, strategy=cfg.strategy, valuation=cfg.valuation,
                   report_months=(H - 1,), merge=MergePolicy(threshold=cfg.merge_threshold),
                   haircuts=cfg.haircuts, label=f'SBA funding trial {cfg.name}')


def summarise(R, b, cfg, fxv, acc, liab_end, t_start):
    """Run trial R to its end and summarise it (``solve.TrialSummary`` as a tuple).

    A month fails when its shortfall (borrowing at the month end, after the strategy and the
    funding rule have sold what they may) exceeds ``cfg.cash_tol_rel`` x b; the terminal condition
    'runoff' requires the net value after the last month to cover the liability value then
    owed (``liab_end``)."""
    v0, last = R.v0(), R.last()
    tol = cfg.cash_tol_rel * float(b)
    first_fail = -1
    peak = 0.0
    minliq = math.inf
    cash = []
    defl = 1.0
    sale_months = 0
    for t in range(v0, last + 1):
        c = R.cash(t)
        f = fxv(t)
        rep = float(c @ f)
        cash.append(rep)
        sf = R.shortfall(t)
        if sf > peak:
            peak = sf
        if rep < minliq:
            minliq = rep
        if first_fail < 0 and sf > tol:
            first_fail = t
        if len(R.plan(t).sell_units):
            sale_months += 1
        defl = defl / float(acc(t)[0])
    end_value = float(R.value(last))
    end_liab = float(liab_end) if cfg.terminal == 'runoff' else 0.0
    feasible = first_fail < 0 and (cfg.terminal == 'none' or end_value >= end_liab - tol)
    if first_fail < 0 and not feasible:
        first_fail = last + 1
    digest = hashlib.sha1(np.asarray(cash, dtype=float).tobytes()).hexdigest()[:16]
    s = fws.TrialSummary(b=float(b), feasible=bool(feasible), first_fail=int(first_fail),
                         peak_shortfall=float(peak), min_liquidity=float(minliq),
                         end_value=end_value, end_liability=end_liab,
                         residual=(end_value - end_liab) * defl, sale_months=float(sale_months),
                         digest=digest, seconds=time.perf_counter() - t_start)
    return s.as_tuple()


# ------------------------------------------------------------------ Cells added to Path

def sba_v0():
    """Net value of the opening book as it is (weights unscaled) at the opening node."""
    return float(np.asarray(Universe.opening_weights, float) @ opening_val(-1).pv)


def sba_v0k(k):
    """The opening value of configuration k's book at unit scale: the opening book's
    (``sba_v0``), or for control 'position' the explicit book's at its weights."""
    cfg = sba_configs[k]
    if cfg.control != 'position':
        return sba_v0()
    book, w = cfg.position[:2]
    att = assetlib.attach(book, Scenarios.set_info(), Universe.csas, label='sba position')
    return float(np.asarray(w, float) @ assetlib.values(att, ctx(-1)).pv)


def sba_b0():
    """Where the bracket starts: the liability value at the opening on this path."""
    return float(liab_value(-1))


def sba_liab_end(k):
    """The liability value owed after the trial's last month (0 once run off): at the
    valuation close ``last`` (a close of the build: an error otherwise)."""
    cfg = sba_configs[k]
    last = int(cfg.horizon or horizon) - 1
    if cfg.terminal == 'none':
        return 0.0
    if last not in closes:
        raise ValueError(f'terminal condition: the liability value is needed at close {last}; '
                         f'build the model with it among the valuation closes')
    return float(liab_value(last))


def sba_trial(b, k):
    """Trial (b, k) run to its end, summarised (``TrialSummary`` as a tuple) and released:
    inside a collect item the Trial item and its tree are deleted at once (a Direct item,
    inspected, keeps it)."""
    t0 = sba_clock()
    R = Trial[b, k]
    out = fwm.summarise(R, b, sba_configs[k], fxv, acc, sba_liab_end(k), t0)
    try:
        del Trial[b, k]
    except TypeError:           # a Direct item (inspection): kept
        pass
    return out


def sba_solve(k):
    """The funding solve of this path under trial configuration k: a dict
    (``solve.FundingResult.as_dict``) with the least feasible opening value ``x``.  The
    tolerance ``sba_xtol``: currency units, or (< 0) relative to the liability value at the
    opening (the result's ``xtol`` is in currency units)."""
    # (review m3) the answer cannot be finer than the borrowing tolerance: within it the
    # predicate's switch is not where the residual's root is, and the residual says nothing
    # -- xtol is at least the borrowing tolerance at b0, and the probes start there
    btol = sba_configs[k].cash_tol_rel * sba_b0()
    opts = dict(probe_min=btol)
    opts.update(dict(sba_solve_opts))
    xt = sba_xtol if sba_xtol > 0 else -sba_xtol * sba_b0()
    res = fws.funding_solve(lambda bb: fws.TrialSummary.from_tuple(sba_trial(bb, k)), sba_b0(),
                            xtol=max(xt, btol), **opts)
    return res.as_dict()


def _sba_outputs():
    """Declared outputs of the framework's Path.collect: per path, the solve of each
    configuration in ``sba_keys`` and the liability value at the opening; summed: trials."""
    res = {k_: sba_solve(k_) for k_ in sba_keys}
    return {'individual': {'sba': res, 'liab0': sba_b0(), 'v0': sba_v0()},
            'sum': {'trials': sum(r['trials'] for r in res.values())}}


def _trial_key(b, k):
    return None


def _trial_run_spec():
    return fwm.trial_spec(P.sba_configs[k], b, P.sba_v0k(k), horizon)


# ------------------------------------------------------------------ build

def views(T, first_id=FIRST_ID, base_id=0, v=0, views_=None):
    """The views dict with the nine SBA paths from (path ``base_id``, node ``v``)."""
    out = dict(views_ or {})
    bermuda_sba.register(out, first_id, base_id, v, T)
    return out


def extend(m, configs, xtol, solve_opts=(), keys=None):
    """Add the framework's Trial Space and Path Cells to a core model ``m`` (built with the
    SBA views and the 'llsba' strategy kind)."""
    import sys
    from model import build as core_build
    configs = tuple(configs)
    for c in configs:
        if not isinstance(c, TrialConfig):
            raise TypeError('configs are TrialConfig')
        if c.candidates not in CANDIDATE_MODES_AVAILABLE:     # (F3)
            raise NotImplementedError(
                f"configuration {c.name!r}: candidates {c.candidates!r} waits for the core's "
                f"shared candidate pool, Path.pool_struck(dm, key) (CORE-1: one pool per "
                f"path, decision month and bid-offer key, read by every run on the path); "
                f"in this core the ad hoc pool is already a function of (path, month, "
                f"bid-offer) only -- the results would be the same; use 'adhoc'")
    core_build.derive_run(m, 'Trial', _trial_key, _trial_run_spec,
                          refs=dict(fwm=sys.modules[__name__]), trial_id='lambda: b')
    P = m.Path
    P.fwm = sys.modules[__name__]
    P.fws = fws
    P.sba_configs = configs
    P.sba_xtol = float(xtol)
    P.sba_solve_opts = tuple(dict(solve_opts).items())
    P.sba_keys = tuple(range(len(configs)) if keys is None else keys)
    P.sba_clock = time.perf_counter
    P.np = np
    for f in (sba_v0, sba_v0k, sba_b0, sba_liab_end, sba_trial, sba_solve):
        P.new_cells(f.__name__, f)
    P.set_collect(over={'s': 'path_ids'}, outputs=_sba_outputs)
    P.path_ids = tuple(range(FIRST_ID, FIRST_ID + N_PATHS))
    return m


def build_model(T, *, configs=None, xtol=1.0, solve_opts=(), first_id=FIRST_ID, **core_kw):
    """The framework model: the core's ``build_model`` with the nine paths and the 'llsba'
    kind, then ``extend``.  ``core_kw``: the core's build inputs (opening book, templates,
    liabilities, ...)."""
    from model import build as core_build
    core_kw = dict(core_kw)
    vw = views(T, first_id, views_=core_kw.pop('views_', None))
    st = dict(core_kw.pop('strategies', None) or {})
    st.update(bermuda_sba.STRATEGIES)
    core_kw.setdefault('specs', {0: RunSpec(horizon=T, label='outer (unused by FW-1)')})
    # the terminal condition reads the liability value at the last month's close
    cl = core_kw.get('closes')
    cl = set(cl) if cl is not None else {12 * d - 1 for d in range(0, (T - 1) // 12 + 1)}
    core_kw['closes'] = tuple(sorted(cl | {T - 1}))
    m = core_build.build_model(horizon=T, views_=vw, strategies=st, **core_kw)
    configs = configs if configs is not None else default_configs()
    if any(c.haircuts is not None for c in configs):     # D&D: every package covered (m5)
        from .assumptions import check_dd_coverage
        try:
            check_dd_coverage(m.Universe.opening_book, 'opening book')
            for t_, tpl in sorted(dict(m.Universe.templates).items()):
                check_dd_coverage(tpl, f'candidate template {t_}')
        except BaseException:
            m.close()
            raise
    extend(m, configs, xtol, solve_opts)
    return m


def export(folder, T, package='fw1_model', **kw):
    """Export the framework model (the core's export recipe: product tables beside it, the
    static Spaces locked)."""
    import shutil
    from pathlib import Path as _P
    from model import build as core_build, export as core_export
    folder = _P(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    for table in core_build.PRODUCT.glob('*.csv'):
        shutil.copyfile(table, folder / table.name)
    m = build_model(T, **kw)
    t0 = time.perf_counter()
    try:
        if (folder / package).exists():
            shutil.rmtree(folder / package)
        m.export(folder / package, locked_spaces=[n for n in core_export.LOCKED if n in m.spaces])
    finally:
        m.close()
    return time.perf_counter() - t0
