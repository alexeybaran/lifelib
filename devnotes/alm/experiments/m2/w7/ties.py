"""What ties a prebuilt compiled model (and the kernel wheels) to its build, demonstrated case by
case.  Each case runs in its own process (``ties.sh`` drives them; the clean venvs have no C
compiler on PATH) and appends one JSON line to results/ties.jsonl.

usage: python ties.py CASE [args]
  import            import the installed compiled model W6K_nomx_cy and report what loaded
  run N             K, compiled, N instruments: first run and repeat, bit-equal to W6's (b) reference
  ranges            W6's form C built for i < 541 (W6_BUILD) on the 5,000 book
  dtype             K compiled at 100 with one array Reference of another dtype (float32, int64)
  where             cenv.where() only
"""
import json
import os
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent


def out(rec):
    rec['case_env'] = {k: os.environ.get(k) for k in ('W7_TIE', 'W6_BUILD', 'LD_LIBRARY_PATH')}
    rec['python'] = sys.version.split()[0] + (' t' if not getattr(sys, '_is_gil_enabled', lambda: True)() else '')
    with open(HERE / 'results' / 'ties.jsonl', 'a') as f:
        f.write(json.dumps(rec) + '\n')
    print(json.dumps(rec)[:600])


def err(e):
    return dict(type=type(e).__name__, msg=str(e)[:400], tb=traceback.format_exc()[-600:])


def run_k(n, mutate=None, form='K'):
    import cenv
    import numpy as np
    import pickle
    import ref
    import w6alm
    import check
    sys.setrecursionlimit(100000)
    path, spec, S, mis, info = ref.setup(n)
    refs, tb = w6alm.path_arrays(path, spec, S)
    if mutate:
        mutate(refs)
    m, refs, tb = check.load(form, 'cy', n, refs, tb)
    w6alm.fill(tb, 1)
    R = pickle.load(open(f'/root/alm_build/m2/w6/refb_{n}.pkl', 'rb'))
    rv = np.array([R['months'][t]['value'] for t in range(600)])
    res = {}
    for name, b in (('first', 0.0), ('repeat', refs['ratio'] * refs['liab0'])):
        a = time.perf_counter()
        s = m.Run[b]
        s.value(599)
        res[name] = dict(sec=time.perf_counter() - a,
                         value_equal=bool(np.array_equal(np.array([s.value(t) for t in range(600)]), rv)))
    return dict(where=cenv.where(), runs=res)


def main():
    case = sys.argv[1]
    tie = os.environ.get('W7_TIE', '')
    rec = dict(case=case, tie=tie)
    try:
        if case == 'import':
            import cenv
            rec['where'] = cenv.where()
            import W6K_nomx_cy as M
            rec['model_file'] = M.__file__
            import W6K_nomx_cy._mx_classes as C
            rec['classes_file'] = C.__file__
            rec['ok'] = True
        elif case == 'run':
            rec.update(run_k(int(sys.argv[2])))
            rec['ok'] = True
        elif case == 'ranges':
            rec.update(run_k(5000, form='C'))
            rec['ok'] = True
        elif case == 'dtype':
            import numpy as np
            kind = sys.argv[2]

            def mutate(refs):
                refs['acc'] = refs['acc'].astype(getattr(np, kind))
            rec['dtype'] = kind
            rec.update(run_k(100, mutate))
            rec['ok'] = True
        elif case == 'where':
            import cenv
            rec['where'] = cenv.where()
            rec['ok'] = True
    except BaseException as e:      # noqa: BLE001  (the failure is the result)
        rec['ok'] = False
        rec['error'] = err(e)
    out(rec)


if __name__ == '__main__':
    main()
