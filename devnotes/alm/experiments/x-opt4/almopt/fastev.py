"""Evaluation at a decision with the compiled kernel (almopt.kernel): same outputs as
xo.ue.evaluate (an ``ue.Eval``) for flow books (held cohorts, liabilities) and for term books
(candidate pools, almopt.pool.TermBook) without materialising flows."""
import os
import sys

import numpy as np

from xo import ue

_KDIR = os.environ.get('ALMOPT_KERNEL', os.path.expanduser('~/alm_build/x-opt4/kernel'))
if os.path.isdir(_KDIR) and _KDIR not in sys.path and os.environ.get('ALMOPT_PURE') != '1':
    sys.path.append(_KDIR)
try:
    if os.environ.get('ALMOPT_PURE') == '1':
        raise ImportError
    import almopt_kernel as K                       # compiled
    COMPILED = True
except ImportError:                                  # pragma: no cover - slow fallback
    from . import kernel as K
    COMPILED = False

J = 5


class Tables:
    """Per (path, bucket edges): key-rate factors, the (<= 2) keys of each tenor, buckets."""
    _cache = {}

    def __init__(self, path, edges):
        krw = path.krw
        self.krf = np.ascontiguousarray(path.kr_factor())
        nz = krw != 0
        self.jlo = np.ascontiguousarray(np.argmax(nz, axis=0).astype(np.int32))
        self.jn = np.ascontiguousarray(nz.sum(0).astype(np.int32))
        k = np.arange(krw.shape[1])
        self.bk = np.ascontiguousarray(np.searchsorted(np.asarray(edges), k, side='left')
                                       .astype(np.int32))
        self.B = len(edges)

    @classmethod
    def get(cls, path, edges):
        key = (id(path), tuple(np.asarray(edges).tolist()))
        t = cls._cache.get(key)
        if t is None:
            t = cls._cache[key] = Tables(path, edges)
        return t


def _i64(a):
    return np.ascontiguousarray(a, dtype=np.int64)


def _u8(a):
    return np.ascontiguousarray(a, dtype=bool).view(np.uint8)


def _f64(a):
    return np.ascontiguousarray(a, dtype=np.float64)


def _pack(P, l_ccy, l_deriv, l_spread, fx, lv, lkr, lad, C, B):
    nu = P.shape[0]
    v = np.zeros(nu); vcash = np.zeros(nu); carry = np.zeros(nu); vd = np.zeros(nu)
    vccy = np.zeros((nu, C)); kr = np.zeros((nu, C * J)); krd = np.zeros((nu, C * J))
    ulad = np.zeros((nu, C * B))
    K.pack_units(_i64(P.indptr), _i64(P.indices), _f64(P.data), l_ccy, l_deriv, l_spread,
                 _f64(fx), lv, lkr, lad, v, vcash, vccy, kr, krd, ulad, carry, vd)
    return v, vcash, vccy, kr, krd, ulad.reshape(nu, C, B), carry, vd


def _finish(book, path, a, packed, flows):
    v, vcash, vccy, kr, krd, lad, carry, vd = packed
    fx = path.fx[a, :path.ncur]
    notional = book.u_notional * fx[book.u_ccy]
    cost = book.u_cost_v * np.abs(vcash * fx[book.u_ccy]) + book.u_cost_n * notional
    return ue.Eval(v=v, vcash=vcash, vccy=vccy, kr=kr, krd=krd, lad=lad, carry=carry, vd=vd,
                   notional=notional, cost=cost, live=book.u_last >= a, flows=int(flows))


def eval_book(book, path, a, edges, float_nan=True):
    """A flow book (xo.ue.Book) at as-of ``a``: ue.Eval."""
    T = Tables.get(path, edges)
    C, nl, B = path.ncur, book.nl, T.B
    df = np.ascontiguousarray(path.df(a))
    lv = np.zeros(nl); lkr = np.zeros((nl, J)); lad = np.zeros((nl, B))
    l_ccy = _i64(book.l_ccy)
    l_sp = _f64(book.l_spread)
    n = K.legs_flows(int(a), _i64(book.f_leg), _i64(book.f_m), _f64(book.f_amt), l_ccy,
                     _u8(book.l_float), l_sp, _i64(book.l_fstart), _i64(book.l_fend),
                     df, T.krf, T.jlo, T.jn, T.bk, lv, lkr, lad, int(float_nan))
    packed = _pack(book.P, l_ccy, _u8(book.l_deriv), l_sp, path.fx[a, :C], lv, lkr, lad, C, B)
    return _finish(book, path, a, packed, n)


def eval_terms(tb, path, a, edges):
    """A term book (almopt.pool.TermBook) at as-of ``a``: ue.Eval, no flow table."""
    T = Tables.get(path, edges)
    C, nl, B = path.ncur, tb.nl, T.B
    df = np.ascontiguousarray(path.df(a))
    lv = np.zeros(nl); lkr = np.zeros((nl, J)); lad = np.zeros((nl, B))
    l_ccy = _i64(tb.l_ccy)
    l_sp = _f64(tb.l_spread)
    n = K.legs_terms(int(a), l_ccy, _u8(tb.l_float), l_sp, _i64(tb.l_issue), _i64(tb.l_mat),
                     _f64(tb.l_cpn), _i64(tb.l_freq), df, T.krf, T.jlo, T.jn, T.bk, lv, lkr, lad)
    packed = _pack(tb.P, l_ccy, _u8(tb.l_deriv), l_sp, path.fx[a, :C], lv, lkr, lad, C, B)
    return _finish(tb, path, a, packed, n)
