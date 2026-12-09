"""F10: the simple-policy Bermuda solve on W1 run 0's path (f8 section 4: the framework's
funding_solve driving simple-policy trials, opening Scaled(amount=b), host TableHost, checks
off), with the native entry built from a given tree (``ALM_NATIVE``: the F8 build, or the F10
build with the inline memo read and the per-leg cursor).

usage:
  ALM_NATIVE=DIR quiet-run taskset -c 3 python seq10.py seq TAG   -> results/seq.jsonl
  ALM_NATIVE=DIR python seq10.py check TAG                        -> results/check_<TAG>.json
      the trial sequence's b, statuses, digests and month results against F8's
      (results of f8/results/simple_seq.jsonl and simple_check.json), and table vs py host
  python seq10.py solve-sim                                       -> results/solve_sim.json
      lever 4 on the recorded residuals (no runs): see the record
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
F8 = HERE.parent / 'f8'
sys.path.insert(0, str(F8))
sys.path.insert(0, str(HERE.parent / 'f3'))
import simple_run as sr  # noqa: E402
from simple_run import np, nhost  # noqa: E402
import fixedprop2 as fp  # noqa: E402

_pc = time.perf_counter


def run_seq(tag, record=True):
    import trials as T3
    fws = T3._fws()
    load = os.getloadavg()
    c0 = time.process_time()
    path, spec, S, mis, nk, U, t_path = sr.setup('table', False)
    b0 = float(path.liab_value(-1))
    btol = 1e-9 * b0
    recs = []

    def trial(b):
        for k in fp.TIMES:
            fp.TIMES[k] = 0
        r, out = sr.one_run(path, spec, S, mis, nk, U, 'table', checks=False, emit_kind='trial',
                            b=b)
        s = T3.summarise(path, b, out)
        r['summary'] = s
        recs.append(r)
        return fws.TrialSummary(**s, seconds=r['wall_s'])
    t0 = _pc()
    res = fws.funding_solve(trial, b0, xtol=max(1.0, btol), probe_min=btol, max_trials=8,
                            verify=(1e-3,))
    t_solve = _pc() - t0
    out = dict(tag=tag, native=str(nhost.NATIVE), loadavg_start=load, path_s=t_path, b0=b0,
               solve_s=t_solve, cpu_s=time.process_time() - c0, result=res.as_dict(),
               trials=recs, table_bytes=sr.table_bytes(path))
    if record:
        with open(HERE / 'results' / 'seq.jsonl', 'a') as f:
            f.write(json.dumps(out, default=float) + '\n')
    return out


def cmd_seq(a):
    o = run_seq(a[0])
    print(json.dumps(dict(tag=o['tag'], x=o['result']['x'], trials=o['result']['trials'],
                          solve=round(o['solve_s'], 3),
                          walls=[round(r['wall_s'], 3) for r in o['trials']],
                          kern=[round(r['parts']['kernels'], 3) for r in o['trials']])))


def cmd_check(a):
    tag = a[0]
    o = run_seq(tag, record=False)
    ref = [json.loads(x) for x in (F8 / 'results' / 'simple_seq.jsonl').read_text().splitlines()][-1]
    h1, h0 = o['result']['history'], ref['result']['history']
    res = dict(tag=tag, x=o['result']['x'], x_f8=ref['result']['x'],
               history_equal=h1 == h0, n_trials=len(h1), n_trials_f8=len(h0),
               digests_equal=[a_[4] == b_[4] for a_, b_ in zip(h1, h0)])
    # month results: table host first and repeat against the py host, checks on (as f8 check)
    path, spec, S, mis, nk, U, _ = sr.setup('table', True)
    _, ref_ = sr.one_run(path, spec, S, mis, nk, None, 'py', checks=True)
    _, t1 = sr.one_run(path, spec, S, mis, nk, U, 'table', checks=True)
    _, t2 = sr.one_run(path, spec, S, mis, nk, U, 'table', checks=True)
    r_ = np.array(ref_, float)
    res['table_first_vs_py'] = float(np.nanmax(np.abs(np.array(t1, float) - r_)))
    res['table_repeat_vs_py'] = float(np.nanmax(np.abs(np.array(t2, float) - r_)))
    (HERE / 'results' / f'check_{tag}.json').write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


def cmd_solve_sim(a):
    """Lever 4 without runs: the recorded trials' residuals as a function of b (piecewise
    linear between them) and how many trials other rules would need to reach the same
    certified bracket (feasible x, infeasible x - xtol)."""
    ref = [json.loads(x) for x in (F8 / 'results' / 'simple_seq.jsonl').read_text().splitlines()][-1]
    hist = sorted((h[0], h[2], h[1]) for h in ref['result']['history'])
    b = np.array([h[0] for h in hist])
    r = np.array([h[1] for h in hist])
    slopes = np.diff(r) / np.diff(b)
    out = dict(points=[(float(x), float(y), bool(f)) for x, y, f in hist],
               slopes=slopes.tolist(), x=ref['result']['x'])
    (HERE / 'results' / 'solve_sim.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out))


if __name__ == '__main__':
    {'seq': cmd_seq, 'check': cmd_check, 'solve-sim': cmd_solve_sim}[sys.argv[1]](sys.argv[2:])
