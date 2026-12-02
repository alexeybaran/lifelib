# cython: boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False
"""Decision kernel (X-OPT2): everything a decision needs from units, in one pass over flows.

Python-authored Cython (pure-Python mode, like almcore.assetlib.legkern): runs as plain Python
(slow, for tests) and compiles with cythonize (``build_kernel.py``).  Stateless functions over
arrays; the caller allocates the outputs.

* ``legs_terms``: legs given by their *terms* (fixed: issue, maturity, coupon, frequency,
  spread; floating: first reset, maturity) -- the coupon schedule is generated inside the loop,
  so a candidate pool needs no flow table at all;
* ``legs_flows``: legs given by a flow table (held cohorts, liabilities);
* ``pack_units``: fixed-ratio packages of legs -> per-unit value, cash part, value by currency,
  key-rate risk (total and derivative legs), cumulative ladder, carry, derivative value.

Per flow: discount factor (curve x spread), value, the (at most two) key-rate weights of its
tenor (triangular keys, continuous 1 bp bumps: exact expm1 factors), ladder bucket.  Conventions
are those of xo.ue.evaluate (the reference; tests compare bit-for-bit up to rounding).
Floating legs: value 1 on a reset date (NaN otherwise); ladder from forward coupons.
"""
import cython

if cython.compiled:
    from cython.cimports.libc.math import exp, ceil
else:
    from math import exp, ceil


@cython.cfunc
@cython.inline
@cython.exceptval(check=False)
def _flow(l: cython.Py_ssize_t, c: cython.Py_ssize_t, k: cython.Py_ssize_t, amt: cython.double,
          spread: cython.double, df: cython.double[:, ::1], krf: cython.double[:, ::1],
          jlo: cython.int[::1], jn: cython.int[::1], bk: cython.int[::1], nb: cython.int,
          lv: cython.double[::1], lkr: cython.double[:, ::1], lad: cython.double[:, ::1]) -> cython.void:
    w: cython.double = amt * df[c, k] * exp(-spread * k / 12.0)
    lv[l] += w
    j: cython.int = jlo[k]
    if jn[k] > 0:
        lkr[l, j] += w * krf[j, k]
        if jn[k] > 1:
            lkr[l, j + 1] += w * krf[j + 1, k]
    b: cython.int = bk[k]
    if b < nb:
        lad[l, b] += amt


@cython.ccall
def legs_terms(a: cython.int, ccy: cython.longlong[::1], isfloat: cython.uchar[::1],
               spread: cython.double[::1], issue: cython.longlong[::1], mat: cython.longlong[::1],
               cpn: cython.double[::1], freq: cython.longlong[::1],
               df: cython.double[:, ::1], krf: cython.double[:, ::1], jlo: cython.int[::1],
               jn: cython.int[::1], bk: cython.int[::1],
               lv: cython.double[::1], lkr: cython.double[:, ::1], lad: cython.double[:, ::1]) -> cython.longlong:
    """Legs from terms at as-of month ``a``; returns the number of live flows.  Fixed leg:
    notional 1 at ``mat``, coupons cpn x freq / 12 every ``freq`` months backwards from ``mat``
    while after ``issue`` (freq 0: zero coupon); a flow at month m is received at the end of
    month m - 1, i.e. k = m - a months after the as-of."""
    nl: cython.Py_ssize_t = ccy.shape[0]
    nb: cython.int = lad.shape[1]
    kmax: cython.Py_ssize_t = df.shape[1] - 1
    l: cython.Py_ssize_t
    c: cython.Py_ssize_t
    m: cython.longlong
    k: cython.Py_ssize_t
    f: cython.longlong
    nfl: cython.longlong
    i: cython.longlong
    r: cython.longlong
    kk: cython.longlong
    amt: cython.double
    cp: cython.double
    nres: cython.longlong
    flows: cython.longlong = 0
    for l in range(nl):
        c = ccy[l]
        if isfloat[l]:
            if mat[l] <= a:
                continue
            if issue[l] > a or (a - issue[l]) % 12 != 0:
                lv[l] = float('nan')
            else:
                lv[l] += 1.0
            nres = (mat[l] - a + 11) // 12
            for i in range(nres):
                r = a + 12 * i
                kk = r + 12
                if kk > mat[l]:
                    kk = mat[l]
                kk -= a
                cp = df[c, r - a] / df[c, kk] - 1.0
                if kk == mat[l] - a:
                    cp += 1.0
                if bk[kk] < nb:
                    lad[l, bk[kk]] += cp
                flows += 1
            continue
        f = freq[l]
        if f > 0:
            nfl = cython.cast(cython.longlong, ceil((mat[l] - issue[l]) / cython.cast(cython.double, f)))
        else:
            nfl = 1
            f = 1
        amt = cpn[l] * f / 12.0 if freq[l] > 0 else 0.0
        for i in range(nfl):
            m = mat[l] - i * f
            k = m - a
            if k < 1:
                break
            if k > kmax:
                continue
            _flow(l, c, k, amt + (1.0 if i == 0 else 0.0), spread[l], df, krf, jlo, jn, bk, nb,
                  lv, lkr, lad)
            flows += 1
    return flows


@cython.ccall
def legs_flows(a: cython.int, f_leg: cython.longlong[::1], f_m: cython.longlong[::1],
               f_amt: cython.double[::1], ccy: cython.longlong[::1], isfloat: cython.uchar[::1],
               spread: cython.double[::1], fstart: cython.longlong[::1], fend: cython.longlong[::1],
               df: cython.double[:, ::1], krf: cython.double[:, ::1], jlo: cython.int[::1],
               jn: cython.int[::1], bk: cython.int[::1],
               lv: cython.double[::1], lkr: cython.double[:, ::1], lad: cython.double[:, ::1],
               float_nan: cython.int) -> cython.longlong:
    """Legs from a flow table (fixed flows; floating legs from their reset terms)."""
    nf: cython.Py_ssize_t = f_leg.shape[0]
    nl: cython.Py_ssize_t = ccy.shape[0]
    nb: cython.int = lad.shape[1]
    kmax: cython.Py_ssize_t = df.shape[1] - 1
    q: cython.Py_ssize_t
    l: cython.Py_ssize_t
    k: cython.Py_ssize_t
    c: cython.Py_ssize_t
    i: cython.longlong
    r: cython.longlong
    kk: cython.longlong
    cp: cython.double
    flows: cython.longlong = 0
    for q in range(nf):
        if f_m[q] < a:
            continue
        l = f_leg[q]
        k = f_m[q] + 1 - a
        if k > kmax:
            continue
        _flow(l, ccy[l], k, f_amt[q], spread[l], df, krf, jlo, jn, bk, nb, lv, lkr, lad)
        flows += 1
    for l in range(nl):
        if not isfloat[l] or fend[l] <= a:
            continue
        c = ccy[l]
        if fstart[l] > a or (a - fstart[l]) % 12 != 0:
            if float_nan:
                lv[l] = float('nan')
            continue
        lv[l] += 1.0
        for i in range((fend[l] - a + 11) // 12):
            r = a + 12 * i
            kk = r + 12
            if kk > fend[l]:
                kk = fend[l]
            kk -= a
            cp = df[c, r - a] / df[c, kk] - 1.0
            if kk == fend[l] - a:
                cp += 1.0
            if bk[kk] < nb:
                lad[l, bk[kk]] += cp
            flows += 1
    return flows


@cython.ccall
def pack_units(ptr: cython.longlong[::1], idx: cython.longlong[::1], ratio: cython.double[::1],
               ccy: cython.longlong[::1], deriv: cython.uchar[::1], spread: cython.double[::1],
               fx: cython.double[::1], lv: cython.double[::1], lkr: cython.double[:, ::1],
               lad: cython.double[:, ::1],
               v: cython.double[::1], vcash: cython.double[::1], vccy: cython.double[:, ::1],
               kr: cython.double[:, ::1], krd: cython.double[:, ::1], ulad: cython.double[:, ::1],
               carry: cython.double[::1], vd: cython.double[::1]) -> cython.void:
    """Units = fixed-ratio packages of legs (CSR ptr/idx/ratio).  Ladder cumulative, local
    currency; risk in reporting currency per 1 bp, columns c * J + j."""
    nu: cython.Py_ssize_t = ptr.shape[0] - 1
    J: cython.Py_ssize_t = lkr.shape[1]
    nb: cython.Py_ssize_t = lad.shape[1]
    u: cython.Py_ssize_t
    e: cython.Py_ssize_t
    l: cython.Py_ssize_t
    j: cython.Py_ssize_t
    c: cython.Py_ssize_t
    b: cython.Py_ssize_t
    x: cython.double
    xr: cython.double
    acc: cython.double
    for u in range(nu):
        for e in range(ptr[u], ptr[u + 1]):
            l = idx[e]
            c = ccy[l]
            x = ratio[e] * lv[l]
            xr = x * fx[c]
            v[u] += xr
            vccy[u, c] += xr
            carry[u] += xr * spread[l]
            if deriv[l]:
                vd[u] += xr
            else:
                vcash[u] += x
            for j in range(J):
                kr[u, c * J + j] += ratio[e] * lkr[l, j] * fx[c]
                if deriv[l]:
                    krd[u, c * J + j] += ratio[e] * lkr[l, j] * fx[c]
            acc = 0.0
            for b in range(nb):
                acc += lad[l, b]
                ulad[u, c * nb + b] += ratio[e] * acc
