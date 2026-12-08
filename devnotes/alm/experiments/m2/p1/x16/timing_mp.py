"""Timing protocol of PLAN-M2 v9 (orchestrator, 2026-12-08): each configuration in at least 5
separate processes, configurations taken in turn; per process a warm-up, then ``reps``
timed calls; reported: minimum and median of wall time, and CPU time (process_time) of the
same calls.  Differences inside the spread of the reference configuration are ties.

    python timing_mp.py run <out.json> <procs> <cfg> [<cfg> ...]
    python timing_mp.py one <cfg>            (internal: one process, prints JSON)

Configurations (``CONFIGS``): X16 protocol overhead on P2 (S1 against S2 variants), X16 warm
against cold on a sequence, X4 build and solve per problem and back end.
"""
import json
import os
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ALM = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, ALM)


def _setup():
    from m2opt import data, problems
    from m2opt.protocol import BACKENDS
    from m2opt import backends  # noqa: F401
    return data, problems, BACKENDS


def _p2(problems, data):
    U = data.universe()
    prob, V = problems.p2_keyrate(U)
    return U, prob, prob.to_standard_form()


def make(cfg):
    """-> (callable timed once per rep, reps, warm-up count)."""
    data, problems, B = _setup()
    kind, _, rest = cfg.partition(':')
    if kind == 'x16':
        U, prob, sf = _p2(problems, data)
        if rest == 's1_cold':
            from almopt.lp import lp_run
            lp = prob.compile()
            return (lambda: lp_run(lp)), 7, 2
        if rest == 's1_keep_basis':
            from almopt.lp import lp_run
            lp = prob.compile()
            return (lambda: lp_run(lp, keep=True)), 7, 2
        be = B['highs']()
        if rest == 's2_full':
            return (lambda: be.solve(sf)), 7, 2
        if rest == 's2_no_verify':
            return (lambda: be.solve(sf, verify=False)), 7, 2
        if rest == 's2_bare':
            return (lambda: be.solve(sf, verify=False, want_warm=False)), 7, 2
        if rest in ('seq_cold', 'seq_warm'):
            sfs = [problems.p2_keyrate(data.decision(U, t))[0].to_standard_form()
                   for t in range(8)]
            state = {}

            def seq():
                w = None
                for s in sfs:
                    r = be.solve(s, w if rest == 'seq_warm' else None)
                    w = r.warm
            return seq, 3, 1
    if kind == 'x4build':
        U = data.universe()
        fn = problems.PROBLEMS[rest]
        return (lambda: fn(U)[0].to_standard_form()), 7, 2
    if kind == 'x4solve':
        pname, bname = rest.split('@')
        U = data.universe()
        sf = problems.PROBLEMS[pname](U)[0].to_standard_form()
        opts = dict(highs=dict(mip_rel_gap=1e-4), scip=dict(gap=1e-4)).get(bname, {}) \
            if sf.pclass in ('milp', 'miqp') else {}
        heavy = sf.pclass in ('milp', 'miqp')
        be = B[bname](**opts)
        return (lambda: be.solve(sf, time_limit=120.0)), (1 if heavy else 5), (0 if heavy else 1)
    raise KeyError(cfg)


def one(cfg):
    f, reps, warm = make(cfg)
    for _ in range(warm):
        f()
    wall, cpu = [], []
    for _ in range(reps):
        c0, t0 = time.process_time(), time.perf_counter()
        f()
        wall.append(time.perf_counter() - t0)
        cpu.append(time.process_time() - c0)
    print(json.dumps(dict(cfg=cfg, wall=wall, cpu=cpu)))


def run(out, procs, cfgs):
    res = {c: [] for c in cfgs}
    for p in range(procs):
        for c in cfgs:                         # configurations in turn
            o = subprocess.run([sys.executable, __file__, 'one', c], capture_output=True,
                               text=True, check=True)
            line = [l for l in o.stdout.splitlines() if l.startswith('{')][-1]
            res[c].append(json.loads(line))
            print(p, c, round(min(res[c][-1]['wall']) * 1e3, 2), 'ms', flush=True)
    summary = {}
    for c, runs in res.items():
        mins = [min(r['wall']) for r in runs]
        meds = [statistics.median(r['wall']) for r in runs]
        cpus = [min(r['cpu']) for r in runs]
        summary[c] = dict(processes=len(runs), wall_min=min(mins), wall_median=statistics.median(meds),
                          wall_min_spread=[min(mins), max(mins)], cpu_min=min(cpus),
                          cpu_median=statistics.median([statistics.median(r['cpu']) for r in runs]),
                          raw=runs)
    with open(out, 'w') as fh:
        json.dump(summary, fh, indent=1)
    for c, s in summary.items():
        print(f"{c:28s} min {s['wall_min']*1e3:9.2f} ms  median {s['wall_median']*1e3:9.2f} ms  "
              f"spread of process minima {s['wall_min_spread'][0]*1e3:.2f}-{s['wall_min_spread'][1]*1e3:.2f}  "
              f"cpu {s['cpu_min']*1e3:.2f}")


if __name__ == '__main__':
    if sys.argv[1] == 'one':
        one(sys.argv[2])
    else:
        run(sys.argv[2], int(sys.argv[3]), sys.argv[4:])
