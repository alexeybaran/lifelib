"""Candidate pools as *terms* (no flow tables), generated vectorised, prepared per path.

A ``TermBook`` holds legs by their terms (currency, fixed/floating, derivative, spread, issue,
maturity, coupon, frequency) and units as fixed-ratio packages (CSR ``P``) with the attributes
the mandate reads -- the same names as ``xo.ue.Book``.  ``fastev.eval_terms`` evaluates it at a
decision without generating flows; ``to_book(tb, rows)`` materialises flows (an ``ue.Book``)
only for the rows a decision bought, which become the cohort.

``make_pool`` has the composition of x-opt's pools (bonds at or near par over the issuers'
curves, receiver/payer par swaps per currency, tenor and netting set, asset swaps, 1y FX
forwards), drawn without replacement over distinct terms; no Python loop per unit.
"""
from dataclasses import dataclass

import numpy as np
import scipy.sparse as sp

from xo import ue
from xo.ue import RATING_COST

TENORS_Y = np.array([1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30])
VARIANTS = 4                       # par, par - 1%, par + 1%, zero coupon


@dataclass(frozen=True, eq=False)
class TermBook:
    nl: int
    l_ccy: np.ndarray
    l_float: np.ndarray
    l_deriv: np.ndarray
    l_spread: np.ndarray
    l_issue: np.ndarray
    l_mat: np.ndarray
    l_cpn: np.ndarray
    l_freq: np.ndarray
    nu: int
    P: sp.csr_matrix
    u_ccy: np.ndarray
    u_issuer: np.ndarray
    u_rating: np.ndarray
    u_sector: np.ndarray
    u_deriv: np.ndarray
    u_netting: np.ndarray
    u_notional: np.ndarray
    u_cost_v: np.ndarray
    u_cost_n: np.ndarray
    u_lot: np.ndarray
    u_min: np.ndarray
    u_tenor: np.ndarray
    u_created: np.ndarray
    u_last: np.ndarray
    u_kind: np.ndarray


def size_parts(M, ncur):
    ns = 2 if M >= 1000 else 1
    tenors = np.array((2, 3, 5, 7, 10, 15, 20, 25, 30) if M >= 1000 else (2, 5, 10, 20, 30))
    nd = len(tenors) * ncur * 2 * ns + (2 if ncur > 1 else 0)
    n_asw = M // 100
    return max(M - nd - n_asw, 10), tenors, ns, n_asw


def universe_for(ncur, M, seed=11):
    """A universe with enough issuers for M distinct bonds (200 as in x-opt, more for 100k)."""
    n = max(200, int(np.ceil(M / (len(TENORS_Y) * VARIANTS) * 1.15)))
    return ue.Universe(ncur, n_issuers=n, seed=seed)


def make_pool(uni, path, a, M, seed=0):
    rng = np.random.default_rng([seed, a, 7])
    df = path.df(a)
    C = path.ncur
    nb, swap_t, ns, n_asw = size_parts(M, C)
    ncomb = uni.n * len(TENORS_Y) * VARIANTS
    if nb > ncomb:
        raise ValueError(f'pool of {nb} bonds exceeds {ncomb} distinct terms')
    pick = np.sort(rng.choice(ncomb, nb, replace=False))
    iss = pick // (len(TENORS_Y) * VARIANTS)
    ty = TENORS_Y[(pick // VARIANTS) % len(TENORS_Y)]
    var = pick % VARIANTS
    # par coupons on each issuer's spread-adjusted curve (semi-annual): one cumulative sum
    # per issuer, looked up per bond
    K6 = np.arange(6, 481, 6)
    spr_i = uni.spread(np.arange(uni.n))
    Di = df[uni.ccy[:, None], K6[None, :]] * np.exp(-spr_i[:, None] * K6[None, :] / 12.0)
    Ci = np.cumsum(Di, axis=1)
    j = (12 * ty) // 6 - 1
    cpn = 2.0 * (1.0 - Di[iss, j]) / Ci[iss, j]
    cpn = np.maximum(cpn + np.array([0.0, -0.01, 0.01, 0.0])[var], 0.0)
    zero = var == 3
    cpn = np.where(zero, 0.0, cpn)
    ccy = uni.ccy[iss]
    L = dict(ccy=[ccy], float=[np.zeros(nb, bool)], deriv=[np.zeros(nb, bool)],
             spread=[spr_i[iss]], issue=[np.full(nb, a)], mat=[a + 12 * ty], cpn=[cpn],
             freq=[np.where(zero, 0, 6)])
    U = dict(row=[np.arange(nb)], leg=[np.arange(nb)], ratio=[np.ones(nb)], u_ccy=[ccy],
             issuer=[iss], rating=[uni.rating[iss]], sector=[uni.sector[iss]],
             netting=[-np.ones(nb, np.int64)], notional=[np.zeros(nb)],
             cost_v=[RATING_COST[uni.rating[iss]]], cost_n=[np.zeros(nb)],
             lot=[np.full(nb, 0.5)], min=[np.full(nb, 2.0)], tenor=[12 * ty],
             created=[np.full(nb, a)], kind=[np.zeros(nb, np.int64)])
    nl0, nu0 = nb, nb
    # ------------------------------------------------------------------ par swaps
    cc, TT, nn, sg = (x.ravel() for x in np.meshgrid(np.arange(C), swap_t, np.arange(ns),
                                                      np.array([1.0, -1.0]), indexing='ij'))
    nsw = len(cc)
    annual = np.cumsum(df[:, 12:481:12], axis=1)          # [C, 40]: sum of annual dfs to T
    ann = annual[cc, TT - 1]
    par = (1.0 - df[cc, 12 * TT]) / ann
    nl0, nu0 = _add_swaps(L, U, cc, TT, nn, sg, par, ann, a, nl0, nu0, kind=1)
    # ------------------------------------------------------------------ asset swaps
    if n_asw:
        b = np.sort(rng.choice(nb, min(n_asw, nb), replace=False))
        c_, T_ = ccy[b], ty[b]
        ann_b = annual[c_, T_ - 1]
        par_b = (1.0 - df[c_, 12 * T_]) / ann_b
        k = len(b)
        fl = nl0 + 2 * np.arange(k)
        L['ccy'] += [np.repeat(c_, 2)]
        L['float'] += [np.tile([False, True], k)]
        L['deriv'] += [np.ones(2 * k, bool)]
        L['spread'] += [np.zeros(2 * k)]
        L['issue'] += [np.full(2 * k, a)]
        L['mat'] += [np.repeat(a + 12 * T_, 2)]
        L['cpn'] += [np.ravel(np.column_stack([par_b, np.zeros(k)]))]
        L['freq'] += [np.tile([12, 0], k)]
        rows = nu0 + np.arange(k)
        U['row'] += [np.repeat(rows, 3)]
        U['leg'] += [np.ravel(np.column_stack([b, fl, fl + 1]))]
        U['ratio'] += [np.tile([1.0, -1.0, 1.0], k)]
        r = uni.rating[iss[b]]
        for key, val in (('u_ccy', c_), ('issuer', iss[b]), ('rating', r),
                         ('sector', uni.sector[iss[b]]), ('netting', np.zeros(k, np.int64)),
                         ('notional', np.ones(k)), ('cost_v', RATING_COST[r]),
                         ('cost_n', 0.00005 * ann_b), ('lot', np.full(k, 0.5)),
                         ('min', np.full(k, 2.0)), ('tenor', 12 * T_),
                         ('created', np.full(k, a)), ('kind', np.full(k, 2))):
            U[key] += [val]
        nl0 += 2 * k
        nu0 += k
    # ------------------------------------------------------------------ FX forwards
    if C > 1:
        s = path.fx[a, 1]
        Kf = s * df[1, 12] / df[0, 12]
        L['ccy'] += [np.array([1, 0, 1, 0])]
        L['float'] += [np.zeros(4, bool)]
        L['deriv'] += [np.ones(4, bool)]
        L['spread'] += [np.zeros(4)]
        L['issue'] += [np.full(4, a)]
        L['mat'] += [np.full(4, a + 12)]
        L['cpn'] += [np.zeros(4)]
        L['freq'] += [np.zeros(4, np.int64)]
        U['row'] += [np.repeat([nu0, nu0 + 1], 2)]
        U['leg'] += [nl0 + np.arange(4)]
        U['ratio'] += [np.array([1.0, -Kf, -1.0, Kf])]
        for key, val in (('u_ccy', 0), ('issuer', -1), ('rating', -1), ('sector', -1),
                         ('netting', 1), ('notional', s), ('cost_v', 0.0), ('cost_n', 0.0002),
                         ('lot', 1.0), ('min', 5.0), ('tenor', 12), ('created', a),
                         ('kind', 3)):
            U[key] += [np.full(2, val)]
        nl0 += 4
        nu0 += 2
    return assemble_terms({k: np.concatenate(v) for k, v in L.items()},
                          {k: np.concatenate(v) for k, v in U.items()})


def _add_swaps(L, U, cc, TT, nn, sg, par, ann, a, nl0, nu0, kind):
    k = len(cc)
    if not k:
        return nl0, nu0
    L['ccy'] += [np.repeat(cc, 2)]
    L['float'] += [np.tile([False, True], k)]
    L['deriv'] += [np.ones(2 * k, bool)]
    L['spread'] += [np.zeros(2 * k)]
    L['issue'] += [np.full(2 * k, a)]
    L['mat'] += [np.repeat(a + 12 * TT, 2)]
    L['cpn'] += [np.ravel(np.column_stack([par, np.zeros(k)]))]
    L['freq'] += [np.tile([12, 0], k)]
    U['row'] += [np.repeat(nu0 + np.arange(k), 2)]
    U['leg'] += [nl0 + np.arange(2 * k)]
    U['ratio'] += [np.ravel(np.column_stack([sg, -sg]))]
    for key, val in (('u_ccy', cc), ('issuer', -np.ones(k, np.int64)),
                     ('rating', -np.ones(k, np.int64)), ('sector', -np.ones(k, np.int64)),
                     ('netting', nn), ('notional', np.ones(k)), ('cost_v', np.zeros(k)),
                     ('cost_n', 0.00005 * ann), ('lot', np.ones(k)), ('min', np.full(k, 5.0)),
                     ('tenor', 12 * TT), ('created', np.full(k, a)), ('kind', np.full(k, kind))):
        U[key] += [val]
    return nl0 + 2 * k, nu0 + k


def assemble_terms(L, U):
    nl = len(L['ccy'])
    nu = int(U['row'].max()) + 1 if len(U['row']) else 0
    P = sp.csr_matrix((U['ratio'].astype(float), (U['row'], U['leg'])), shape=(nu, nl))
    last = L['mat'].astype(np.int64) - 1
    u_last = np.zeros(nu, np.int64)
    np.maximum.at(u_last, U['row'], last[U['leg']])
    u_deriv = np.ones(nu, bool)
    np.logical_and.at(u_deriv, U['row'], L['deriv'][U['leg']].astype(bool))
    i64 = lambda x: np.asarray(x).astype(np.int64)
    f64 = lambda x: np.asarray(x).astype(float)
    return TermBook(nl=nl, l_ccy=i64(L['ccy']), l_float=L['float'].astype(bool),
                    l_deriv=L['deriv'].astype(bool), l_spread=f64(L['spread']),
                    l_issue=i64(L['issue']), l_mat=i64(L['mat']), l_cpn=f64(L['cpn']),
                    l_freq=i64(L['freq']), nu=nu, P=P, u_ccy=i64(U['u_ccy']),
                    u_issuer=i64(U['issuer']), u_rating=i64(U['rating']),
                    u_sector=i64(U['sector']), u_deriv=u_deriv, u_netting=i64(U['netting']),
                    u_notional=f64(U['notional']), u_cost_v=f64(U['cost_v']),
                    u_cost_n=f64(U['cost_n']), u_lot=f64(U['lot']), u_min=f64(U['min']),
                    u_tenor=i64(U['tenor']), u_created=i64(U['created']), u_last=u_last,
                    u_kind=i64(U['kind']))


def to_book(tb, rows):
    """Flows (an ``xo.ue.Book``) for the units ``rows`` only: the purchased cohort."""
    rows = np.asarray(rows, np.int64)
    Ps = tb.P[rows]
    legs = np.unique(Ps.indices)
    remap = -np.ones(tb.nl, np.int64)
    remap[legs] = np.arange(len(legs))
    coo = Ps.tocoo()
    L = dict(ccy=tb.l_ccy[legs], float=tb.l_float[legs], deriv=tb.l_deriv[legs],
             spread=tb.l_spread[legs], issue=tb.l_issue[legs], mat=tb.l_mat[legs],
             cpn=tb.l_cpn[legs], freq=tb.l_freq[legs])
    U = dict(row=coo.row.astype(np.int64), leg=remap[coo.col], ratio=coo.data,
             u_ccy=tb.u_ccy[rows], issuer=tb.u_issuer[rows], rating=tb.u_rating[rows],
             sector=tb.u_sector[rows], netting=tb.u_netting[rows], notional=tb.u_notional[rows],
             cost_v=tb.u_cost_v[rows], cost_n=tb.u_cost_n[rows], lot=tb.u_lot[rows],
             min=tb.u_min[rows], tenor=tb.u_tenor[rows], created=tb.u_created[rows],
             kind=tb.u_kind[rows])
    return ue.assemble(L, U)


def terms_hash(tb):
    """Deterministic hash in [0, 1) of each unit's terms (order-free tie-break)."""
    first = tb.P.indices[tb.P.indptr[:-1]]
    cols = [tb.u_issuer, tb.u_kind, tb.u_ccy, tb.u_tenor, tb.u_netting,
            np.round(np.asarray(tb.P @ np.ones(tb.nl)) * 1e6).astype(np.int64),
            np.round(tb.l_cpn[first] * 1e9).astype(np.int64), tb.l_freq[first],
            np.round(tb.P.data[tb.P.indptr[:-1]] * 1e6).astype(np.int64)]
    hv = np.zeros(tb.nu, dtype=np.uint64)
    for c in cols:
        x = np.asarray(c).astype(np.int64).view(np.uint64)
        hv = (hv ^ x) * np.uint64(1099511628211)
        hv ^= hv >> np.uint64(29)
    return (hv >> np.uint64(11)).astype(np.float64) / float(1 << 53)
