"""W15 parallel scaling (W14's ``par_w14.py`` on the W15 model; a stress fills its table from its
copy's base, ``reuse``): whole valuations (path item, value-table fill, liability, funding solve)
run by K workers, as threads in one process or as processes forked after the shared set-up.

usage: python par_w15.py MODE K N COPIES [--lapse]
  MODE thread | proc;  K workers;  N instruments;  COPIES copies of workload A's stresses
  (base, ir_up, ir_down, spread, fx; each copy has its own path items), dealt round robin.
  --lapse adds each copy's lapse_up (it shares its copy's base path item: same worker).
Shared before the workers start: the compiled model, the book item, the liability package.
Every valuation's x (hex), status and trial digests are compared with W14's serial batch record
w14/results/alone_raw_A_<N>.jsonl (the batch line).  W15: a released item is freed by its
reference count (no gc.collect; W14_TRIM=1 restores W14's gc.collect and malloc_trim per release).
-> results/par.jsonl
"""
import time
_P_ENTRY = time.perf_counter()
import json  # noqa: E402
import os  # noqa: E402
import sys  # noqa: E402
import threading  # noqa: E402

import batch_w15 as B  # noqa: E402

_pc = time.perf_counter
STRESSES = ('base', 'ir_up', 'ir_down', 'spread', 'fx')


def pss():
    try:
        with open('/proc/self/smaps_rollup') as f:
            for line in f:
                if line.startswith('Pss:'):
                    return int(line.split()[1]) * 1024
    except OSError:
        return None


def plan(n, copies, lapse):
    ai, ab, _ = B.plan('A', n)
    base_e = {s: ai[i] for i, s in enumerate(B.A_STRESSES)}
    inputs, units = {}, []
    for c in range(copies):
        unit = []
        for j, s in enumerate(STRESSES):
            p = 10 * c + j
            inputs[p] = dict(base_e[s])
            if 'scen' in inputs[p]:
                inputs[p]['scen'] = dict(inputs[p]['scen'])
            if 'reuse' in inputs[p]:
                inputs[p]['reuse'] = 10 * c          # this copy's base
            unit.append((f'c{c}:{s}', p, s))
        if lapse:
            p = 10 * c + 9
            inputs[p] = dict(share=10 * c, lshock=2)
            unit.append((f'c{c}:lapse_up', p, 'lapse_up'))
        units.append(unit)
    return inputs, ab, units


def reference(n):
    with open(B.HERE.parent / 'w14' / 'results' / f'alone_raw_A_{n}.jsonl') as f:
        rows = [json.loads(x) for x in f]
    bat = [r for r in rows if r['tag'] == 'batch'][-1]
    return {v['stress']: (v['x_hex'], v['status'], [t['digest'] for t in v['trials']])
            for v in bat['valuations']}


def work(X, units, out, slot):
    for unit in units:
        base_p = unit[0][1]
        for vid, p, s in unit:
            rec = dict(id=vid, p=p, stress=s, worker=slot)
            a = _pc()
            X.valuation(vid, p, s, 0, None, rec)
            rec['wall_s'] = _pc() - a
            if s != 'base' or not any(u[2] == 'lapse_up' for u in unit):
                X.release_path(p)
            out.append(rec)
        if any(u[2] == 'lapse_up' for u in unit):
            X.release_path(base_p)


def main(mode, k, n, copies, lapse):
    load = os.getloadavg()
    X = B.Ctx('A', n, 1, False)
    inputs, books, units = plan(n, copies, lapse)
    X.attach(inputs, books)
    a = _pc()
    X.w14path.load_sec(X.w14path.LIAB14, X.w14path.BOOKS[14])
    liab_load = _pc() - a
    X.book(0, 0)
    setup_s = _pc() - _P_ENTRY
    rss0, pss0 = B.rss(), pss()
    slots = [units[i::k] for i in range(k)]
    T0 = _pc()
    recs, workers = [], []
    if mode == 'thread':
        outs = [[] for _ in range(k)]
        errs = []

        def run(i):
            try:
                work(X, slots[i], outs[i], i)
            except BaseException as e:          # report, do not hang
                errs.append(f'worker {i}: {type(e).__name__}: {e}')
        th = [threading.Thread(target=run, args=(i,)) for i in range(k)]
        for t in th:
            t.start()
        for t in th:
            t.join()
        wall = _pc() - T0
        for o in outs:
            recs += o
        workers = [dict(worker=i, rss_end=B.rss()) for i in range(k)]
    else:
        pipes = []
        for i in range(k):
            r, w = os.pipe()
            pid = os.fork()
            if pid == 0:
                os.close(r)
                out, err = [], None
                try:
                    work(X, slots[i], out, i)
                except BaseException as e:
                    err = f'{type(e).__name__}: {e}'
                import resource
                msg = json.dumps(dict(recs=out, err=err, pss=pss(), rss=B.rss(),
                                      maxrss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                                      * 1024), default=float).encode()
                with os.fdopen(w, 'wb') as f:
                    f.write(msg)
                os._exit(0)
            os.close(w)
            pipes.append((pid, r))
        errs = []
        for i, (pid, r) in enumerate(pipes):
            with os.fdopen(r, 'rb') as f:
                d = json.loads(f.read())
            os.waitpid(pid, 0)
            recs += d['recs']
            if d['err']:
                errs.append(f'worker {i}: {d["err"]}')
            workers.append(dict(worker=i, pss=d['pss'], rss=d['rss'], maxrss=d['maxrss']))
        wall = _pc() - T0
    ref = reference(n)
    for r in recs:
        x_hex, st, dg = ref[r['stress']]
        r['equal_serial'] = (r.get('x_hex') == x_hex and r.get('status') == st
                             and [t['digest'] for t in r.get('trials', ())] == dg)
    import resource
    nv = len(recs)
    out = dict(mode=mode, workers=k, n=n, copies=copies, lapse=lapse, valuations=nv,
               expected=sum(len(u) for u in units), errors=errs,
               all_equal_serial=bool(recs) and all(r['equal_serial'] for r in recs),
               wall_s=wall, vals_per_s=nv / wall if wall else None, setup_s=setup_s,
               liab_load_s=liab_load, rss_shared_before=rss0, pss_shared_before=pss0,
               rss_end=B.rss(), maxrss_parent=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
               * 1024, worker_mem=workers, python=sys.version,
               gil_enabled=getattr(sys, '_is_gil_enabled', lambda: True)(),
               build=str(B.BUILD), native=os.environ.get('ALM_NATIVE'),
               loadavg_start=load, loadavg_end=os.getloadavg(),
               affinity=sorted(os.sched_getaffinity(0)), tag=os.environ.get('TAG', ''),
               per_valuation=[dict(id=r['id'], worker=r['worker'], wall_s=r['wall_s'],
                                   item_s=r.get('path_item_s'), fill_s=r.get('fill_s'),
                                   solve_s=r.get('solve_s'), n_trials=r.get('n_trials'),
                                   equal=r['equal_serial']) for r in recs])
    with open(os.environ.get('OUT', B.HERE / 'results' / 'par.jsonl'), 'a') as f:
        f.write(json.dumps(out, default=float) + '\n')
    print(json.dumps({k_: out[k_] for k_ in ('mode', 'workers', 'n', 'valuations', 'wall_s',
                                              'vals_per_s', 'all_equal_serial', 'errors',
                                              'gil_enabled')}))


if __name__ == '__main__':
    a = sys.argv[1:]
    main(a[0], int(a[1]), int(a[2]), int(a[3]), '--lapse' in a)
