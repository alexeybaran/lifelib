"""Parity at N=100: every representation x runtime against the independent oracle (rel 1e-12),
plus bit-equality between runtimes and, on 3.14t, between 1 and 4 collect workers.

usage: python parity.py OUT.json
"""
import json
import sys

import numpy as np

import env

env.use_kernel(True)
import book as B  # noqa: E402
import oracle as O  # noqa: E402

N = 100
c = B.make_contracts(N)
mkt = B.market()
R, V, K = O.run(c, mkt)
report = {'python': env.TAG, 'n': N, 'oracle_vs_naive_full_revaluation_K':
          O.check_difference(c, mkt, V, K, rows=20), 'checks': []}
results = {}


def outputs(rep, m):
    if rep == 'a':
        v, k = m.Assets.VK()
        return {'R': m.Assets.R(), 'V': v, 'K': k}
    if rep == 'b':
        return m.Book.outputs(0)
    if rep == 'brows':
        return m.Book.outputs_rows(0)
    return {'R': m.Arr.R(), 'V': m.Arr.V(), 'K': m.Arr.K()}


for rep in ('a', 'b', 'brows', 'c'):
    modname = {'a': 'a', 'b': 'b', 'brows': 'b', 'c': 'c'}[rep]
    mod = __import__(f'model_{modname}')
    for rt in ('live', 'export', 'compiled'):
        for workers in ((1, 4) if (rt == 'compiled' and env.FT and rep in ('b', 'brows')) else (1,)):
            if rt == 'live':
                if env.FT:
                    continue
                m = mod.build_model(c, mkt)
            else:
                sys.path.insert(0, str(env.BUILD / f'{modname}{env.TAG}'))
                for k in [k for k in sys.modules if k == 'model' or k.startswith(('model.', 'model_cy'))]:
                    del sys.modules[k]
                pkg = __import__('model_cy' if rt == 'compiled' else 'model')
                sys.path.pop(0)
                m = type(pkg.mx_model)()
                mod.set_inputs(m, c, mkt)
                m._mx_collect_workers = workers
            out = outputs(rep, m)
            results[rep, rt, workers] = out
            for name, ref in (('R', R), ('V', V), ('K', K)):
                chk = O.compare(name, out[name], ref)
                chk.update({'rep': rep, 'runtime': rt, 'workers': workers})
                report['checks'].append(chk)
                print(chk)
            if rt == 'live':
                m.close()

base = {}
for (rep, rt, w), out in results.items():
    ref = results.get((rep, 'compiled', 1)) or results.get((rep, 'export', 1))
    report.setdefault('bit_equal_vs_compiled_1worker', []).append({
        'rep': rep, 'runtime': rt, 'workers': w,
        'equal': {k: bool(np.array_equal(out[k], ref[k])) for k in ('R', 'V', 'K')}})
report['all_ok'] = all(ch['ok'] for ch in report['checks'])
print('all_ok', report['all_ok'])
json.dump(report, open(sys.argv[1], 'w'), indent=1)
