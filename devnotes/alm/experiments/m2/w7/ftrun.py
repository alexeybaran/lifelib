"""Candidate 4: a whole compiled model on free-threaded Python, GIL asserted off.

usage: python ftrun.py N THREADS [--model PKG]
W6's form K (contract (b)), compiled for this interpreter, kernels and model from wheels
(``cenv``).  The process:
  1. imports everything with every warning recorded; ``sys._is_gil_enabled()`` after the imports
     (a module without the free-threading declaration turns the GIL on, with a RuntimeWarning
     naming it);
  2. loads the model, fills the opening rows' table (1 thread), runs Run[0.0] on the main thread
     (the first run on the path: new-issue rows valued) and checks it bit-equal to W6's (b)
     reference;
  3. makes the items Run[b0 + i], i = 1..4, on the main thread, then evaluates value(599) of the
     four in THREADS threads (1: one after the other; 4: at once, started by a barrier);
  4. digests every month's value and cash_rep of each item (compared across processes and
     interpreters by ``ftsum.py``) and asserts the GIL is still off.
-> one JSON line appended to results/ft.jsonl
"""
import json
import os
import sys
import time
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(n, nthreads, pkg):
    rec = dict(model=pkg, n=n, threads=nthreads, python=sys.version, loadavg=open('/proc/loadavg').read().split()[:3],
               cpus=sorted(os.sched_getaffinity(0)))
    gil = getattr(sys, '_is_gil_enabled', lambda: True)
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter('always')
        import hashlib
        import pickle
        import threading
        import numpy as np
        import cenv
        import check
        import w6alm
        sys.setrecursionlimit(100000)
        threading.stack_size(256 * 1024 * 1024)
        os.environ['W6_BUILD'] = os.environ.get('W6_BUILD', str(cenv.W7 / 'empty_native'))
        a = time.perf_counter()
        m, refs, tb = check.load('K', 'cy', n)
        rec['load_s'] = time.perf_counter() - a
        mod = sys.modules[type(m).__module__]
    rec['gil_after_imports'] = gil()
    import nkern._abi
    rec['nkern_variant'] = nkern._abi.VARIANT
    rec['import_warnings'] = [str(x.message)[:300] for x in w if 'GIL' in str(x.message)]
    rec['where'] = cenv.where()
    rec['model_module'] = getattr(mod, '__file__', None)
    a = time.perf_counter()
    w6alm.fill(tb, 1)
    rec['fill_s'] = time.perf_counter() - a
    R = pickle.load(open(f'/root/alm_build/m2/w6/refb_{n}.pkl', 'rb'))
    rv = np.array([R['months'][t]['value'] for t in range(600)])
    rc = np.array([R['months'][t]['cash_rep'] for t in range(600)])

    def digest(s):
        v = np.array([s.value(t) for t in range(600)])
        c = np.array([s.cash_rep(t) for t in range(600)])
        return v, c, hashlib.sha1(v.tobytes() + c.tobytes()).hexdigest()[:16]

    a = time.perf_counter()
    s0 = m.Run[0.0]
    s0.value(599)
    rec['first_s'] = time.perf_counter() - a
    v, c, d = digest(s0)
    rec['first_equal_ref'] = bool(np.array_equal(v, rv) and np.array_equal(c, rc))
    b0 = refs['ratio'] * refs['liab0']
    keys = [b0 + float(i) for i in range(1, 5)]
    items = [m.Run[k] for k in keys]
    errors = []

    def work(s, bar):
        try:
            if bar is not None:
                bar.wait()
            s.value(599)
        except BaseException as e:     # noqa: BLE001
            errors.append(repr(e))

    a = time.perf_counter()
    if nthreads == 1:
        for s in items:
            work(s, None)
    else:
        bar = threading.Barrier(len(items))
        ts = [threading.Thread(target=work, args=(s, bar)) for s in items]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
    rec['four_runs_s'] = time.perf_counter() - a
    rec['errors'] = errors
    rec['digests'] = {repr(k): digest(s)[2] for k, s in zip(keys, items)}
    rec['gil_at_end'] = gil()
    with open(HERE / 'results' / 'ft.jsonl', 'a') as f:
        f.write(json.dumps(rec) + '\n')
    print(json.dumps({k: rec[k] for k in ('n', 'threads', 'gil_after_imports', 'gil_at_end', 'first_equal_ref',
                                          'four_runs_s', 'errors', 'digests', 'import_warnings')}))


if __name__ == '__main__':
    main(int(sys.argv[1]), int(sys.argv[2]),
         sys.argv[sys.argv.index('--model') + 1] if '--model' in sys.argv else 'W6K_nomx_cy')
