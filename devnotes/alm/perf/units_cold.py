"""Hot loop against in-run conditions: the same library call timed (a) repeated back to back
-- the direct-call benches' condition: its data and code stay in the CPU caches -- and (b)
after the CPU caches are flushed by reading a buffer of B megabytes between calls (the run's
condition: between two calls on a cohort the model touches every other cohort's arrays, the
caches, and ~1.8 GB of model state).  Calls are captured from W1 compiled (run 0, then run 2)
to month CAP: per function, per cohort class (opening = 5,000 packages; purchased; pool),
the first call at a few months.  Exclusive seconds (instr), per call, min over REPEATS.

usage: python units_cold.py W1DIR OUT.json [--cap CAP]
"""
import json
import sys
import time

import _paths  # noqa: F401
import numpy as np

import instr
from model import export

pc = time.perf_counter
REPEATS = 7
BUFS_MB = (0, 4, 32, 256)
MONTHS = (24, 120, 240)
KEYS = {
    # module path, attribute, instr key
    'values': ('almcore.assetlib', 'values', 'assetlib.values'),
    'value_risk': ('almcore.assetlib', 'value_risk', 'assetlib.value_risk'),
    'receipts_ccy': ('almcore.portfoliolib', 'receipts_ccy', 'portfoliolib.receipts_ccy'),
    'mtm_by_netting': ('almcore.portfoliolib', 'mtm_by_netting', 'portfoliolib.mtm_by_netting'),
    'dval': ('model.helpers', 'dval', 'helpers.dval'),
    'make_context': ('almcore.marketlib', 'make_context', 'marketlib.make_context'),
    'expected_ladder': ('almcore.portfoliolib.decision', 'expected_ladder', 'decision.expected_ladder'),
    'unit_table': ('almcore.portfoliolib.decision', 'unit_table', 'decision.unit_table'),
    'apply': ('almcore.portfoliolib', 'apply', 'portfoliolib.apply'),
}
CAP = {}


def cls_of(a):
    b = a[0] if a else None
    b = getattr(b, 'book', b)
    try:
        o = int(b.pk_origin[0, 0]) if b.npkg else -9
    except Exception:
        return 'other'
    return 'opening' if o == 0 else ('purchased' if o > 0 else 'pool')


def install(month):
    import importlib
    for name, (mod, attr, key) in KEYS.items():
        m = importlib.import_module(mod)
        f = getattr(m, attr)

        def g(*a, _f=f, _name=name, **k):
            c = cls_of(a) if _name not in ('make_context', 'apply') else 'other'
            sel = (_name, c, month[0] // 100)
            if month[0] in MONTHS or (_name == 'make_context' and month[0] in MONTHS):
                if sel not in CAP:
                    CAP[sel] = (a, k)
            return _f(*a, **k)
        g._orig = f
        setattr(m, attr, g)


def uninstall():
    import importlib
    for name, (mod, attr, key) in KEYS.items():
        m = importlib.import_module(mod)
        f = getattr(m, attr)
        setattr(m, attr, getattr(f, '_orig', f))


def main():
    folder, outp = sys.argv[1], sys.argv[2]
    cap = int(sys.argv[sys.argv.index('--cap') + 1]) if '--cap' in sys.argv else 250
    instr.library(raw=False)
    month = [0]
    install(month)
    m = export.load(folder, 'core_model_cy')
    P = m.Path[0]
    for r in (0, 2):
        R = P.Run[r]
        for t in range(R.v0(), cap):
            month[0] = t
            R.cash(t)
            R.coll(t)
    uninstall()
    import importlib
    bufs = {mb: np.ones(mb * 131072) for mb in BUFS_MB if mb}
    out = dict(folder=folder, cap=cap, repeats=REPEATS, buffers_mb=BUFS_MB, calls=[])
    for sel, (a, k) in sorted(CAP.items(), key=lambda x: str(x[0])):
        name = sel[0]
        mod, attr, key = KEYS[name]
        fn = getattr(importlib.import_module(mod), attr)   # the instr wrapper
        b = a[0] if a else None
        npkg = int(getattr(getattr(b, 'book', b), 'npkg', 0) or 0) if name != 'make_context' else 0
        res = dict(function=name, cls=sel[1], month_block=sel[2], npkg=npkg, per_call={})
        try:
            fn(*a, **k)
            for mb in BUFS_MB:
                per = []
                for _ in range(REPEATS):
                    instr.reset()
                    n = 0
                    t0 = pc()
                    while n < 3 or (pc() - t0 < 0.05 and n < 200):
                        if mb:
                            float(bufs[mb].sum())          # flush: read B MB (not timed: outside the wrapper)
                        fn(*a, **k)
                        n += 1
                    r = instr.REC[key]
                    per.append(r.excl / r.n)
                res['per_call'][str(mb)] = dict(min=min(per), median=float(np.median(per)))
        except Exception as e:
            res['error'] = repr(e)[:300]
        out['calls'].append(res)
        print(sel, {x: round(v['min'] * 1e6, 1) for x, v in res['per_call'].items()}, file=sys.stderr, flush=True)
        with open(outp, 'w') as f:
            json.dump(out, f)
    print(json.dumps(dict(done=True, calls=len(out['calls']))))


if __name__ == '__main__':
    sys.setrecursionlimit(100_000)
    main()
