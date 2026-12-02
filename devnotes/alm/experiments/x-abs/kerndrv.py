"""Python-side driver of the loan kernel (used by representation (c) Cells and the benchmarks)."""
import numpy as np

import absparams as P

ATTRS = ('kind', 'cpn0', 'margin', 'rfreq', 'floor', 'cap', 'term', 'age0', 'io', 'fico', 'ltv',
         'sfee')


def params():
    """The kernel's constants, in its order, from absparams (read at call time)."""
    return np.array([P.TURNOVER, P.RAMP, P.REFI_MAX, P.REFI_MID, P.REFI_SLOPE, P.BURN, P.CPR_CAP,
                     P.CDR_BASE, P.FICO_REF, P.FICO_SCALE, P.LTV_REF, P.IO_SHOCK,
                     float(P.IO_SHOCK_MONTHS), P.SEV_A, P.SEV_B, P.SEV_MIN, P.SEV_MAX])


def initial_state(pool):
    n = len(pool['bal0'])
    return (np.ascontiguousarray(pool['bal0'], dtype=float), np.ascontiguousarray(pool['cpn0'], dtype=float),
            np.zeros(n), np.zeros((n, P.LAG)))


def state_at(states, q):
    """(bal, rate, cum, pend) at saved close q from a states array [n, nsave, NSTATE]."""
    s = states[:, q, :]
    return (np.ascontiguousarray(s[:, 0]), np.ascontiguousarray(s[:, 1]),
            np.ascontiguousarray(s[:, 2]), np.ascontiguousarray(s[:, 3:]))


def run(kern, pool, v0, state, mr, idx, save_v=(), r0=0, r1=None, start=None, coh=None, ncoh=1,
        prm=None):
    """Rows [6, 361] (or [ncoh, 6, 361] when coh is given) and states [n, len(save_v), NSTATE].

    v0 is the view's start; a loan with a later start month (bought by a revolving pool) starts
    there, with the state given for it in ``state``."""
    n = len(pool['bal0'])
    r1 = n if r1 is None else r1
    v0s = np.full(n, v0, dtype=np.int64) if start is None else np.maximum(np.asarray(start, dtype=np.int64), v0)
    cidx = np.zeros(n, dtype=np.int64) if coh is None else np.ascontiguousarray(coh, dtype=np.int64)
    rows = np.zeros((ncoh, 6, P.NW))
    sv = np.asarray(save_v, dtype=np.int64)
    states = np.zeros((n, len(sv), P.NSTATE)) if len(sv) else np.zeros((1, 1, P.NSTATE))
    bal, rate, cum, pend = state
    kern.project(*(np.ascontiguousarray(pool[a]) for a in ATTRS), v0s, cidx, bal, rate, cum, pend,
                 np.ascontiguousarray(mr), np.ascontiguousarray(idx), r0, r1, rows,
                 sv if len(sv) else np.zeros(0, dtype=np.int64), states,
                 params() if prm is None else prm)
    return (rows[0] if coh is None else rows), states


def run_views(kern, pool, v0, state, mr, idx, prm=None):
    """Rows [nv, 6, 361] of nv views from one close (mr, idx: [nv, 361])."""
    n = len(pool['bal0'])
    rows = np.zeros((mr.shape[0], 6, P.NW))
    bal, rate, cum, pend = state
    kern.project_views(*(np.ascontiguousarray(pool[a]) for a in ATTRS), v0, bal, rate, cum, pend,
                       np.ascontiguousarray(mr), np.ascontiguousarray(idx), 0, n, rows,
                       params() if prm is None else prm)
    return rows
