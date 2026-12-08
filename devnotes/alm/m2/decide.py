"""Decisions on the step harness: decision inputs built from the carry and the month, the
strategy called through its one interface, and the funding after a decision (Milestone I
``cells_decision.py`` and ``Run.plan`` / ``after_decision`` / ``held_after_decision`` /
``buffer_on``, restated as plain functions of (carry, month inputs, month identities, policies)).

``Deciding(strategy)`` is the strategy slot of ``step.step`` that decides for itself.  Everything
a decision needs is computed only at decision months, on request (risk on the plan's columns,
stressed derivative values, expected-receipt ladders, the struck pool).
"""
from __future__ import annotations

import numpy as np

import env

env.setup()

from almcore import assetlib, portfoliolib as pf  # noqa: E402
from almcore.portfoliolib import decision as dec  # noqa: E402
from model import helpers as mh  # noqa: E402

import pathdata  # noqa: E402
import step as stp  # noqa: E402

POOL = 10 ** 9


class DecisionMonth:
    """Lazy per-decision quantities (one object per decision month; dropped after it)."""

    def __init__(self, c, mi, M, P):
        self.c, self.mi, self.M, self.P = c, mi, M, P
        self.path = mi.path
        self.t = mi.t
        self._rval = {}
        self._erec = {}
        self._pool = None
        self._pool_risk = None
        self._cands = None
        self._held = None
        self._dvd_cache = {}

    # -- settings -------------------------------------------------------------------------
    def param(self, k):
        return self.P.params[k]

    def settings(self):
        p = self.param
        return dict(kr_cols=np.asarray(pathdata.KR_COLS), J=pathdata.J,
                    edges=np.asarray(p('ladder_edges')), bond_cost=p('bond_cost'),
                    swap_cost_bp_yr=p('swap_cost_bp_yr'), fx_cost=p('fx_cost'),
                    xccy_cost_bp_yr=p('xccy_cost_bp_yr'), codes=self.path.codes,
                    bond_half_spread=tuple(p('bond_half_spread')))

    def margin_kind(self):
        m = self.param('buffer_method')
        if m in ('stress', 'linear'):
            return m
        if m == 'cashflow':
            return self.param('buffer_margin')
        return 'none'

    def stresses(self):
        if self.margin_kind() != 'stress':
            return ()
        return tuple(self.path.shock_index(n) for n in self.param('stresses'))

    def stress_names(self):
        if self.margin_kind() == 'linear':
            return ('linear.up', 'linear.down')
        return tuple(self.path.shock_names[j] for j in self.stresses())

    def bracket(self):
        return self.param('buffer_method') == 'cashflow'

    # -- market under stress ----------------------------------------------------------------
    def stress_fx_ratio(self, j):
        c0, cs = self.mi.ctx, self.path.ctx_shock(self.t, j)
        return np.array([cs.fx_today(k) / c0.fx_today(k) for k in range(self.P.C)])

    def dval_shocked(self, book, j):
        return mh.dval(book, self.path.info, self.path.csas, self.path.ctx_shock(self.t, j))

    # -- held cohorts -----------------------------------------------------------------------
    def book(self, d, books=None):
        if d == POOL:
            return self.pool()[0]
        return (books or self.c.books)[d]

    def dval(self, d, vals=None):
        """Derivative value per unit at close t (valuation 'all': from the month's values)."""
        if d == POOL:
            return mh.dval(self.pool()[0], self.path.info, self.path.csas, self.mi.ctx)
        return (vals or self.M.vals)[d].pvd

    def rval(self, d):
        r = self._rval.get(d)
        if r is None:
            b = self.book(d)
            r = self._rval[d] = assetlib.value_risk(b, self.mi.ctx, self.path.risk_plan(),
                                                    shocked=lambda j: self.path.ctx_shock(self.t, j))
        return r

    def linear_dvd(self, d):
        pkd = self.pool_risk().pkd if d == POOL else self.rval(d).pkd
        cols = [self.path.shock_index(f'par.{c}') for c in self.path.info.currencies]
        s = self.param('buffer_mult') * self.param('stress_bp') * np.asarray(pkd)[:, cols].sum(axis=1)
        return np.column_stack([s, -s])

    def unit_dvd(self, d):
        js = self.stresses()
        b = self.book(d)
        if not js or getattr(b, 'kind', 'legs') == 'flows':
            return np.zeros((b.npkg, len(js)))
        base = self.dval(d)
        ns = np.asarray(b.pk_netting, np.int64)
        cc = self.P.csa_ccy
        cols = []
        for j in js:
            r = self.stress_fx_ratio(j)
            f = np.where(ns >= 0, r[cc[np.maximum(ns, 0)]], 1.0)
            cols.append(self.dval_shocked(b, j) - base * f)
        return np.column_stack(cols)

    def receipts_months(self):
        H = self.param('buffer_months')
        if self.param('between') == 'reinvest' and self.param('reinvest_target') in (
                'next_decision', 'at_next_decision'):
            return H + self.P.spec.decision_every
        return H

    def deriv_book(self, b):
        if b.kind != 'legs' or not np.any(b.book.pk_has_deriv):
            return 0
        dv = b.deriv_view()
        if dv is None or dv.nleg == 0:
            return 0
        return self.path.attach(dv, 'derivatives')

    def expected_receipts(self, d, books=None):
        key = (d, id(books))
        r = self._erec.get(key)
        if r is None:
            b = self.book(d, books)
            edges = np.arange(1, self.receipts_months() + 1)
            lad = dec.expected_ladder(b, self.mi.ctx, edges, self.P.C)
            dv = self.deriv_book(b)
            if not isinstance(dv, int):
                lad = lad - dec.expected_ladder(dv, self.mi.ctx, edges, self.P.C)
            r = self._erec[key] = lad
        return r

    def window_receipts(self, d):
        return self.expected_receipts(d)[:, :, self.param('buffer_months') - 1] @ self.mi.fxv

    def held(self):
        if self._held is not None:
            return self._held
        st = dec.Settings(**self.settings())
        q = self.c.qty
        en = self.c.enc
        lin = self.margin_kind() == 'linear'
        tabs = []
        for d in sorted(q):
            b = self.book(d)
            dvd = self.linear_dvd(d) if lin else self.unit_dvd(d)
            free = np.maximum(q[d], 0.0) - (en[d] if d in en else 0.0)
            hc = self.P.haircut_rates(d, b, self.t, 'sales')
            tabs.append(dec.unit_table(b, self.rval(d), self.mi.ctx, st,
                                       issuers=dec.IssuerCodes(self.path.codes), t=self.t, q=q[d],
                                       free=np.where(q[d] < 0, np.abs(q[d]), free), cohort=d,
                                       dvd=dvd, haircut=hc,
                                       wcf=self.window_receipts(d) if self.bracket() else None))
        out = dec.stack(tabs, canonical=True)
        self._held = out if out is not None else dec.empty_held(self.cands())
        return self._held

    # -- candidates -------------------------------------------------------------------------
    def pool(self):
        if self._pool is None:
            self._pool = self.path.pool(self.t)
        return self._pool

    def _shared(self, k):
        sh = getattr(self.path, 'shared_decision', None)   # X17 (v): per path, between runs
        return None if sh is None else sh.setdefault(self.t, {}), k

    def pool_risk(self):
        if self._pool_risk is None:
            sh, k = self._shared('pool_risk')
            if sh is not None and k in sh:
                self._pool_risk = sh[k]
                return self._pool_risk
            self._pool_risk = assetlib.value_risk(self.pool()[0], self.mi.ctx, self.path.risk_plan(),
                                                  shocked=lambda j: self.path.ctx_shock(self.t, j))
            if sh is not None:
                sh[k] = self._pool_risk
        return self._pool_risk

    def pool_window(self):
        H = self.param('buffer_months')
        pb = self.pool()[0]
        edges = np.arange(1, H + 1)
        lad = dec.expected_ladder(pb, self.mi.ctx, edges, self.P.C)
        if np.any(pb.book.pk_has_deriv):
            dv = pb.deriv_view()
            if dv is not None and dv.nleg:
                att = self.path.attach(dv, 'pool derivatives')
                lad = lad - dec.expected_ladder(att, self.mi.ctx, edges, self.P.C)
        return lad[:, :, -1] @ self.mi.fxv

    def cands(self):
        if self._cands is None:
            sh, k = self._shared('cands')
            if sh is not None and k in sh:
                self._cands = sh[k]
                return self._cands
            st = dec.Settings(**self.settings())
            pb, dc = self.pool()
            dvd = self.linear_dvd(POOL) if self.margin_kind() == 'linear' else self.unit_dvd(POOL)
            self._cands = dec.unit_table(pb, self.pool_risk(), self.mi.ctx, st,
                                         issuers=dec.IssuerCodes(self.path.codes), t=self.t,
                                         dvd=dvd, eligible=mh.eligible(pb, self.param('eligible')),
                                         wcf=self.pool_window() if self.bracket() else None,
                                         cost_deriv=np.where(dc > 0.0, dc, np.nan))
            if sh is not None:
                sh[k] = self._cands
        return self._cands

    # -- buffer -----------------------------------------------------------------------------
    def liab_window(self):
        H = self.param('buffer_months')
        t = self.t
        c = self.path.floor_close(t)
        fl = self.path.expected_flows(c)
        liab = np.array([fl[k] if 0 <= k < len(fl) else 0.0 for k in range(t - c, t - c + H)])
        return liab * self.mi.fxv[self.P.REP]

    def buffer_cf(self, q, books):
        H = self.param('buffer_months')
        f = self.mi.fxv
        cum = np.zeros(H)
        for d in q:
            cum = cum + np.einsum('p,pch,c->h', q[d], self.expected_receipts(d, books)[:, :, :H], f)
        rec = np.diff(np.concatenate([[0.0], cum]))
        return rec - self.liab_window()

    def stress_dmtm(self, q, books, vals):
        js = [self.path.shock_index(n) for n in self.param('stresses')]
        NS = self.P.NS
        out = np.zeros((len(js), NS))
        for k, j in enumerate(js):
            r = self.stress_fx_ratio(j)[self.P.csa_ccy]
            for d in q:
                b = books[d]
                base = vals[d].pvd
                s = self.dval_shocked(b, j)
                out[k] = out[k] + (pf.mtm_by_netting(b, q[d], s, NS)
                                   - pf.mtm_by_netting(b, q[d], base, NS) * r)
        return out

    def linear_dmtm(self, sign, q, books):
        NS = self.P.NS
        out = np.zeros(NS)
        cols = [self.path.shock_index(f'par.{c}') for c in self.path.info.currencies]
        for d in q:
            k = assetlib.value_risk(books[d], self.mi.ctx, self.path.risk_plan(),
                                    shocked=lambda j: self.path.ctx_shock(self.t, j)).pkd
            for j in cols:
                out = out + pf.mtm_by_netting(books[d], q[d], k[:, j], NS) * (sign * self.param('stress_bp'))
        return out

    def stressed_change(self, q, books, vals):
        how = self.param('buffer_margin')
        if how == 'stress':
            return self.stress_dmtm(q, books, vals)
        if how == 'linear':
            return self.param('buffer_mult') * np.vstack([self.linear_dmtm(1, q, books),
                                                          self.linear_dmtm(-1, q, books)])
        if how == 'none':
            return np.zeros((0, self.P.NS))
        raise ValueError(how)

    def buffer_on(self, q, books, vals):
        """Milestone I ``buffer_on`` on positions ``q`` (held before: the carry's; after: the
        month's closing units, ``books`` and ``vals`` of those cohorts)."""
        method = self.param('buffer_method')
        mode = self.param('buffer_mode')
        if method == 'none':
            return 0.0
        if method == 'cashflow':
            return pf.buffers.bracket(self.buffer_cf(q, books), self.stressed_change(q, books, vals),
                                      mode, self.param('buffer_cap_gains'))
        if method == 'stress':
            return pf.buffer(self.stress_dmtm(q, books, vals), mode)
        if method == 'linear':
            return self.param('buffer_mult') * max(pf.buffer(self.linear_dmtm(1, q, books), mode),
                                                   pf.buffer(self.linear_dmtm(-1, q, books), mode))
        raise ValueError(method)

    def buffer(self):
        return self.buffer_on(self.c.qty, self.c.books, self.M.vals)

    # -- inputs -----------------------------------------------------------------------------
    def inputs(self):
        P = self.P
        edges = np.asarray(self.param('ladder_edges'))
        lv = np.zeros(P.C)
        lv[P.REP] = self.path.liab_value(self.t)
        M = self.M
        return dec.DecisionInputs(
            as_of=self.t, held=self.held(), cand=self.cands(), cash=M.cash_call, fx=self.mi.fxv,
            liab_value_ccy=lv, liab_kr=self.path.liab_kr(self.t),
            liab_lad=self.path.liab_ladder(self.t, tuple(int(e) for e in edges)),
            floor=M.cash_floor, buffer=self.buffer(), buffer_mode=self.param('buffer_mode'),
            stresses=self.stress_names(),
            window=-float(self.liab_window().sum()) if self.bracket() else None,
            cap_gains=bool(self.param('buffer_cap_gains')), sweep_cost=self.param('fx_cost'),
            purchase_gains=bool(self.param('buffer_purchase_gains')),
            collateral_received=float(np.maximum(M.coll_pre + M.vm_pre, 0.0).sum(axis=0)
                                      @ self.mi.fxv),
            currencies=self.path.info.currencies, reporting=P.REP,
            settings=dec.Settings(**self.settings()))


def _after_decision(dm, dp, new, bk, vals):
    """(liquidity after the decision's trades and the margin call on what they leave, the
    holdings after them) -- Milestone I ``after_decision`` / ``held_after_decision``."""
    c, mi, M, P = dm.c, dm.mi, dm.M, dm.P
    t = mi.t
    nu = {d: u for d, (b, u) in new.items()}
    dq, tc, _ = mh.plan_trades(dp, t, nu, lambda d: bk[d], lambda d: vals[d],
                               lambda d: P.haircut_rates(d, bk[d], t, 'sales'), c.qty, P.C,
                               fx=mi.fxv, csa_ccy=P.csa_ccy)
    conv, _ = mh.plan_fx(dp, P.C, mi.fxv)
    q = pf.apply(c.qty, dq, bk, mi.date)
    m = np.zeros(P.NS)
    for d in q:
        m = m + pf.mtm_by_netting(bk[d], q[d], vals[d].pvd, P.NS)
    vm_ = P.collateral(m, M.coll_pre, mi.fxv[P.csa_ccy]) - M.coll_pre
    cc = M.cash_pre + tc - np.asarray(dp.cost, float) + conv + vm_.sum(axis=0)
    return float(mh.liquidity(cc, mi.fxv, P.REP, P.param('fx_cost'))), q


def held_buffer(c, mi, P, qty, books, vals):
    """Milestone I ``buffer_after``: the buffer policy on positions ``qty`` held after month
    ``mi.t`` (read by ``funding_need`` when ``buffer_use='margin'``; at the opening when
    ``buffer_at_open``)."""
    dm = DecisionMonth(c, mi, None, P)
    b = float(dm.buffer_on(qty, books, vals))
    mi.path.drop_shocked(mi.t)
    return b


class Deciding:
    """Strategy slot: the run's strategy object decides at each decision month (one object
    per run; in 'fast' reproducibility its optimiser carries the basis between decisions)."""

    def __init__(self, strategy, trial=0, check_buffer_after=False, keep_inputs=()):
        self.S = strategy
        self.keep_inputs = set(keep_inputs)
        self.inputs = {}
        self.trial = trial
        self.check_buffer_after = check_buffer_after
        self.records = {}

    def plan(self, c, mi, M, P):
        t = mi.t
        S = self.S
        dm = DecisionMonth(c, mi, M, P)
        where = (f'strategy {S.kind!r}, run {self.trial} ({P.spec.label}), decision at month {t}')
        if S.kind == 'none':
            dp = pf.empty_plan(t, P.C, status='none', method='none')
            inp = None
        else:
            inp = dm.inputs()
            try:
                pl = S.decide(inp, trial=self.trial, k=P.spec.decisions_before(t))
            except pf.PlanError as e:
                raise pf.PlanError(f'{where}: {e}') from e
            dp = pf.take_plan(inp, pl, where)
            if t in self.keep_inputs:
                self.inputs[t] = inp
        pool, _ = dm.pool() if inp is not None else (None, None)
        new = stp.new_cohort_from_pool(pool, dp, t, mi.path) if inp is not None else {}
        bk = dict(c.books)
        vals = dict(M.vals)
        for d, (b, u) in new.items():
            bk[d] = b
            vals[d] = assetlib.values(b, mi.ctx)
        rec = dict(buffer=float(inp.buffer) if inp is not None else 0.0, floor=M.cash_floor,
                   n_offered=int(inp.cand.n) if inp is not None else 0)
        if inp is not None:
            rec['reinvest_sold'] = float(mh.reinvested_sold(inp, dp, c.reinvest_born))
        # funding after the decision (Milestone I Run.plan, decision branch)
        post = float(dp.diagnostics.get('buffer_after', rec['buffer']))
        liq_after, qa = _after_decision(dm, dp, new, bk, vals)
        rec['liquidity_after_decision'] = liq_after
        need = M.cash_floor + post - liq_after
        combined = dp
        if need > 1e-9 * max(M.cash_floor + post, 1.0):
            q = {d: u for d, u in qa.items() if d in c.qty}
            cashflow = P.param('buffer_method') in ('cashflow', 'stress')
            h = inp.held
            pb0 = dec.post_buffer(inp, *dec.post_units(inp, dp))
            raised = 0.0
            for _pass in range(3):
                relief, free = None, 0.0
                if cashflow and h is not None and h.n:
                    qh, qc = dec.post_units(inp, combined)
                    free, k = dec.post_bracket(inp, qh, qc)
                    wcf_ = (np.asarray(h.wcf, float) if inp.window is not None else np.zeros(h.n))
                    r_unit = wcf_ + (np.asarray(h.dvd, float)[:, k] if k is not None else 0.0)
                    relief = {}
                    for i, (c_, w_) in enumerate(zip(h.cohort, h.row)):
                        if int(c_) in q:
                            relief.setdefault(int(c_), np.zeros(c.books[int(c_)].npkg))[int(w_)] = r_unit[i]
                fp = S.fund(q, c.enc, c.books, M.vals, need, P.sale_haircuts(c, t), t, P.C, P.REP,
                            relief=relief, fx=mi.fxv, ctx=mi.ctx, relief_free=free)
                mh.check_fund(fp, P.where('funding plan', t), S, c.qty, c.books, M.vals, mi.fxv,
                              t, mi.ctx, P.C, P.REP)
                if not len(fp.sell_units):
                    break
                combined = mh.with_funding(combined, fp)
                raised += float(fp.diagnostics.get('proceeds', fp.diagnostics.get('raised', 0.0)))
                for c_, w_, d_ in zip(fp.sell_cohort, fp.sell_row, fp.sell_dq):
                    q[int(c_)] = q[int(c_)].copy()
                    q[int(c_)][int(w_)] += d_
                pb = dec.post_buffer(inp, *dec.post_units(inp, combined))
                need = M.cash_floor + post + (pb - pb0) - (liq_after + raised)
                if need <= 1e-9 * max(M.cash_floor + post, 1.0):
                    break
        rec['method'] = combined.method
        self.records[t] = rec
        self._dm = dm
        self._dp = dp
        mi.path.drop_pool(t)
        return combined, new

    def after(self, c, mi, M, P, qty, books):
        """The decision state after month t's trades (step 13)."""
        dm = self._dm
        st = stp.decision_state(self._dp, mi, M, P, qty, books)
        if self.check_buffer_after or P.param('buffer_use') == 'margin' or (
                P.param('between') == 'reinvest' and P.param('buffer_method') != 'cashflow'):
            st.held_buffer = float(dm.buffer_on(qty, books, M.vals))
            self.records[mi.t]['buffer_after'] = st.held_buffer
        self._dm = None
        mi.path.drop_shocked(mi.t)
        return st

    def report(self):
        return self.records
