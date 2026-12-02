"""Python driver of the loan library: allocation, chunking, threads, buckets (plain Python).

A *tape* is a dict of per-loan arrays: contract terms ``kind cpn0 margin rfreq floor cap term
age0 io sfee`` (engine), ``bal0``, and the attributes the standard formulas read (``fico
ltv``). A *state* at a close is a dict: ``bal rate pend`` (engine: balance, note rate, defaults
of the last ``lag`` months) and ``cum`` (the standard prepayment model's burnout state).

Every entry point splits the loans into fixed chunks of ``chunk`` loans, runs the chunks (on
``threads`` threads: the compiled kernels release the GIL) into one row buffer per chunk, and
adds the buffers in chunk order. Results therefore do not depend on the number of threads, and
the fused and the split paths, which share the chunking, agree bit for bit.

Entry points (all return rows [nv, ncoh, 7, nw]; with ``save_v``, states at those closes):
  project_fused   standard formulas inside the loan loop (fused.project_std); no tables
  rate_tables     the standard formulas as tables: smm [n, nv, nw], mdr [n, 1, nw], sev [n]
                  (prepay_table, default_table: one of them)
  project_tables  the generic engine on given tables (per loan, per bucket, by age, ...)
  project_split   rate_tables + project_tables, tables for all loans materialised
  project_chunked the same, tables filled per chunk (memory: chunk x views x months)
  buckets / project_grouped   behavioural buckets: rates of a representative per bucket
"""
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from loanlib import behaviour, engine, fused

TERMS = ('kind', 'cpn0', 'margin', 'rfreq', 'floor', 'cap', 'term', 'age0', 'io', 'sfee')
INT_FIELDS = ('kind', 'rfreq', 'term', 'age0', 'io')
NROWS = 7
ROWS = engine.ROWS


def _c(a, dt=np.float64):
    return np.ascontiguousarray(a, dtype=dt)


def tape_arrays(tape):
    """Contiguous typed arrays of the tape (int64 for integer fields)."""
    out = {}
    for k, v in tape.items():
        out[k] = _c(v, np.int64 if k in INT_FIELDS else np.float64)
    return out


def take(tape, rows):
    return {k: np.ascontiguousarray(np.asarray(v)[rows]) for k, v in tape.items()}


def fresh_state(tape, lag):
    n = len(tape['bal0'])
    return {'bal': _c(tape['bal0']), 'rate': _c(tape['cpn0']), 'pend': np.zeros((n, lag)),
            'cum': np.zeros(n)}


def state_at(est, bst, q, rows=None):
    """The state at saved close q (est [n, ns, 2+lag], bst [n, ns]), optionally for some loans."""
    e = est[:, q, :] if rows is None else est[rows, q, :]
    out = {'bal': _c(e[:, 0]), 'rate': _c(e[:, 1]), 'pend': _c(e[:, 2:])}
    if bst is not None:
        out['cum'] = _c(bst[:, q] if rows is None else bst[rows, q])
    return out


def chunks(n, chunk):
    return [(r0, min(n, r0 + chunk)) for r0 in range(0, n, chunk)] or [(0, 0)]


def _for_chunks(n, chunk, threads, fn):
    parts = chunks(n, chunk)
    if threads <= 1 or len(parts) == 1:
        for ci, (r0, r1) in enumerate(parts):
            fn(ci, r0, r1)
    else:
        with ThreadPoolExecutor(threads) as ex:
            list(ex.map(lambda a: fn(*a), [(ci, r0, r1) for ci, (r0, r1) in enumerate(parts)]))
    return len(parts)


def _starts(n, v0, start):
    if start is None:
        return np.full(n, v0, dtype=np.int64)
    return np.maximum(_c(start, np.int64), v0)


def _coh(n, coh):
    return np.zeros(n, dtype=np.int64) if coh is None else _c(coh, np.int64)


def _outputs(n, nv, ncoh, nw, nchunk, save_v, lag):
    rows = np.zeros((nchunk, nv, ncoh, NROWS, nw))
    sv = _c(save_v, np.int64)
    est = np.zeros((n, len(sv), 2 + lag))
    bst = np.zeros((n, len(sv)))
    return rows, sv, est, bst


def _reduce(rows_c):
    out = rows_c[0].copy()
    for c in range(1, rows_c.shape[0]):
        out += rows_c[c]
    return out


def _t(T, k, r0, r1):
    return T[k][r0:r1]


def project_fused(tape, v0, state, mr, idx, cp, cd, cs, lag, save_v=(), start=None, coh=None,
                  ncoh=1, chunk=256, threads=1):
    """(rows [nv, ncoh, 7, nw], est [n, ns, 2+lag], bst [n, ns]) with the standard formulas."""
    T = tape_arrays(tape)
    n = len(T['bal0'])
    nv, nw = idx.shape
    v0s, cc = _starts(n, v0, start), _coh(n, coh)
    rows_c, sv, est, bst = _outputs(n, nv, ncoh, nw, len(chunks(n, chunk)), save_v, lag)
    mr, idx = _c(mr), _c(idx)
    cp, cd, cs = _c(cp), _c(cd), _c(cs)

    def run(ci, r0, r1):
        fused.project_std(*(_t(T, k, r0, r1) for k in TERMS), T['fico'][r0:r1], T['ltv'][r0:r1],
                          v0s[r0:r1], cc[r0:r1], state['bal'][r0:r1], state['rate'][r0:r1],
                          state['cum'][r0:r1], state['pend'][r0:r1], mr, idx, cp, cd, cs, lag,
                          rows_c[ci], sv, est[r0:r1], bst[r0:r1])
    _for_chunks(n, chunk, threads, run)
    return _reduce(rows_c), est, bst


def prepay_table(tape, v0, state, mr, idx, cp, lag, save_v=(), start=None, r0=0, r1=None,
                 out=None):
    """SMM by the standard formula for loans r0..r1: smm [m, nv, nw]; burnout state bst [m, ns]."""
    T = tape_arrays(tape)
    n = len(T['bal0'])
    r1 = n if r1 is None else r1
    m = r1 - r0
    nv, nw = idx.shape
    v0s = _starts(n, v0, start)[r0:r1]
    sv = _c(save_v, np.int64)
    smm = np.zeros((m, nv, nw)) if out is None else out
    bst = np.zeros((m, len(sv)))
    behaviour.fill_prepay(*(_t(T, k, r0, r1) for k in TERMS[:8]), v0s, _c(state['rate'][r0:r1]),
                          _c(state['cum'][r0:r1]), _c(mr), _c(idx), _c(cp), lag, smm, sv, bst)
    return smm, bst


def default_table(tape, v0, cd, nw, start=None, r0=0, r1=None):
    """MDR by the standard formula for loans r0..r1: mdr [m, 1, nw] (view-independent)."""
    T = tape_arrays(tape)
    n = len(T['bal0'])
    r1 = n if r1 is None else r1
    v0s = _starts(n, v0, start)[r0:r1]
    mdr = np.zeros((r1 - r0, 1, nw))
    behaviour.fill_default(T['fico'][r0:r1], T['ltv'][r0:r1], T['io'][r0:r1], T['term'][r0:r1],
                           T['age0'][r0:r1], v0s, _c(cd), mdr[:, 0])
    return mdr


def rate_tables(tape, v0, state, mr, idx, cp, cd, cs, lag, save_v=(), start=None, r0=0, r1=None):
    """Standard-formula rate tables of loans r0..r1: smm [m, nv, nw], mdr [m, 1, nw], sev [m],
    and the burnout state at save_v, bst [m, ns]."""
    nw = idx.shape[1]
    smm, bst = prepay_table(tape, v0, state, mr, idx, cp, lag, save_v, start, r0, r1)
    mdr = default_table(tape, v0, cd, nw, start, r0, r1)
    T = tape_arrays(tape)
    r1 = len(T['bal0']) if r1 is None else r1
    sev = np.zeros(r1 - r0)
    behaviour.fill_severity(T['ltv'][r0:r1], _c(cs), sev)
    return smm, mdr, sev, bst


def project_tables(tape, v0, state, idx, smm, mdr, sev, lag, gp=None, offp=None, gd=None,
                   offd=None, save_v=(), start=None, coh=None, ncoh=1, chunk=256, threads=1):
    """The generic engine on given rate tables. gp/gd None: one table row per loan (row i of the
    table is loan i; chunks read their slice); else the row of each loan. offp/offd None: tables
    by calendar month; else the column offset per loan (age0 for tables by age)."""
    T = tape_arrays(tape)
    n = len(T['bal0'])
    nv, nw = idx.shape
    v0s, cc = _starts(n, v0, start), _coh(n, coh)
    rows_c, sv, est, _ = _outputs(n, nv, ncoh, nw, len(chunks(n, chunk)), save_v, lag)
    idx, sev = _c(idx), _c(sev)
    zero = np.zeros(n, dtype=np.int64)
    offp = zero if offp is None else _c(offp, np.int64)
    offd = zero if offd is None else _c(offd, np.int64)

    def run(ci, r0, r1):
        loc = np.arange(r1 - r0, dtype=np.int64)
        sp, gpc = (smm[r0:r1], loc) if gp is None else (smm, _c(gp[r0:r1], np.int64))
        sd, gdc = (mdr[r0:r1], loc) if gd is None else (mdr, _c(gd[r0:r1], np.int64))
        engine.amortise(*(_t(T, k, r0, r1) for k in TERMS), v0s[r0:r1], cc[r0:r1],
                        state['bal'][r0:r1], state['rate'][r0:r1], state['pend'][r0:r1],
                        sp, gpc, offp[r0:r1], sd, gdc, offd[r0:r1], sev[r0:r1], lag, idx,
                        rows_c[ci], sv, est[r0:r1])
    _for_chunks(n, chunk, threads, run)
    return _reduce(rows_c), est


def project_split(tape, v0, state, mr, idx, cp, cd, cs, lag, save_v=(), start=None, coh=None,
                  ncoh=1, chunk=256, threads=1, keep=None):
    """Standard rate tables for all loans, then the engine (the tables are materialised).
    keep: a dict that receives the tables (for inspection and memory accounting)."""
    smm, mdr, sev, bst = rate_tables(tape, v0, state, mr, idx, cp, cd, cs, lag, save_v, start)
    if keep is not None:
        keep.update(smm=smm, mdr=mdr, sev=sev)
    rows, est = project_tables(tape, v0, state, idx, smm, mdr, sev, lag, save_v=save_v,
                               start=start, coh=coh, ncoh=ncoh, chunk=chunk, threads=threads)
    return rows, est, bst


def project_chunked(tape, v0, state, mr, idx, cp, cd, cs, lag, save_v=(), start=None, coh=None,
                    ncoh=1, chunk=256, threads=1):
    """As project_split, but each chunk fills its own tables and runs the engine on them: table
    memory is chunk x views x months per thread instead of loans x views x months."""
    T = tape_arrays(tape)
    n = len(T['bal0'])
    nv, nw = idx.shape
    v0s, cc = _starts(n, v0, start), _coh(n, coh)
    rows_c, sv, est, bst = _outputs(n, nv, ncoh, nw, len(chunks(n, chunk)), save_v, lag)
    idx = _c(idx)

    def run(ci, r0, r1):
        smm, mdr, sev, b = rate_tables(T, v0, state, mr, idx, cp, cd, cs, lag, save_v, start,
                                       r0, r1)
        bst[r0:r1] = b
        loc = np.arange(r1 - r0, dtype=np.int64)
        zero = np.zeros(r1 - r0, dtype=np.int64)
        engine.amortise(*(_t(T, k, r0, r1) for k in TERMS), v0s[r0:r1], cc[r0:r1],
                        state['bal'][r0:r1], state['rate'][r0:r1], state['pend'][r0:r1],
                        smm, loc, zero, mdr, loc, zero, sev, lag, idx, rows_c[ci], sv,
                        est[r0:r1])
    _for_chunks(n, chunk, threads, run)
    return _reduce(rows_c), est, bst


# ---------------------------------------------------------------- behavioural buckets

def buckets(tape, cpn_band=0.0025, age_band=12, fico_band=20.0, ltv_band=0.05):
    """Behavioural buckets of a tape and their representatives (balance-weighted means).

    Prepayment bucket: kind, term, coupon band (fixed) or margin, reset frequency and reset
    phase (floating), age band. Default bucket: FICO band, LTV band, age band, IO length.
    Returns (rep_p, gp, rep_d, gd): representative tapes (a 'loan' each, term 10**6 so that its
    rates are filled for every month) and the bucket of each loan."""
    T = tape_arrays(tape)
    w = T['bal0']
    age_b = T['age0'] // age_band
    fixed = T['kind'] == 0
    cb = np.where(fixed, np.round(T['cpn0'] / cpn_band), np.round(T['margin'] / 1e-4))
    phase = np.where(fixed, 0, T['age0'] % T['rfreq'])
    kp = np.stack([T['kind'], T['term'], cb.astype(np.int64), T['rfreq'], phase, age_b], axis=1)
    _, gp = np.unique(kp, axis=0, return_inverse=True)
    kd = np.stack([np.round(T['fico'] / fico_band).astype(np.int64),
                   np.round(T['ltv'] / ltv_band).astype(np.int64), age_b, T['io']], axis=1)
    _, gd = np.unique(kd, axis=0, return_inverse=True)
    gp, gd = gp.ravel().astype(np.int64), gd.ravel().astype(np.int64)

    def rep(g, fields_mean, fields_first):
        G = int(g.max()) + 1
        W = np.bincount(g, weights=w, minlength=G)
        out = {}
        for f in fields_mean:
            out[f] = np.bincount(g, weights=w * T[f], minlength=G) / W
        first = np.zeros(G, dtype=np.int64)
        first[g[::-1]] = np.arange(len(g))[::-1]
        for f in fields_first:
            out[f] = T[f][first].copy()
        out['bal0'] = W
        return out

    rep_p = rep(gp, ('cpn0', 'margin', 'floor', 'cap'), ('kind', 'rfreq', 'io', 'sfee', 'fico', 'ltv'))
    age_mean = np.bincount(gp, weights=w * T['age0'], minlength=len(rep_p['bal0'])) / rep_p['bal0']
    rep_p['age0'] = np.round(age_mean).astype(np.int64)
    # keep a floating representative on its bucket's reset phase
    flt = rep_p['kind'] == 1
    ph = np.zeros(len(rep_p['bal0']), dtype=np.int64)
    ph[gp] = phase
    rep_p['age0'] = np.where(flt, rep_p['age0'] + (ph - rep_p['age0']) % rep_p['rfreq'], rep_p['age0'])
    rep_p['term'] = np.full(len(rep_p['bal0']), 10 ** 6, dtype=np.int64)
    rep_d = rep(gd, ('fico', 'ltv'), ('kind', 'io'))
    age_d = np.bincount(gd, weights=w * T['age0'], minlength=len(rep_d['bal0'])) / rep_d['bal0']
    rep_d['age0'] = np.round(age_d).astype(np.int64)
    rep_d['term'] = np.full(len(rep_d['bal0']), 10 ** 6, dtype=np.int64)
    return rep_p, gp, rep_d, gd


def grouped_tables(rep_p, rep_d, v0, rate, cum, mr, idx, cp, cd, lag, save_v=()):
    """Rate tables by bucket: smm [Gp, nv, nw] from each prepayment representative started at v0
    from (rate, cum) [Gp] (the members' balance-weighted note rate and the bucket's burnout state),
    mdr [Gd, 1, nw]; the buckets' burnout state at save_v, bst [Gp, ns]."""
    nv, nw = idx.shape
    Gp, Gd = len(rep_p['bal0']), len(rep_d['bal0'])
    R = tape_arrays(rep_p)
    D = tape_arrays(rep_d)
    sv = _c(save_v, np.int64)
    smm = np.zeros((Gp, nv, nw))
    bst = np.zeros((Gp, len(sv)))
    behaviour.fill_prepay(*(R[k] for k in TERMS[:8]), np.full(Gp, v0, dtype=np.int64), _c(rate),
                          _c(cum), _c(mr), _c(idx), _c(cp), lag, smm, sv, bst)
    mdr = np.zeros((Gd, 1, nw))
    behaviour.fill_default(D['fico'], D['ltv'], D['io'], D['term'], D['age0'],
                           np.full(Gd, v0, dtype=np.int64), _c(cd), mdr[:, 0])
    return smm, mdr, bst


def bucket_rate(gp, Gp, bal, rate):
    """Balance-weighted note rate of each bucket's live loans (the representative's rate at a
    close); a bucket with no balance keeps 0 (its rates are then never read)."""
    W = np.bincount(gp, weights=bal, minlength=Gp)
    R = np.bincount(gp, weights=bal * rate, minlength=Gp)
    return np.divide(R, W, out=np.zeros(Gp), where=W > 0)


def severity(tape, cs):
    out = np.zeros(len(tape['bal0']))
    behaviour.fill_severity(_c(tape['ltv']), _c(cs), out)
    return out


def table_bytes(*tables):
    return int(sum(t.nbytes for t in tables))
