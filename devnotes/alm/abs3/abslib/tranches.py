"""Tranche flows as leg books valued by the core's leg kernel.

At a node v = N0 + a a tranche's expected cash (the waterfall's interest paid and principal
paid in the deal's months w > a, per unit of the tranche's original face) is two legs of FIXED
dated flows -- interest and principal -- of one package, paid at node ``N0 + w`` (the close of
core month N0 + w - 1), discounted on the tranche's role with its z-spread
(``assetlib.dated_book``).  Value = ``assetlib.values`` at the node's context; the same book on
a shocked context gives the value with the flows held, and the flows re-projected under the
shock (prepayment reacts to rates) on the shocked context give the prepayment-adjusted risk.

Conventions (stated in INTERFACES):
* **defaults and losses** are in the flows: the loan model's expected defaults, recoveries
  after the lag and the waterfall's write-downs reduce the cash the tranche receives; nothing
  is deducted again in the spread.
* **spread**: ``zs`` is calibrated once, at the deal's first node (its cut-off: the opening
  for an opening deal, the issue for a candidate), so that the value equals the price, and is
  then held.  Mode 'bucket' (default) discounts on the rating's credit role of the core, so the
  value follows the scenario's spread bucket after the calibration; 'held' discounts on OIS
  with the whole spread calibrated and held.
"""
import numpy as np

from almcore import assetlib, solverlib


def contracts(deal_id, names, ratings, tp):
    """FlowBook / leg-book contract of each tranche (names on the book, as every asset's)."""
    return [dict(type='FLOWS', family=tp['family'], label=f'ABS {deal_id} {n}',
                 issuer=f'SPV{deal_id}', rating=r, sector=tp['sector'],
                 liq_rank=tp['liq_rank'][r], half_spread=tp['half_spread'][r],
                 deal=int(deal_id), tranche=j, supply_key=(int(deal_id), j))
            for j, (n, r) in enumerate(zip(names, ratings))]


def disc_roles(ratings, tp, mode):
    if mode == 'bucket':
        return [tp['role'][r] for r in ratings]
    if mode == 'held':
        return [tp['ois_role']] * len(ratings)
    raise ValueError(f'spread mode {mode!r}')


def book(cons, conv, info, N0, a, cash_int, cash_prin, roles, zs, ccy='USD'):
    """Leg book [package per tranche: interest leg, principal leg] of the flows in the deal's
    months w > a (``cash_int`` / ``cash_prin`` [ntr, NW] per unit of original face)."""
    ntr, nw = cash_int.shape
    w = np.arange(a + 1, nw)
    dates = np.array([info.node_date(N0 + int(x)) for x in w], dtype=np.int64)
    leg_pkg, lccy, ldisc, lzs, lo, cd, ca = [], [], [], [], [0], [], []
    for j in range(ntr):
        for row in (cash_int[j, a + 1:], cash_prin[j, a + 1:]):
            nz = np.nonzero(row)[0]
            leg_pkg.append(j); lccy.append(ccy); ldisc.append(roles[j]); lzs.append(float(zs[j]))
            cd.append(dates[nz]); ca.append(row[nz])
            lo.append(lo[-1] + len(nz))
    return assetlib.dated_book(cons, conv, leg_pkg=leg_pkg, ccy=lccy, disc=ldisc, zs=lzs,
                               cf_lo=lo, cf_date=np.concatenate(cd), cf_amount=np.concatenate(ca))


def value(bk, info, ctx):
    """Value per unit of each package at ``ctx`` (local currency = the context's reporting)."""
    att = assetlib.attach(bk, info)
    return np.asarray(assetlib.values(att, ctx).lv, float).reshape(-1, 2).sum(axis=1)


def calibrate(cons, conv, info, N0, a, cash_int, cash_prin, roles, ctx, price, xtol=1e-12):
    """Z-spreads [ntr] at which the leg kernel values the flows at ``price`` (per unit of
    original face) at ``ctx``: Brent (``solverlib.root``) per tranche on [-5 %, 50 %]."""
    ntr = cash_int.shape[0]
    out = np.zeros(ntr)
    for j in range(ntr):
        if not np.any(cash_int[j, a + 1:]) and not np.any(cash_prin[j, a + 1:]):
            continue
        sub = (cons[j:j + 1], conv, info, N0, a, cash_int[j:j + 1], cash_prin[j:j + 1],
               roles[j:j + 1])

        def f(z):
            return float(value(book(*sub, np.array([z])), info, ctx)[0]) - float(price[j])
        r = solverlib.root(f, -0.05, 0.5, xtol=xtol)
        if r.status != 'converged':
            raise ValueError(f'tranche {cons[j]["label"]}: no z-spread prices it at '
                             f'{price[j]} ({r.status})')
        out[j] = r.x
    return out
