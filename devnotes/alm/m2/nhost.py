"""F2: hosts of the native step kernels (``m2/native/nkern/nstep``) for the step's hooks
``Policies.month_kernel`` (receipts, values and pre-trade margin of the held cohorts),
``Policies.margin_post`` (post-trade margin) and ``Policies.valuer`` (the decision's new cohort).

* ``PyHost``        plain Python: a loop over the month's cohorts calling the native entries
                    through their Python wrappers (one call per cohort-month);
* ``CompiledHost``  the same loop inside a modelx Cell (``kern(t)`` of model ``NHost``),
                    compiled by modelx-cython with ``native_kernels: ['nkern.nstep']``, so the
                    entries are C calls; the host binds the month's books, units and context
                    to a holder the Cell reads.

``all_rows=False`` values only rows held (X17 (iii)); ``True`` every row (the native entry
alone).  Receipts with a haircut fall back to ``portfoliolib.receipts_ccy`` for that cohort
(``PyHost``); ``CompiledHost`` hands such a month to ``PyHost``.

usage:  import nhost; nhost.install(P, nhost.PyHost(nk, P.C, P.NS))
The native module is built from ``m2/native`` into ``NATIVE`` (``nhost.build()``).
"""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

import env

env.setup()

from almcore import portfoliolib as pf  # noqa: E402
from almcore.assetlib import risk  # noqa: E402
from universe import _legs_of  # noqa: E402
from almcore.assetlib.attach import _set_arrays  # noqa: E402
import step as st  # noqa: E402

HERE = Path(__file__).resolve().parent
NATIVE = Path(os.environ.get('ALM_NATIVE', '/root/alm_build/m2/a3/native'))
_pc = time.perf_counter


def build():
    """Copy ``m2/native`` to NATIVE and compile it in place."""
    if NATIVE.exists():
        shutil.rmtree(NATIVE)
    shutil.copytree(HERE / 'native', NATIVE)
    subprocess.check_call([sys.executable, 'setup.py', 'build_ext', '--inplace', '-q'],
                          cwd=NATIVE)


def load():
    if str(NATIVE) not in sys.path:
        sys.path.insert(0, str(NATIVE))
    from nkern import nstep
    if not nstep.__file__.endswith('.so'):
        raise ImportError(f'nstep not compiled: {nstep.__file__}')
    return nstep


def nbook(nk, att, R, C, NS, all_rows):
    """The ``NBook`` of an attached book (cached on it); ``R`` the cohort's receipts table."""
    key = '_m2_nbook_all' if all_rows else '_m2_nbook'
    nb = getattr(att, key, None)
    if nb is None:
        b = att.book
        nb = nk.NBook(_set_arrays(b.a, att.codes), b.pk_lo, b.pk_leg, b.pk_ratio,
                      b.pk_cash_ratio, b.pk_deriv_ratio, att.lg_ccy, att.pk_netting, R, C, NS,
                      all_rows)
        nb.set_uv(risk.UnitValues(nb.lv_np, nb.pv_np, nb.pvc_np, nb.pvd_np))
        object.__setattr__(att, key, nb)
    elif R is not None and nb.R_obj is not R:
        nb.set_R(R)
    return nb


def _err(where, t):
    raise ValueError(f'{where} month {t}: a fixing on or before the date is missing')


class PyHost:
    def __init__(self, nk, C, NS, all_rows=False):
        self.nk, self.C, self.NS, self.all_rows = nk, C, NS, all_rows
        self.acc = nk.NAcc(C, NS)
        self.acc_post = nk.NAcc(C, NS)

    def nb(self, att, R=None):
        return nbook(self.nk, att, R, self.C, self.NS, self.all_rows)

    # Policies.month_kernel
    def month(self, c, mi, P):
        K = st.KERNEL
        t0 = _pc() if K.timing else 0.0
        nk, acc = self.nk, self.acc
        nk.acc_reset(acc)
        t, ctx = mi.t, mi.ctx
        vals = {}
        n = 0
        for d, u in c.qty.items():
            att = c.books[d]
            nb = self.nb(att, c.R[d])
            n += nk.bind(nb, u)
            h = P.haircut_rates(d, att, t, 'receipts')
            if isinstance(h, float) and h == 0.0 or not np.any(h):
                err = nk.cohort_month(nb, ctx, t, acc)
            else:
                a, lo = pf.receipts_ccy(att, c.R[d], u, t, self.C, h)
                acc.rec_np[:] = acc.rec_np + a
                acc.lost_np[:] = acc.lost_np + lo
                err = nk.value_held(nb, ctx)
                nk.margin_add(nb, acc)
            if err:
                _err('native kernel', t)
            vals[d] = nb.uv
        out = acc.rec_np.copy(), acc.lost_np.copy(), vals, acc.mtm_np.copy()
        K.n_values += len(vals)
        K.n_receipts += len(vals)
        K.n_mtm += len(vals)
        K.rows_values += n
        if K.timing:
            K.t_values += _pc() - t0
        return out

    # Policies.margin_post
    def margin_post(self, qty, books, vals, NS):
        K = st.KERNEL
        t0 = _pc() if K.timing else 0.0
        nk, acc = self.nk, self.acc_post
        nk.acc_reset(acc)
        for d, u in qty.items():
            nk.margin_units_add(self.nb(books[d]), u, vals[d].pvd, acc)
        K.n_mtm += len(qty)
        if K.timing:
            K.t_mtm += _pc() - t0
        return acc.mtm_np.copy()

    # Policies.valuer (the decision's new cohort; also usable for any cohort)
    def valuer(self, d, att, u, mi):
        K = st.KERNEL
        t0 = _pc() if K.timing else 0.0
        nb = self.nb(att)
        n = self.nk.bind(nb, np.ascontiguousarray(u, float))
        if self.nk.value_held(nb, mi.ctx):
            _err('native valuer', mi.t)
        K.n_values += 1
        K.rows_values += n
        if K.timing:
            K.t_values += _pc() - t0
        return nb.uv


class TableHost(PyHost):
    """F8: per-unit values kept per path in the cohort's own layout and looked up by later runs.
    Books of the simple policy are path-level objects (the opening book; new issues from the
    path's new-issue table, ``fixedprop2.new_issue``), so a table on the book serves every run
    on the path: per month, the rows valued (compact: rows, pv, pvc, pvd, their legs' lv).  A
    run whose held rows are within the stored rows scatters them into the book's arrays (no
    valuation); otherwise the native entry values the held rows (as ``PyHost``) and the entry
    is replaced.  Receipts and margin by the native entry on the bound units.  Bit-equal to
    ``PyHost`` (same kernel, same order)."""

    def __init__(self, nk, C, NS):
        super().__init__(nk, C, NS, False)
        self.hits = self.misses = 0

    @staticmethod
    def _table(att):
        T = getattr(att, '_m2_uvtab', None)
        if T is None:
            T = {}
            object.__setattr__(att, '_m2_uvtab', T)
        return T

    def _lookup(self, att, nb, u, t):
        e = self._table(att).get(t)
        if e is None:
            return False
        held = u != 0
        if (held & ~e[0]).any():
            return False
        _, r, pv, pvc, pvd, lg, lv = e
        nb.pv_np[r] = pv
        nb.pvc_np[r] = pvc
        nb.pvd_np[r] = pvd
        nb.lv_np[lg] = lv
        return True

    def _store(self, att, nb, u, t):
        held = u != 0
        r = np.flatnonzero(held)
        b = att.book
        lg, _ = _legs_of(np.asarray(b.pk_lo, np.int64), b.pk_leg, r)
        self._table(att)[t] = (held, r, nb.pv_np[r], nb.pvc_np[r], nb.pvd_np[r], lg,
                               nb.lv_np[lg])

    def month(self, c, mi, P):
        K = st.KERNEL
        t0 = _pc() if K.timing else 0.0
        nk, acc = self.nk, self.acc
        nk.acc_reset(acc)
        t, ctx = mi.t, mi.ctx
        vals = {}
        n = 0
        for d, u in c.qty.items():
            att = c.books[d]
            nb = self.nb(att, c.R[d])
            n += nk.bind(nb, u)
            h = P.haircut_rates(d, att, t, 'receipts')
            plain = isinstance(h, float) and h == 0.0 or not np.any(h)
            if self._lookup(att, nb, u, t):
                self.hits += 1
                if plain:
                    nk.receipts_add(nb, t, acc)
                else:
                    a, lo = pf.receipts_ccy(att, c.R[d], u, t, self.C, h)
                    acc.rec_np[:] = acc.rec_np + a
                    acc.lost_np[:] = acc.lost_np + lo
                nk.margin_add(nb, acc)
            else:
                self.misses += 1
                if plain:
                    err = nk.cohort_month(nb, ctx, t, acc)
                else:
                    a, lo = pf.receipts_ccy(att, c.R[d], u, t, self.C, h)
                    acc.rec_np[:] = acc.rec_np + a
                    acc.lost_np[:] = acc.lost_np + lo
                    err = nk.value_held(nb, ctx)
                    nk.margin_add(nb, acc)
                if err:
                    _err('native kernel', t)
                self._store(att, nb, u, t)
                K.rows_values += int(np.count_nonzero(u))
            vals[d] = nb.uv
        out = acc.rec_np.copy(), acc.lost_np.copy(), vals, acc.mtm_np.copy()
        K.n_values += len(vals)
        if K.timing:
            K.t_values += _pc() - t0
        return out

    def valuer(self, d, att, u, mi):
        nb = self.nb(att)
        uu = np.ascontiguousarray(u, float)
        self.nk.bind(nb, uu)
        if not self._lookup(att, nb, uu, mi.t):
            return PyHost.valuer(self, d, att, uu, mi) if self._store_after(att, nb, uu, mi) \
                else nb.uv
        return nb.uv

    def _store_after(self, att, nb, u, mi):
        uv = PyHost.valuer(self, None, att, u, mi)
        self._store(att, nb, u, mi.t)
        return False


class Holder:
    """What the compiled Cell reads in a month (rebound by the host each month)."""
    def __init__(self):
        self.B = []
        self.U = []
        self.X = None
        self.n = 0
        self.acc = None


class CompiledHost(PyHost):
    """The cohort loop inside a modelx Cell ``S.kern(t)``; ``space`` is the model's Space."""

    def __init__(self, nk, C, NS, space, all_rows=False):
        super().__init__(nk, C, NS, all_rows)
        self.S = space
        self.H = Holder()
        self.H.acc = self.acc
        space.H = self.H
        space.nk = nk
        self.fallback_months = 0

    def month(self, c, mi, P):
        t = mi.t
        for d in c.qty:
            h = P.haircut_rates(d, c.books[d], t, 'receipts')
            if not (isinstance(h, float) and h == 0.0 or not np.any(h)):
                self.fallback_months += 1
                return PyHost.month(self, c, mi, P)
        K = st.KERNEL
        t0 = _pc() if K.timing else 0.0
        H = self.H
        H.B = [self.nb(c.books[d], c.R[d]) for d in c.qty]
        H.U = list(c.qty.values())
        H.X = mi.ctx
        H.n = len(H.B)
        n = self.S.kern(t)
        if n < 0:
            _err('compiled host', t)
        acc = self.acc
        vals = {d: b.uv for d, b in zip(c.qty, H.B)}
        out = acc.rec_np.copy(), acc.lost_np.copy(), vals, acc.mtm_np.copy()
        K.n_values += H.n
        K.n_receipts += H.n
        K.n_mtm += H.n
        K.rows_values += n
        if K.timing:
            K.t_values += _pc() - t0
        return out


KERN_CELL = '''def kern(t):
    acc = H.acc
    nk.acc_reset(acc)
    n = 0
    for k in range(H.n):
        b = H.B[k]
        n += nk.bind(b, H.U[k])
        if nk.cohort_month(b, H.X, t, acc):
            return -1
    return n
'''


def build_model():
    """The live modelx model NHost (Space S, Cell kern, References nk, H)."""
    import modelx as mx
    m = mx.new_model('NHost')
    s = m.new_space('S')
    s.nk = load()
    s.H = None
    s.new_cells('kern', KERN_CELL)
    return m


def install(P, host):
    """Set the step's hooks to ``host``."""
    P.month_kernel = host.month
    P.margin_post = host.margin_post
    P.valuer = host.valuer
    return P
