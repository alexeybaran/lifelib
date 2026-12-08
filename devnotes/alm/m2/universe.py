"""X17 (v): the instrument universe of a path, separate from holdings.

The instruments of a path are defined once: the opening book (source 0) and each decision's
pool (source dm + 1, the candidates issued at decision dm).  A run holds only units (per
cohort row) and maps each held row to (source, source row) through the row's origin: the
opening cohort's row r is (0, r); the cohort bought at decision dm has origin (dm + 1, r),
and its row r is the pool row ``buy_rows[r]`` of that decision (recorded per run by
``Recording``).  Merged cohorts keep their rows' origins.

``Universe`` holds, per (source, month), a table of per-unit values (``lv``, ``pv``, ``pvc``,
``pvd``) over the source rows that some run has asked for: filled on demand, only rows held
(rows with nonzero units), each computed once per path and month whatever the number of runs.
Storage is compact: a source row (and its legs) gets a slot the first time any run holds it;
a table holds values by slot.  ``keep=False`` drops a month's tables when a later month is
first asked for (runs in lockstep over months); ``keep=True`` keeps every month (runs one
after another on the path).

``Shared(U)`` is the run's ``Policies.valuer``: it gathers a cohort's values from the
tables (the cohort's legs and packages, rows not held left 0, as ``valuers.Rows``); filling
and gathering are one compiled call per (cohort, source) and month
(``kern17.vkern.universe_values``).

Decision-time quantities that depend only on the path and the strategy's settings (the
pool's values with risk, the candidate unit table) are shared through ``share_decisions``:
``decide.DecisionMonth`` reads them from ``path.shared_decision`` when present.
"""
import time

import numpy as np

from almcore.assetlib import risk

import step as st
import valuers

vk = valuers.vk
_pc = time.perf_counter


def _legs_of(pk_lo, pk_leg, rows):
    """Leg entries of packages ``rows``: (leg ids, position of the package in ``rows``)."""
    lo = pk_lo[rows]
    n = pk_lo[rows + 1] - lo
    tot = int(n.sum())
    if not tot:
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    which = np.repeat(np.arange(len(rows)), n)
    start = np.repeat(lo - np.concatenate([[0], np.cumsum(n)[:-1]]), n)
    e = start + np.arange(tot)
    return np.asarray(pk_leg, np.int64)[e], which


class Source:
    __slots__ = ('att', 'pb', 'pk_lo', 'pk_leg', 'pslot', 'lslot', 'np', 'nl', 's_lv', 's_pv',
                 's_pvc', 's_pvd')

    def __init__(self, att):
        self.att = att
        self.pb = valuers.pbook(att)
        b = att.book
        self.pk_lo = np.asarray(b.pk_lo, np.int64)
        self.pk_leg = np.asarray(b.pk_leg, np.int64)
        self.pslot = np.full(b.npkg, -1, np.int64)
        self.lslot = np.full(self.pb.nleg, -1, np.int64)
        self.np = 0
        self.nl = 0
        # scratch (dense over the source) for the kernel's outputs
        self.s_lv = np.zeros(self.pb.nleg)
        self.s_pv = np.zeros(b.npkg)
        self.s_pvc = np.zeros(b.npkg)
        self.s_pvd = np.zeros(b.npkg)

    def register(self, rows):
        new = rows[self.pslot[rows] < 0]
        if len(new):
            new = np.unique(new)
            self.pslot[new] = self.np + np.arange(len(new))
            self.np += len(new)
            legs, _ = _legs_of(self.pk_lo, self.pk_leg, new)
            legs = np.unique(legs[self.lslot[legs] < 0])
            self.lslot[legs] = self.nl + np.arange(len(legs))
            self.nl += len(legs)

    def nbytes(self):
        return int(self.pslot.nbytes + self.lslot.nbytes + self.s_lv.nbytes + 3 * self.s_pv.nbytes)


class Table:
    """Per-unit values of one source at one month, by slot."""
    __slots__ = ('done', 'lv', 'pv', 'pvc', 'pvd')

    def __init__(self, np_, nl):
        self.done = np.zeros(np_, np.uint8)
        self.pv, self.pvc, self.pvd = np.zeros(np_), np.zeros(np_), np.zeros(np_)
        self.lv = np.zeros(nl)

    def fit(self, np_, nl):
        k = np_ - len(self.done)
        if k > 0:
            self.done = np.concatenate([self.done, np.zeros(k, np.uint8)])
            self.pv = np.concatenate([self.pv, np.zeros(k)])
            self.pvc = np.concatenate([self.pvc, np.zeros(k)])
            self.pvd = np.concatenate([self.pvd, np.zeros(k)])
        k = nl - len(self.lv)
        if k > 0:
            self.lv = np.concatenate([self.lv, np.zeros(k)])

    def nbytes(self):
        return int(self.done.nbytes + self.lv.nbytes + 3 * self.pv.nbytes)


class Universe:
    def __init__(self, path, keep=True):
        self.path = path
        self.keep = keep
        self.src = {}
        self.tab = {}
        self.t_max = None
        self.rows_computed = 0      # package-months valued (each once per path)
        self.rows_served = 0        # package-months handed to runs
        self.peak_bytes = 0

    def source(self, s):
        S = self.src.get(s)
        if S is None:
            pool = getattr(self.path, 'new_issues', self.path.pool)     # (vi): not the selection
            att = self.path.opening_book() if s == 0 else pool(s - 1)[0]
            S = self.src[s] = Source(att)
        return S

    def table(self, s, t, S):
        if not self.keep and (self.t_max is None or t > self.t_max):
            if self.t_max is not None:
                self.peak_bytes = max(self.peak_bytes, self.nbytes())
                for k in [k for k in self.tab if k[1] < t]:
                    del self.tab[k]
            self.t_max = t
        T = self.tab.get((s, t))
        if T is None:
            T = self.tab[(s, t)] = Table(S.np, S.nl)
        else:
            T.fit(S.np, S.nl)
        return T

    def gather(self, s, mi, rows, cpk, cpb, lv, pv, pvc, pvd):
        """Source ``s``'s rows ``rows`` at month ``mi.t``: computed once per path and month
        (the slots not yet done), then gathered into a cohort's outputs (its packages
        ``cpk``, book ``cpb``); one compiled call."""
        S = self.source(s)
        S.register(rows)
        T = self.table(s, mi.t, S)
        n = vk.universe_values(S.pb, mi.ctx, rows, cpk, cpb, S.pslot, S.lslot, T.done, T.lv,
                               T.pv, T.pvc, T.pvd, S.s_lv, S.s_pv, S.s_pvc, S.s_pvd,
                               lv, pv, pvc, pvd)
        if S.pb.err:
            raise ValueError('Universe: a fixing on or before the date is missing')
        self.rows_computed += n
        self.rows_served += len(rows)

    def nbytes(self):
        return (sum(T.nbytes() for T in self.tab.values())
                + sum(S.nbytes() for S in self.src.values()))

    def stats(self):
        return dict(rows_computed=self.rows_computed, rows_served=self.rows_served,
                    tables=len(self.tab), sources=len(self.src),
                    table_bytes=self.nbytes(), peak_bytes=max(self.peak_bytes, self.nbytes()),
                    slots_pkg=sum(S.np for S in self.src.values()),
                    slots_leg=sum(S.nl for S in self.src.values()),
                    source_pkg=sum(S.pb.npkg for S in self.src.values()))


class Shared:
    """Per run: ``Policies.valuer`` reading from a shared ``Universe``."""

    def __init__(self, U):
        self.U = U
        self.rowmap = {0: None}     # origin cohort -> its rows' source rows: None (identity),
        #                             rows of source oc, or (source ids, source rows)
        self._groups = {}           # id(att) -> (att, [(source, cohort pkgs, source pkgs)])

    def groups(self, att):
        e = self._groups.get(id(att))
        if e is not None and e[0] is att:
            return e[1]
        org = np.asarray(att.book.pk_origin, np.int64)
        out = []
        for oc in np.unique(org[:, 0]):
            cpk = np.flatnonzero(org[:, 0] == oc).astype(np.int64)
            rm = self.rowmap[int(oc)]
            if rm is None or not isinstance(rm, tuple):
                spk = org[cpk, 1] if rm is None else np.asarray(rm, np.int64)[org[cpk, 1]]
                out.append((int(oc), cpk, np.ascontiguousarray(spk, np.int64)))
                continue
            # (vi): a cohort whose rows come from several sources (seasoned purchases)
            ss, sr = rm[0][org[cpk, 1]], rm[1][org[cpk, 1]]
            for s in np.unique(ss):
                k = ss == s
                out.append((int(s), cpk[k], np.ascontiguousarray(sr[k], np.int64)))
        self._groups[id(att)] = (att, out)
        return out

    def __call__(self, d, att, u, mi):
        t0 = _pc()
        cpb = valuers.pbook(att)
        npk = cpb.npkg
        lv, pv, pvc, pvd = np.zeros(cpb.nleg), np.zeros(npk), np.zeros(npk), np.zeros(npk)
        held = np.asarray(u) != 0
        n = 0
        for s, cpk, spk in self.groups(att):
            h = held[cpk]
            if not h.any():
                continue
            rows = spk[h]
            self.U.gather(s, mi, rows, cpk[h], cpb, lv, pv, pvc, pvd)
            n += len(rows)
        K = st.KERNEL
        K.n_values += 1
        K.rows_values += n
        K.t_values += _pc() - t0
        return risk.UnitValues(lv, pv, pvc, pvd)


class Recording:
    """Strategy wrapper: records each decision's pool rows bought, so the run's new cohort
    (origin dm + 1) maps to the universe's source dm + 1."""

    def __init__(self, inner, valuer):
        self.inner = inner
        self.valuer = valuer

    def plan(self, c, mi, M, P):
        pl, new = self.inner.plan(c, mi, M, P)
        if new:
            rows = np.asarray(pl.buy_rows, np.int64)
            cs = getattr(mi.path, 'cand_source', None)     # (vi): candidates from several sources
            m = cs(mi.t) if cs is not None else None
            self.valuer.rowmap[mi.t + 1] = rows if m is None else (m[0][rows], m[1][rows])
        return pl, new

    def __getattr__(self, k):
        return getattr(self.inner, k)


def share_decisions(path):
    """Share the path-level decision quantities between runs on ``path`` (same strategy
    settings): the pool's values with risk and the candidate unit table per decision month;
    pools are kept (not dropped after their decision)."""
    path.shared_decision = {}
    path.drop_pool = lambda dm: None
    return path.shared_decision
