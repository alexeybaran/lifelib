"""Decision inputs: what a strategy sees at a decision date, as labelled arrays (no modelx).

A decision is stateless: it reads the held units (by cohort and row), the candidate pool, the
liability target, cash and the market, and returns a ``TradePlan``.  This module turns
attached books and their unit values / risk at the decision date into one **unit table** per
side (held, candidates) with the columns every strategy implementation reads:

* identity: ``cohort``, ``row`` (held: the stable cohort id and package row; candidates: the
  pool row), ``q`` and ``free`` units (held);
* attributes (integer codes, from the contracts' **names** via ``Codes``): ``ccy``,
  ``issuer``, ``rating``, ``sector``, ``kind`` (0 cash instrument, 1 swap, 2 cross-currency
  swap, 3 FX forward), ``deriv``, ``netting``, ``last`` (month of the last payment),
  ``tenor`` (months to maturity at the decision);
* economics per unit: ``v`` value (reporting), ``vcash`` cash-instrument part (settlement
  currency), ``vccy`` [n, C] value by leg currency (reporting), ``kr`` / ``krd`` [n, C*J]
  key-rate risk per bp per currency and key (all / derivative legs; reporting), ``lad``
  [n, C, B] cumulative expected receipts by ladder bucket (local), ``carry`` (spread carry
  per year, reporting), ``vd`` derivative value, ``notional`` (reporting), ``cost`` per unit
  traded (reporting), ``live``, ``dvd`` [n, S] change of the derivative value under each
  named stress (revaluation, reporting), ``haircut`` on sale proceeds, ``eligible``.

The arrays are framework-neutral; ``almcore.mandate`` reads them (both the rule and the LP),
and another optimisation library can read the same object.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace

import numpy as np

KIND_CASH, KIND_SWAP, KIND_XCCY, KIND_FXFWD = 0, 1, 2, 3


@dataclass(frozen=True)
class Codes:
    """Attribute names -> integer codes of a decision (the mandate's limits refer to codes).
    ``ratings`` / ``sectors``: ordered names (code = position); issuers are coded in the order
    ``issuers`` then the other names sorted (the model sets them; nothing is assumed here)."""
    ratings: tuple = ('GOV', 'AAA', 'AA', 'A', 'BBB', 'BB', 'B', 'NR')
    sectors: tuple = ('GOV', 'CORP', 'FIN', 'SPV', 'DERIV')
    issuers: tuple = ()               # fixed issuers first (the model's: universe.FIXED_ISSUERS)

    def code(self, kind, name, table=None):
        tab = getattr(self, kind) if table is None else table
        if name is None:
            return -1
        if name in tab:
            return tab.index(name)
        raise KeyError(f'{kind[:-1]} {name!r} has no code (known: {tab})')


class IssuerCodes:
    """Kept for compatibility: issuer codes are assigned per decision by ``code_issuers``."""

    def __init__(self, codes: Codes):
        self.codes = codes


def code_issuers(tables, codes: Codes):
    """Dense issuer codes over the unit tables of one decision: the fixed issuers of ``Codes``
    first (0, 1, ...), then every other name in sorted order -- independent of the order in
    which books were met, so a plan does not depend on evaluation order."""
    tables = [x for x in tables if x is not None]
    names = np.concatenate([x.issuer_name for x in tables]) if tables else np.zeros(0, object)
    fixed = {n: i for i, n in enumerate(codes.issuers)}
    other = sorted({n for n in names if n is not None and n not in fixed})
    table = dict(fixed)
    table.update({n: len(fixed) + i for i, n in enumerate(other)})
    for x in tables:
        x.issuer = np.array([table.get(n, -1) if n is not None else -1 for n in x.issuer_name],
                            dtype=np.int64)
    return table


def attr_codes(book, st, issuers):
    """Attribute codes of a book's packages (cached on the book per Codes); issuers as names."""
    cache = book.__dict__.setdefault('_codes', {})
    key = st.codes
    hit = cache.get(key)
    if hit is None:
        con = book.contracts
        hit = cache[key] = dict(
            issuer=np.array([c.get('issuer') for c in con], dtype=object),
            rating=np.array([st.codes.code('ratings', c.get('rating')) for c in con], dtype=np.int64),
            sector=np.array([st.codes.code('sectors', c.get('sector')) for c in con], dtype=np.int64),
            kind=np.array([_kind(c) for c in con], dtype=np.int64))
    return hit


def _kind(c):
    t = c.get('kind_code')
    if t is not None:
        return int(t)
    fam = c.get('family', c['type'])
    if c['type'] == 'IRS':
        return KIND_SWAP
    if c['type'] == 'XCCY':
        return KIND_XCCY
    if c['type'] == 'FXFWD' or fam == 'FXFWD':
        return KIND_FXFWD
    return KIND_CASH


@dataclass
class Settings:
    """Per-decision settings of the unit tables (strategy parameters, not regulatory)."""
    kr_cols: np.ndarray                 # [C*J] plan column of (currency c, key j)
    J: int = 5
    edges: np.ndarray = field(default_factory=lambda: np.arange(12, 121, 12))
    bond_cost: float = 0.001             # half-spread on a cash instrument's price where its
                                         # rating has no entry below
    swap_cost_bp_yr: float = 0.2         # a swap's half-spread in bp of its fixed rate (x DV01)
    fx_cost: float = 0.0003              # FX points' half-spread, relative (x notional)
    xccy_cost_bp_yr: float = 0.5         # a cross-currency swap's basis half-spread, bp a year
                                         # (x notional x remaining years)
    codes: Codes = Codes()
    # third review (owner, 2026-12-03): the bid-offer of each instrument -- a cash
    # instrument's half-spread on its price by rating (a contract's own ``half_spread``
    # overrides it)
    bond_half_spread: tuple = (('GOV', 0.0002), ('AAA', 0.0005), ('AA', 0.0010),
                               ('A', 0.0015), ('BBB', 0.0025), ('BB', 0.0050),
                               ('B', 0.0075), ('NR', 0.0050))


def bond_half_spread(book, st):
    """[npkg]: each package's half-spread on the price of its cash instruments: the
    contract's ``half_spread``, else by its rating (``Settings.bond_half_spread``), else
    ``bond_cost``."""
    cache = _cache(book)
    key = ('half_spread', tuple(st.bond_half_spread), float(st.bond_cost))
    hit = cache.get(key)
    if hit is None:
        table = dict(st.bond_half_spread)
        con = getattr(book, 'contracts', None) or [{}] * book.npkg
        hit = cache[key] = np.array(
            [float(c.get('half_spread', table.get(c.get('rating'), st.bond_cost)))
             for c in con[:book.npkg]] + [st.bond_cost] * max(0, book.npkg - len(con)))
    return hit.copy()


def _cache(book):
    """The per-book cache of what depends on the book's contracts and arrays only (S2: built
    once per cohort, not at every decision; a book's arrays are fixed once built)."""
    d = getattr(book, '__dict__', None)
    return d.setdefault('_codes', {}) if d is not None else {}


def _pkg_entries(book):
    """(package of each package-leg entry, its leg) of a book, once per book."""
    cache = _cache(book)
    hit = cache.get('entries')
    if hit is None:
        hit = cache['entries'] = (np.repeat(np.arange(book.npkg), np.diff(book.pk_lo)),
                                  np.asarray(book.pk_leg))
    return hit


DERIV_NONE, DERIV_IRS, DERIV_XCCY, DERIV_FXFWD = 0, 1, 2, 3


def _deriv_type(c):
    t = c.get('type')
    if t == 'IRS':
        return DERIV_IRS
    if t == 'XCCY':
        return DERIV_XCCY
    if t == 'FXFWD':
        return DERIV_FXFWD
    return max([_deriv_type(p[0]) for p in c.get('parts', ())] or [DERIV_NONE])


def deriv_type(book):
    """[npkg]: the type of a package's derivative part, which sets its bid-offer (FX forward
    > cross-currency swap > interest-rate swap where a package holds several; 0: none)."""
    cache = book.__dict__.setdefault('_codes', {})
    hit = cache.get('deriv_type')
    if hit is None:
        con = getattr(book, 'contracts', None) or []
        hit = np.array([_deriv_type(c) for c in con[:book.npkg]]
                       + [DERIV_NONE] * max(0, book.npkg - len(con)), dtype=np.int64)
        cache['deriv_type'] = hit
    return hit


def deriv_notional(att, fx):
    """[npkg] notional of each package's derivative legs (reporting; the largest leg)."""
    b = getattr(att, 'book', att)
    n = b.npkg
    out = np.zeros(n)
    if getattr(b, 'kind', 'legs') != 'legs' or n == 0:
        return out
    cache = _cache(b)
    hit = cache.get('deriv_notional')
    if hit is None:
        a = b.a
        nf = np.diff(a['cf_lo'])
        leg_nom = np.zeros(b.nleg)
        np.maximum.at(leg_nom, np.repeat(np.arange(b.nleg), nf), np.abs(a['cf_nominal']))
        pe, le = _pkg_entries(b)
        der = np.asarray(b.lg_deriv)[le]
        # the per-entry nominal, fx applied per call (the same product, in the same order)
        hit = cache['deriv_notional'] = (pe[der], le[der],
                                         np.abs(b.pk_ratio[der]) * leg_nom[le[der]])
    pd, ld, base = hit
    np.maximum.at(out, pd, base * np.asarray(fx)[np.asarray(att.lg_ccy)[ld]])
    return out


def deriv_cost(att, notional, tenor_months, st, dv01=None):
    """[npkg] half-spread cost of trading one unit of each package's derivative part (reporting;
    owner, 2026-12-03: all trading incurs its bid-offer): an FX forward ``fx_cost`` x notional;
    a cross-currency swap ``xccy_cost_bp_yr`` bp x notional x remaining years (the basis
    annuity, undiscounted); an interest-rate swap ``swap_cost_bp_yr`` bp x its DV01 (``dv01``,
    the derivative legs' parallel key-rate risk), or x notional x remaining years where no risk
    was computed (a funding sale between decisions)."""
    b = getattr(att, 'book', att)
    ty = deriv_type(b)
    nt = np.asarray(notional, float)
    yrs = np.maximum(np.asarray(tenor_months, float), 0.0) / 12.0
    irs = (st.swap_cost_bp_yr * np.asarray(dv01, float) if dv01 is not None
           else st.swap_cost_bp_yr * 1e-4 * nt * yrs)
    out = np.where(ty == DERIV_FXFWD, st.fx_cost * nt,
                   np.where(ty == DERIV_XCCY, getattr(st, 'xccy_cost_bp_yr', 0.5) * 1e-4 * nt * yrs,
                            np.where(ty == DERIV_IRS, irs, 0.0)))
    has = np.asarray(b.pk_has_deriv, bool) if b.npkg else np.zeros(0, bool)
    return np.where(has, out, 0.0)


def deriv_annuity_cost(att, ctx, st):
    """[npkg] the half-spread cost of trading one unit of each package's derivative part
    (reporting), on the sensitivity its level is quoted on, from the remaining flows at
    ``ctx`` -- one measure at entry, unwind and funding (fourth review m2):

    * an interest-rate swap: ``swap_cost_bp_yr`` bp x its fixed leg's annuity
      (sum |accrual x nominal| x DF);
    * a cross-currency swap: ``xccy_cost_bp_yr`` bp x the annuity of its quoted floating leg
      (the paid one where there is one -- the basis leg);
    * an FX forward: ``fx_cost`` x the reporting-currency amount delivered x its DF (the
      points on the forward amount; the reporting currency's leg, else the larger).
    Each derivative part of a package counts (an asset swap's IRS, a hedged bond's XCCY)."""
    from ..assetlib.books import FIXED, FLOAT
    b = getattr(att, 'book', att)
    n = b.npkg
    out = np.zeros(n)
    if getattr(b, 'kind', 'legs') != 'legs' or n == 0 or not np.any(b.pk_has_deriv):
        return out
    a = b.a
    C = len(ctx.info.currencies)
    fx = np.array([ctx.fx_today(k) for k in range(C)])
    date = int(ctx.date)
    rep = 0
    disc = np.asarray(att.sa['lg_disc'])
    lccy = np.asarray(att.lg_ccy)
    der = np.asarray(b.lg_deriv, bool)
    ty = deriv_type(b)
    # package entries (pkg, leg, ratio) of derivative legs
    pe = np.repeat(np.arange(n), np.diff(b.pk_lo))
    le = np.asarray(b.pk_leg)
    ratio = np.abs(np.asarray(b.pk_ratio, float))
    sel = der[le] & np.asarray(b.pk_has_deriv, bool)[pe]
    pe, le, ratio = pe[sel], le[sel], ratio[sel]
    if not len(le):
        return out
    # their flows, live after the context date, each discounted on its leg's curve
    lo, hi = a['cf_lo'][le], a['cf_lo'][le + 1]
    nf = hi - lo
    fe = np.repeat(np.arange(len(le)), nf)                  # entry of each flow
    fi = np.repeat(lo - (np.cumsum(nf) - nf), nf) + np.arange(int(nf.sum()))
    dts = np.asarray(a['cf_date'])[fi]
    live = dts > date
    fe, fi, dts = fe[live], fi[live], dts[live]
    curve = disc[le[fe]]
    key = curve.astype(np.int64) * 10_000_000 + dts.astype(np.int64)
    uk, inv = np.unique(key, return_inverse=True)
    dfu = np.array([float(ctx.df(int(k // 10_000_000), max(int(k % 10_000_000) - date, 0) / 365.0))
                    for k in uk])
    df = dfu[inv]
    acc = np.asarray(a['cf_accrual_period'])[fi]
    nom = np.asarray(a['cf_nominal'])[fi]
    amt = np.asarray(a['cf_amount'])[fi]
    kind = np.asarray(a['cf_kind'])[fi]
    w = fx[lccy[le[fe]]] * ratio[fe] * df
    E = len(le)
    ann = np.bincount(fe, np.where(acc != 0.0, np.abs(acc * nom) * w, 0.0), minlength=E)
    deliver = np.bincount(fe, np.where(kind == FIXED, np.abs(amt) * w, 0.0), minlength=E)
    has_fixed = np.bincount(fe, kind == FIXED, minlength=E) > 0
    has_float = np.bincount(fe, kind == FLOAT, minlength=E) > 0
    paid = np.bincount(fe, nom < 0.0, minlength=E) > 0
    is_rep = lccy[le] == rep
    tp = ty[pe]
    # IRS: the fixed leg's annuity
    m = (tp == DERIV_IRS) & has_fixed & (ann > 0)
    irs = np.zeros(n)
    np.maximum.at(irs, pe[m], ann[m])
    # XCCY: the paid floating leg's annuity, else the received one
    xp, xr = np.zeros(n), np.zeros(n)
    m = (tp == DERIV_XCCY) & has_float
    np.maximum.at(xp, pe[m & paid], ann[m & paid])
    np.maximum.at(xr, pe[m & ~paid], ann[m & ~paid])
    xccy = np.where(xp > 0, xp, xr)
    # FX forward: the reporting currency's delivered amount, else the larger
    fr, fa = np.zeros(n), np.zeros(n)
    m = tp == DERIV_FXFWD
    np.maximum.at(fr, pe[m & is_rep], deliver[m & is_rep])
    np.maximum.at(fa, pe[m], deliver[m])
    fxv = np.where(fr > 0, fr, fa)
    out = np.where(ty == DERIV_FXFWD, st.fx_cost * fxv,
                   np.where(ty == DERIV_XCCY, getattr(st, 'xccy_cost_bp_yr', 0.5) * 1e-4 * xccy,
                            np.where(ty == DERIV_IRS, st.swap_cost_bp_yr * 1e-4 * irs, 0.0)))
    return out


def deriv_only(book):
    """[npkg] bool: packages whose legs are all derivative (swaps, FX forwards): struck at
    off-mid terms when bought, their bid-offer settled through margin (third review)."""
    n = book.npkg
    if getattr(book, 'kind', 'legs') != 'legs' or n == 0:
        return np.zeros(n, bool)
    der = np.asarray(book.lg_deriv, bool)[np.asarray(book.pk_leg)]
    pe = np.repeat(np.arange(n), np.diff(book.pk_lo))
    cash_legs = np.bincount(pe, ~der, minlength=n)
    return (cash_legs == 0) & np.asarray(book.pk_has_deriv, bool)


def expected_ladder(att, ctx, edges, C):
    """Cumulative expected receipts per package by bucket (months from the context date,
    ``edges``), by currency, local: [npkg, C, B].  Fixed amounts as scheduled; floating
    coupons fixed on or before the date from the fixing table, later ones forward-projected on
    the context's projection curve (no look-ahead)."""
    from ..scenariolib import curves
    b = att.book
    B = len(edges)
    out = np.zeros((b.npkg, C, B))
    if b.npkg == 0:
        return out
    if b.kind == 'flows':
        # the supplier's expectation as of the node, never the realised path (no look-ahead)
        from ..assetlib.flowbook import expected
        m0 = int(ctx.as_of)
        R = expected(b, m0)
        for k, e in enumerate(edges):
            hi = min(m0 + int(e), R.shape[1])
            s = R[:, m0:hi].sum(axis=1) if hi > m0 else np.zeros(b.npkg)
            out[np.arange(b.npkg), att.lg_ccy, k] = s
        return out
    a = b.a
    date = int(ctx.date)
    cache = _cache(b)
    leg = cache.get('flow_leg')
    if leg is None:
        leg = cache['flow_leg'] = np.repeat(np.arange(b.nleg), np.diff(a['cf_lo']))
    live = a['cf_date'] > date
    q = np.nonzero(live)[0]
    if not len(q):
        return out
    leg = leg[q]
    amt = a['cf_amount'][q].copy()
    fl = a['cf_kind'][q] == 1
    if fl.any():
        fq = q[fl]
        lf = leg[fl]
        fixd = a['cf_fixing_date'][fq]
        F = np.empty(len(fq))
        known = fixd <= date
        if known.any():
            ix = att.sa['lg_index'][lf[known]]
            off = fixd[known] - ctx.fix_base
            fix = np.asarray(ctx.fix)
            ok = (off >= 0) & (off < fix.shape[1])
            vals = np.where(ok, fix[ix, np.clip(off, 0, fix.shape[1] - 1)], np.nan)
            F[known] = np.nan_to_num(vals)
        fut = ~known
        if fut.any():
            proj = att.sa['lg_proj'][lf[fut]]
            t1 = (a['cf_index_start'][fq[fut]] - date) / 365.0
            t2 = (a['cf_index_end'][fq[fut]] - date) / 365.0
            zr = np.asarray(ctx.zero)
            grid = np.asarray(ctx.grid)
            interp = 'linear_zero' if ctx.interp == 0 else 'loglinear_df'
            Ff = np.empty(fut.sum())
            for c in np.unique(proj):
                m = proj == c
                l1 = curves.lnp(grid, zr[c], np.maximum(t1[m], 0.0), interp)
                l2 = curves.lnp(grid, zr[c], t2[m], interp)
                Ff[m] = np.expm1(l1 - l2) / a['cf_index_tau'][fq[fut]][m]
            F[fut] = Ff
        amt[fl] = ((a['cf_gearing'][fq] * F + a['cf_spread'][fq]) * a['cf_accrual_period'][fq]
                   * a['cf_nominal'][fq])
    mo = (a['cf_month'][q] - int(ctx.as_of) + 1)            # months from the node
    bk = np.searchsorted(np.asarray(edges), mo, side='left')
    ok = bk < B
    lad_leg = np.bincount(leg[ok] * B + bk[ok], amt[ok], minlength=b.nleg * B).reshape(b.nleg, B)
    lad_leg = np.cumsum(lad_leg, axis=1)
    ccy = att.lg_ccy
    pe, le = _pkg_entries(b)
    np.add.at(out, (pe, ccy[le]), b.pk_ratio[:, None] * lad_leg[le])
    return out


def unit_table(att, uv, ctx, st: Settings, *, issuers=None, t=0, q=None, free=None,
               cohort=-1, dvd=None, haircut=None, eligible=None, months=None, wcf=None,
               cost_deriv=None):
    """One unit table (SimpleNamespace of arrays) for the packages of ``att`` valued at
    ``ctx`` with ``uv`` (UnitValues with risk on the plan's columns).  ``dvd`` [n, S]: change
    of each unit's derivative value under each named stress; ``wcf`` [n]: each unit's expected
    cash flow in the buffer's window (reporting; the cash-flow bracket, ``DecisionInputs.window``)."""
    b = att.book
    n = b.npkg
    C = len(ctx.info.currencies)
    J = st.J
    issuers = issuers or IssuerCodes(st.codes)
    fx = np.array([ctx.fx_today(k) for k in range(C)])
    con = b.contracts
    ns = SimpleNamespace()
    ns.n = n
    ns.cohort = np.full(n, int(cohort), dtype=np.int64)
    ns.row = np.arange(n, dtype=np.int64)
    org = np.asarray(b.pk_origin)
    ns.origin_cohort = org[:, 0].astype(np.int64) if n else np.zeros(0, np.int64)
    ns.origin_row = org[:, 1].astype(np.int64) if n else np.zeros(0, np.int64)
    ns.q = np.zeros(n) if q is None else np.asarray(q, float)
    ns.free = (np.abs(ns.q) if free is None else np.asarray(free, float))
    ns.ccy = np.asarray(att.pk_ccy, dtype=np.int64)
    ac = attr_codes(b, st, issuers)
    ns.issuer_name = ac['issuer']
    ns.issuer = np.full(n, -1, dtype=np.int64)          # set per decision (code_issuers)
    ns.rating, ns.sector, ns.kind = ac['rating'], ac['sector'], ac['kind']
    ns.deriv = np.asarray(b.pk_has_deriv, dtype=bool) & (ns.kind != KIND_CASH)
    ns.netting = np.asarray(att.pk_netting, dtype=np.int64)
    last = np.asarray(b.pk_last_month) if n else np.zeros(0, np.int64)
    if b.kind == 'flows' and n:
        last = b.expected_last(int(ctx.as_of))      # as of the node (core change 3, ABS-3)
    ns.last = last
    ns.tenor = np.maximum(last - int(ctx.as_of) + 1, 0)
    ns.v = np.asarray(uv.pv, float)
    # cash-instrument part in the settlement (package) currency
    ns.vcash = np.asarray(uv.pvc, float) / fx[ns.ccy] if n else np.zeros(0)
    lv = np.asarray(uv.lv, float)
    vccy = np.zeros((n, C))
    pe, le = _pkg_entries(b)
    ke = np.asarray(att.lg_ccy)[le]
    np.add.at(vccy, (pe, ke), b.pk_ratio * lv[le] * fx[ke])
    ns.vccy = vccy
    ns.kr = np.asarray(uv.pk, float)[:, st.kr_cols] if n else np.zeros((0, C * J))
    ns.krd = np.asarray(uv.pkd, float)[:, st.kr_cols] if n else np.zeros((0, C * J))
    ns.lad = expected_ladder(att, ctx, st.edges, C)
    ns.vd = np.asarray(uv.pvd, float)
    # notional of derivative legs (reporting) and carry of cash legs
    notional = deriv_notional(att, fx)
    carry = np.zeros(n)
    if b.kind == 'legs' and n:
        a = b.a
        der = np.asarray(b.lg_deriv)[le]
        cash = ~der
        disc = np.asarray(att.sa['lg_disc'])[le[cash]]
        ten = np.minimum(np.maximum(ns.tenor[pe[cash]] / 12.0, 0.25), 10.0)
        kind = np.asarray(ctx.kind)
        sp = np.asarray(a['lg_zs'])[le[cash]].copy()
        isspr = kind[disc] == 2
        if isspr.any():
            memo = {}
            for i in np.nonzero(isspr)[0]:
                key = (int(disc[i]), float(ten[i]))
                if key not in memo:
                    memo[key] = ctx.zero_rate(key[0], key[1])
                sp[i] += memo[key]
        np.add.at(carry, pe[cash], b.pk_ratio[cash] * lv[le[cash]] * fx[ke[cash]] * sp)
    ns.notional = notional
    ns.carry = carry
    # bid-offer (third review, owner 2026-12-03): cash instruments -- the half-spread on the
    # price (by rating); derivative parts by type (``deriv_cost``: FX points x notional, the
    # cross-currency basis x notional x years, the swap half-spread x DV01); ``cost_deriv``
    # (e.g. the strike's exact cost of a candidate struck off-mid) overrides
    ns.cost_cash = bond_half_spread(b, st) * np.abs(np.asarray(uv.pvc, float)) if n else np.zeros(0)
    cd = deriv_annuity_cost(att, ctx, st) if n else np.zeros(0)
    if cost_deriv is not None:
        o = np.asarray(cost_deriv, float)
        cd = np.where(np.isnan(o), cd, o)
    ns.cost_deriv = cd
    ns.cost = ns.cost_cash + ns.cost_deriv
    ns.deriv_only = deriv_only(b)
    ns.live = (b.pk_last_pay > int(ctx.date)) if n else np.zeros(0, bool)
    S = 0 if dvd is None else np.asarray(dvd).shape[1]
    ns.dvd = np.zeros((n, S)) if dvd is None else np.asarray(dvd, float)
    ns.wcf = np.zeros(n) if wcf is None else np.asarray(wcf, float)
    ns.haircut = np.zeros(n) if haircut is None else np.broadcast_to(np.asarray(haircut, float), (n,)).copy()
    ns.eligible = np.ones(n, bool) if eligible is None else np.asarray(eligible, bool)
    ns.lot = np.zeros(n)
    ns.min = np.zeros(n)
    ns.months = months
    return ns


def empty_held(like):
    """A unit table of no held units with the columns (and column shapes) of ``like`` (the
    decision's candidate table) plus the held-only ones: a decision on an empty book (every
    unit sold or matured; a funding trial below its answer)."""
    out = SimpleNamespace(n=0)
    for k, v in vars(like).items():
        if isinstance(v, np.ndarray):
            out.__dict__[k] = v[:0]
    zi = np.zeros(0, np.int64)
    for k in ('cohort', 'row', 'origin_cohort', 'origin_row'):
        out.__dict__.setdefault(k, zi)
    for k in ('q', 'free', 'haircut', 'wcf'):
        out.__dict__.setdefault(k, np.zeros(0))
    return out


def stack(tables, canonical=False):
    """Rows of several unit tables (the cohorts held) as one table.  ``canonical``: rows in
    the order of their stable origin ids, so that the decision (and every sum it forms) does
    not depend on how the held units are blocked into cohorts (merging)."""
    tables = [x for x in tables if x.n]
    if not tables:
        return None
    out = SimpleNamespace(n=sum(x.n for x in tables))
    for k, v in vars(tables[0]).items():
        if k in ('n', 'months'):
            continue
        out.__dict__[k] = np.concatenate([getattr(x, k) for x in tables])
    if canonical:
        o = np.lexsort((out.origin_row, out.origin_cohort))
        for k, v in list(out.__dict__.items()):
            if k != 'n' and isinstance(v, np.ndarray) and len(v) == out.n:
                out.__dict__[k] = v[o]
    return out


@dataclass(eq=False)
class DecisionInputs:
    """Everything a strategy reads at one decision (framework-neutral).

    **The floor contract.**  ``cash`` is cash by currency after the month's margin call on
    the held positions.  ``floor`` is the minimum liquidity after the plan (reporting
    currency, every currency's cash at ``fx``), **excluding** the buffer.  The buffer comes on
    top and is always that of the **post-plan** positions (``post_buffer``):

    * with ``window`` (the cash-flow bracket; CORE-1 owner's buffer):
      ``max(0, -[window + sum_u wcf_u q_u + min_s agg_s(sum_u dvd_us q_u)])`` -- ``window``
      the constant part of the window's cash flows (minus the liability payments), ``wcf``
      each unit's expected cash flow in the window, ``dvd`` [n, S] each unit's change of
      derivative value under each stress (``stresses``; none: no stress term), ``agg`` net or
      gross by netting set (``buffer_mode``); a gain offsets unless ``cap_gains``;
    * without ``window``, with stress columns: the stressed margin alone,
      ``max(0, -min_s agg_s)``;
    * with neither: the fixed ``buffer`` (outside the core).

    Every strategy leaves liquidity >= floor + buffer
    after the plan when the free units allow it, selling as needed; when they cannot, it sells
    every free unit that raises cash and reports the remaining gap in
    ``plan.diagnostics['floor_gap']`` (``liquidity_after``).  No strategy applies another
    cash floor."""
    as_of: int                           # model month of the decision (its close)
    held: object                         # unit table of the held units (or None)
    cand: object                         # unit table of the candidate pool
    cash: np.ndarray                     # [C] local, after the month's margin call on held units
    fx: np.ndarray                       # [C] value today of one unit, reporting
    liab_value_ccy: np.ndarray           # [C] reporting
    liab_kr: np.ndarray                  # [C*J] reporting per bp
    liab_lad: np.ndarray                 # [C, B] cumulative expected outflows, local
    floor: float = 0.0                   # minimum liquidity after the plan, excluding the buffer
    buffer: float = 0.0                  # fixed buffer: no stress columns and no window
    buffer_mode: str = 'net'             # 'net' | 'gross' (stressed buffer by netting set)
    window: object = None                # cash-flow bracket: constant part of the window's
                                         # cash flows (reporting; None: no bracket)
    cap_gains: bool = False              # bracket: a stressed gain counts as 0
    purchase_gains: bool = True          # third review F3: a PURCHASED unit's stressed gain
                                         # reduces the buffer (default; False -- the clip, a
                                         # setting: each candidate's column enters as
                                         # min(0, dvd), losses in full)
    collateral_received: float = 0.0     # cash collateral held from counterparties after the
                                         # month's call (reporting; turnover's free cash)
    sweep_cost: float = 0.0              # liquidity values foreign cash at fx x (1 - cost)
                                         # (the model's sweep rate; 0: at fx)
    stresses: tuple = ()                 # names of the stresses in ``dvd`` columns
    currencies: tuple = ()
    keys: tuple = ('2y', '5y', '10y', '20y', '30y')
    settings: object = None
    reporting: int = 0                   # index of the reporting currency (fx = 1)

    def __post_init__(self):
        code_issuers([self.held, self.cand], self.settings.codes if self.settings is not None
                     else Codes())


def cand_dvd(inp: DecisionInputs):
    """[n_cand, S]: the candidates' stress columns as the buffer reads them -- gains of
    units bought at the decision count only with ``purchase_gains`` (third review F3: the
    optimiser otherwise buys derivatives that gain under every named stress to cancel the
    buffer); losses always count in full."""
    d = np.asarray(inp.cand.dvd, float)
    return d if inp.purchase_gains else np.minimum(d, 0.0)


def to_mandate_objects(inp: DecisionInputs):
    """The decision inputs in the shapes ``almcore.mandate`` reads (Holdings, Candidates,
    LiabTarget, DecisionMarket of the X-OPT2 layer), by duck typing."""
    from ..mandate.state import Holdings, LiabTarget, DecisionMarket
    h, c = inp.held, inp.cand
    C = len(inp.fx)

    def ev(x):
        return SimpleNamespace(v=x.v, vcash=x.vcash, vccy=x.vccy, kr=x.kr, krd=x.krd, lad=x.lad,
                               carry=x.carry, vd=x.vd, notional=x.notional, cost=x.cost,
                               live=x.live, dvd=x.dvd, haircut=x.haircut,
                               wcf=getattr(x, 'wcf', np.zeros(len(x.v))),
                               cost_cash=getattr(x, 'cost_cash', x.cost),
                               cost_deriv=getattr(x, 'cost_deriv', np.zeros(len(x.v))),
                               deriv_only=getattr(x, 'deriv_only', np.zeros(len(x.v), bool)))

    def attrs(x):
        return dict(issuer=x.issuer, rating=x.rating, sector=x.sector, ccy=x.ccy,
                    deriv=x.deriv, netting=x.netting, kind=x.kind, last=x.last,
                    origin_cohort=getattr(x, 'origin_cohort', x.cohort),
                    origin_row=getattr(x, 'origin_row', x.row))
    if h is None:
        B = c.lad.shape[2]
        z = np.zeros(0)
        zi = np.zeros(0, np.int64)
        h = SimpleNamespace(n=0, cohort=zi, row=zi, q=z, free=z, v=z, vcash=z,
                            vccy=np.zeros((0, C)), kr=np.zeros((0, c.kr.shape[1])),
                            krd=np.zeros((0, c.kr.shape[1])), lad=np.zeros((0, C, B)), carry=z,
                            vd=z, notional=z, cost=z, live=np.zeros(0, bool),
                            dvd=np.zeros((0, c.dvd.shape[1])), haircut=z, wcf=z, cost_cash=z,
                            cost_deriv=z, deriv_only=np.zeros(0, bool), issuer=zi,
                            rating=zi,
                            sector=zi, ccy=zi, deriv=np.zeros(0, bool), netting=zi, kind=zi,
                            last=zi)
    state = Holdings(cohort=h.cohort, row=h.row, q=h.q, free=h.free, ev=ev(h), attrs=attrs(h),
                     cash=np.asarray(inp.cash, float))
    cand_attrs = attrs(c)
    cand_attrs.update(lot=c.lot, min=c.min)
    cev = ev(c)
    cev.dvd = cand_dvd(inp)
    cev.live = c.live & c.eligible
    cands = SimpleNamespace(book=SimpleNamespace(u_tenor=c.tenor), ev=cev, attrs=cand_attrs,
                            tiehash=_tiehash(c), idkey=_idkey(c))
    liab = LiabTarget(value_ccy=np.asarray(inp.liab_value_ccy, float),
                      kr=np.asarray(inp.liab_kr, float), lad=np.asarray(inp.liab_lad, float))
    # the floor contract: floor (excluding the buffer), fixed buffer, its mode
    liab.floor, liab.buffer, liab.buffer_mode = float(inp.floor), float(inp.buffer), inp.buffer_mode
    liab.window = None if inp.window is None else float(inp.window)
    liab.cap_gains = bool(inp.cap_gains)
    liab.sweep_cost = float(inp.sweep_cost)
    liab.collateral_received = float(inp.collateral_received)
    mkt = DecisionMarket(as_of=int(inp.as_of), fx=np.asarray(inp.fx, float))
    mkt.reporting, mkt.currencies = int(inp.reporting), tuple(inp.currencies)
    return state, cands, liab, mkt


def post_units(inp: DecisionInputs, plan):
    """(held units after the plan's sales [n_held], candidate units bought [n_cand])."""
    h = inp.held
    q = np.zeros(0) if h is None else np.asarray(h.q, float).copy()
    if h is not None and len(plan.sell_units):
        key = {(int(c), int(r)): i for i, (c, r) in enumerate(zip(h.cohort, h.row))}
        for c, r, d in zip(plan.sell_cohort, plan.sell_row, plan.sell_dq):
            q[key[(int(c), int(r))]] += d
    b = np.zeros(inp.cand.n)
    if len(plan.buy_rows):
        pos = np.searchsorted(inp.cand.row, plan.buy_rows)
        np.add.at(b, pos, plan.buy_units)
    return q, b


def post_buffer(inp: DecisionInputs, q_held, q_cand):
    """The buffer of positions (units of the held and candidate tables) as the floor contract
    defines it (``DecisionInputs``): the cash-flow bracket with ``window``, else the stressed
    margin under the named stresses ([S, netting] changes reduced by ``buffer_mode``), else
    the fixed ``inp.buffer``."""
    from . import csa, buffers
    tabs = [(x, u) for x, u in ((inp.held, q_held), (inp.cand, q_cand)) if x is not None and x.n]
    S = tabs[0][0].dvd.shape[1] if tabs else 0
    d = None
    if S:
        NS = max(int(np.max(x.netting, initial=-1)) for x, _ in tabs) + 1
        d = np.zeros((S, max(NS, 1)))
        for x, u in tabs:
            ok = x.netting >= 0
            dv = cand_dvd(inp) if x is inp.cand else x.dvd
            for k in range(S):
                d[k] += np.bincount(x.netting[ok], u[ok] * dv[ok, k], minlength=d.shape[1])
    if inp.window is not None:
        cf = float(inp.window) + sum(float(np.asarray(u, float) @ getattr(x, 'wcf', np.zeros(x.n)))
                                     for x, u in tabs)
        return buffers.bracket([cf], d, inp.buffer_mode, inp.cap_gains)
    if d is None:
        return float(inp.buffer)
    return csa.buffer(d, inp.buffer_mode)


def post_bracket(inp: DecisionInputs, q_held, q_cand):
    """(slack, worst stress index) of the buffer's bracket of positions: ``slack`` = the
    bracket's argument when positive (the window's flows + the worst stressed change; the
    buffer is 0 until that much relief is given up), 0 when it binds; the index of the named
    stress that is worst (None without stresses).  Without a window the stressed margin alone
    (no cash flows); (0, None) with neither."""
    from . import buffers
    tabs = [(x, u) for x, u in ((inp.held, q_held), (inp.cand, q_cand)) if x is not None and x.n]
    S = tabs[0][0].dvd.shape[1] if tabs else 0
    if inp.window is None and not S:
        return 0.0, None
    # the stressed margin alone (no window): the bracket with no cash flows
    cf = 0.0 if inp.window is None else float(inp.window) + sum(
        float(np.asarray(u, float) @ getattr(x, 'wcf', np.zeros(x.n))) for x, u in tabs)
    worst, k = 0.0, None
    if S:
        NS = max(int(np.max(x.netting, initial=-1)) for x, _ in tabs) + 1
        d = np.zeros((S, max(NS, 1)))
        for x, u in tabs:
            ok = x.netting >= 0
            dv = cand_dvd(inp) if x is inp.cand else x.dvd
            for j in range(S):
                d[j] += np.bincount(x.netting[ok], u[ok] * dv[ok, j], minlength=d.shape[1])
        vc = buffers.value_change(d, inp.buffer_mode)
        k = int(np.argmin(vc))
        worst = float(vc[k])
        if inp.cap_gains:
            worst = min(0.0, worst)
    return max(0.0, cf + worst), k


stressed_buffer = post_buffer            # the earlier name


def liquidity(inp: DecisionInputs, cash):
    """Reporting liquidity of cash by currency: the reporting currency at par, foreign cash
    at fx x (1 - sweep_cost) (a negative foreign balance bought at fx x (1 + sweep_cost))."""
    x = np.asarray(cash, float) * np.asarray(inp.fx, float)
    c = float(inp.sweep_cost)
    rep = int(inp.reporting)
    adj = np.where(x > 0, 1.0 - c, 1.0 + c)
    adj[rep] = 1.0
    return float(x @ adj)


def liquidity_after(inp: DecisionInputs, plan):
    """The floor contract checked on a plan: liquidity after it (cash by currency at fx,
    reporting; foreign cash at the sweep rate when ``sweep_cost``), the buffer of the post-plan
    positions, floor + buffer, and the gap (> 0: the plan leaves less than floor + buffer)."""
    liq = liquidity(inp, np.asarray(inp.cash, float) + np.asarray(plan.cash_delta, float))
    buf = post_buffer(inp, *post_units(inp, plan))
    need = float(inp.floor) + buf
    return dict(liquidity=liq, buffer=buf, required=need, gap=max(0.0, need - liq))


def plan_from_units(inp: DecisionInputs, buy=None, sell=None, *, status='custom',
                    method='custom', diagnostics=None):
    """A TradePlan from units -- the one thing a strategy has to decide (eighth check: writing a
    strategy meant filling twenty TradePlan fields consistently with the unit tables).
    ``buy`` [n_cand]: units of each candidate bought (>= 0); ``sell`` [n_held]: units of each
    held unit sold (>= 0, reducing |q|, at most ``free``).  Prices, settlement cash, currency,
    the bid-offer cost (``cost``, local) and the cash change are taken from the unit tables;
    ``diagnostics`` gains ``buffer_after`` (the post-plan buffer, which the model holds after
    the decision) and ``floor_gap`` (the floor contract checked on the plan,
    ``liquidity_after``).  No FX conversion: a purchase settles in its own currency."""
    from .tradeplan import TradePlan
    c, h = inp.cand, inp.held
    C = len(inp.fx)
    fx = np.asarray(inp.fx, float)
    from .plancheck import PlanError, TOL
    nh = 0 if h is None else h.n
    bu = np.zeros(c.n) if buy is None else np.asarray(buy, float)
    su = np.zeros(nh) if sell is None else np.asarray(sell, float)
    # tenth check m-1: lengths and numbers checked here, not left to numpy (a short vector
    # was accepted, NaN dropped); the model names the strategy, run and month (Decision.plan)
    if bu.shape != (c.n,):
        raise PlanError(f'plan_from_units: buy has shape {bu.shape}, the candidates {c.n} rows')
    if su.shape != (nh,):
        raise PlanError(f'plan_from_units: sell has shape {su.shape}, the held units {nh} rows')
    for name, x in (('buy', bu), ('sell', su)):
        if not np.all(np.isfinite(x)):
            i = int(np.nonzero(~np.isfinite(x))[0][0])
            raise PlanError(f'plan_from_units: {name}[{i}] = {x[i]!r} is not finite')
        if (x < 0).any():
            i = int(np.nonzero(x < 0)[0][0])
            raise PlanError(f'plan_from_units: {name}[{i}] = {x[i]} < 0 (units bought and sold '
                            'are >= 0)')
    if nh and (su - np.asarray(h.free, float) > TOL * np.maximum(1.0, np.abs(h.free))).any():
        i = int(np.nonzero(su - np.asarray(h.free, float) > TOL * np.maximum(1.0, np.abs(h.free)))[0][0])
        raise PlanError(f'plan_from_units: sell[{i}] = {su[i]} exceeds the free units {h.free[i]}')
    bi = np.nonzero(bu > 0)[0]
    si = np.nonzero(su > 0)[0]
    cost = np.zeros(C)
    delta = np.zeros(C)
    # a purchase pays its cash part's bid-offer as a fee; its derivative part is struck off-mid
    # and the bid-offer is posted through the margin on the day-one value (as the optimiser
    # and the rule book it; ninth check M1: the whole cost was charged, the derivative's twice)
    np.add.at(cost, c.ccy[bi], bu[bi] * c.cost_cash[bi] / fx[c.ccy[bi]])
    np.add.at(delta, c.ccy[bi], -bu[bi] * (c.vcash[bi] + c.cost_deriv[bi] / fx[c.ccy[bi]]))
    if len(si):
        sg = np.sign(h.q[si])
        np.add.at(cost, h.ccy[si], su[si] * h.cost[si] / fx[h.ccy[si]])
        np.add.at(delta, h.ccy[si], su[si] * sg * h.vcash[si] * (1.0 - h.haircut[si]))
    delta -= cost
    zi = np.zeros(0, np.int64)
    pl = TradePlan(as_of=int(inp.as_of), status=status, method=method, ncur=C,
                   buy_rows=c.row[bi], buy_units=bu[bi], buy_price=c.v[bi],
                   buy_cash=c.vcash[bi], buy_ccy=c.ccy[bi],
                   sell_cohort=h.cohort[si] if len(si) else zi,
                   sell_row=h.row[si] if len(si) else zi, sell_units=su[si],
                   sell_dq=-np.sign(h.q[si]) * su[si] if len(si) else np.zeros(0),
                   sell_price=h.v[si] if len(si) else np.zeros(0),
                   sell_cash=h.vcash[si] if len(si) else np.zeros(0),
                   sell_ccy=h.ccy[si] if len(si) else zi,
                   fx_from=zi, fx_to=zi, fx_amount=np.zeros(0), fx_rate=np.zeros(0),
                   fx_cost_rate=0.0, cost=cost, cash_delta=delta,
                   diagnostics=dict(diagnostics or {}))
    chk = liquidity_after(inp, pl)
    pl.diagnostics.update(buffer_after=chk['buffer'], floor_gap=chk['gap'])
    return pl


def _idkey(c):
    """Stable key in [0, 1) of each candidate's identity (issuer, kind, currency, term,
    netting set, pool row) -- no value enters it, so the last bit of an input cannot change it
    (the lexicographic tie-break's key; CORE-1, sixth check)."""
    import zlib
    iss = np.array([zlib.crc32(str(n).encode()) for n in c.issuer_name], dtype=np.int64) \
        if hasattr(c, 'issuer_name') else np.asarray(c.issuer, np.int64)
    cols = [iss, c.kind, c.ccy, c.tenor, c.netting, c.row]
    hv = np.zeros(c.n, dtype=np.uint64)
    for x in cols:
        x = np.asarray(x).astype(np.int64).view(np.uint64)
        hv = (hv ^ x) * np.uint64(1099511628211)
        hv ^= hv >> np.uint64(29)
    return (hv >> np.uint64(11)).astype(np.float64) / float(1 << 53)


def _tiehash(c):
    """Deterministic hash in [0, 1) of each candidate's terms (not its position)."""
    import zlib
    iss = np.array([zlib.crc32(str(n).encode()) for n in c.issuer_name], dtype=np.int64) \
        if hasattr(c, 'issuer_name') else c.issuer
    cols = [iss, c.kind, c.ccy, c.tenor, c.netting, np.round(c.v * 1e6).astype(np.int64),
            np.round(c.carry * 1e9).astype(np.int64)]
    hv = np.zeros(c.n, dtype=np.uint64)
    for x in cols:
        x = np.asarray(x).astype(np.int64).view(np.uint64)
        hv = (hv ^ x) * np.uint64(1099511628211)
        hv ^= hv >> np.uint64(29)
    return (hv >> np.uint64(11)).astype(np.float64) / float(1 << 53)
