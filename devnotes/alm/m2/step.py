"""The monthly step (Milestone II, X1): ``step(carry, month_inputs, policies, strategy) ->
(carry, emitted)``, and the loop placement A2s (``run_loop``: months in a loop inside one
function).

Specification: ``experiments/m2/p0/X1-SPEC.md`` §1 (carry), §2 (signature, order of
operations as coded in Milestone I: the foreign cash sweep comes after variation margin).  The
calculation is granular: every package row of every cohort held is valued and moved each month
with the Milestone I library calls (``assetlib.values``, ``portfoliolib.receipts_ccy``,
``mtm_by_netting``, ``funding_sale``, ``plan_trades`` ...).  Nothing here is a Cell; the step
is plain Python and identical in a script, in an exported model and inside a Cell.

Layout: the carry keeps cohorts as Milestone I does ({cohort id: units}) with the attached
books and their receipts tables; ``books`` only holds cohorts still held (entries are added at
purchase and merge, dropped when a cohort is sold out, matured or merged).

Strategy slot (``strategy``): an object with ``plan(carry, mi, month, policies)`` returning
``(TradePlan, {cohort id: (attached book, units)})`` at a decision month.  ``Replay`` applies
recorded plans (B3); ``Deciding`` calls a Milestone I strategy on decision inputs built by
``decide.py``.

Kernel accounting: ``KERNEL`` counts rows valued always and, when ``KERNEL.timing`` is on,
times the kernel calls (valuation, receipts, margin per netting set), so the monthly loop
splits into kernel and outside-kernel time (PLAN §9 (a)).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field, replace

import numpy as np

import env

env.setup()

from almcore import assetlib, portfoliolib as pf  # noqa: E402
from almcore.portfoliolib import strategy as pfs  # noqa: E402
from model import helpers as mh  # noqa: E402

_pc = time.perf_counter


# ------------------------------------------------------------------------------ kernel accounting

class _Kernel:
    def __init__(self):
        self.timing = False
        self.reset()

    def reset(self):
        self.t_values = self.t_receipts = self.t_mtm = 0.0
        self.n_values = self.rows_values = self.n_receipts = self.n_mtm = 0
        self.live_rows_values = 0

    def as_dict(self):
        return dict(t_values=self.t_values, t_receipts=self.t_receipts, t_mtm=self.t_mtm,
                    n_values=self.n_values, rows_values=self.rows_values,
                    n_receipts=self.n_receipts, n_mtm=self.n_mtm)


KERNEL = _Kernel()


def kvalues(book, ctx):
    KERNEL.n_values += 1
    KERNEL.rows_values += book.npkg
    if KERNEL.timing:
        t0 = _pc()
        v = assetlib.values(book, ctx)
        KERNEL.t_values += _pc() - t0
        return v
    return assetlib.values(book, ctx)


def kreceipts(book, R, q, t, C, h):
    KERNEL.n_receipts += 1
    if KERNEL.timing:
        t0 = _pc()
        v = pf.receipts_ccy(book, R, q, t, C, h)
        KERNEL.t_receipts += _pc() - t0
        return v
    return pf.receipts_ccy(book, R, q, t, C, h)


def kmtm(book, q, pvd, NS):
    KERNEL.n_mtm += 1
    if KERNEL.timing:
        t0 = _pc()
        v = pf.mtm_by_netting(book, q, pvd, NS)
        KERNEL.t_mtm += _pc() - t0
        return v
    return pf.mtm_by_netting(book, q, pvd, NS)


# ------------------------------------------------------------------------------ carry

@dataclass
class DecState:
    """What the latest decision leaves for the months up to the next one (X1-SPEC §1.1)."""
    saa: dict = None                    # SAA weights after the decision (monthly reinvestment)
    buy_rows: np.ndarray = None         # rows of the decision's pool it bought ('decision', 'hybrid')
    held_buffer: float = None           # buffer after the decision (when a policy reads it)
    value: float = None                 # value after the decision (operating_base='decision')


@dataclass
class Carry:
    """Everything month t hands to month t + 1 (the state after month ``t``)."""
    t: int
    qty: dict                           # {cohort: units[npkg]}
    enc: dict                           # {cohort: encumbered units} (cohorts with any only)
    books: dict                         # {cohort: attached book} of the cohorts held
    R: dict                             # {cohort: receipts table [nleg, T]} (with the book)
    cash: np.ndarray                    # [C]
    coll: np.ndarray                    # [NS, C]
    last_decision: int = -1
    dec: DecState = field(default_factory=DecState)
    reinvest_born: frozenset = frozenset()
    reinvest_spent: float = 0.0


@dataclass
class Policies:
    """Run constants and the monthly policies, in their stated order: funding, reinvestment,
    sweep, cash floor and buffer, merging, haircut rules.  Each is a plain function of the
    carry and the month's identities (methods below; replaceable by assignment)."""
    spec: object                        # RunSpec
    params: dict                        # strategy parameters (defaults + the spec's)
    fund_strategy: object               # the object whose ``fund`` sells (Milestone I: the run's strategy)
    C: int
    REP: int
    NS: int
    csa_ccy: np.ndarray
    csa_rate_ccy: np.ndarray
    sweep_on: bool = True
    trial: int = 0
    emit: object = None                 # callable(month) -> emitted dict (default: ``emit_full``)
    fast_hold: bool = False             # skip pf.apply in months with no trade and no maturity
    valuer: object = None               # X17: callable(d, book, units, mi) -> UnitValues-like
    value_every_month: bool = True      # X17 (iv): False computes value_pre / value only at
                                        # decisions (operating base 'decision', no monthly value)
    csa_threshold: np.ndarray = None    # [NS] threshold per CSA (its currency); None: 0 (M1)
    csa_mta: np.ndarray = None          # [NS] minimum transfer amount per CSA; None: 0 (M1)
    reinvest_policy: object = None      # callable(carry, mi, M, policies) -> (plan, new) or None
    month_kernel: object = None         # F2: callable(carry, mi, policies) -> (receipts, lost,
                                        # vals, mtm_pre): the pre-trade kernels in one hook
    margin_post: object = None          # F2: callable(qty, books, vals, NS) -> post-trade mtm
    checks: bool = True                 # F8: plan checks of array-level plans (on in tests; the
                                        # timed runs of p1/f8 switch them off and say so)
    funding_mode: str = 'prorata'       # F8 (owner): 'prorata' (default, every policy: one factor
                                        # on every tradeable row, fixedprop2.prorata_funding) |
                                        # 'm1' (Milestone I's funding sale: identity with captures)

    def param(self, k):
        return self.params[k]

    # -- haircut rules (spec.haircuts; Milestone I haircut_rates) ---------------------------
    def haircut_rates(self, d, book, t, on):
        hc = self.spec.haircuts
        if hc is None or not hc.any(on):
            return 0.0
        masks = getattr(book, '_m2_hc_masks', None)
        if masks is None:
            masks = {}
            try:
                object.__setattr__(book, '_m2_hc_masks', masks)
            except (AttributeError, TypeError):
                pass
        last = masks.get(('t', on))           # F8: the month's rates, reused within the month
        if last is not None and last[0] == t:
            return last[1]
        m = masks.get(on)
        if m is None:
            m = masks[on] = hc.masks(book, on)
        held = mh.months_held(book, t, self.spec.v0 if hc.clock == 'run' else None)
        tab = masks.get(('tab', on))
        if tab is None:
            tab = masks[('tab', on)] = _haircut_table(m, book.npkg)
        pid, grid, lo, table = tab
        hi = lo + len(grid) - 2
        if held.size and (held.min() >= lo and (held <= hi) | (held == grid[-1])).all():
            hidx = np.where(held == grid[-1], len(grid) - 1, held - lo)
            h = table[pid, hidx]                      # F8: one look-up (exact: same rule values)
        else:
            h = hc.apply(m, book.npkg, held)
        masks[('t', on)] = (t, h)
        return h

    # -- cash floor (operating base) and funding need ---------------------------------------
    def operating_base(self, c, mi, M):
        how = self.param('operating_base')
        if how == 'auto':
            how = 'current' if self.spec.valuation == 'all' else 'decision'
        if how == 'current' or mi.is_decision:
            return M.value_pre
        if how != 'decision':
            raise ValueError(f'operating_base {how!r}')
        return c.dec.value

    def cash_floor(self, c, mi, M):
        return max(self.param('min_cash'), self.param('operating_cash') * self.operating_base(c, mi, M))

    def funding_need(self, c, mi, M, held=None):
        """Milestone I ``funding_need``.  With ``buffer_use='margin'`` it reads the buffer held
        after the latest decision at or before t: in a decision month that is the month's own
        (``held``, known after its trades; the figure is then reported only)."""
        fl = M.cash_floor
        use = self.param('buffer_use')
        if use == 'cash':
            return fl - M.liquidity_pre
        if use == 'margin':
            liq_before = float(mh.liquidity(M.cash_pre, mi.fxv, self.REP, self.param('fx_cost')))
            hb = c.dec.held_buffer if held is None else held
            return max(fl + hb - liq_before, fl - M.liquidity_pre)
        raise ValueError(f'buffer_use {use!r}')

    # -- funding sale (a month without a decision) ------------------------------------------
    def sale_haircuts(self, c, t):
        out = {}
        for d in c.qty:
            h = self.haircut_rates(d, c.books[d], t, 'sales')
            if np.any(h):
                out[d] = h
        return out

    def where(self, what, t):
        S = self.fund_strategy
        return (f'strategy {S.kind!r}, run {self.trial} ({self.spec.label}), {what} at month {t}')

    def funding(self, c, mi, M, need, relief=None, relief_free=0.0, q=None):
        if self.funding_mode == 'prorata' and relief is None and q is None:
            import fixedprop2
            return fixedprop2.prorata_funding(c, mi, M, need, self)
        S = self.fund_strategy
        t = mi.t
        qq = c.qty if q is None else q
        fp = S.fund(qq, c.enc, c.books, M.vals, need, self.sale_haircuts(c, t), t, self.C,
                    self.REP, relief=relief, fx=mi.fxv, ctx=mi.ctx, relief_free=relief_free) \
            if relief is not None else \
            S.fund(qq, c.enc, c.books, M.vals, need, self.sale_haircuts(c, t), t, self.C,
                   self.REP, fx=mi.fxv, ctx=mi.ctx)
        return mh.check_fund(fp, self.where('funding plan', t), S, c.qty, c.books, M.vals,
                             mi.fxv, t, mi.ctx, self.C, self.REP)

    # -- sweep (after variation margin) -------------------------------------------------------
    def sweep(self, pre, fxv):
        out = np.zeros(self.C)
        fxc = 0.0
        if not self.sweep_on:
            return out, fxc
        for k in range(self.C):
            if k != self.REP and pre[k] != 0.0:
                ck, c1 = pf.fx_convert(pre[k], k, self.REP, fxv[k], self.param('fx_cost'), self.C)
                out = out + ck
                fxc += c1
        return out, fxc

    # -- collateral (variation margin per netting set) ----------------------------------------
    def collateral(self, mtm, coll_pre, fc):
        """Collateral [NS, C] after the month's call on derivative MTM ``mtm`` (reporting) per
        netting set: Milestone I resets it to the MTM in the CSA currency (fully
        collateralised).  With a threshold H and a minimum transfer amount A (new in M2): the
        credit support amount is sign(E) max(|E| - H, 0) of the exposure E in the CSA
        currency; a call smaller than A in absolute value is not made (the balance stays)."""
        if self.csa_threshold is None and self.csa_mta is None:
            return pf.coll_matrix(mtm / fc, self.csa_ccy, self.C)
        E = mtm / fc
        H = np.zeros(self.NS) if self.csa_threshold is None else self.csa_threshold
        A = np.zeros(self.NS) if self.csa_mta is None else self.csa_mta
        tgt = np.sign(E) * np.maximum(np.abs(E) - H, 0.0)
        bal = coll_pre[np.arange(self.NS), self.csa_ccy]
        new = np.where(np.abs(tgt - bal) < A, bal, tgt)
        return pf.coll_matrix(new, self.csa_ccy, self.C)

    # -- merging ------------------------------------------------------------------------------
    def merge_ids(self, q, books, t, is_decision):
        m = self.spec.merge
        if not m.on:
            return ()
        keep = {d for d in q if books[d].kind != 'legs'}
        if m.at_decisions and is_decision:
            return tuple(pf.merge_candidates(q, 0, keep))
        if m.threshold > 0:
            return tuple(pf.merge_candidates(q, m.threshold, keep))
        return ()


class Month:
    """Within-month identities of month t (dropped after the step unless emitted)."""
    __slots__ = ('t', 'vals', 'receipts', 'rec_lost', 'cash_pre', 'coll_pre', 'mtm_pre', 'vm_pre',
                 'cash_call', 'liquidity_pre', 'value_pre', 'cash_floor', 'operating_base',
                 'funding_need', 'plan', 'new', 'dq', 'trade_cash', 'haircut', 'conv', 'cost',
                 'cost_rep', 'entry_cost', 'mtm_post', 'coll', 'vm', 'sweep', 'sweep_cost',
                 'cash', 'merge_ids', 'merge_rowmap', 'qty', 'enc', 'books', 'value', 'decision', 'extra')

    def __init__(self, t):
        self.t = t
        self.extra = None
        self.decision = None
        self.merge_ids = ()
        self.merge_rowmap = None


# ------------------------------------------------------------------------------ the step

def _haircut_table(masks, npkg, lo=-1, hi=1300, pre=10**6):
    """F8: Milestone I's haircut rates (``Haircuts.apply``) as a table over (rule pattern, months
    held): ``pid`` the pattern of each package (which rules' attribute masks it is in), ``table``
    [pattern, months held lo..hi, then ``pre``] by ``Haircuts.apply`` itself on the grid.  The
    rate of a package depends only on its pattern and its months held, so a look-up returns
    the same numbers; months held outside the grid fall back to ``Haircuts.apply``."""
    from almcore.portfoliolib.haircuts import Haircuts
    if masks:
        M = np.array([m for _, m, _ in masks], dtype=bool).reshape(len(masks), npkg)
        pats, pid = np.unique(M, axis=1, return_inverse=True)
    else:
        pats, pid = np.zeros((0, 1), bool), np.zeros(npkg, np.int64)
    grid = np.r_[np.arange(lo, hi + 1), pre].astype(np.int64)
    G = len(grid)
    table = np.zeros((pats.shape[1], G))
    for p in range(pats.shape[1]):
        mk = tuple((r, np.full(G, bool(pats[j, p])), mx) for j, (r, _, mx) in enumerate(masks))
        table[p] = Haircuts.apply(mk, G, grid)
    return np.asarray(pid, np.int64).ravel(), grid, lo, table


def step(c: Carry, mi, P: Policies, strategy):
    """Month ``mi.t`` from the state after month t - 1.  Returns (carry after month t, emitted)."""
    t = mi.t
    C, REP, NS = P.C, P.REP, P.NS
    f = mi.fxv
    ctx = mi.ctx
    M = Month(t)
    q0 = c.qty
    books = c.books
    # 1-3. accrual, receipts (less the haircut on receipts), liability payment
    if P.month_kernel is not None:      # F2: receipts, values and pre-trade margin in one hook
        rec, lost, vals, mtm = P.month_kernel(c, mi, P)
    else:
        rec = np.zeros(C)
        lost = np.zeros(C)
        for d, u in q0.items():
            a, l = kreceipts(books[d], c.R[d], u, t, C, P.haircut_rates(d, books[d], t, 'receipts'))
            rec = rec + a
            lost = lost + l
    M.receipts, M.rec_lost = rec, lost
    M.cash_pre = cash_pre = c.cash * mi.acc + rec - mi.pay
    M.coll_pre = coll_pre = c.coll * mi.acc[P.csa_rate_ccy][:, None]
    # 4. value the held book at close t; margin call on unchanged positions
    if P.month_kernel is None:
        vals = {}
        mtm = np.zeros(NS)
        for d, u in q0.items():
            v = kvalues(books[d], ctx) if P.valuer is None else P.valuer(d, books[d], u, mi)
            vals[d] = v
            mtm = mtm + kmtm(books[d], u, v.pvd, NS)
    M.vals = vals
    M.mtm_pre = mtm
    fc = f[P.csa_ccy]
    M.vm_pre = vm_pre = P.collateral(mtm, coll_pre, fc) - coll_pre
    M.cash_call = cash_pre + vm_pre.sum(axis=0)
    M.liquidity_pre = float(mh.liquidity(M.cash_call, f, REP, P.param('fx_cost')))
    # 5. operating base (value before trades), cash floor, funding need
    # (summed in Milestone I's order: bit-equal states keep a deciding strategy's plans equal)
    if P.value_every_month or mi.is_decision:
        vp = float(cash_pre @ f - (coll_pre @ f).sum())
        for d, u in q0.items():
            vp += float(u @ vals[d].pv)
    else:
        vp = float('nan')               # X17 (iv): not needed this month
    M.value_pre = vp
    M.operating_base = P.operating_base(c, mi, M)
    M.cash_floor = max(P.param('min_cash'), P.param('operating_cash') * M.operating_base)
    M.funding_need = P.funding_need(c, mi, M)
    # 6. the month's plan
    new = {}
    if mi.is_decision:
        plan, new = strategy.plan(c, mi, M, P)
    elif M.funding_need > 0:
        plan = P.funding(c, mi, M, M.funding_need)
    elif P.param('between') == 'reinvest' and P.reinvest_policy is not None:
        plan, new = P.reinvest_policy(c, mi, M, P)
    else:
        plan = pf.empty_plan(t, C, status='none', method='none')
    M.plan = plan
    new_units = {d: u for d, (b, u) in new.items()}
    # 7. apply the plan: checks, units, trade cash at close values, costs, FX, entry cost
    bk = dict(books)
    for d, (b, u) in new.items():
        bk[d] = b
        vals[d] = kvalues(b, ctx) if P.valuer is None else P.valuer(d, b, u, mi)
    trade_cash, conv, cost, entry, hl, dq = _apply_plan(c, mi, M, P, plan, new_units, bk, vals)
    # 8. units after trades (matured packages dropped, empty cohorts dropped)
    qpre = pf.apply(q0, dq, bk, mi.date) if (dq or not P.fast_hold
                                            or _any_matured(q0, bk, mi.date)) else q0
    # 12 (done here; it moves no cash). merging, encumbrance follows
    enc = _enc_after(c.enc, qpre)
    ids = P.merge_ids(qpre, bk, t, mi.is_decision)
    nb = {d: bk[d] for d in qpre}
    nR = {}
    for d in qpre:
        r = c.R.get(d)
        nR[d] = r if r is not None else mi.path.receipts_table(bk[d])
    qty = qpre
    if ids:
        qty, enc, nb, nR = _merge(ids, qpre, enc, nb, nR, vals, mi, P, M)
    M.qty = qty
    M.enc = enc
    M.books = nb
    # 9. variation margin: collateral reset to the post-trade MTM per netting set (closing
    # units, in Milestone I's order)
    if qty is q0:
        mtm_post = M.mtm_pre
    elif P.margin_post is not None:
        mtm_post = P.margin_post(qty, nb, vals, NS)
    else:
        mtm_post = np.zeros(NS)
        for d, u in qty.items():
            mtm_post = mtm_post + kmtm(nb[d], u, vals[d].pvd, NS)
    M.mtm_post = mtm_post
    M.coll = coll = P.collateral(mtm_post, coll_pre, fc)
    M.vm = vm = coll - coll_pre
    # 10. sweep foreign cash after VM; 11. cash
    pre = cash_pre + (trade_cash + conv) + vm.sum(axis=0)
    M.sweep, M.sweep_cost = P.sweep(pre, f)
    M.cash = cash = pre + M.sweep
    # value after the month
    if P.value_every_month or mi.is_decision:
        mv = 0.0
        for d, u in qty.items():
            mv = mv + u @ vals[d].pv
        M.value = float(cash @ f + mv - (coll @ f).sum())
    else:
        M.value = float('nan')
    # 13. decision state; reinvestment bookkeeping
    dec = c.dec
    last = c.last_decision
    born, spent = c.reinvest_born, c.reinvest_spent
    if mi.is_decision:
        last = t
        dec = strategy.after(c, mi, M, P, qty, nb) if hasattr(strategy, 'after') else \
            decision_state(plan, mi, M, P, qty, nb)
        if P.param('operating_base') == 'decision':
            dec = replace(dec, value=M.value)
        if P.param('buffer_use') == 'margin':
            M.funding_need = P.funding_need(c, mi, M, held=dec.held_buffer)
        born, spent = frozenset(), 0.0
    elif plan.method == 'reinvest':
        if len(plan.buy_rows):
            born = born | {t + 1}
        spent = spent + float(plan.diagnostics.get('spent', 0.0))
    c2 = Carry(t=t, qty=qty, enc=enc, books=nb, R=nR, cash=cash, coll=coll, last_decision=last,
               dec=dec, reinvest_born=born, reinvest_spent=spent)
    # 14. emit
    em = P.emit(M) if P.emit is not None else emit_full(M)
    return c2, em


def decision_state(plan, mi, M, P, qty, books):
    """The decision state after a decision month's trades (X1-SPEC §2 step 13): the rows it
    bought and, with monthly reinvestment, the SAA weights measured on the closing book."""
    st = DecState(buy_rows=np.asarray(plan.buy_rows, np.int64))
    if P.param('between') == 'reinvest':
        st.saa = pf.saa.weights([(pf.saa.bucket_keys(books[d], mi.ctx.date,
                                                     tuple(P.param('saa_edges')),
                                                     tuple(P.param('saa_attrs'))),
                                  M.vals[d].pvc, qty[d]) for d in qty])
    if P.param('buffer_use') == 'margin':   # replay: the buffer after the decision's trades
        import decide
        st.held_buffer = decide.held_buffer(None, mi, P, qty, books, M.vals)
    return st


def _merged_order(q, ids, t):
    """The closing cohorts' order after a merge (Milestone I ``qty``: the kept ones, then the
    merged cohort)."""
    out = [d for d in q if d not in ids]
    out.append(pf.MERGE_BASE + t + 1)
    return out


def _any_matured(q, books, date):
    for d, u in q.items():
        lp = books[d].pk_last_pay
        if np.any((lp <= date) & (u != 0.0)):
            return True
    return False


def _enc_after(prev, q):
    if not prev:
        return {}
    out = {d: np.minimum(prev[d], np.maximum(q[d], 0.0)) for d in prev if d in q}
    return {d: e for d, e in out.items() if np.any(e > 0)}


def _apply_plan(c, mi, M, P, plan, new_units, bk, vals):
    if getattr(plan, 'array_level', False):     # F4: trades as arrays (fixedprop2.ArrayPlan)
        import fixedprop2
        return fixedprop2.apply_array_plan(c, mi, M, P, plan, new_units, bk, vals)
    t = mi.t
    C = P.C
    f = mi.fxv
    if not (len(plan.sell_units) or len(plan.buy_rows) or len(plan.fx_amount) or new_units
            or np.any(np.asarray(plan.cost, float))):
        z = np.zeros(C)
        M.dq, M.trade_cash, M.haircut, M.conv, M.cost = {}, z, z, z, z
        M.cost_rep, M.entry_cost, M.new = 0.0, 0.0, {}
        return z, z, z, 0.0, z, {}
    pf.check_applied(plan, c.qty, c.enc, new_units, C, P.where(f'{plan.method} plan', t),
                     fx=f, fx_cost=P.param('fx_cost'))
    dq, tc, hl = mh.plan_trades(plan, t, new_units, lambda d: bk[d], lambda d: vals[d],
                                lambda d: P.haircut_rates(d, bk[d], t, 'sales'), c.qty, C,
                                fx=f, csa_ccy=P.csa_ccy)
    cost = np.asarray(plan.cost, float)
    tc = tc - cost
    conv, fxc = mh.plan_fx(plan, C, f)
    entry = 0.0
    for d, u in new_units.items():
        b = bk[d]
        hd = np.asarray(getattr(getattr(b, 'book', b), 'pk_has_deriv', np.zeros(0)), bool)
        if hd.any():
            entry -= float(np.asarray(u, float)[hd] @ vals[d].pvd[hd])
    M.dq, M.trade_cash, M.haircut, M.conv, M.cost = dq, tc, hl, conv, cost
    M.cost_rep = float(cost @ f) + fxc + entry
    M.entry_cost = entry
    M.new = new_units
    return tc, conv, cost, entry, hl, dq


def _merge(ids, q, enc, nb, nR, vals, mi, P, M):
    t = mi.t
    Mid = pf.MERGE_BASE + t + 1
    parts = [(nb[i], np.nonzero(q[i])[0]) for i in ids]
    (book, rowmap), = assetlib.merge(parts)
    att = assetlib.attach(book, mi.path.info, mi.path.csas, label=f'merged cohort {Mid}')
    rm = [(int(i), int(r)) for i, r in rowmap]
    out = {d: u for d, u in q.items() if d not in ids}
    out[Mid] = np.array([q[ids[i]][r] for i, r in rm])
    e2 = {d: e for d, e in enc.items() if d not in ids}
    if any(i in enc for i in ids):
        e = np.minimum(np.array([enc[ids[i]][r] if ids[i] in enc else 0.0 for i, r in rm]),
                       np.maximum(out[Mid], 0.0))
        if np.any(e > 0):
            e2[Mid] = e
    nb2 = {d: b for d, b in nb.items() if d not in ids}
    nb2[Mid] = att
    nR2 = {d: r for d, r in nR.items() if d not in ids}
    nR2[Mid] = mi.path.receipts_table(att)
    # the merged cohort's values at close t, row for row from its parts (the kernel's result
    # does not depend on how rows are blocked: assetlib.merge's contract)
    g = lambda k: np.array([getattr(vals[ids[i]], k)[r] for i, r in rm])    # noqa: E731
    vals[Mid] = assetlib.UnitValues(None, g('pv'), g('pvc'), g('pvd'))
    M.merge_ids, M.merge_rowmap = tuple(ids), rm
    return out, e2, nb2, nR2


# ------------------------------------------------------------------------------ opening

def opening_carry(path, spec, P):
    """The state after month v0 - 1 (Milestone I ``opening``, ``opening_coll``,
    ``opening_cash``).  Scaled openings only (the W1 runs) and Positions."""
    t0 = spec.v0 - 1
    o = spec.opening
    C, REP = P.C, P.REP
    ctx = path.ctx(t0)
    f = path.fxv[t0]
    if isinstance(o, mh.Scaled):
        b = path.opening_book()
        w = np.asarray(path.cap.universe['opening_weights'], float)
        v = kvalues(b, ctx)
        target = o.amount if o.amount > 0 else o.ratio * path.liab_value(t0)
        cash = np.zeros(C)
        cash[REP] = o.cash
        q = {0: w * ((target - o.cash) / float(w @ v.pv))}
        books = {0: b}
        R = {0: path.opening_R()}
        enc = {}
        coll = None
        coll_cash = True
        vals = {0: v}
    elif isinstance(o, mh.Position):
        books, q, enc, R, vals = {}, {}, {}, {}, {}
        for i, (cid, b) in enumerate(o.books):
            att = path.attach(b.with_origin(cid) if b.pk_origin[0, 0] < 0 else b,
                              f'opening cohort {cid}')
            books[cid] = att
            q[cid] = np.asarray(o.units[i], float)
            if o.encumbered:
                enc[cid] = np.asarray(o.encumbered[i], float)
            R[cid] = path.receipts_table(att)
            vals[cid] = kvalues(att, ctx)
        coll = (mh.coll_vector(o.collateral, path.csas, C, P.csa_ccy) if o.collateral else None)
        cash = mh.ccy_vector(o.cash, path.info.currencies)
        coll_cash = True
    else:
        raise NotImplementedError(f'opening {type(o).__name__}')
    if coll is None:
        mtm = np.zeros(P.NS)
        for d in q:
            mtm = mtm + kmtm(books[d], q[d], vals[d].pvd, P.NS)
        coll = pf.coll_matrix(mtm / f[P.csa_ccy], P.csa_ccy, C)
    if coll_cash:
        cash = cash + coll.sum(axis=0)
    enc = {d: np.minimum(enc[d], np.maximum(q[d], 0.0)) for d in enc}
    c = Carry(t=t0, qty=q, enc=enc, books=books, R=R, cash=cash, coll=coll)
    mv = 0.0
    for d, u in q.items():
        mv = mv + u @ vals[d].pv
    value = float(cash @ f + mv - (coll @ f).sum())
    c.dec.value = value                 # operating base 'decision' before the first decision
    if P.param('buffer_use') == 'margin':   # Milestone I held_buffer before the first decision
        if P.param('buffer_at_open'):
            import decide
            import pathdata
            mi0 = pathdata.MonthInputs(t=t0, ctx=ctx, acc=None, fxv=f, pay=None,
                                       date=int(ctx.date), is_decision=False, path=path)
            c.dec.held_buffer = decide.held_buffer(c, mi0, P, q, books, vals)
        else:
            c.dec.held_buffer = 0.0
    return c, value


# ------------------------------------------------------------------------------ outputs

def emit_full(M):
    """Full detail of the month (the identity comparison's record)."""
    p = M.plan
    return dict(t=M.t, cash=M.cash, coll=M.coll, q=M.qty, enc=M.enc, value=M.value, value_pre=M.value_pre,
                cash_pre=M.cash_pre, coll_pre=M.coll_pre, receipts=M.receipts,
                receipts_haircut=M.rec_lost, vm=M.vm, vm_pre=M.vm_pre, cash_call=M.cash_call,
                liquidity_pre=M.liquidity_pre, cash_floor=M.cash_floor,
                operating_base=M.operating_base, funding_need=M.funding_need, mtm_pre=M.mtm_pre,
                mtm_post=M.mtm_post, sweep=M.sweep, sweep_cost=M.sweep_cost, dq=M.dq,
                trade_cash=M.trade_cash, haircut=M.haircut, conv=M.conv, cost=M.cost,
                cost_rep=M.cost_rep, entry_cost=M.entry_cost, method=p.method,
                sell_cohort=np.asarray(p.sell_cohort), sell_row=np.asarray(p.sell_row),
                sell_dq=np.asarray(p.sell_dq), buy_rows=np.asarray(p.buy_rows),
                buy_units=np.asarray(p.buy_units), new=M.new, merge_ids=M.merge_ids,
                merge_rowmap=M.merge_rowmap, decision=M.decision, plan=p)


def emit_none(M):
    return None


# ------------------------------------------------------------------------------ strategy slot

def new_cohort_from_pool(pool, plan, dm, path):
    """The decision's purchases from its pool: cohort dm + 1 (leg rows), with stable origin ids
    and the price paid per unit (Milestone I ``Decision.new_cohort``).  Flow candidates are not
    supported (W1 has none)."""
    rows = np.asarray(plan.buy_rows, np.int64)
    n = pool.npkg
    if np.any(rows >= n):
        raise NotImplementedError('flow-book candidates (supplied rows) are not in the harness')
    if not len(rows):
        return {}
    b = assetlib.take(pool, rows)
    # the price paid = the pool's value of the rows (the kernel is row-independent: valued on
    # the rows taken, not the whole pool)
    pv = assetlib.values(path.attach(b, 'price'), path.ctx(dm)).pv
    b = b.with_origin(dm + 1).with_cost(pv)
    att = path.attach(b, f'cohort {dm + 1}')
    return {dm + 1: (att, np.asarray(plan.buy_units, float))}


class Replay:
    """Strategy slot that applies recorded plans at decisions (B3: re-runs replay trades)."""

    def __init__(self, plans):
        self.plans = plans                  # {t: TradePlan} (the month's whole plan)

    def plan(self, c, mi, M, P):
        pl = self.plans[mi.t]
        pool, _ = mi.path.pool(mi.t)
        new = new_cohort_from_pool(pool, pl, mi.t, mi.path)
        mi.path.drop_pool(mi.t)
        return pl, new


# ------------------------------------------------------------------------------ the loop (A2s)

def make_policies(path, spec, params, strategy_obj, trial=0, emit=None, funding='prorata'):
    """``funding``: 'prorata' (default since F8) or 'm1' (Milestone I's sale; identity runs)."""
    return Policies(spec=spec, params=params, fund_strategy=strategy_obj, C=path.C, REP=path.REP,
                    NS=path.NS, csa_ccy=path.csa_ccy, csa_rate_ccy=path.csa_rate_ccy,
                    sweep_on=bool(path.defaults['sweep']), trial=trial, emit=emit,
                    funding_mode=funding)


def run_loop(carry, months_inputs, P, strategy, keep=None, checkpoints=()):
    """A2s: the months in a loop inside one function.  ``keep(t, emitted)`` receives each
    month's output (default: a list); ``checkpoints``: months whose carry is returned."""
    out = [] if keep is None else None
    cps = {}
    cp = set(checkpoints)
    for mi in months_inputs:
        carry, em = step(carry, mi, P, strategy)
        if keep is None:
            out.append(em)
        else:
            keep(mi.t, em)
        if mi.t in cp:
            cps[mi.t] = carry
    return carry, out, cps


def strategy_object(path, spec):
    return pfs.make(spec.strategy, path.defaults)
