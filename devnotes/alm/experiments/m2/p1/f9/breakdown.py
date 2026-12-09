"""F9: the monthly kernel (part 2) of W1 run 0's path taken apart, on the cohorts and units the
step actually holds each month.

usage:
  python breakdown.py check RUN                      -> results/check_<RUN>.json
      counts (rows, legs, flows, live flows by family / maturity / over time, curve look-ups,
      exp calls, zero-unit rows), what each month reads, and bit-equality of every variant
  quiet-run taskset -c 3 python breakdown.py time RUN   -> results/stages_<RUN>.jsonl (a line)
      stage timings, warm (contexts as a repeated run finds them: memo filled) and cold (fresh
      contexts: memo empty, as a first run), -O3 and -O3 -march=native builds of f9kern
RUN: simple   the simple policy (fixedprop2.FixedProportions2, pro-rata funding; f8 settings)
     rule     the rule (decide.Deciding on run 0, pro-rata funding)
Both decided by the policy (not replayed); native entry, plain-Python host, rows held.
The run itself is only the recorder: each month's (book, units) pairs and context are kept
(PyHost.month wrapped), then every stage is run over all 600 recorded months, one call per
cohort-month with bind before it, as the host does.
"""
import json
import os
import resource
import sys
import time
from pathlib import Path

os.environ.setdefault('M2_FUNDING', 'prorata')
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'f8'))
sys.path.insert(0, str(HERE.parent / 'x01'))
import simple_run as sr  # noqa: E402   (env, m2/, f2 on sys.path)
from simple_run import st, nhost, np  # noqa: E402
import env  # noqa: E402
from almcore import marketlib as mkl  # noqa: E402

_pc = time.perf_counter
nk = nhost.load()
import f9kern as fk  # noqa: E402   (built into nhost.NATIVE, see RECORD)
import f9kern_nat as fkn  # noqa: E402
import f9kern_natnc as fknc  # noqa: E402   (-march=native -ffp-contract=off)
FAMS = ['ASSET_SWAP', 'BOND', 'FRN', 'HEDGED_FX_BOND', 'IRS']


class Rec:
    def __init__(self):
        self.months = []        # (t, ctx, [(att, nb, u, d)])
        self.flags = {}         # t -> dict(decision, funding, value)


def record(run):
    R = Rec()
    m0 = nhost.PyHost.month

    def month(self, c, mi, P):
        coh = []
        for d, u in c.qty.items():
            att = c.books[d]
            nb = self.nb(att, c.R[d])
            coh.append((att, nb, np.array(u, float, copy=True), d))
        R.months.append((mi.t, mi.ctx, coh))
        return m0(self, c, mi, P)
    nhost.PyHost.month = month
    seen = []
    a0 = st._apply_plan

    def apply(c, mi, M, P_, plan, *x):
        seen.append((mi, M))
        return a0(c, mi, M, P_, plan, *x)
    st._apply_plan = apply
    t0 = _pc()
    if run == 'simple':
        path, spec, S, mis, nk_, U, _ = sr.setup('py', False)
        sr.one_run(path, spec, S, mis, nk_, U, 'py', checks=False)
    else:
        from identity import setup_run
        path, spec, S, P, strat = setup_run(env.CAPTURE, 0, 'strategy')
        nhost.install(P, nhost.PyHost(nk, P.C, P.NS))
        mis = [path.month_inputs(t, spec) for t in path.cap.months]
        c0, _ = st.opening_carry(path, spec, P)
        st.run_loop(c0, mis, P, strat)
    st._apply_plan = a0
    for mi, M in seen:
        R.flags[M.t] = dict(decision=bool(mi.is_decision),
                            funding=M.plan.method == 'prorata_funding', method=M.plan.method,
                            value=bool(np.isfinite(M.value)))
    nhost.PyHost.month = m0
    return path, R, _pc() - t0


def fresh_ctx(path, t):
    return mkl.make_context(path.info, path.scen_path, t + 1, mkl.Shock('none'), path.n_table,
                            path.fixings)


def run_stage(R, path, fn, cold, extra=None, rows='held'):
    """Seconds of fn over every recorded cohort-month (bind before each call, timed apart)."""
    tb = ts = 0.0
    for t, ctx, coh in R.months:
        if cold:
            ctx = fresh_ctx(path, t)
        for att, nb, u, d in coh:
            b = nb if rows == 'held' else nhost.nbook(nk, att, None, nb.C, nb.NS, True)
            t0 = _pc()
            nk.bind(b, u)
            t1 = _pc()
            if extra is None:
                fn(b, ctx)
            else:
                fn(b, ctx, *extra(att, b))
            ts += _pc() - t1
            tb += t1 - t0
    return ts, tb


def run_rec(R, fn_kind):
    ts = 0.0
    for t, ctx, coh in R.months:
        acc = nk.NAcc(coh[0][1].C, coh[0][1].NS) if coh else None
        for att, nb, u, d in coh:
            nk.bind(nb, u)
            t1 = _pc()
            if fn_kind == 'rec':
                fk.s_rec(nb, t, acc)
            else:
                fk.s_mar(nb, acc)
            ts += _pc() - t1
    return ts


D0 = 45000


class Cur:
    """Per-pass cursors (one per cohort book), reset at the start of each pass over the months."""
    def __init__(self):
        self.d = {}

    def __call__(self, att, b):
        c = self.d.get(id(b))
        if c is None:
            c = self.d[id(b)] = fk.cur0(b)
        return (c,)


def cur_fac(cur):
    def f(att, b):
        return facA(att, b) + cur(att, b)
    return f


def facA(att, b):
    A = getattr(att, '_f9_A', None)
    if A is None:
        A = fk.fac_A(b, D0)
        object.__setattr__(att, '_f9_A', A)
    return A, D0


def cmd_time(a):
    run = a[0]
    load = os.getloadavg()
    path, R, t_rec = record(run)
    out = dict(run=run, loadavg_start=load, record_s=t_rec, months=len(R.months),
               cohort_months=sum(len(c) for _, _, c in R.months))
    S = {}
    for cold in (False, True):
        tag = 'cold' if cold else 'warm'
        for name, mod, fn in [
                ('sched', 'O3', fk.s_sched), ('df', 'O3', fk.s_df), ('dfz', 'O3', fk.s_dfz),
                ('leg', 'O3', fk.s_leg), ('full', 'O3', fk.s_full), ('pv', 'O3', fk.s_pv),
                ('cohort_month', 'O3', None),
                ('inl0', 'O3', lambda b, c: fk.s_inl(b, c, 0)),
                ('inl1', 'O3', lambda b, c: fk.s_inl(b, c, 1)),
                ('inl2', 'O3', lambda b, c: fk.s_inl(b, c, 2)),
                ('sched', 'nat', fkn.s_sched), ('df', 'nat', fkn.s_df), ('dfz', 'nat', fkn.s_dfz),
                ('inl0', 'nat', lambda b, c: fkn.s_inl(b, c, 0)),
                ('inl1', 'nat', lambda b, c: fkn.s_inl(b, c, 1))]:
            if name == 'cohort_month':
                acc = nk.NAcc(R.months[0][2][0][1].C, R.months[0][2][0][1].NS)
                ts = tb = 0.0
                for t, ctx, coh in R.months:
                    if cold:
                        ctx = fresh_ctx(path, t)
                    for att, nb, u, d in coh:
                        t0 = _pc()
                        nk.bind(nb, u)
                        t1 = _pc()
                        nk.cohort_month(nb, ctx, t, acc)
                        ts += _pc() - t1
                        tb += t1 - t0
            else:
                ts, tb = run_stage(R, path, fn, cold)
            S[f'{name}.{mod}.{tag}'] = ts
            S[f'bind.{tag}'] = tb
        ts, _ = run_stage(R, path, lambda b, c, A, d0: fk.s_fac(b, c, A, d0), cold, extra=facA)
        S[f'fac.O3.{tag}'] = ts
        ts, _ = run_stage(R, path, lambda b, c, A, d0: fkn.s_fac(b, c, A, d0), cold, extra=facA)
        S[f'fac.nat.{tag}'] = ts
        for mod, m in (('O3', fk), ('nat', fkn), ('natnc', fknc)):
            ts, _ = run_stage(R, path, lambda b, c, cu, m=m: m.s_cur(b, c, 0, cu), cold, extra=Cur())
            S[f'cur0.{mod}.{tag}'] = ts
        ts, _ = run_stage(R, path, lambda b, c, cu: fk.s_cur(b, c, 1, cu), cold, extra=Cur())
        S[f'cur1.O3.{tag}'] = ts
        ts, _ = run_stage(R, path, lambda b, c, cu: fk.s_cur(b, c, 2, cu), cold, extra=Cur())
        S[f'cur2.O3.{tag}'] = ts
        for mod, m in (('O3', fk), ('nat', fkn)):
            ts, _ = run_stage(R, path, lambda b, c, A, d0, cu, m=m: m.s_faccur(b, c, A, d0, cu),
                              cold, extra=cur_fac(Cur()))
            S[f'faccur.{mod}.{tag}'] = ts
        ts, _ = run_stage(R, path, lambda b, c: fknc.s_inl(b, c, 0), cold)
        S[f'inl0.natnc.{tag}'] = ts
        if not cold:
            S['dfm.O3.warm'] = run_stage(R, path, fk.s_dfm, False)[0]
            S['dfm.nat.warm'] = run_stage(R, path, fkn.s_dfm, False)[0]
            S['full_allrows.O3.warm'] = run_stage(R, path, fk.s_full, False, rows='all')[0]
            S['bind_allrows.warm'] = run_stage(R, path, fk.s_full, False, rows='all')[1]
        else:
            S['full_allrows.O3.cold'] = run_stage(R, path, fk.s_full, True, rows='all')[0]
    S['rec'] = run_rec(R, 'rec')
    S['mar'] = run_rec(R, 'mar')
    # the memo fill done ahead in one C loop (B5): the cells a month uses, into a fresh context
    tf = tm = 0.0
    nc = 0
    for t, ctx, coh in R.months:
        M = fk.memo_copy(ctx)
        cs, ds = np.nonzero(M)
        cs = cs.astype(np.int32)
        ds = ds.astype(np.int32)
        t0 = _pc()
        c2 = fresh_ctx(path, t)
        t1 = _pc()
        fk.memo_prefill(c2, cs, ds)
        tf += _pc() - t1
        tm += t1 - t0
        nc += len(cs)
    S['memo_prefill'] = tf
    S['context_make'] = tm
    out['memo_cells'] = nc
    # the step's units products (Python: u @ pv per cohort, as step 5 and the month's value)
    t0 = _pc()
    for t, ctx, coh in R.months:
        v = 0.0
        for att, nb, u, d in coh:
            v += float(u @ nb.uv.pv)
    S['units_dot_py'] = _pc() - t0
    out['seconds'] = S
    out['maxrss_mb'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    with open(HERE / 'results' / f"stages_{run}{os.environ.get('F9_TAG', '')}.jsonl", 'a') as f:
        f.write(json.dumps(out, default=float) + '\n')
    print(json.dumps({k: round(v, 4) for k, v in S.items()}))


def cmd_check(a):
    run = a[0]
    path, R, t_rec = record(run)
    nm = len(R.months)
    per = np.zeros((nm, 10))
    hist = np.zeros(60, np.int64)
    fam_rows = np.zeros((nm, len(FAMS)))
    fam_live = np.zeros((nm, len(FAMS)))
    all_per = np.zeros((nm, 10))
    zero_live = 0.0
    memo_cells = np.zeros(nm)
    eq = dict(inl0=0, inl1=0, inl2=0, inl0_nat=0, fac_nat_vs_fac=0, cur0=0, cur0_natnc=0,
              faccur_vs_fac=0, inl0_natnc=0)
    CU, CU2, CU3 = Cur(), Cur(), Cur()
    fac_err = 0.0
    nat_err = 0.0
    n_ck = 0
    ncoh = np.zeros(nm)
    t_of = np.zeros(nm, int)
    for i, (t, ctx, coh) in enumerate(R.months):
        t_of[i] = t
        ncoh[i] = len(coh)
        c2 = fresh_ctx(path, t)
        for att, nb, u, d in coh:
            nk.bind(nb, u)
            o = np.zeros(10)
            fk.counts(nb, ctx, hist, o)
            per[i] += o
            fams = np.asarray(att.book.pk_family)
            code = np.searchsorted(FAMS, fams)
            lp = np.zeros(nb.npkg)
            fk.live_by_pkg(nb, ctx.date, lp)
            held = u != 0
            fam_rows[i] += np.bincount(code[held], minlength=len(FAMS))
            fam_live[i] += np.bincount(code, weights=lp, minlength=len(FAMS))
            ba = nhost.nbook(nk, att, None, nb.C, nb.NS, True)
            nk.bind(ba, u)
            oa = np.zeros(10)
            fk.counts(ba, ctx, np.zeros(60, np.int64), oa)
            all_per[i] += oa
            # bit-equality of the variants against the production entry (same rows, same ctx)
            nk.bind(nb, u)
            nk.value_held(nb, c2)                     # cold context: fills c2's memo
            ref = [x.copy() for x in (nb.pv_np, nb.pvc_np, nb.pvd_np)]
            fk.s_inl(nb, ctx, 0)
            eq['inl0'] += sum(int((x != y).sum()) for x, y in
                              zip(ref, (nb.pv_np, nb.pvc_np, nb.pvd_np)))
            fk.s_inl(nb, ctx, 1)
            eq['inl1'] += int((ref[0] != nb.pv_np).sum())
            fk.s_inl(nb, ctx, 2)
            der = np.asarray(att.pk_netting) >= 0
            eq['inl2'] += int((ref[2][der] != nb.pvd_np[der]).sum())
            fk.s_cur(nb, ctx, 0, *CU(att, nb))
            eq['cur0'] += sum(int((x != y).sum()) for x, y in
                              zip(ref, (nb.pv_np, nb.pvc_np, nb.pvd_np)))
            fknc.s_cur(nb, ctx, 0, *CU2(att, nb))
            eq['cur0_natnc'] += sum(int((x != y).sum()) for x, y in
                                    zip(ref, (nb.pv_np, nb.pvc_np, nb.pvd_np)))
            fknc.s_inl(nb, ctx, 0)
            eq['inl0_natnc'] += sum(int((x != y).sum()) for x, y in
                                    zip(ref, (nb.pv_np, nb.pvc_np, nb.pvd_np)))
            fkn.s_inl(nb, ctx, 0)
            got = (nb.pv_np.copy(), nb.pvc_np.copy(), nb.pvd_np.copy())
            eq['inl0_nat'] += sum(int((x != y).sum()) for x, y in zip(ref, got))
            for x, y in zip(ref, got):
                m = x != 0
                if m.any():
                    nat_err = max(nat_err, float(np.max(np.abs(y[m] / x[m] - 1))))
            A, d0 = facA(att, nb)
            fk.s_fac(nb, ctx, A, d0)
            f1 = nb.pv_np.copy()
            m = ref[0] != 0
            if m.any():
                fac_err = max(fac_err, float(np.max(np.abs(f1[m] / ref[0][m] - 1))))
            fkn.s_fac(nb, ctx, A, d0)
            eq['fac_nat_vs_fac'] += int((f1 != nb.pv_np).sum())
            fk.s_faccur(nb, ctx, A, d0, *CU3(att, nb))
            eq['faccur_vs_fac'] += int((f1 != nb.pv_np).sum())
            n_ck += int(held.sum())
        memo_cells[i] = np.count_nonzero(fk.memo_copy(c2))
        # memo prefill gives the lazy fill's values (B5)
        if i % 50 == 0:
            M = fk.memo_copy(ctx)
            cs, ds = np.nonzero(M)
            c3 = fresh_ctx(path, t)
            fk.memo_prefill(c3, cs.astype(np.int32), ds.astype(np.int32))
            eq.setdefault('prefill_cells_diff', 0)
            M3 = fk.memo_copy(c3)
            eq['prefill_cells_diff'] += int((M3 != M).sum())
            w = np.argwhere(M3 != M)
            if len(w):
                eq.setdefault('prefill_diff_cells', []).extend(
                    [(int(t), int(x), int(y), float(M[x, y]), float(M3[x, y])) for x, y in w[:4]])
    F = R.flags
    flags = np.array([[F.get(t, {}).get('decision', False), F.get(t, {}).get('funding', False),
                       F.get(t, {}).get('value', False)] for t in t_of])
    rows, legs, flows, live = per[:, 0], per[:, 1], per[:, 2], per[:, 3]
    by_dec = {}
    for k in range(0, nm, 60):
        s = slice(k, k + 60)
        by_dec[f'months {k}-{min(k + 59, nm - 1)}'] = dict(
            rows=float(rows[s].mean()), live_per_row=float(live[s].sum() / rows[s].sum()),
            cohorts=float(ncoh[s].mean()))
    res = dict(
        run=run, months=nm, cohort_months=int(ncoh.sum()),
        totals=dict(row_months=float(rows.sum()), leg_months=float(legs.sum()),
                    flow_months=float(flows.sum()), live_flow_months=float(live.sum()),
                    live_fixed=float(per[:, 4].sum()), live_float_fixed=float(per[:, 5].sum()),
                    live_float_projected=float(per[:, 6].sum()), zs_exp=float(per[:, 7].sum()),
                    df_day_calls_in_legs=float(per[:, 8].sum()),
                    other_ccy_pkg_legs=float(per[:, 9].sum()),
                    df_day_calls_pkg=float(3 * per[:, 9].sum() + ncoh.sum()),
                    memo_cells_filled=float(memo_cells.sum())),
        per_row_month=dict(legs=float(legs.sum() / rows.sum()), flows=float(flows.sum() / rows.sum()),
                           live=float(live.sum() / rows.sum())),
        live_per_row_by_family={f: float(fam_live[:, j].sum() / max(fam_rows[:, j].sum(), 1))
                                for j, f in enumerate(FAMS)},
        row_months_by_family={f: float(fam_rows[:, j].sum()) for j, f in enumerate(FAMS)},
        live_by_family={f: float(fam_live[:, j].sum()) for j, f in enumerate(FAMS)},
        over_time=by_dec,
        live_by_years_to_payment=hist.tolist(),
        all_rows=dict(row_months=float(all_per[:, 0].sum()), live_flow_months=float(all_per[:, 3].sum()),
                      flow_months=float(all_per[:, 2].sum())),
        months_reading=dict(decision=int(flags[:, 0].sum()), funding=int(flags[:, 1].sum()),
                            value=int(flags[:, 2].sum()), quarterly_value=int(((t_of % 3) == 2).sum())),
        bit_equality=dict(differing_values=eq, rows_checked=n_ck,
                          fac_max_rel_err_pv=fac_err, nat_max_rel_err=nat_err),
        record_s=t_rec,
        note='counts over the rows held each month (bind of the recorded units); all_rows: the '
             'same cohorts with every row; differing_values: number of differing doubles '
             'against nstep.value_held on a cold context')
    (HERE / 'results' / f'check_{run}.json').write_text(json.dumps(res, indent=1, default=float))
    per_m = dict(t=t_of.tolist(), rows=rows.tolist(), live=live.tolist(), cohorts=ncoh.tolist(),
                 flags=flags.astype(int).tolist(), memo_cells=memo_cells.tolist(),
                 fam_rows=fam_rows.tolist(), fam_live=fam_live.tolist())
    (HERE / 'results' / f'months_{run}.json').write_text(json.dumps(per_m))
    print(json.dumps({k: res[k] for k in ('totals', 'per_row_month', 'live_per_row_by_family',
                                          'all_rows', 'months_reading', 'bit_equality')},
                     default=float))


if __name__ == '__main__':
    {'time': cmd_time, 'check': cmd_check}[sys.argv[1]](sys.argv[2:])
