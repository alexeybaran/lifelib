"""Python driver of the loan library: allocation, chunking, threads (plain Python).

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
  project_tables  the generic engine on given tables (per loan, per group of loans, by age, ...)
  project_split   rate_tables + project_tables, tables for all loans materialised
  project_chunked the same, tables filled per chunk (memory: chunk x views x months)
Inspection (opt-in, separate entry points; the pool runs above do not change):
  loan_rows_fused / loan_rows_tables   [m, 8, nw] rows of chosen loans in one view, with the
                  note rate (LOAN_ROWS)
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
    rows = np.zeros((nchunk, nv, ncoh, nw, NROWS))      # the kernels' layout: month, then row
    sv = _c(save_v, np.int64)
    est = np.zeros((n, len(sv), 2 + lag))
    bst = np.zeros((n, len(sv)))
    return rows, sv, est, bst


def _reduce(rows_c):
    """Chunk sums in chunk order, returned as [nv, ncoh, 7, nw]."""
    out = rows_c[0].copy()
    for c in range(1, rows_c.shape[0]):
        out += rows_c[c]
    return np.ascontiguousarray(out.transpose(0, 1, 3, 2))


def _t(T, k, r0, r1):
    return T[k][r0:r1]


def same_prefix(mr, idx):
    """[nv] for each view k, the last month w whose inputs (mr[k, w-1], idx[k, w-1]) and those
    of every earlier month equal view 0's (0 for view 0)."""
    nv, nw = idx.shape
    out = np.zeros(nv, dtype=np.int64)
    for k in range(1, nv):
        eq = (mr[k] == mr[0]) & (idx[k] == idx[0])
        out[k] = nw - 1 if eq.all() else int(np.argmin(eq))
    return out


def project_fused(tape, v0, state, mr, idx, cp, cd, cs, lag, save_v=(), start=None, coh=None,
                  ncoh=1, chunk=256, threads=1, share='auto'):
    """(rows [nv, ncoh, 7, nw], est [n, ns, 2+lag], bst [n, ns]) with the standard formulas.
    share: 'auto' uses project_grouped when the loans have at most SHARE_MAX prepayment keys
    per loan (the same result, bit for bit); True / False force it on / off."""
    T = tape_arrays(tape)
    n = len(T['bal0'])
    nv, nw = idx.shape
    v0s, cc = _starts(n, v0, start), _coh(n, coh)
    if share is not False and n:
        keys = prepay_keys(T, v0s, state, float(cp[1]))
        if share is True or len(keys[1]) <= SHARE_MAX * n:
            return project_grouped(T, v0, state, mr, idx, cp, cd, cs, lag, save_v, start, coh,
                                   ncoh, chunk, threads, keys)
    rows_c, sv, est, bst = _outputs(n, nv, ncoh, nw, len(chunks(n, chunk)), save_v, lag)
    mr, idx = _c(mr), _c(idx)
    cp, cd, cs = _c(cp), _c(cd), _c(cs)
    assert nv <= 8, 'at most 8 views per call'
    same = same_prefix(mr, idx)

    def run(ci, r0, r1):
        fused.project_std(*(_t(T, k, r0, r1) for k in TERMS), T['fico'][r0:r1], T['ltv'][r0:r1],
                          v0s[r0:r1], cc[r0:r1], state['bal'][r0:r1], state['rate'][r0:r1],
                          state['cum'][r0:r1], state['pend'][r0:r1], mr, idx, cp, cd, cs, lag,
                          rows_c[ci], sv, est[r0:r1], bst[r0:r1], same)
    _for_chunks(n, chunk, threads, run)
    return _reduce(rows_c), est, bst


# ------------------------------------------------------------------ shared by exact key
# The standard prepayment rate of a loan in month w under view k is a function of its note-rate
# path (fixed: the coupon; floating: margin, reset frequency and phase, floor, cap, the rate at
# the start), its start month and burnout state, the view, and its age only while it is not
# yet seasoned (age < ramp). Loans with equal values of all these (compared bit for bit) get
# the same SMM from the same operands; the table is filled once per key (one representative,
# the member with the longest remaining term) and the engine reads row g[i] (its gp argument).

SHARE_MAX = 0.5     # project_fused shares when there are at most this many keys per loan


_NOF, _NOG = np.zeros((0, 0)), np.zeros(0, np.int64)     # no shared frac table
_MULT = np.random.default_rng(20261202).integers(1, 2**63, 16, dtype=np.uint64) | np.uint64(1)


def _exact_groups(B):
    """Group index of each row of B [n, m] (bit patterns): rows are equal iff their groups are.
    A hash of each row sorts fast; the groups are then checked row by row against their first
    member, and a full row sort is used on a collision."""
    with np.errstate(over='ignore'):
        h = (B * _MULT[:B.shape[1]]).sum(axis=1)
        h ^= h >> np.uint64(29)
    _, first, g = np.unique(h, return_index=True, return_inverse=True)
    g = _c(np.asarray(g).reshape(-1), np.int64)
    if not (B == B[first[g]]).all():
        V = np.ascontiguousarray(B).view(np.dtype((np.void, 8 * B.shape[1]))).ravel()
        g = _c(np.unique(V, return_inverse=True)[1].reshape(-1), np.int64)
    return g


def prepay_keys(tape, v0s, state, ramp):
    """(g [n] key index of each loan, rep [ng] one member per key, the longest remaining term)."""
    T = tape_arrays(tape)
    n = len(T['bal0'])
    if n == 0:
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    flt = T['kind'] == 1
    seasoned = T['age0'] + v0s + 1 >= ramp
    K = np.stack([T['kind'].astype(float), np.where(flt, 0.0, T['cpn0']),
                  np.where(flt, T['margin'], 0.0), np.where(flt, T['rfreq'], 0).astype(float),
                  np.where(flt, T['age0'] % np.maximum(T['rfreq'], 1), 0).astype(float),
                  np.where(flt, T['floor'], 0.0), np.where(flt, T['cap'], 0.0),
                  np.where(flt, np.asarray(state['rate'], float), 0.0), v0s.astype(float),
                  np.asarray(state['cum'], float),
                  np.where(seasoned, -1, T['age0']).astype(float)], axis=1)
    g = _exact_groups(np.ascontiguousarray(K).view(np.uint64))
    order = np.lexsort((-(T['term'] - T['age0']), g))
    first = np.r_[True, g[order][1:] != g[order][:-1]]
    return g, _c(order[first], np.int64)


def frac_shared(T):
    """A fixed loan's scheduled share by distinct coupon and remaining term (engine.frac_table):
    (ftab [ncoupons, max term + 1], fg [n] row of each loan, -1 for floating loans)."""
    fixed = T['kind'] == 0
    cpn, inv = np.unique(T['cpn0'][fixed], return_inverse=True)
    fg = np.full(len(T['kind']), -1, dtype=np.int64)
    fg[fixed] = np.asarray(inv).reshape(-1)
    ftab = np.zeros((len(cpn), int(T['term'].max(initial=1)) + 1))
    engine.frac_table(_c(cpn), ftab)
    return ftab, fg


def project_grouped(tape, v0, state, mr, idx, cp, cd, cs, lag, save_v=(), start=None, coh=None,
                    ncoh=1, chunk=256, threads=1, keys=None):
    """As project_fused, with the prepayment rates filled once per exact key (one shared
    read-only table [ng, nv, nw], built before the chunks) and the generic engine reading row
    g[i]; default rates per loan and chunk (view-independent). Bit for bit project_fused."""
    T = tape_arrays(tape)
    n = len(T['bal0'])
    nv, nw = idx.shape
    v0s, cc = _starts(n, v0, start), _coh(n, coh)
    mr, idx, cp, cd, cs = _c(mr), _c(idx), _c(cp), _c(cd), _c(cs)
    g, rep = prepay_keys(T, v0s, state, cp[1]) if keys is None else keys
    R = {k: _c(T[k][rep], T[k].dtype) for k in TERMS[:8]}
    rate_r, cum_r = _c(np.asarray(state['rate'])[rep]), _c(np.asarray(state['cum'])[rep])
    mrp, idxp = (mr[:1], idx[:1]) if cp[2] == 0.0 else (mr, idx)   # refinancing off: no
    smm = np.zeros((len(rep), idxp.shape[0], nw))                   # market input, one view
    v0r = v0s[rep]

    def fill(_, r0, r1):
        behaviour.fill_prepay(*(R[k][r0:r1] for k in TERMS[:8]), v0r[r0:r1], rate_r[r0:r1],
                              cum_r[r0:r1], mrp, idxp, cp, lag, smm[r0:r1], np.zeros(0, np.int64),
                              np.zeros((r1 - r0, 0)))
    _for_chunks(len(rep), max(1, -(-len(rep) // threads)), threads, fill)
    ftab, fg = frac_shared(T)
    rows_c, sv, est, bst = _outputs(n, nv, ncoh, nw, len(chunks(n, chunk)), save_v, lag)

    def run(ci, r0, r1):
        m = r1 - r0
        mdr = np.zeros((m, 1, nw))
        behaviour.fill_default(T['fico'][r0:r1], T['ltv'][r0:r1], T['io'][r0:r1],
                               T['term'][r0:r1], T['age0'][r0:r1], v0s[r0:r1], cd, mdr[:, 0])
        sev = np.zeros(m)
        behaviour.fill_severity(T['ltv'][r0:r1], cs, sev)
        loc, zero = np.arange(m, dtype=np.int64), np.zeros(m, dtype=np.int64)
        engine.amortise(*(_t(T, k, r0, r1) for k in TERMS), v0s[r0:r1], cc[r0:r1],
                        _c(state['bal'][r0:r1]), _c(state['rate'][r0:r1]),
                        _c(state['pend'][r0:r1]), smm, g[r0:r1], zero, mdr, loc, zero, sev, lag,
                        idx, rows_c[ci], sv, est[r0:r1], ftab, fg[r0:r1])
    _for_chunks(n, chunk, threads, run)
    if len(sv) and n:
        gcum = np.zeros((len(rep), nw))
        behaviour.cum_path(*(R[k] for k in TERMS[:8]), v0r, rate_r, cum_r, _c(mr[0]),
                           _c(idx[0]), gcum)
        mat = T['term'] - T['age0']
        last = np.minimum(nw - 1, np.maximum(v0s, mat) + lag)
        for q, w in enumerate(sv):
            col = np.minimum(w, np.maximum(mat, v0s))
            ok = (w >= v0s) & (w <= last)
            bst[:, q] = np.where(ok, gcum[g, np.clip(col, 0, nw - 1)], 0.0)
    return _reduce(rows_c), est, bst


def prepay_table(tape, v0, state, mr, idx, cp, lag, save_v=(), start=None, r0=0, r1=None,
                 out=None):
    """SMM by the standard formula for loans r0..r1: smm [m, nv, nw]; burnout state bst [m, ns]."""
    T = tape_arrays(tape)
    n = len(T['bal0'])
    r1 = n if r1 is None else r1
    m = r1 - r0
    if cp[2] == 0.0:        # refinancing off: no market input, one table row for every view
        mr, idx = mr[:1], idx[:1]
    nv, nw = idx.shape
    v0s = _starts(n, v0, start)[r0:r1]
    sv = _c(save_v, np.int64)
    smm = np.zeros((m, nv, nw)) if out is None else out
    bst = np.zeros((m, len(sv)))
    behaviour.fill_prepay(*(_t(T, k, r0, r1) for k in TERMS[:8]), v0s, _c(state['rate'][r0:r1]),
                          _c(state['cum'][r0:r1]), _c(mr), _c(idx), _c(cp), lag, smm, sv, bst)
    return smm, bst


def default_table(tape, v0, cd, nw, start=None, r0=0, r1=None, threads=1, chunk=256):
    """MDR by the standard formula for loans r0..r1: mdr [m, 1, nw] (view-independent), filled
    by chunks of loans on `threads` threads (each loan's row on its own: the same values)."""
    T = tape_arrays(tape)
    n = len(T['bal0'])
    r1 = n if r1 is None else r1
    v0s = _starts(n, v0, start)
    mdr = np.zeros((r1 - r0, 1, nw))
    cd = _c(cd)

    def fill(_, a, b):
        behaviour.fill_default(T['fico'][r0 + a:r0 + b], T['ltv'][r0 + a:r0 + b],
                               T['io'][r0 + a:r0 + b], T['term'][r0 + a:r0 + b],
                               T['age0'][r0 + a:r0 + b], v0s[r0 + a:r0 + b], cd, mdr[a:b, 0])
    _for_chunks(r1 - r0, chunk, threads, fill)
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
    table is loan i; chunks read their slice); else the row of each loan (e.g. one row shared by
    all loans). offp/offd None: tables by calendar month; else the column offset per loan (age0
    for tables by age)."""
    T = tape_arrays(tape)
    n = len(T['bal0'])
    nv, nw = idx.shape
    v0s, cc = _starts(n, v0, start), _coh(n, coh)
    rows_c, sv, est, _ = _outputs(n, nv, ncoh, nw, len(chunks(n, chunk)), save_v, lag)
    idx, sev = _c(idx), _c(sev)
    zero = np.zeros(n, dtype=np.int64)
    ftab, fg = frac_shared(T)
    offp = zero if offp is None else _c(offp, np.int64)
    offd = zero if offd is None else _c(offd, np.int64)

    def run(ci, r0, r1):
        loc = np.arange(r1 - r0, dtype=np.int64)
        sp, gpc = (smm[r0:r1], loc) if gp is None else (smm, _c(gp[r0:r1], np.int64))
        sd, gdc = (mdr[r0:r1], loc) if gd is None else (mdr, _c(gd[r0:r1], np.int64))
        engine.amortise(*(_t(T, k, r0, r1) for k in TERMS), v0s[r0:r1], cc[r0:r1],
                        state['bal'][r0:r1], state['rate'][r0:r1], state['pend'][r0:r1],
                        sp, gpc, offp[r0:r1], sd, gdc, offd[r0:r1], sev[r0:r1], lag, idx,
                        rows_c[ci], sv, est[r0:r1], ftab, fg[r0:r1])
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
    ftab, fg = frac_shared(T)

    def run(ci, r0, r1):
        smm, mdr, sev, b = rate_tables(T, v0, state, mr, idx, cp, cd, cs, lag, save_v, start,
                                       r0, r1)
        bst[r0:r1] = b
        loc = np.arange(r1 - r0, dtype=np.int64)
        zero = np.zeros(r1 - r0, dtype=np.int64)
        engine.amortise(*(_t(T, k, r0, r1) for k in TERMS), v0s[r0:r1], cc[r0:r1],
                        state['bal'][r0:r1], state['rate'][r0:r1], state['pend'][r0:r1],
                        smm, loc, zero, mdr, loc, zero, sev, lag, idx, rows_c[ci], sv,
                        est[r0:r1], ftab, fg[r0:r1])
    _for_chunks(n, chunk, threads, run)
    return _reduce(rows_c), est, bst


def severity(tape, cs):
    out = np.zeros(len(tape['bal0']))
    behaviour.fill_severity(_c(tape['ltv']), _c(cs), out)
    return out


def table_bytes(*tables):
    return int(sum(t.nbytes for t in tables))


# ------------------------------------------------------------------ per-loan rows (inspection)
# Opt-in and outside the projection: the chosen loans run through the same kernels, each loan
# its own cohort, in one view; the note rate comes from engine.rate_path (the same note_rate).
# The pool entry points above are untouched, so they cost nothing more.

LOAN_ROWS = ROWS + ('rate',)


def _select(tape, sel):
    s = np.asarray(sel)
    if s.dtype == bool:
        s = np.flatnonzero(s)
    return np.ascontiguousarray(s, dtype=np.int64)


def _sub_state(state, s):
    return {k: _c(np.asarray(v)[s]) for k, v in state.items()}


def _with_rate(sub, v0s, st, idx1, lag, rows):
    T = tape_arrays(sub)
    m, nw = len(v0s), idx1.shape[0]
    rate = np.zeros((m, nw))
    engine.rate_path(*(T[k] for k in TERMS[:8]), v0s, _c(st['rate']), lag, _c(idx1), rate)
    return np.ascontiguousarray(np.concatenate([rows, rate[:, None, :]], axis=1))


def loan_rows_fused(tape, sel, v0, state, mr, idx, cp, cd, cs, lag, view=0, start=None):
    """[m, 8, nw] rows LOAN_ROWS (ni, sp, up, rc, bl, ls, df, note rate) of the loans sel
    (positions or a boolean mask) in view `view`, by the standard formulas."""
    s = _select(tape, sel)
    m = len(s)
    if m == 0:
        return np.zeros((0, len(LOAN_ROWS), idx.shape[1]))
    sub, st = take(tape, s), _sub_state(state, s)
    v0s = _starts(len(np.asarray(tape['bal0'])), v0, start)[s]
    idx1 = _c(idx[view:view + 1])
    rows = project_fused(sub, v0, st, _c(mr[view:view + 1]), idx1, cp, cd, cs, lag, start=v0s,
                         coh=np.arange(m), ncoh=max(m, 1), chunk=max(m, 1))[0][0]
    return _with_rate(sub, v0s, st, idx1[0], lag, rows)


def loan_rows_tables(tape, sel, v0, state, idx, smm, mdr, sev, lag, gp=None, offp=None, gd=None,
                     offd=None, view=0, start=None):
    """The same through the generic engine on given rate tables (arguments as project_tables,
    for all loans of the tape)."""
    s = _select(tape, sel)
    m = len(s)
    if m == 0:
        return np.zeros((0, len(LOAN_ROWS), idx.shape[1]))
    sub, st = take(tape, s), _sub_state(state, s)
    v0s = _starts(len(np.asarray(tape['bal0'])), v0, start)[s]
    idx1 = _c(idx[view:view + 1])
    smm = smm[:, view:view + 1] if smm.shape[1] > 1 else smm
    mdr = mdr[:, view:view + 1] if mdr.shape[1] > 1 else mdr
    smm, gp = (_c(smm[s]), None) if gp is None else (_c(smm), np.asarray(gp)[s])
    mdr, gd = (_c(mdr[s]), None) if gd is None else (_c(mdr), np.asarray(gd)[s])
    offp = None if offp is None else np.asarray(offp)[s]
    offd = None if offd is None else np.asarray(offd)[s]
    rows = project_tables(sub, v0, st, idx1, smm, mdr, _c(np.asarray(sev)[s]), lag, gp, offp, gd,
                          offd, start=v0s, coh=np.arange(m), ncoh=max(m, 1), chunk=max(m, 1))[0][0]
    return _with_rate(sub, v0s, st, idx1[0], lag, rows)
