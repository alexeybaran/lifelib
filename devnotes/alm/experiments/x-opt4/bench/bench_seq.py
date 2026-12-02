"""Sequences of 50 decisions under each mode; plans compared with the cold reference.

Usage: bench_seq.py SEQ N M MODE K0 [reps]
  SEQ  proj   : the 49 annual decisions recorded from a 600-month portfolio run
                (record_seq.py: holdings change through purchases and maturities, new pool
                every year, prices and targets move)
       shock  : 50 decisions on one book and pool, every per-unit number, price, target and
                cash shocked by ~2% (same structure: the favourable case for reuse)
       trials : one date, 10 funding trials x 5: held units and cash scaled by b in [0.9, 1.1]
  MODE cold | reuse | warm (almopt.session) | param (almopt.param: DECLARE_SHOCKS for shock,
       DECLARE_TRIALS otherwise); K0 = 0 full LP, > 0 column pricing
Fresh process per configuration; ``reps`` repeats of the whole sequence (a fresh Decider
each, so the first decision is always cold); min and median of the mean time of decisions
2..50; the first decision separately."""
import os
import pickle
import statistics
import sys
import time
from dataclasses import replace

from common import emit, stats, rss_mb
import numpy as np

from almopt import xmandate as xm, decision as dc
from almopt.state import LiabTarget, Candidates, Holdings

SEQ, N, M, MODE, K0 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], int(sys.argv[5])
REPS = int(sys.argv[6]) if len(sys.argv) > 6 else 7
md = xm.default_mandate()


def shocked_ev(ev, rng, s=0.02):
    kw = {k: getattr(ev, k) for k in ev.__dataclass_fields__}
    for k in ('v', 'vcash', 'vccy', 'kr', 'krd', 'lad', 'carry', 'vd', 'cost'):
        a = np.asarray(kw[k])
        if a.dtype.kind == 'f':
            kw[k] = a * (1 + s * rng.standard_normal(a.shape))
    return type(ev)(**kw)


def sequence():
    if SEQ == 'proj':
        with open(os.path.expanduser(f'~/alm_build/x-opt4/seq_{N}_{M}.pkl'), 'rb') as f:
            rec = pickle.load(f)['decisions']
        return [(d['state'], d['cands'], d['liab'], d['mkt']) for d in rec]
    inst = dc.Instance(N, M)
    lt, mk = inst.target(), inst.mkt()
    ca = dc.evaluate_pool(inst.prepare(), inst.path, 0, inst.edges)
    st = inst.state()
    rng = np.random.default_rng(42)
    out = []
    for k in range(50):
        if SEQ == 'shock':
            ca2 = Candidates(book=ca.book, ev=shocked_ev(ca.ev, rng), tiehash=ca.tiehash)
            st2 = replace(st, ev=shocked_ev(st.ev, rng),
                          cash=st.cash * (1 + 0.02 * rng.standard_normal(len(st.cash))))
            lt2 = LiabTarget(value_ccy=lt.value_ccy * (1 + 0.02 * rng.standard_normal()),
                             kr=lt.kr * (1 + 0.02 * rng.standard_normal(lt.kr.shape)),
                             lad=lt.lad * (1 + 0.02 * rng.standard_normal(lt.lad.shape)))
            out.append((st2, ca2, lt2, mk))
        else:                                                    # trials
            b = np.linspace(0.9, 1.1, 10)[k % 10]
            out.append((replace(st, q=st.q * b, free=st.free * b, cash=st.cash * b), ca, lt, mk))
    return out


seq = sequence()
t0 = time.perf_counter()
ref = [xm.decide(md, *d) for d in seq]                     # cold full LP: the reference
t_ref = time.perf_counter() - t0


def run_once():
    if MODE == 'param':
        dec = xm.Decider(md, mode='param', declare=xm.DECLARE_SHOCKS if SEQ == 'shock' else
                         xm.DECLARE_TRIALS)
    else:
        dec = xm.Decider(md, mode=MODE, pricing=K0)
    ts, plans, hows = [], [], []
    for d in seq:
        T = {}
        t = time.perf_counter()
        p = dec.decide(*d, timings=T)
        ts.append(time.perf_counter() - t)
        plans.append(p)
        hows.append(T.get('how'))
    return ts, plans, hows, dec


run_once()                                                 # warm-up
first, later, phases = [], [], []
for _ in range(REPS):
    ts, plans, hows, dec = run_once()
    first.append(ts[0])
    later.append(statistics.mean(ts[1:]))


def compare(a, b):
    """Max difference of two plans (units by row) and of their objectives."""
    def units(p):
        d = {('b', int(r)): u for r, u in zip(p.buy_rows, p.buy_units)}
        d.update({('s', int(c), int(r)): u for c, r, u in zip(p.sell_cohort, p.sell_row,
                                                              p.sell_units)})
        d.update({('f', int(f), int(t)): u for f, t, u in zip(p.fx_from, p.fx_to, p.fx_amount)})
        return d
    ua, ub = units(a), units(b)
    keys = set(ua) | set(ub)
    du = max((abs(ua.get(k, 0.0) - ub.get(k, 0.0)) for k in keys), default=0.0)
    return du, abs(a.objective - b.objective) / max(1.0, abs(a.objective))


diffs = [compare(p, r) for p, r in zip(plans, ref)]
bit = [xm.plan_digest(p) == xm.plan_digest(r) for p, r in zip(plans, ref)]
repeat_same = True
ts2, plans2, _, _ = run_once()
repeat_same = all(xm.plan_digest(a) == xm.plan_digest(b) for a, b in zip(plans, plans2))
emit('seq.jsonl', dict(
    seq=SEQ, N=N, M=M, mode=MODE, k0=K0, reps=REPS, decisions=len(seq),
    held=[len(d[0].q) for d in seq][::8], pool=[d[1].book.nu for d in seq][::8],
    first_ms=stats([1e3 * x for x in first]), later_ms=stats([1e3 * x for x in later]),
    hows={h: hows.count(h) for h in set(hows)}, ref_cold_ms_per_decision=1e3 * t_ref / len(seq),
    max_unit_diff=max(d[0] for d in diffs), max_obj_rel_diff=max(d[1] for d in diffs),
    bit_equal_to_cold=sum(bit), repeat_bit_equal=repeat_same,
    statuses=sorted({p.status for p in plans}), peak_rss_mb=rss_mb()))
