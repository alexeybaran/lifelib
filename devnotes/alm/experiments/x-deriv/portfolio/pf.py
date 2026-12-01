"""portfoliolib stand-in: stateless array helpers the portfolio Cells call (no state, no cache).

Conventions: units are per *package* (a tradable unit with fixed leg ratios); a derivative-only
package may be held in negative units (a short receiver swap is a payer).  Trade cash settles
per leg currency at the leg's value; package values are in USD (reporting); EUR cash is
valued at the value-today rate ``fxv`` (USD.OIS / EUR.USDcsa parity), and FX conversions are
booked at that rate with a proportional cost.
"""
import numpy as np

from xd import legbook

C = 2          # currencies: USD, EUR
NS = 2         # netting sets: 0 = CPTY1 (asset-level hedges), 1 = CPTY2 (portfolio hedges)
KR_USD = slice(0, 5)


def receipts(book, path):
    """R[leg, month] on the path, months 0..T-1 of the run (leg currency, per unit of leg)."""
    return legbook.receipts(book, path.fixings, 0, path.T)


def valuation(book, market, sh):
    """Per unit: legs (local), packages (USD) in total, derivative part and cash part."""
    J = sh.nj
    lv, lk, pv, pk = legbook.value_risk(book, market, sh)
    mk = market.kernel()
    scr, _ = legbook.scratch(J)
    out = dict(lv=lv, lk=lk, pv=pv, pk=pk)
    for name, ratio in (("d", book.pk_deriv_ratio), ("c", book.pk_cash_ratio)):
        v = np.zeros(book.npkg)
        k = np.zeros((book.npkg, J))
        legbook.legkern.pkg_value_risk(book.pk_lo, book.pk_leg, ratio, book.kbook, mk, sh, lv, lk,
                                       0, book.npkg, True, v, k, scr)
        out["pv" + name] = v
        out["pk" + name] = k
    return out


def leg_units(book, q):
    """Units of each leg held for package units q (pk_leg is the identity in prepared books)."""
    u = np.zeros(book.nleg)
    for p in range(book.npkg):
        sl = slice(book.pk_lo[p], book.pk_lo[p + 1])
        u[book.pk_leg[sl]] += q[p] * book.pk_ratio[sl]
    return u


def by_ccy(book, leg_amounts):
    return np.bincount(book.a["lg_ccy"], weights=leg_amounts, minlength=C)


def receipts_ccy(book, R, q, t):
    if t >= R.shape[1]:
        return np.zeros(C)
    return by_ccy(book, leg_units(book, q) * R[:, t])


def trade_cash(book, dq, val):
    """Cash by currency for buying dq units (negative = sale) at the legs' values."""
    return -by_ccy(book, leg_units(book, dq) * val["lv"])


def mtm_ns(book, q, val):
    out = np.zeros(NS)
    for p in range(book.npkg):
        ns = book.pk_netting[p]
        if ns >= 0:
            out[ns] += q[p] * val["pvd"][p]
    return out


def apply(prev, dq, books, as_of):
    """qty(t) = qty(t-1) + dq with matured packages zeroed; empty cohorts dropped."""
    out = {}
    for d in set(prev) | set(dq):
        b = books[d]
        u = np.zeros(b.npkg)
        if d in prev:
            u = u + prev[d]
        if d in dq:
            u = u + dq[d]
        u[b.pk_last_pay <= as_of] = 0.0
        if np.any(u != 0.0):
            out[d] = u
    return out


def fx_sweep(eur, fxv_eur, cost):
    """Convert the whole EUR balance to USD at the value-today rate with a proportional cost:
    returns (cash change by currency, cost in USD)."""
    usd = eur * fxv_eur
    c = abs(usd) * cost
    return np.array([usd - c, -eur]), c


def priority_sale(q, books, vals, need, cost):
    """Sell cash-instrument value (packages sold whole, at fixed leg ratios) in liquidity rank
    order until ``need`` USD of net liquidity is raised.  Net liquidity of a package unit is
    its cash-part value: its derivative legs are unwound at value and their collateral returned,
    so they raise nothing net.  Returns dq by cohort, net liquidity raised, cost (USD)."""
    order = []
    for d in q:
        b = books[d]
        for p in range(b.npkg):
            pvc = vals[d]["pvc"][p]
            if q[d][p] > 0 and pvc > 0:
                order.append((b.contracts[p].get("liq_rank", 50), d, p))
    order.sort()
    dq = {}
    raised = 0.0
    c = 0.0
    for _, d, p in order:
        if raised >= need:
            break
        lq = vals[d]["pvc"][p] * (1.0 - cost)
        x = min(q[d][p], (need - raised) / lq)
        dq.setdefault(d, np.zeros(books[d].npkg))[p] -= x
        raised += x * lq
        c += x * vals[d]["pvc"][p] * cost
    return dq, raised, c


def conv_leg_value(book, market, lv, units):
    """Flat leg-level USD value (independent of the package kernel): USD legs as is, foreign
    legs at spot parity on their own discount curve."""
    tot = 0.0
    a = book.a
    for l in range(book.nleg):
        if units[l] == 0.0:
            continue
        ccy = a["lg_ccy"][l]
        if ccy == 0:
            f = 1.0
        else:
            f = market.fx_spot[ccy] * market.df(0, market.spot_tau) / market.df(int(a["lg_disc"][l]), market.spot_tau)
        tot += units[l] * lv[l] * f
    return tot


def candidates(path, t):
    """The candidate pool at decision month t, at par: (book, valuation).  The template's
    fixed coupons are affine in the rate, so values at rates 0 and 1 fix every par rate; the
    bond's par coupon prices it at 1 (face), a swap's par rate at 0."""
    tpl = path.templates[t]
    m = path.market(t)
    sh, _ = legbook.shocks(per_ccy=False, basis=False, spread=False, fx=False)
    v0 = legbook.value_risk(legbook.reprice(tpl, [0.0] * tpl.npkg), m, sh, do_risk=False)[2]
    v1 = legbook.value_risk(legbook.reprice(tpl, [1.0] * tpl.npkg), m, sh, do_risk=False)[2]
    target = np.array([1.0] + [0.0] * (tpl.npkg - 1))
    r = (target - v0) / (v1 - v0)
    b = legbook.reprice(tpl, [float(x) for x in r])
    return b, valuation(b, m, path.shocks)
