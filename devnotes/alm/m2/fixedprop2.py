"""F4: fixed-proportion rebalancing that sells and buys, tops up what is held, keeps cash at
the floor, and costs a few vector operations per decision (owner's direction, 2026-12-08).

Definition (choices stated in ``experiments/m2/p1/f4/RECORD.md``):
* classes: the rating of cash instruments (packages without a derivative leg); proportions by
  market value per class (``pvc`` x units), fixed at the first decision (or given);
* after a decision the class values are w_k (H + X) and liquidity equals the cash floor,
  where H is the cash instruments' value before and X the net purchase; trades are pro rata
  to current holdings within a class: every held row of class k is scaled by one factor
  f_k = 1 + x_k / H_k (sales are limited to free units);
* a class that buys and holds nothing within ``tol`` months of its wanted tenor (its
  value-weighted remaining life at the first decision) buys one new issue instead: the
  eligible cash candidate of the class whose life is nearest that tenor;
* costs: each row's half-spread (``decision.bond_half_spread``: by rating) on the value traded;
  FX: purchases and sales settle in the instrument's currency and the step sweeps (the
  liquidity measure counts the sweep cost); haircuts on sale proceeds as the run's.
The user's part is ``rebalance`` (arrays in, arrays out).  ``FixedProportions2`` is the strategy
slot: it gathers arrays per cohort (a loop over cohorts, never over rows), calls ``rebalance``,
and returns an ``ArrayPlan``: per-cohort unit changes applied by the step at array level
(``apply_array_plan``: ``portfoliolib.trade_cash`` per cohort, vectorised checks), not a
TradePlan of row lists.
Instrument attributes (class code, half-spread, last payment date) are read once per book and
cached on it: they belong to the path's instrument table, not to a decision.
"""
import time

import numpy as np

from almcore import assetlib, portfoliolib as pf
from model import helpers as mh

_pc = time.perf_counter
RATINGS = ('GOV', 'AAA', 'AA', 'A', 'BBB', 'BB', 'B', 'NR')
G = len(RATINGS) + 1                  # + class 'none' (no rating)
DAYS_PER_MONTH = 365.25 / 12


# ------------------------------------------------------------------ the user's arithmetic

def rebalance(w, cls, v, hs, life, free_v, L, F, cand_cls, cand_life, cand_hs, tau, tol,
              fxc=0.0, iters=4):
    """Class factors and new-issue choices.

    w [G] target shares; per held cash row: cls (class), v (value held), hs (half-spread),
    life (months to last payment), free_v (value of free units); L liquidity, F floor;
    candidates: cand_cls, cand_life, cand_hs (eligible cash candidates only); tau [G] wanted tenor,
    tol months.  Returns (f [G] factor on every held row of the class, x [G] net purchase,
    newc [G] candidate index or -1).  ``fxc``: an allowance for the sweep cost on the net
    trade (liquidity is measured exactly by the step)."""
    H = np.bincount(cls, v, minlength=G)
    hsv = np.bincount(cls, v * hs, minlength=G)
    hsbar = np.divide(hsv, H, out=np.zeros(G), where=H > 0)
    at = np.bincount(cls, (np.abs(life - tau[cls]) <= tol) & (v > 0), minlength=G) > 0
    # new issue per class: nearest candidate life to the wanted tenor
    newc = np.full(G, -1)
    if len(cand_cls):
        d = np.abs(cand_life - tau[cand_cls])
        o = np.lexsort((d, cand_cls))
        first = np.r_[True, cand_cls[o][1:] != cand_cls[o][:-1]]
        newc[cand_cls[o][first]] = o[first]
    X = L - F
    for _ in range(iters):
        x = w * (H.sum() + X) - H
        buy_new = (x > 0) & ~at & (newc >= 0)
        hs_k = np.where(buy_new, cand_hs[np.maximum(newc, 0)] if len(cand_cls) else 0.0, hsbar)
        X = L - F - float(hs_k @ np.abs(x)) - fxc * abs(X)
    x = w * (H.sum() + X) - H
    sell_cap = -np.bincount(cls, free_v, minlength=G)
    x = np.maximum(x, sell_cap)
    buy_new = (x > 0) & ~at & (newc >= 0)
    f = np.where((H > 0) & ~buy_new, 1.0 + np.divide(x, H, out=np.zeros(G), where=H > 0), 1.0)
    return f, x, np.where(buy_new, newc, -1)


# ------------------------------------------------------------------ instrument attributes

def attrs(att):
    """(class code, half-spread, last payment serial, cash instrument) per row; cached."""
    a = getattr(att, '_m2_fp_attrs', None)
    if a is None:
        b = att.book
        code = {r: i for i, r in enumerate(RATINGS)}
        cls = np.array([code.get(c.get('rating'), G - 1) for c in b.contracts[:b.npkg]], np.int64)
        table = dict(_HS[0])
        hs = np.array([float(c.get('half_spread', table.get(c.get('rating'), _BOND_COST[0])))
                       for c in b.contracts[:b.npkg]])        # decision.bond_half_spread's rule
        a = (cls, hs, np.asarray(b.pk_last_pay, np.int64), ~np.asarray(b.pk_has_deriv, bool),
             np.asarray(att.pk_ccy, np.int64))
        object.__setattr__(att, '_m2_fp_attrs', a)
    return a


_BOND_COST = [0.001]
_HS = [()]


# ------------------------------------------------------------------ plan and its application

class ArrayPlan:
    """A decision's trades as arrays: ``dq`` {cohort: signed unit change} on held rows and
    ``buy_rows`` / ``buy_units`` of the pool (new issues).  Carries the TradePlan fields the
    step and its outputs read (empty row lists)."""
    array_level = True

    def __init__(self, t, C, dq, buy_rows, buy_units, cost_rep, REP, diagnostics):
        z, zi = np.zeros(0), np.zeros(0, np.int64)
        self.as_of, self.status, self.method, self.ncur = t, 'rule', 'fixed', C
        self.dq = dq
        self.buy_rows = np.asarray(buy_rows, np.int64)
        self.buy_units = np.asarray(buy_units, float)
        self.sell_cohort = self.sell_row = zi
        self.sell_units = self.sell_dq = z
        self.fx_amount = self.fx_from = self.fx_to = z
        self.cost = np.zeros(C)
        self.cost[REP] = cost_rep
        self.diagnostics = diagnostics


TIMES = {'arith': 0.0, 'gather': 0.0, 'apply': 0.0, 'checks': 0.0, 'new_issue': 0.0, 'n': 0,
         'funding': 0.0, 'funding_checks': 0.0, 'n_funding': 0}


def check_array_plan(plan, q, enc, rows_cash, where):
    """The checks of ``plancheck.check_applied`` on array trades, vectorised per cohort: no
    sale beyond the holding or into encumbered units, purchases only of held long cash rows
    (top-ups), finite units; new issues non-negative."""
    for d, dq in plan.dq.items():
        u = q[d]
        after = u + dq
        e = enc.get(d)
        noise = pf._TOL * np.maximum(1.0, np.abs(u))
        bad = ~np.isfinite(dq)
        bad |= (after < -noise) & (u >= 0)
        bad |= (dq > 0) & ~((u > 0) & rows_cash[d])
        if e is not None:
            bad |= (dq < 0) & (after < e - noise)
        if bad.any():
            i = int(np.flatnonzero(bad)[0])
            raise pf.PlanError(f'{where}: cohort {d}, row {i}: held {u[i]}, change {dq[i]}')
    if not np.all(np.isfinite(plan.buy_units)) or (plan.buy_units < 0).any():
        raise pf.PlanError(f'{where}: new issue units negative or not finite')


def deriv_ccy(att, csa_ccy):
    """The CSA currency of each package's derivative legs (-1: none), as ``mh.plan_trades``;
    cached on the book."""
    dc = getattr(att, '_m2_dc', 0)
    if isinstance(dc, int):
        dc = None
        if getattr(att, 'kind', 'legs') == 'legs' and att.pk_netting is not None:
            ns = np.asarray(att.pk_netting, np.int64)
            dc = np.where(ns >= 0, np.asarray(csa_ccy)[np.maximum(ns, 0)], -1)
        object.__setattr__(att, '_m2_dc', dc)
    return dc


def apply_array_plan(c, mi, M, P, plan, new_units, bk, vals):
    """The step's trade application for an ``ArrayPlan`` (same returns as ``step._apply_plan``):
    trade cash per cohort by ``portfoliolib.trade_cash`` (legs at value, sale haircuts), the new
    issues at value, the plan's cost; units changes as dq."""
    t0 = _pc()
    C = P.C
    tc = np.zeros(C)
    hl = np.zeros(C)
    hc = getattr(plan, 'haircuts', None) or {}
    for d, dq in plan.dq.items():
        h = hc[d] if d in hc else P.haircut_rates(d, bk[d], mi.t, 'sales')
        a, lo = pf.trade_cash(bk[d], dq, vals[d], C, haircut=h if np.any(h) else None,
                              fx=mi.fxv, deriv_ccy=deriv_ccy(bk[d], P.csa_ccy))
        tc = tc + a
        hl = hl + lo
    for d, u in new_units.items():
        a, _ = pf.trade_cash(bk[d], np.asarray(u, float), vals[d], C, entry=True)
        tc = tc + a
    cost = plan.cost
    tc = tc - cost
    z = np.zeros(C)
    dq = dict(plan.dq)
    dq.update(new_units)                       # new cohorts enter with their units
    M.dq, M.trade_cash, M.haircut, M.conv, M.cost = dq, tc, hl, z, cost
    M.cost_rep = float(cost @ mi.fxv)
    M.entry_cost = 0.0
    M.new = new_units
    TIMES['apply'] += _pc() - t0
    return tc, z, cost, 0.0, hl, dq


def new_issue(path, pool, t, rows):
    """The new-issue table of a path (F8): the cohort a decision at month ``t`` buys from its pool
    rows ``rows`` -- attached, with origin t + 1 and the price paid per unit (``pv``), as
    ``step.new_cohort_from_pool`` builds it -- and its price per unit for the purchase (``pvc``).
    Built once per path, decision and rows (instrument and path only), looked up by every
    later run on the path."""
    tab = path.__dict__.setdefault('_m2_new_issues', {})
    key = (t, rows.tobytes())
    e = tab.get(key)
    if e is None:
        b = assetlib.take(pool, rows)
        uv = assetlib.values(path.attach(b, 'price'), path.ctx(t))
        b = b.with_origin(t + 1).with_cost(uv.pv)
        e = tab[key] = (path.attach(b, f'cohort {t + 1}'), uv.pvc)
    return e


def set_costs(params):
    """The half-spread table (``decision.bond_half_spread``'s rule) from strategy parameters."""
    _BOND_COST[0] = float(params.get('bond_cost', 0.001))
    _HS[0] = tuple(params.get('bond_half_spread', ()))
    _HS_SET[0] = True


_HS_SET = [False]


def gather(c, M, date):
    """Per cohort (a loop over cohorts, never over rows): rows that can trade (cash instruments
    held long, not matured), class, value held, half-spread, months to last payment, free value."""
    parts = []
    for d, u in c.qty.items():
        cls, hs, lp, cash, ccy = attrs(c.books[d])
        ok = cash & (u > 0) & (lp > date)
        e = c.enc.get(d)
        pvc = M.vals[d].pvc
        fr = u if e is None else u - e
        parts.append((d, ok, cls, u * pvc, hs, (lp - date) / DAYS_PER_MONTH, fr * pvc))
    return parts


def prorata_funding(c, mi, M, need, P):
    """Funding between decisions, the default of every policy (owner's direction, F8): raise
    ``need`` by selling every tradeable row (packages with cash legs held long, not matured; a
    package's derivative legs go with it and settle through margin; pure derivatives are not
    sold) by one factor s, so the proportions are kept: s sum v (1 - h - hs) = need (1 + fx
    cost), with the sale haircuts h and half-spreads hs; each row's sale is limited to its free
    units.  An ``ArrayPlan`` (applied by ``apply_array_plan``); checked by ``check_array_plan``
    when ``P.checks`` (on in tests, off in timed runs)."""
    t0 = _pc()
    if not _HS_SET[0]:
        set_costs(P.params)
    t = mi.t
    date = mi.date
    parts = []
    hc = {}
    net = 0.0
    for d, u in c.qty.items():
        att = c.books[d]
        cls, hs, lp, cash, ccy = attrs(att)
        pvc = M.vals[d].pvc
        ok = (u > 0) & (lp > date) & (pvc > 0)     # every package with cash legs held long
        v = u * pvc
        h = P.haircut_rates(d, att, t, 'sales')
        hc[d] = h
        if np.ndim(h):
            net += float(v[ok] @ (1.0 - h[ok] - hs[ok]))
        else:
            net += float(v[ok] @ (1.0 - hs[ok])) - float(h) * float(v[ok].sum())
        parts.append((d, ok, v, hs))
    s = need * (1.0 + P.param('fx_cost')) / net if net > 0 else 0.0
    dq = {}
    cost = 0.0
    if s > 0:
        for d, ok, v, hs in parts:
            e = c.enc.get(d)
            if e is None:
                k = np.where(ok, min(s, 1.0), 0.0)
            else:                      # limited to the free units
                u = c.qty[d]
                k = np.where(ok, np.minimum(s, np.clip((u - e) / np.where(u > 0, u, 1.0), 0.0,
                                                       1.0)), 0.0)
            dq[d] = -k * c.qty[d]
            cost += float((k * v) @ hs)
    plan = ArrayPlan(t, P.C, dq, np.zeros(0, np.int64), np.zeros(0), cost, P.REP,
                     dict(s=s, need=need))
    plan.method = plan.status = 'prorata_funding'
    plan.haircuts = hc                 # the month's sale haircuts, reused by the application
    t1 = _pc()
    if getattr(P, 'checks', True):
        check_array_plan(plan, c.qty, c.enc, {d: ok for d, ok, *_ in parts},
                         P.where('pro-rata funding', t))
    t2 = _pc()
    TIMES['funding'] += t2 - t0
    TIMES['funding_checks'] += t2 - t1
    TIMES['n_funding'] += 1
    return plan


class FixedProportions2:
    """Strategy slot (``step.step``'s ``strategy``): see the module docstring."""
    kind = 'fixed_proportions'

    def __init__(self, params, weights=None, tol=12.0, check=False, P=None, keep_records=True):
        self.params = params
        self.keep_records = keep_records
        self.P = P                    # with P: P.funding is this strategy's pro-rata sale
        self.w = None if weights is None else np.asarray(weights, float)
        self.tau = None
        self.tol = tol
        self.check = check
        self.records = {}
        set_costs(params)
        if P is not None:
            P.funding = self.funding

    def funding(self, c, mi, M, need, **kw):
        """Between decisions: ``prorata_funding`` (the default funding of every policy, F8)."""
        return prorata_funding(c, mi, M, need, self.P)

    def plan(self, c, mi, M, P):
        t0 = _pc()
        t = mi.t
        date = mi.date
        parts = gather(c, M, date)
        if not parts:                                  # nothing held: an empty book
            parts = [(-1, np.zeros(0, bool), np.zeros(0, np.int64), np.zeros(0), np.zeros(0),
                      np.zeros(0), np.zeros(0))]
        okc = np.concatenate([p[1] for p in parts])
        cls = np.concatenate([p[2] for p in parts])[okc]
        v = np.concatenate([p[3] for p in parts])[okc]
        hs = np.concatenate([p[4] for p in parts])[okc]
        life = np.concatenate([p[5] for p in parts])[okc]
        free_v = np.concatenate([p[6] for p in parts])[okc]
        pool, _ = mi.path.pool(t)
        pcls, phs, plp, pcash, _ = attrs(pool)
        elig = getattr(pool, '_m2_fp_elig', None)
        if elig is None:
            elig = mh.eligible(pool, self.params.get('eligible', ())) & pcash
            object.__setattr__(pool, '_m2_fp_elig', elig)
        cidx = np.flatnonzero(elig & (plp > date))
        t1 = _pc()
        TIMES['gather'] += t1 - t0
        # the user's arithmetic
        if self.w is None:
            H0 = np.bincount(cls, v, minlength=G)
            self.w = H0 / H0.sum()
            lv = np.bincount(cls, v * life, minlength=G)
            self.tau = np.divide(lv, H0, out=np.zeros(G), where=H0 > 0)
        elif self.tau is None:
            lv = np.bincount(cls, v * life, minlength=G)
            H0 = np.bincount(cls, v, minlength=G)
            self.tau = np.divide(lv, H0, out=np.zeros(G), where=H0 > 0)
        f, x, newc = rebalance(self.w, cls, v, hs, life, free_v, M.liquidity_pre, M.cash_floor,
                               pcls[cidx], (plp[cidx] - date) / DAYS_PER_MONTH, phs[cidx], self.tau,
                               self.tol, fxc=self.params.get('fx_cost', 0.0))
        # per cohort unit changes and costs (a loop over cohorts)
        dq = {}
        cost = 0.0
        for d, ok, ccl, vv, hh, _, _ in parts:
            if d < 0:
                continue
            k = np.where(ok, f[ccl] - 1.0, 0.0)
            if k.any():
                dq[d] = c.qty[d] * k
                cost += float(np.abs(vv * k) @ hh)
        t2 = _pc()
        TIMES['arith'] += t2 - t1
        # new issues: looked up in the path's new-issue table (priced and attached once per
        # path and decision; F8), units = purchase / price
        sel = np.flatnonzero(newc >= 0)
        rows = cidx[newc[sel]]
        units = np.zeros(0)
        ni = None
        if len(rows):
            o = np.argsort(rows)
            rows, sel = rows[o], sel[o]
            ni = new_issue(mi.path, pool, t, rows)
            units = x[sel] / ni[1]
            cost += float(np.abs(x[sel]) @ phs[rows])
        t3 = _pc()
        TIMES['new_issue'] += t3 - t2
        plan = ArrayPlan(t, P.C, dq, rows, units, cost, P.REP,
                         dict(x=x, f=f, w=self.w, new_classes=sel, H=None))
        if getattr(P, 'checks', True):
            rows_cash = {d: ok for d, ok, *_ in parts if d >= 0}
            check_array_plan(plan, c.qty, c.enc, rows_cash, P.where('fixed proportions', t))
        TIMES['checks'] += _pc() - t3
        TIMES['n'] += 1
        new = {t + 1: (ni[0], np.asarray(units, float))} if ni is not None else {}
        mi.path.drop_pool(t)
        if self.keep_records:
            self.records[t] = dict(x=x.tolist(), f=f.tolist(), new_rows=rows.tolist(),
                                   L=M.liquidity_pre, F=M.cash_floor, n_rows=int(len(v)))
        return plan, new
