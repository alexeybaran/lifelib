"""Export the X-LIAB model and compile it with modelx-cython (adapted from X-SKEL's build.py).

    python build.py DIR [--t N] [--dense-rate]  # export DIR/model, trace DIR/sample.py, compile DIR/model_cy

Built on the shipped book; a book is chosen at load time (``load(dir, book_dir)``).  Locked
Spaces as dv01_sec: ESG, Market, Data, Actual.  ``Market.rate`` and ``Market.rate_differs``
use the hash store (X-SKEL build B).  Compiler log: DIR/compile.log.
"""
import ast
import importlib
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from xliab.model import PRODUCT, TABLES, build_model  # noqa: E402
from book import copy_tables  # noqa: E402

_ENTRY = """
import sys, threading
sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)
sys.path.insert(0, {here!r})
from modelx_cython.cli import entry_point_main
sys.argv[0] = 'modelx_cython'
entry_point_main()
"""

SAMPLE = '''"""Trace sample for X-LIAB: the shipped book, path 1, closes -1 and 11.  Every Market code
path (12 keys, 5 keys, parallel, +10 bp, -1 bp) is reached with a few shocks; ValuationK with
and without restart."""
import sys
sys.setrecursionlimit(20_000)
from model import mx_model as m
V, VK, A = m.Valuation, m.ValuationK, m.Actual
ids = V.point_indices()
A.collect(1)
for v in (-1, 11):
    for shock in (-1, 0, 11, 12, 16, 17, 18, 23):
        V.collect(v, 1, shock)
    VK.collect(v, 1, 0)
    for i in ids[:4] + ids[-3:]:
        it = V[v, i, 1, -1]
        it.liability_pv(); it.cashflow_at_offset(0)
        del it, V[v, i, 1, -1]
        for restart in (True, False):
            VK.restart = restart
            for g in (0, 6):
                it = VK[v, i, 1, g]
                for j in it.shock_positions():
                    it.liability_pv(j); it.pv_disc(j)
                    if j >= 0:
                        it.react_month(j)
                te = it.t_entry()
                it.remaining_months(); it.is_active(te); it.duration_mth(te); it.pols_if_init()
                it.credit_rate(-1, te); it.market_rate(-1, te)
                del it, VK[v, i, 1, g]
        VK.restart = True
for i in ids:                 # Direct route on Actual (book restatement)
    a = A[i, 0]
    for c in ('pols_if_open', 'av_pp_open', 'mgsv_pp_open', 'prem_accum_gmir_pp_open',
              'interest_credited_pp_open', 'interest_credited_pp_prev_anniv_open',
              'free_wd_allow_open', 'free_wd_remain_open', 'tax_basis_pp_open',
              'credit_rate_open', 'mva_ref_yield_locked_open'):
        getattr(a, c)(13)
    del a, A[i, 0]
'''


def spec(t_size=1322, dense_rate=False):
    sec = ast.literal_eval((PRODUCT / 'spec_sec.py').read_text())
    sizes = sec['spaces']['Projection']['cells_param_size']
    proj = {'t': t_size, 'timing': 8, 'kind': 8, 'name': 8, 'y': 102, 'a': 101}
    assert sizes['t'] == 1322
    return {'spaces': {
        'ESG': {'cells_param_size': {**dict.fromkeys(('i', 'j', 'm', 'k'), 1801),
                                     'scen_id': (0, 1001)}},
        'Market': {'cells_param_size': {
            'maturity_month': 1801, 'tenor_month': 1801,
            ('tenor_month', 'forward_month'): (361, 1202)},
            'cells': {'rate': {'max_dense_entries': 361 * 1202 if dense_rate else 1},
                      'rate_differs': {'max_dense_entries': 1}}},
        'Actual': {'cells_param_size': {**sizes, 't': t_size}},
        'Valuation': {'cells_param_size': {**sizes, 't': t_size, 'k': (-1, t_size + 1),
                                           'month': (-1, 601)}},
        'ValuationK': {'cells_param_size': {**proj, 'j': (-1, 5), 'k': (-1, t_size + 1),
                                            'month': (-1, 601)},
                       # (t, timing|kind, j) caches: 1322 x 8 x 8 entries, dense (the
                       # default ceiling of 65,536 sends them to the hash store)
                       'cells': {name: {'max_dense_entries': t_size * 8 * 6} for name in (
                           'av_pp_at', 'pols_if_at', 'pols_decr', 'claim_pp', 'claims',
                           'claim_from_av_pp', 'claims_from_av', 'claims_over_av', 'av_at')}},
    }}


def build(folder, t_size=1322, dense_rate=False):
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    model = build_model()
    try:
        copy_tables(folder)
        model.export(folder / 'model', locked_spaces=['ESG', 'Market', 'Data', 'Actual'])
    finally:
        model.close()
    export_s = time.perf_counter() - start
    (folder / 'spec.py').write_text(repr(spec(t_size, dense_rate)) + '\n')
    (folder / 'sample.py').write_text(SAMPLE)
    t0 = time.perf_counter()
    with open(folder / 'compile.log', 'w') as stream:
        done = subprocess.run([sys.executable, '-c', _ENTRY.format(here=str(HERE)), 'model',
                               '--sample', 'sample.py', '--spec', 'spec.py',
                               '--log-level', 'INFO'],
                              cwd=folder, stdout=stream, stderr=subprocess.STDOUT)
    print(f'export {export_s:.0f} s, trace+compile {time.perf_counter() - t0:.0f} s, '
          f'exit {done.returncode}')
    return done.returncode


def load(folder, input_dir=None):
    """The compiled model in ``folder`` reading its book from ``input_dir`` (a book directory)."""
    folder = Path(folder).resolve()
    sys.path.insert(0, str(folder))
    module = importlib.import_module('model_cy')
    classes = importlib.import_module('model_cy._mx_classes')
    if Path(classes.__file__).suffix not in ('.so', '.pyd'):
        raise RuntimeError(f'{folder} imported without its extension modules')
    model = module.mx_model
    model.path = Path(input_dir or folder).resolve() / 'model'
    for table in TABLES:
        getattr(model.Data, table)()
    model.ESG.param_table()
    model.ESG.curve_knots()
    return model


if __name__ == '__main__':
    # --t N: size the month caches for this experiment's books only (N > longest frame + 1),
    # instead of MYGA_US_SEC's 1,322 (issue age 0 + 120 months' future issue)
    # --dense-rate: Market.rate as a dense 361 x 1,202 array per Market item (dv01_sec's spec)
    sys.exit(build(sys.argv[1], int(sys.argv[sys.argv.index('--t') + 1]) if '--t' in sys.argv
                   else 1322, '--dense-rate' in sys.argv))
