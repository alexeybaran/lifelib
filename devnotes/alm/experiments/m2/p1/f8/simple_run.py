"""F8: the simple policy (``fixedprop2.FixedProportions2``, pro-rata funding) on W1 run 0's path:
a first run and repeated runs on the same path, by part, in one process.

usage:
  quiet-run taskset -c 3 python simple_run.py time HOST [REPEATS]   -> results/simple_timing.jsonl
  python simple_run.py check                                         identity py vs table host
HOST: py     F2's native entry (rows held), values computed every run
      table  values kept per path in the books' layout and looked up by later runs; receipts and
             margin native (nhost.TableHost)
Settings of timed runs: plan checks off (``P.checks = False``; on in ``check``), decision
records off, output = a default aggregated reducer (month, cash and value in the reporting
currency: three floats a month).  Decided by the policy (not replayed).
Parts per run: decisions (strategy ``plan`` + its trade application), funding (``P.funding`` +
its trade application), kernels (step.KERNEL: values, receipts, margin), outputs (the reducer),
opening (opening carry), rest (the loop outside these: the step's Python), unattributed = wall -
sum.  Path-level work before the first run (path data, contexts of 600 months, pools) is timed
as 'path' (F7 breaks it down).
"""
import json
import os
import resource
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'f2'))
import native_run as nr  # noqa: E402,F401  (env, m2/ and x01/ on sys.path)
from native_run import st, nhost, np  # noqa: E402
import fixedprop2 as fp  # noqa: E402
import pathdata  # noqa: E402
import universe  # noqa: E402
import env  # noqa: E402

_pc = time.perf_counter
RUN = 0


def setup(host, checks):
    t0 = _pc()
    path = pathdata.PathData(env.CAPTURE, RUN)
    spec = path.cap.run_spec['spec']
    S = st.strategy_object(path, spec)
    mis = [path.month_inputs(t, spec) for t in path.cap.months]
    for dm in path.cap.manifest['decisions']:
        path.pool(dm)
    universe.share_decisions(path)          # pools kept for every run on the path
    t_path = _pc() - t0
    nk = nhost.load()
    U = None
    return path, spec, S, mis, nk, U, t_path


class Parts:
    def __init__(self):
        self.d = dict(decisions=0.0, funding=0.0, outputs=0.0, apply_dec=0.0, apply_fund=0.0)
        self.n_dec = self.n_fund = 0


def one_run(path, spec, S, mis, nk, U, host, checks, emit_kind='agg', fast_hold=True, b=None):
    if b is not None:                       # a Bermuda-style trial: opening Scaled(amount=b)
        import dataclasses
        spec = dataclasses.replace(spec, opening=dataclasses.replace(spec.opening, amount=float(b)))
    P = st.make_policies(path, spec, S.params, S, trial=RUN)          # funding: pro rata
    P.checks = checks
    strat = fp.FixedProportions2(S.params, P=P, keep_records=False)
    P.fast_hold = fast_hold                 # True: no pf.apply in months without trade or maturity
    if host == 'table':
        H = nhost.TableHost(nk, P.C, P.NS)
        strat_run = strat
    else:
        H = nhost.PyHost(nk, P.C, P.NS, False)
        strat_run = strat
    nhost.install(P, H)
    pt = Parts()
    fx = path.fxv
    out = []

    def emit(M):
        t1 = _pc()
        out.append((M.t, float(M.cash @ fx[M.t]), M.value))
        pt.d['outputs'] += _pc() - t1
        return None
    def emit_trial(M):
        t1 = _pc()
        out.append(dict(t=M.t, cash=M.cash, value=M.value,
                        nsell=sum(int((dq < 0).sum()) for dq in M.dq.values()
                                  if M.plan.method == 'prorata_funding')))
        pt.d['outputs'] += _pc() - t1
        return None
    P.emit = {'agg': emit, 'trial': emit_trial}.get(emit_kind, st.emit_none)
    f0 = P.funding

    def fund(*a, **k):
        t1 = _pc()
        try:
            return f0(*a, **k)
        finally:
            pt.d['funding'] += _pc() - t1
            pt.n_fund += 1
    P.funding = fund
    inner = strat_run.plan

    class Slot:
        def plan(self, c, mi, M, P_):
            t1 = _pc()
            try:
                return inner(c, mi, M, P_)
            finally:
                pt.d['decisions'] += _pc() - t1
                pt.n_dec += 1
    a0 = st._apply_plan

    def apply(c, mi, M, P_, plan, *x):
        t1 = _pc()
        try:
            return a0(c, mi, M, P_, plan, *x)
        finally:
            k = 'apply_fund' if plan.method == 'prorata_funding' else 'apply_dec'
            pt.d[k] += _pc() - t1
    st._apply_plan = apply
    K = st.KERNEL
    K.reset()
    K.timing = True
    c_0 = time.process_time()
    t0 = _pc()
    c0, _ = st.opening_carry(path, spec, P)
    t_open = _pc() - t0
    carry, _, _ = st.run_loop(c0, mis, P, Slot())
    wall = _pc() - t0
    cpu = time.process_time() - c_0
    st._apply_plan = a0
    kern = dict(values=K.t_values, receipts=K.t_receipts, margin=K.t_mtm)
    parts = dict(decisions=pt.d['decisions'] + pt.d['apply_dec'],
                 funding=pt.d['funding'] + pt.d['apply_fund'],
                 kernels=sum(kern.values()), outputs=pt.d['outputs'], opening=t_open)
    parts['rest'] = wall - sum(parts.values())
    return dict(wall_s=wall, cpu_s=cpu, parts=parts, kernels=kern, n_dec=pt.n_dec,
                n_fund=pt.n_fund, rows_valued=K.rows_values,
                end_cash=out[-1][1] if out and emit_kind == 'agg' else None,
                end_value=out[-1][2] if out and emit_kind == 'agg' else None,
                fp_times=dict(fp.TIMES)), out


def table_bytes(path):
    """Bytes of the per-path value tables (on the opening book and the new-issue books)."""
    atts = [path.opening_book()] + [e[0] for e in getattr(path, '_m2_new_issues', {}).values()]
    n = 0
    for att in atts:
        for e in getattr(att, '_m2_uvtab', {}).values():
            n += sum(x.nbytes for x in e)
    return n


def cmd_time(a):
    host = a[0]
    reps = int(a[1]) if len(a) > 1 else 4
    load = os.getloadavg()
    c_0 = time.process_time()
    path, spec, S, mis, nk, U, t_path = setup(host, False)
    runs = []
    for i in range(1 + reps):
        for k in fp.TIMES:
            fp.TIMES[k] = 0
        r, _ = one_run(path, spec, S, mis, nk, U, host, checks=False)
        r['run'] = 'first' if i == 0 else 'repeat'
        if host == 'table':
            r['table_bytes'] = table_bytes(path)
        runs.append(r)
    res = dict(host=host, loadavg_start=load, path_s=t_path, runs=runs,
               process_cpu_s=time.process_time() - c_0,
               maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
               settings='decided by the policy; checks off; records off; aggregated output')
    with open(HERE / 'results' / 'simple_timing.jsonl', 'a') as f:
        f.write(json.dumps(res, default=float) + '\n')
    print(json.dumps(dict(host=host, path_s=round(t_path, 3),
                          runs=[dict(w=round(r['wall_s'], 3), **{k: round(v, 3) for k, v in
                                                                  r['parts'].items()})
                                for r in runs]), default=float))


def cmd_seq(a):
    """The framework's funding solve (frameworks/bermuda/solve.funding_solve, as f3/trials.py)
    driving simple-policy trials on run 0's path (opening Scaled(amount=b); the framework's
    summary), host 'table', checks off; per trial the parts; 8 trials (solve + verification).
    Timed under quiet-run: -> results/simple_seq.jsonl (one line per process)."""
    sys.path.insert(0, str(HERE.parent / 'f3'))
    import trials as T3
    fws = T3._fws()
    host = a[0] if a else 'table'
    load = os.getloadavg()
    path, spec, S, mis, nk, U, t_path = setup(host, False)
    b0 = float(path.liab_value(-1))
    btol = 1e-9 * b0
    recs = []

    def trial(b):
        for k in fp.TIMES:
            fp.TIMES[k] = 0
        r, out = one_run(path, spec, S, mis, nk, U, host, checks=False, emit_kind='trial', b=b)
        s = T3.summarise(path, b, out)
        r['summary'] = s
        recs.append(r)
        return fws.TrialSummary(**s, seconds=r['wall_s'])
    res = fws.funding_solve(trial, b0, xtol=max(1.0, btol), probe_min=btol, max_trials=8,
                            verify=(1e-3,))
    out = dict(host=host, loadavg_start=load, path_s=t_path, b0=b0, result=res.as_dict(),
               b_sequence=[h[0] for h in res.history], trials=recs,
               table_bytes=table_bytes(path),
               maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
               settings='decided by the policy; checks off; records off; trial summary output')
    with open(HERE / 'results' / 'simple_seq.jsonl', 'a') as f:
        f.write(json.dumps(out, default=float) + '\n')
    print(json.dumps(dict(status=res.status, x=res.x, trials=res.trials,
                          walls=[round(r['wall_s'], 3) for r in recs],
                          parts=[{k: round(v, 3) for k, v in r['parts'].items()} for r in recs]),
                     default=float))


def cmd_check(a):
    """Bit-equality of the table host against the py host on a first and a repeated run, with
    checks on; and the repeated run against the first."""
    path, spec, S, mis, nk, U, _ = setup('table', True)
    _, ref = one_run(path, spec, S, mis, nk, None, 'py', checks=True)
    _, t1 = one_run(path, spec, S, mis, nk, U, 'table', checks=True)
    _, t2 = one_run(path, spec, S, mis, nk, U, 'table', checks=True)
    _, p2 = one_run(path, spec, S, mis, nk, None, 'py', checks=True)
    _, p0 = one_run(path, spec, S, mis, nk, None, 'py', checks=True, fast_hold=False)
    a = np.array(ref, float)
    res = dict(table_first_vs_py=float(np.nanmax(np.abs(np.array(t1, float) - a))),
               table_repeat_vs_py=float(np.nanmax(np.abs(np.array(t2, float) - a))),
               py_fast_hold_off_vs_on=float(np.nanmax(np.abs(np.array(p0, float) - a))),
               py_repeat_vs_py=float(np.nanmax(np.abs(np.array(p2, float) - a))),
               months=len(ref), table_bytes=table_bytes(path),
               note='max abs difference of (month, cash, value) over 600 months; checks on')
    (HERE / 'results' / 'simple_check.json').write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, default=float))


if __name__ == '__main__':
    {'time': cmd_time, 'check': cmd_check, 'seq': cmd_seq}[sys.argv[1]](sys.argv[2:])
