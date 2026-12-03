"""The small FW-1 fixture for parity (live == exported == compiled): T = 36, the core's shipped
18-unit opening book (bonds, FRNs, an asset swap, FX-hedged EUR bonds, swaps), candidate
templates of 2 issuers, 1,000 MYGA policies (product liabilities: the core's compile sample
needs them), the three inner strategies with the framework's D&D haircuts.

usage:
  python bench/small.py compile DIR              # export core_model + compile core_model_cy
  python bench/small.py solve RUNTIME DIR OUT    # RUNTIME: live | export | compiled
  python bench/small.py compare OUT_A OUT_B ...  # x, histories, residuals
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = HERE.parent.parent.parent
sys.path.insert(0, str(CORE))
import almcore_path  # noqa: E402
almcore_path.setup()

from frameworks.bermuda import assumptions as A, model as FM, run as RUN  # noqa: E402

T = 36
KEYS = (0, 1, 2)


def kw():
    from model import universe as U
    return dict(templates=U.template_books(T, every=12, n_issuers=2),
                configs=A.default_configs(), xtol=-1e-7)


def solve(runtime, folder, out):
    t0 = time.perf_counter()
    if runtime == 'live':
        m = FM.build_model(T, model_name='FW1small', **kw())
    else:
        from model import export
        m = export.load(folder, 'core_model' + ('_cy' if runtime == 'compiled' else ''))
    load = time.perf_counter() - t0
    paths = tuple(range(FM.FIRST_ID, FM.FIRST_ID + FM.N_PATHS))
    res, dt = RUN.solve_paths(m, paths, KEYS)
    rows = {}
    for s, v in res.items():
        for k, r in v['sba'].items():
            rows[f'{s}/{k}'] = {'x': r['x'], 'status': r['status'], 'trials': r['trials'],
                                'history': r['history']}
    json.dump({'runtime': runtime, 'load_s': load, 'solve_s': dt, 'rows': rows,
               'bel': {k: RUN.bel_table(res, k)['bel'] for k in KEYS}},
              open(out, 'w'), indent=1)
    print(runtime, 'load', round(load, 1), 'solve', round(dt, 1))


def compare(files):
    ds = [json.load(open(f)) for f in files]
    a = ds[0]
    out = []
    for d in ds[1:]:
        dx = max(abs(a['rows'][k]['x'] - d['rows'][k]['x']) for k in a['rows'])
        same_hist = all([h[:2] for h in a['rows'][k]['history']] ==
                        [h[:2] for h in d['rows'][k]['history']] for k in a['rows'])
        dres = max((abs(h1[2] - h2[2]) for k in a['rows']
                    for h1, h2 in zip(a['rows'][k]['history'], d['rows'][k]['history'])),
                   default=0.0)
        bits = all(a['rows'][k]['x'] == d['rows'][k]['x'] for k in a['rows'])
        out.append({'a': a['runtime'], 'b': d['runtime'], 'max_dx': dx, 'x_bit_equal': bits,
                    'same_trials_and_predicates': same_hist, 'max_residual_diff': dres,
                    'bel_a': a['bel'], 'bel_b': d['bel'],
                    'statuses': sorted({r['status'] for r in d['rows'].values()})})
    print(json.dumps(out, indent=1))
    return out


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'compile':
        from frameworks.bermuda import compile as FC
        sys.exit(FC.compile_model(sys.argv[2], T, **kw()))
    if cmd == 'solve':
        solve(sys.argv[2], sys.argv[3], sys.argv[4])
    if cmd == 'compare':
        compare(sys.argv[2:])
