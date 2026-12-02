"""Unit economics of tradable units (ARCHITECTURE 3, 4.2, 4.6), NumPy, stateless.

A ``Book`` is an immutable set of *legs* and *units*:

* legs: fixed legs (a CSR table of flows per unit of leg, received at the end of month m) and
  floating legs with annual resets and a notional at the end (an FRN; worth exactly its
  notional on a reset date, so a receiver par swap = fixed leg with notional - FRN);
* units: the tradable units, each a fixed-ratio package of legs (``P`` [units x legs]);
  a bond is one leg, a par swap two, an asset swap three, an FX forward two (one per currency).

Per-unit attributes the mandate reads: settlement currency, issuer, rating, sector, derivative
flag, netting set, notional, proportional costs, lot, minimum ticket, creation month.

``evaluate(book, path, a, edges)`` returns everything a decision at as-of month ``a`` needs, per
unit: value (reporting), value of the cash-instrument part in the settlement currency (what a
trade pays), value by currency (FX exposure), key-rate risk per 1 bp in reporting units for
5 keys x currencies (total and derivative part), the cumulative receipts ladder by currency
and bucket (local currency), spread carry, notional, cost.  Work is proportional to live flows.
"""
from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp

from .market import MAXK

J = 5                                    # key rates per currency
RATING_SPREAD = np.array([0.0025, 0.0050, 0.0090, 0.0160])     # AAA, AA, A, BBB
RATING_COST = np.array([0.0005, 0.0008, 0.0012, 0.0020])       # bid-ask, fraction of value
GOV = 0                                  # sector 0 = government


@dataclass(frozen=True)
class Book:
    # legs
    nl: int
    l_ccy: np.ndarray
    l_float: np.ndarray                  # bool
    l_deriv: np.ndarray                  # bool: a derivative leg (collateralised, no trade cash)
    l_spread: np.ndarray
    l_fstart: np.ndarray                 # floating: first reset month
    l_fend: np.ndarray                   # floating: maturity (notional paid at end of month fend-1)
    l_last: np.ndarray                   # last flow month
    f_leg: np.ndarray                    # fixed flows: leg, month, amount (sorted by leg)
    f_m: np.ndarray
    f_amt: np.ndarray
    # units
    nu: int
    P: sp.csr_matrix                     # [nu, nl] leg ratios
    u_ccy: np.ndarray
    u_issuer: np.ndarray                 # -1 for derivatives
    u_rating: np.ndarray
    u_sector: np.ndarray
    u_deriv: np.ndarray                  # bool: all legs derivative (signed holdings allowed)
    u_netting: np.ndarray                # -1 none
    u_notional: np.ndarray               # local currency notional per unit (derivatives)
    u_cost_v: np.ndarray                 # cost as a fraction of |cash value|
    u_cost_n: np.ndarray                 # cost per unit of notional (local)
    u_lot: np.ndarray
    u_min: np.ndarray                    # minimum ticket, units
    u_tenor: np.ndarray                  # months to maturity at creation
    u_created: np.ndarray
    u_last: np.ndarray                   # last flow month of the unit
    u_kind: np.ndarray                   # 0 bond, 1 swap, 2 asset swap, 3 fx forward
    _month_index: dict = field(default_factory=dict, compare=False, repr=False)


# --------------------------------------------------------------------------- construction

def _bond_flows(issue, mat, cpn, freq):
    """Vectorised flows of fixed legs with a notional of 1 at maturity: coupons every ``freq``
    months backwards from ``mat`` while after ``issue``; zero coupon when freq == 0."""
    freq = np.asarray(freq)
    span = mat - issue
    nfl = np.where(freq > 0, np.ceil(span / np.maximum(freq, 1)).astype(np.int64), 1)
    leg = np.repeat(np.arange(len(mat)), nfl)
    start = np.repeat(np.cumsum(nfl) - nfl, nfl)
    j = np.arange(len(leg)) - start                         # 0 = last flow, counting backwards
    m = np.repeat(mat, nfl) - j * np.repeat(np.maximum(freq, 1), nfl)
    amt = np.repeat(cpn * freq / 12.0, nfl)
    amt[j == 0] += 1.0
    # flow received at the end of month m - 1 (time m) -> stored as month m - 1
    order = np.lexsort((m, leg))
    return leg[order], (m - 1)[order], amt[order]


def assemble(legs, units):
    """Build a Book from leg and unit column dicts (see the dataclass for names)."""
    nl = len(legs['ccy'])
    fixed = ~legs['float']
    idx = np.nonzero(fixed)[0]
    fl, fm, fa = _bond_flows(legs['issue'][idx], legs['mat'][idx], legs['cpn'][idx],
                             legs['freq'][idx])
    f_leg = idx[fl]
    last = np.where(fixed, legs['mat'] - 1, legs['mat'] - 1)
    nu = len(units['u_ccy'])
    P = sp.csr_matrix((units['ratio'], (units['row'], units['leg'])), shape=(nu, nl))
    u_last = np.zeros(nu, np.int64)
    np.maximum.at(u_last, units['row'], last[units['leg']])
    u_deriv = np.ones(nu, bool)
    np.logical_and.at(u_deriv, units['row'], legs['deriv'][units['leg']])
    g = units
    return Book(nl=nl, l_ccy=legs['ccy'].astype(np.int64), l_float=legs['float'].astype(bool),
                l_deriv=legs['deriv'].astype(bool), l_spread=legs['spread'].astype(float),
                l_fstart=legs['issue'].astype(np.int64), l_fend=legs['mat'].astype(np.int64),
                l_last=last.astype(np.int64), f_leg=f_leg, f_m=fm, f_amt=fa,
                nu=nu, P=P, u_ccy=g['u_ccy'].astype(np.int64), u_issuer=g['issuer'],
                u_rating=g['rating'], u_sector=g['sector'], u_deriv=u_deriv,
                u_netting=g['netting'], u_notional=g['notional'].astype(float),
                u_cost_v=g['cost_v'].astype(float), u_cost_n=g['cost_n'].astype(float),
                u_lot=g['lot'].astype(float), u_min=g['min'].astype(float),
                u_tenor=g['tenor'].astype(np.int64), u_created=g['created'].astype(np.int64),
                u_last=u_last, u_kind=g['kind'].astype(np.int64))


def take(book, rows):
    """Sub-book of the selected units (and only their legs); a new immutable book."""
    rows = np.asarray(rows, dtype=np.int64)
    Ps = book.P[rows]
    legs_used = np.unique(Ps.indices)
    remap = -np.ones(book.nl, np.int64)
    remap[legs_used] = np.arange(len(legs_used))
    Ps = sp.csr_matrix((Ps.data, remap[Ps.indices], Ps.indptr), shape=(len(rows), len(legs_used)))
    keep = np.isin(book.f_leg, legs_used)
    kw = {}
    for name in ('u_ccy', 'u_issuer', 'u_rating', 'u_sector', 'u_deriv', 'u_netting',
                 'u_notional', 'u_cost_v', 'u_cost_n', 'u_lot', 'u_min', 'u_tenor',
                 'u_created', 'u_last', 'u_kind'):
        kw[name] = getattr(book, name)[rows]
    for name in ('l_ccy', 'l_float', 'l_deriv', 'l_spread', 'l_fstart', 'l_fend', 'l_last'):
        kw[name] = getattr(book, name)[legs_used]
    return Book(nl=len(legs_used), f_leg=remap[book.f_leg[keep]], f_m=book.f_m[keep],
                f_amt=book.f_amt[keep], nu=len(rows), P=Ps, **kw)


# --------------------------------------------------------------------------- generators

class Universe:
    """Issuers (rating, sector, currency, idiosyncratic spread) shared by every pool."""

    def __init__(self, ncur, n_issuers=200, seed=11):
        rng = np.random.default_rng(seed)
        self.ncur = ncur
        n = n_issuers
        self.ccy = rng.integers(0, ncur, n)
        self.rating = rng.choice(4, n, p=[0.15, 0.25, 0.35, 0.25])
        self.sector = rng.integers(1, 6, n)
        self.idio = np.clip(rng.normal(0.0, 0.0015, n), -0.001, 0.004)
        # issuers 0..ncur-1 are the governments of each currency
        for c in range(ncur):
            self.ccy[c] = c
            self.rating[c] = 0
            self.sector[c] = GOV
            self.idio[c] = -RATING_SPREAD[0]
        self.n = n

    def spread(self, i):
        return np.maximum(RATING_SPREAD[self.rating[i]] + self.idio[i], 0.0)


def _new(n):
    return {k: [] for k in n}


def _empty_cols():
    return ({k: [] for k in ('ccy', 'float', 'deriv', 'spread', 'issue', 'mat', 'cpn', 'freq')},
            {k: [] for k in ('row', 'leg', 'ratio', 'u_ccy', 'issuer', 'rating', 'sector',
                             'netting', 'notional', 'cost_v', 'cost_n', 'lot', 'min', 'tenor',
                             'created', 'kind')})


def _cat(cols):
    return {k: (np.concatenate([np.atleast_1d(np.asarray(x)) for x in v]) if len(v) else
                np.zeros(0)) for k, v in cols.items()}


def par_coupon(df, k_end, freq, spread):
    """Par coupon (annual rate) of a fixed bond from as-of to k_end months, paid every freq."""
    k = np.arange(k_end, 0, -freq)[::-1]
    d = df[k] * np.exp(-spread * k / 12.0)
    return float(freq / 12.0 and (1.0 - d[-1]) / (d.sum() * freq / 12.0))


def make_pool(uni, path, a, n_bonds, *, swap_tenors=(2, 3, 5, 7, 10, 15, 20, 25, 30),
              n_asw=0, fx_forwards=True, seed=0, netting_sets=2, rng=None):
    """Candidate pool at decision as-of month ``a``: ``n_bonds`` bonds at (or near) par over
    the issuers, receiver and payer par swaps per currency and tenor in each netting set,
    ``n_asw`` asset-swap packages (bond + payer swap), and buy/sell 1y FX forwards (EUR)."""
    rng = rng or np.random.default_rng([seed, a])
    df = path.df(a)
    ncur = path.ncur
    # distinct terms: (issuer, tenor, coupon variant) drawn without replacement
    tenors_y = np.array([1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30])
    variants = 4                                   # par, par - 1%, par + 1%, zero coupon
    ncomb = uni.n * len(tenors_y) * variants
    if n_bonds > ncomb:
        raise ValueError(f'pool of {n_bonds} bonds exceeds {ncomb} distinct terms')
    pick = np.sort(rng.choice(ncomb, n_bonds, replace=False))
    iss = pick // (len(tenors_y) * variants)
    ty = tenors_y[(pick // variants) % len(tenors_y)]
    var = pick % variants
    shift = np.array([0.0, -0.01, 0.01, 0.0])[var]
    zero = var == 3
    return _pool_from(uni, path, a, df, ncur, iss, ty, shift, zero, swap_tenors, n_asw,
                      fx_forwards, netting_sets, rng)


def _pool_from(uni, path, a, df, ncur, iss, ty, shift, zero, swap_tenors, n_asw, fx_forwards,
               netting_sets, rng, created=None):
    legs, units = _empty_cols()
    created = a if created is None else created
    nb = len(iss)
    ccy = uni.ccy[iss]
    spr = uni.spread(iss)
    mat = a + 12 * ty
    # par coupon per (ccy, tenor, spread) -- vectorised over bonds
    # par coupon of each bond on its spread-adjusted curve, vectorised (semi-annual, <= 40y)
    K = np.arange(6, 481, 6)
    mask = K[None, :] <= (12 * ty)[:, None]
    d = df[ccy[:, None], K[None, :]] * np.exp(-spr[:, None] * K[None, :] / 12.0) * mask
    dlast = d[np.arange(nb), (12 * ty) // 6 - 1]
    cpn = 2.0 * (1.0 - dlast) / d.sum(axis=1)
    cpn = np.maximum(cpn + shift, 0.0)
    freq = np.where(zero, 0, 6)
    cpn = np.where(zero, 0.0, cpn)
    nl0 = 0
    legs['ccy'].append(ccy); legs['float'].append(np.zeros(nb, bool))
    legs['deriv'].append(np.zeros(nb, bool)); legs['spread'].append(spr)
    legs['issue'].append(np.full(nb, a)); legs['mat'].append(mat)
    legs['cpn'].append(cpn); legs['freq'].append(freq)
    rows = np.arange(nb)
    units['row'].append(rows); units['leg'].append(rows); units['ratio'].append(np.ones(nb))
    units['u_ccy'].append(ccy); units['issuer'].append(iss); units['rating'].append(uni.rating[iss])
    units['sector'].append(uni.sector[iss]); units['netting'].append(-np.ones(nb, np.int64))
    units['notional'].append(np.zeros(nb)); units['cost_v'].append(RATING_COST[uni.rating[iss]])
    units['cost_n'].append(np.zeros(nb)); units['lot'].append(np.full(nb, 0.5))
    units['min'].append(np.full(nb, 2.0)); units['tenor'].append(12 * ty)
    units['created'].append(np.full(nb, created)); units['kind'].append(np.zeros(nb, np.int64))
    nl0, nu0 = nb, nb

    def swap(c, T, sign, ns, kind=1):
        """Receiver (sign +1) / payer (-1) annual par swap: fixed leg with notional, FRN."""
        nonlocal nl0, nu0
        k = np.arange(12, 12 * T + 1, 12)
        par = (1.0 - df[c, k[-1]]) / df[c, k].sum()
        for (fl, cp, fq, ratio) in ((False, par, 12, sign), (True, 0.0, 0, -sign)):
            legs['ccy'].append(c); legs['float'].append(fl); legs['deriv'].append(True)
            legs['spread'].append(0.0); legs['issue'].append(a); legs['mat'].append(a + 12 * T)
            legs['cpn'].append(cp); legs['freq'].append(fq)
            units['row'].append(nu0); units['leg'].append(nl0); units['ratio'].append(ratio)
            nl0 += 1
        units['u_ccy'].append(c); units['issuer'].append(-1); units['rating'].append(-1)
        units['sector'].append(-1); units['netting'].append(ns); units['notional'].append(1.0)
        units['cost_v'].append(0.0); units['cost_n'].append(0.00005 * df[c, k].sum())
        units['lot'].append(1.0); units['min'].append(5.0); units['tenor'].append(12 * T)
        units['created'].append(created); units['kind'].append(kind)
        nu0 += 1

    for c in range(ncur):
        for T in swap_tenors:
            for ns in range(netting_sets):
                swap(c, T, +1, ns)
                swap(c, T, -1, ns)
    # asset swaps: an existing pool bond + a payer swap of the same tenor, ratio 1:1
    for b in rng.choice(nb, min(n_asw, nb), replace=False) if n_asw else []:
        c, T = int(ccy[b]), int(ty[b])
        k = np.arange(12, 12 * T + 1, 12)
        par = (1.0 - df[c, k[-1]]) / df[c, k].sum()
        units['row'] += [nu0, nu0, nu0]
        units['leg'] += [int(b), nl0, nl0 + 1]
        units['ratio'] += [1.0, -1.0, 1.0]
        for (fl, cp, fq) in ((False, par, 12), (True, 0.0, 0)):
            legs['ccy'].append(c); legs['float'].append(fl); legs['deriv'].append(True)
            legs['spread'].append(0.0); legs['issue'].append(a); legs['mat'].append(a + 12 * T)
            legs['cpn'].append(cp); legs['freq'].append(fq)
            nl0 += 1
        units['u_ccy'].append(c); units['issuer'].append(int(iss[b]))
        units['rating'].append(int(uni.rating[iss[b]])); units['sector'].append(int(uni.sector[iss[b]]))
        units['netting'].append(0); units['notional'].append(1.0)
        units['cost_v'].append(float(RATING_COST[uni.rating[iss[b]]]))
        units['cost_n'].append(0.00005 * df[c, k].sum()); units['lot'].append(0.5)
        units['min'].append(2.0); units['tenor'].append(12 * T); units['created'].append(created)
        units['kind'].append(2)
        nu0 += 1
    if fx_forwards and ncur > 1:
        # 1y forward: receive 1 EUR, pay K USD at month a + 11; K = S P_EUR / P_USD
        s = path.fx[a, 1]
        K = s * df[1, 12] / df[0, 12]
        for sign in (+1, -1):
            for (c, ratio) in ((1, sign * 1.0), (0, -sign * K)):
                legs['ccy'].append(c); legs['float'].append(False); legs['deriv'].append(True)
                legs['spread'].append(0.0); legs['issue'].append(a); legs['mat'].append(a + 12)
                legs['cpn'].append(0.0); legs['freq'].append(0)
                units['row'].append(nu0); units['leg'].append(nl0); units['ratio'].append(ratio)
                nl0 += 1
            units['u_ccy'].append(0); units['issuer'].append(-1); units['rating'].append(-1)
            units['sector'].append(-1); units['netting'].append(1); units['notional'].append(s)
            units['cost_v'].append(0.0); units['cost_n'].append(0.0002); units['lot'].append(1.0)
            units['min'].append(5.0); units['tenor'].append(12); units['created'].append(created)
            units['kind'].append(3)
            nu0 += 1
    L = _cat(legs)
    U = _cat(units)
    L['float'] = L['float'].astype(bool); L['deriv'] = L['deriv'].astype(bool)
    for k in ('issue', 'mat', 'freq', 'ccy'):
        L[k] = L[k].astype(np.int64)
    for k in ('row', 'leg', 'issuer', 'rating', 'sector', 'netting', 'tenor', 'created', 'kind',
              'u_ccy'):
        U[k] = U[k].astype(np.int64)
    return assemble(L, U)


def make_opening(uni, path, n, *, seed=3, n_swaps=0, ccy_share=(0.7, 0.3)):
    """Opening book (cohort 0): ``n`` seasoned bonds issued in the past at par-ish coupons,
    remaining maturities 1..40 years, plus ``n_swaps`` receiver swaps (annual resets aligned to
    month 0).  Returns (book, units)."""
    rng = np.random.default_rng(seed)
    df = path.df(0)
    sh = np.asarray(ccy_share[:uni.ncur], float)
    cnt = np.bincount(uni.ccy, minlength=uni.ncur)
    w = sh[uni.ccy] / cnt[uni.ccy]
    iss = rng.choice(uni.n, n, p=w / w.sum())
    ty = rng.integers(1, 41, n)
    shift = rng.normal(0.0, 0.01, n)
    zero = rng.random(n) < 0.03
    swap_tenors = tuple(sorted(set(int(x) for x in rng.integers(2, 31, max(n_swaps // 2, 0)))))
    b = _pool_from(uni, path, 0, df, path.ncur, iss, np.minimum(ty, 40), shift, zero,
                   swap_tenors if n_swaps else (), 0, False, 1, rng, created=0)
    w = rng.uniform(0.5, 1.5, b.nu)
    w[b.u_deriv] = rng.uniform(-2.0, 4.0, int(b.u_deriv.sum()))
    return b, w


# --------------------------------------------------------------------------- evaluation

@dataclass
class Eval:
    v: np.ndarray            # [nu] value per unit, reporting
    vcash: np.ndarray        # [nu] cash-instrument part, settlement (local) currency
    vccy: np.ndarray         # [nu, C] value by leg currency, reporting
    kr: np.ndarray           # [nu, C*J] key-rate risk per 1bp, reporting
    krd: np.ndarray          # [nu, C*J] derivative legs' part
    lad: np.ndarray          # [nu, C, B] cumulative receipts, local currency
    carry: np.ndarray        # [nu] spread carry per year, reporting
    vd: np.ndarray           # [nu] derivative legs' value (MTM), reporting
    notional: np.ndarray     # [nu] notional, reporting
    cost: np.ndarray         # [nu] proportional cost per unit traded, reporting
    live: np.ndarray         # [nu] bool
    flows: int = 0


def evaluate(book, path, a, edges, *, need=('v', 'kr', 'lad'), float_off='raise'):
    """Per-unit decision inputs at as-of month ``a`` (see Eval)."""
    C = path.ncur
    B = len(edges)
    df = path.df(a)
    fx = path.fx[a, :C]
    nl = book.nl
    # fixed flows after a
    keep = book.f_m >= a
    fl = book.f_leg[keep]
    k = book.f_m[keep] + 1 - a
    amt = book.f_amt[keep]
    lc = book.l_ccy[fl]
    disc = df[lc, k] * np.exp(-book.l_spread[fl] * (k / 12.0))
    w = amt * disc
    lv = np.bincount(fl, w, minlength=nl)
    # floating legs: value = notional on a reset date; forward coupons + notional for the ladder
    flt = np.nonzero(book.l_float & (book.l_fend > a))[0]
    if len(flt):
        off = ((a - book.l_fstart[flt]) % 12 != 0) | (book.l_fstart[flt] > a)
        if np.any(off):
            if float_off == 'raise':
                raise ValueError('floating legs valued off a reset date')
            lv[flt[off]] = np.nan                 # not needed: funding sales sell bonds only
        lv[flt[~off]] += 1.0
    out_kr = 'kr' in need
    if out_kr:
        krf = path.kr_factor()
        lkr = np.zeros((nl, C * J))
        for j in range(J):
            r = np.bincount(fl, w * krf[j, k], minlength=nl)
            for c in range(C):
                m = book.l_ccy == c
                lkr[m, c * J + j] = r[m]
    lad_leg = None
    if 'lad' in need:
        edges = np.asarray(edges)
        bk = np.searchsorted(edges, k, side='left')
        ok = bk < B
        lad_leg = np.bincount(fl[ok] * B + bk[ok], amt[ok], minlength=nl * B).reshape(nl, B)
        if len(flt):
            nres = (book.l_fend[flt] - a + 11) // 12
            leg = np.repeat(flt, nres)
            st = np.repeat(np.cumsum(nres) - nres, nres)
            r = a + 12 * (np.arange(len(leg)) - st)              # reset months
            c = book.l_ccy[leg]
            kk = np.minimum(r + 12, book.l_fend[leg]) - a
            cp = df[c, r - a] / df[c, kk] - 1.0
            fa = cp.copy()
            last = kk == (book.l_fend[leg] - a)
            fa[last] += 1.0
            bk2 = np.searchsorted(edges, kk, side='left')
            ok2 = bk2 < B
            lad_leg += np.bincount(leg[ok2] * B + bk2[ok2], fa[ok2],
                                   minlength=nl * B).reshape(nl, B)
    P = book.P
    fxl = fx[book.l_ccy]
    lv_rep = lv * fxl
    v = P @ lv_rep
    cashleg = ~book.l_deriv
    vcash = P @ (lv * cashleg)                 # cash legs are in the settlement currency
    # value by currency
    Lc = np.zeros((nl, C))
    Lc[np.arange(nl), book.l_ccy] = lv_rep
    vccy = P @ Lc
    kr = krd = None
    if out_kr:
        lkr *= fxl[:, None]
        kr = P @ lkr
        krd = P @ (lkr * book.l_deriv[:, None])
    lad = None
    if lad_leg is not None:
        Lb = np.zeros((nl, C, B))
        Lb[np.arange(nl), book.l_ccy] = np.cumsum(lad_leg, axis=1)
        lad = (P @ Lb.reshape(nl, C * B)).reshape(book.nu, C, B)
    carry = P @ (lv_rep * book.l_spread)
    vd = P @ (lv_rep * book.l_deriv)
    notional = book.u_notional * fx[book.u_ccy]
    cost = book.u_cost_v * np.abs(vcash * fx[book.u_ccy]) + book.u_cost_n * notional
    live = book.u_last >= a
    return Eval(v=v, vcash=vcash, vccy=vccy, kr=kr, krd=krd, lad=lad, carry=carry, vd=vd,
                notional=notional, cost=cost, live=live, flows=int(keep.sum()))


# --------------------------------------------------------------------------- receipts on the path

def month_index(book):
    """Fixed flows sorted by month (built once per book)."""
    mi = book._month_index
    if not mi:
        order = np.argsort(book.f_m, kind='stable')
        mi['leg'] = book.f_leg[order]
        mi['m'] = book.f_m[order]
        mi['amt'] = book.f_amt[order]
        mi['flt'] = np.nonzero(book.l_float)[0]
    return mi


def receipts(book, path, t, q_units):
    """Cash received in month t by currency (local), for units held q_units: fixed flows of
    month t, floating coupons fixed 12 months earlier on the curve observed then (no look-ahead),
    and floating notionals at maturity."""
    C = path.ncur
    mi = month_index(book)
    ql = book.P.T @ q_units
    lo = np.searchsorted(mi['m'], t, side='left')
    hi = np.searchsorted(mi['m'], t, side='right')
    out = np.zeros(C)
    if hi > lo:
        leg = mi['leg'][lo:hi]
        out += np.bincount(book.l_ccy[leg], ql[leg] * mi['amt'][lo:hi], minlength=C)
    f = mi['flt']
    if len(f):
        r = t - 11
        hit = f[(book.l_fstart[f] <= r) & (book.l_fend[f] > r) &
                ((r - book.l_fstart[f]) % 12 == 0)]
        if len(hit):
            dfr = path.df(r)
            c = book.l_ccy[hit]
            kk = np.minimum(r + 12, book.l_fend[hit]) - r
            amt = dfr[c, 0] / dfr[c, kk] - 1.0
            amt = amt + (book.l_fend[hit] - 1 == t)
            out += np.bincount(c, ql[hit] * amt, minlength=C)
    return out
