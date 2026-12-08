"""PC1 measurements, one configuration per process (peak RSS is per process).

  python run_pc1.py export DIR                  # export the variants into DIR
  python run_pc1.py run DIR PKG T [--ref REF.json] [--out OUT.json] [--live VARIANT]
        run months 0..T forward, then re-read a set of months; with --ref, compare digests

Digest of a month: sha256 of the bytes of both arrays of state(t); totals and decisions are
compared as floats (bit-equal = same repr).
"""
import argparse
import hashlib
import importlib
import json
import resource
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

VARIANTS = {          # package name: build arguments
    'Full': dict(window=None),
    'W12': dict(window=(1, 12)),
    'W1': dict(window=(1, None)),
    'W120': dict(window=(1, 120)),
    'InlFull': dict(window=None, inline=True),
    'InlW12': dict(window=(1, 12), inline=True),
}

REREAD = [1, 5, 11, 13, 59, 61, 119, 299, 301, 587, 599]


def digest(st):
    h = hashlib.sha256()
    for a in st:
        h.update(a.tobytes())
    return h.hexdigest()


def peak_mib():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def cmd_export(out):
    import modelx as mx
    import toy
    out = Path(out)
    for name, kw in VARIANTS.items():
        m = toy.build(name, **kw)
        mx.export_model(m, out / (name + '_nomx'))
        m.close()
        print('exported', name)


def load(dirname, pkg, live):
    if live:
        import toy
        sys.setrecursionlimit(20000)
        m = toy.build(pkg + 'Live', **VARIANTS[pkg])
        return m, m.Run
    # a dropped value with no checkpoint below it is recomputed from month 0: depth up to T
    sys.setrecursionlimit(20000)
    sys.path.insert(0, str(Path(dirname).resolve()))
    mod = importlib.import_module(pkg)
    m = mod.mx_model
    return m, m.Run


def cmd_run(a):
    base = peak_mib()
    t0 = time.perf_counter()
    m, run = load(a.dir, a.pkg, a.live)
    t_load = time.perf_counter() - t0
    after_load = peak_mib()
    T = a.T
    first = {}
    t0 = time.perf_counter()
    for t in range(T + 1):
        st = run.state(t)
        if a.ref or a.out:
            first[t] = digest(st)
    t_run = time.perf_counter() - t0
    totals = [run.total(t) for t in (0, T // 2, T)]
    peak_run = peak_mib()
    cache = getattr(run, '_v_state', None)
    compiled = cache is None and not a.live     # a cdef dict: not visible from Python
    if compiled:
        kept = []
    elif cache is None:                       # live modelx
        kept = sorted(k[0] if isinstance(k, tuple) else k for k in run.state._impl.data)
    else:
        kept = sorted(k for k in cache if k is not None)
    kept_bytes = sum(sum(a_.nbytes for a_ in run.state(k)) for k in kept) if len(kept) < 1000 else None
    ncalls_before = run.ncalls[0] if hasattr(run, 'ncalls') else None
    rereads = {}
    t_reread = []
    for t in REREAD:
        if t > T:
            continue
        t1 = time.perf_counter()
        st = run.state(t)
        t_reread.append(time.perf_counter() - t1)
        rereads[t] = digest(st)
    # 200 re-reads in a random order: what stays kept afterwards
    import random
    rnd = random.Random(1)
    bad_random = 0
    for t in [rnd.randrange(T + 1) for _ in range(200)]:
        d = digest(run.state(t))
        if a.ref and d != json.loads(Path(a.ref).read_text())['digests'][str(t)]:
            bad_random += 1
    if compiled:
        kept_end = None
    elif cache is None:
        kept_end = len(run.state._impl.data)
    else:
        kept_end = len([k for k in cache if k is not None])
    ncalls_after = run.ncalls[0] if hasattr(run, 'ncalls') else None
    res = dict(pkg=a.pkg, live=bool(a.live), T=T, python=sys.version.split()[0],
               peak_mib_start=base, peak_mib_after_load=after_load, peak_mib_after_run=peak_run,
               peak_mib_end=peak_mib(), t_load=t_load, t_run=t_run,
               kept_months=None if compiled else len(kept), kept_mib=(kept_bytes / 2**20 if kept_bytes else None),
               decision_solves_before=ncalls_before, decision_solves_after=ncalls_after,
               reread_months=list(rereads), random_rereads_mismatch=bad_random,
               kept_months_after_random_rereads=kept_end, reread_s=t_reread,
               totals=[repr(x) for x in totals])
    if a.ref:
        ref = json.loads(Path(a.ref).read_text())
        res['first_pass_equal'] = all(first[t] == ref['digests'][str(t)] for t in first)
        res['reread_equal'] = {t: d == ref['digests'][str(t)] for t, d in rereads.items()}
        res['totals_equal'] = res['totals'] == ref['totals'] if ref['T'] == T else None
        if not all(res['reread_equal'].values()):
            # size of the difference, for the hazard demonstration
            import numpy as np
            diffs = {}
            ref_pkg = ref.get('values_from')
            if ref_pkg:
                rm, rrun = load(a.dir, ref_pkg, False)
                for t in rereads:
                    x, y = run.state(t)[1], rrun.state(t)[1]
                    diffs[t] = float(np.max(np.abs(x - y) / np.abs(y)))
                res['reread_max_rel_diff'] = diffs
    if a.out:
        res['digests'] = {str(t): d for t, d in first.items()}
        res['values_from'] = a.pkg
        Path(a.out).write_text(json.dumps(res, indent=1))
    res.pop('digests', None)
    print(json.dumps(res))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd')
    e = sub.add_parser('export')
    e.add_argument('dir')
    r = sub.add_parser('run')
    r.add_argument('dir')
    r.add_argument('pkg')
    r.add_argument('T', type=int)
    r.add_argument('--ref')
    r.add_argument('--out')
    r.add_argument('--live', action='store_true')
    a = p.parse_args()
    if a.cmd == 'export':
        cmd_export(a.dir)
    else:
        cmd_run(a)
