"""Hazards of kernel-owned state (form K), tested at 100 instruments.

usage: python hazards.py      -> results/hazards.json
Each test states what was done and what was read; "equal" means bit-equal to the stated
reference (the reference run's per-month values, or a fresh item computed in order).
"""
import json, pickle, sys
import numpy as np
import run_model as rm


sys.setrecursionlimit(100000)
N = 100
R = pickle.load(open(f'/root/alm_build/m2/n1/ref_{N}.pkl', 'rb'))
RV = np.array([x['value'] for x in R['months']])
out = {}


def values(s, months=range(600)):
    return np.array([s.value(t) for t in months])


def units_rows(s, t):
    return np.array([s.units(i, t) for i in range(N + 441)])


m, tb, _, path = rm.load('K', 'cy', N)
from nkern import kbook as kb  # noqa: E402  (on sys.path once a model is loaded)

# 1 out-of-order reads on a fresh item (compiled): a detail Cell of month 300 first, then
# value(599) first (the precedents run months 0 .. 599 in order)
s = m.Run[0]
u300 = units_rows(s, 300)
v599 = s.value(599)
seq = m.Run[1]
out['out_of_order'] = dict(
    did='fresh item: units(i, 300) for every i, then value(599), before any other read',
    units_300_equal_in_order_item=bool(np.array_equal(u300, units_rows(seq, 300))),
    value_599_equal_reference=bool(v599 == RV[599]),
    all_months_equal_reference=bool(np.array_equal(values(s), RV)))

# 2 items interleaved month by month (shared PathTab: value table, per-leg cursors, contexts)
SEQ = '/root/alm_build/m2/n1/hz_seq.npz'
if len(sys.argv) > 1 and sys.argv[1] == 'seq':     # the references, one item after the other
    np.savez(SEQ, **{f'r{r}': values(m.Run[r]) for r in (5, 6, 10, 11)})
    sys.exit()
SQ = np.load(SEQ)
a, b = m.Run[5], m.Run[6]
va, vb = [], []
for t in range(600):
    va.append(a.value(t)); vb.append(b.value(t))
out['interleaved_items'] = dict(
    did='Run[5] and Run[6] (Bermuda amounts b1, b2) evaluated alternately month by month, '
        'sharing the PathTab; compared with the same items computed one after the other in '
        'another process (hazards.py seq)',
    run5_equal=bool(np.array_equal(va, SQ['r5'])), run6_equal=bool(np.array_equal(vb, SQ['r6'])))

# 3 two items sharing one kernel book (a Reference copied onto another item)
p, q = m.Run[10], m.Run[11]
before = values(p, range(300))
q.bk = p.bk
vq = values(q, range(300))
v10_rest = values(p, range(300, 600))
vp = np.concatenate([before, v10_rest])
out['shared_book'] = dict(
    did='Run[10] computed to month 299; Run[11].bk set to Run[10].bk (a copied Reference); '
        'Run[11] computed to month 299; then Run[10] read on to month 599',
    run10_first_300_equal=bool(np.array_equal(before, SQ['r10'][:300])),
    run11_equal=bool(np.array_equal(vq, SQ['r11'][:300])),
    run11_months_differing=int(np.sum(vq != SQ['r11'][:300])),
    run10_rest_equal=bool(np.array_equal(v10_rest, SQ['r10'][300:])),
    run10_rest_months_differing=int(np.sum(v10_rest != SQ['r10'][300:])),
    run10_rest_max_rel=float(np.max(np.abs(v10_rest - SQ['r10'][300:]) / np.abs(SQ['r10'][300:]))))

# 4 a Reference changed after a run (compiled: no invalidation)
s0 = m.Run[2]
v_before = values(s0, range(300))
old = m.Run.min_cash
m.Run.min_cash = old * 10 + 1e6
v_after_part = values(s0, range(300, 600))
same_item_full = np.concatenate([v_before, v_after_part])
s_new = m.Run[3]
v_new = values(s_new)
m.Run.min_cash = old
out['reference_change_compiled'] = dict(
    did=f'Run[2] computed to month 299; Run.min_cash set from {old} to {old * 10 + 1e6}; '
        'Run[2] read on to 599; a new item Run[3] computed',
    run2_first_300_still_cached=bool(np.array_equal(v_before, RV[:300])),
    run2_equal_reference_all_months=bool(np.array_equal(same_item_full, RV)),
    run3_new_item_differs_from_reference=bool(not np.array_equal(v_new, RV)))
np.save('/root/alm_build/m2/n1/hz_refchange_new.npy', v_new)

live, tbl, _, _ = rm.load('K', 'live', N)
# 5 live modelx: clear a Cell after a run and recompute (dependents cleared, kernel months
# re-entered without k_pre where pre(t) was not cleared)
sl = live.Run[0]
vl = values(sl)
live.Run[0].floor.clear()
vl2 = values(sl)
out['live_clear_recompute'] = dict(
    did='live model: full run, Run[0].floor.clear() (modelx clears floor and its dependents: '
        'need, fund, closed, everything after), value(t) read again for every month',
    first_equal_reference=bool(np.array_equal(vl, RV)),
    recomputed_equal_reference=bool(np.array_equal(vl2, RV)),
    months_differing=int(np.sum(vl2 != RV)))
# live: a Reference change
live.Run.min_cash = live.Run.min_cash
items_after = len(live.Run.itemspaces) if hasattr(live.Run, 'itemspaces') else None
out['live_reference_change'] = dict(
    did='live model: Run.min_cash re-set (same value) after a run',
    items_left=items_after)

# 6 kernel entries re-entered directly (a mid-month retry): month t's sequence called twice
bk = m.Run[0].bk
res = {}
for t, kind in ((11, 'decision'), (int([t for t, x in enumerate(R['months'])
                                         if x['method'] == 'prorata_funding'][0]), 'funding')):
    s = m.Run[0]
    u_next = units_rows(s, t + 1)
    rows_before = np.array([kb.k_units(bk, i, t) for i in range(N + 441)])
    if kind == 'decision':
        kb.k_decide(bk, t, s.liq_pre(t), s.floor(t), s.fx_cost)     # second k_decide, no k_pre
    else:
        kb.k_fund(bk, t, s.need(t), s.fx_cost)
    kb.k_close(bk, t)
    rows_twice = np.array([kb.k_units(bk, i, t) for i in range(N + 441)])
    kb.k_pre(bk, t)
    kb.k_vpre(bk, t, 0.0)
    if kind == 'decision':
        kb.k_decide(bk, t, s.liq_pre(t), s.floor(t), s.fx_cost)
    else:
        kb.k_fund(bk, t, s.need(t), s.fx_cost)
    kb.k_close(bk, t)
    rows_full = np.array([kb.k_units(bk, i, t) for i in range(N + 441)])
    res[kind] = dict(month=t,
                     second_entry_without_k_pre_equal=bool(np.array_equal(rows_before, rows_twice)),
                     max_abs_diff_without_k_pre=float(np.max(np.abs(rows_twice - rows_before))),
                     full_sequence_again_equal=bool(np.array_equal(rows_before, rows_full)),
                     next_month_cells_cached_unchanged=bool(np.array_equal(u_next, units_rows(s, t + 1))))
out['kernel_reentry'] = dict(
    did='after a full compiled run: month t re-entered (k_decide / k_fund then k_close) without '
        'k_pre, then the full sequence k_pre, k_vpre, k_decide / k_fund, k_close',
    **res)

# 7 export / pickle
pk = {}
for nm, obj in (('KBook', m.Run[0].bk), ('PathTab', tb)):
    try:
        pickle.dumps(obj)
        pk[nm] = 'pickled'
    except Exception as e:
        pk[nm] = f'{type(e).__name__}: {e}'[:160]
import subprocess
import os
probe = ("import sys; sys.path[:0] = [%r, %r, %r]; import nenv; "
         "from NK_nomx import mx_model as m; print(m.Run[0].value(0))"
         % (str(rm.HERE), str(rm.ROOT / 'K'), os.environ['ALM_NATIVE']))
done = subprocess.run([sys.executable, '-c', probe], capture_output=True, text=True)
pk['exported_without_attach'] = dict(
    did='the exported model imported and Run[0].value(0) read without nalm.attach (PathTab '
        'Reference None, as exported)', returncode=done.returncode,
    stderr_tail=done.stderr.strip().splitlines()[-1:] if done.stderr else [])
out['export_pickle'] = pk

(rm.HERE / 'results' / 'hazards.json').write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
