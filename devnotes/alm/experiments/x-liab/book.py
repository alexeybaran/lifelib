"""Books for X-LIAB.

    python book.py twins N DIR        # dv01_sec's --policies book: the seven new-business twins repeated
    python book.py hetero N DIR [--seed S] [--build COMPILED_DIR]   # a heterogeneous book (below)

Every book directory holds the MYGA_US_SEC CSVs with its own model_point_table_sec.csv.

The heterogeneous book draws, per policy: the product conventions of one of MYGA_US_SEC's seven
new-business points (renewal architecture, free-withdrawal rule, MVA family and cap,
MGSV convention, withdrawal programme, kept only for premiums of 60,000 or more), issue age 40-80, sex, premium (log-normal, median
100,000), guarantee period 3, 5, 7 or 10 years, declared initial rate 2.5-6.0%, GMIR
0.25-2.0%, MVA reference yield at issue = declared rate + 0.5-1.5%, and a duration: 15% not yet
issued (issued 1-24 months after the valuation date), 15% new business (0), 70% in force
1-119 months.  An in-force point is the new-business point projected by the model's own
``Actual`` on the deterministic forward path (scen_id 0) and restated at its duration with the
openings ``Actual`` gives there (the ``*_open`` Cells, which hold exactly the model point
table's opening columns), as MYGA_US_SEC's own derived rows are.  This is a generation device:
the states are plausible, not a market history.
"""
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from xliab.model import PRODUCT  # noqa: E402

OPEN_COLS = ('av_pp_init', 'mgsv_pp_init', 'prem_accum_gmir_pp_init', 'interest_credited_pp_init',
             'interest_credited_pp_prev_anniv_init', 'free_wd_allow_init', 'free_wd_remain_init',
             'tax_basis_pp_init', 'credit_rate_init', 'mva_ref_yield_locked_init')
OPEN_CELLS = ('av_pp_open', 'mgsv_pp_open', 'prem_accum_gmir_pp_open', 'interest_credited_pp_open',
              'interest_credited_pp_prev_anniv_open', 'free_wd_allow_open', 'free_wd_remain_open',
              'tax_basis_pp_open', 'credit_rate_open', 'mva_ref_yield_locked_open')
CONVENTIONS = ('mgsv_wd_convention', 'renewal_architecture', 'free_wd_rule', 'free_wd_mva_exempt',
               'mva_family', 'mva_cap_rule', 'scenario_id', 'wd_schedule_id')


def copy_tables(folder):
    folder = Path(folder)
    (folder / 'dv01_sec').mkdir(parents=True, exist_ok=True)
    for table in PRODUCT.glob('*.csv'):
        shutil.copyfile(table, folder / table.name)
    shutil.copyfile(PRODUCT / 'dv01_sec' / 'shock_steps.csv', folder / 'dv01_sec' / 'shock_steps.csv')


def twins(n, folder):
    copy_tables(folder)
    table = pd.read_csv(PRODUCT / 'model_point_table_sec.csv')
    table = table[table['row_kind'] == 'twin']
    book = pd.concat([table] * -(-n // len(table)), ignore_index=True).iloc[:n]
    book['point_id'] = range(1, len(book) + 1)
    book.to_csv(Path(folder) / 'model_point_table_sec.csv', index=False)
    return book


def hetero_nb(n, seed):
    """New-business versions of the heterogeneous points, and each one's target duration."""
    rng = np.random.default_rng(seed)
    twins_ = pd.read_csv(PRODUCT / 'model_point_table_sec.csv')
    twins_ = twins_[twins_['row_kind'] == 'twin'].reset_index(drop=True)
    pick = rng.integers(0, len(twins_), n)
    book = twins_.iloc[pick].reset_index(drop=True).copy()
    book['point_id'] = range(1, n + 1)
    book['policy_id'] = [f'HET-{i:06d}' for i in range(1, n + 1)]
    book['age_at_entry'] = rng.integers(40, 81, n)
    book['sex'] = rng.choice(['M', 'F'], n)
    book['premium'] = np.round(np.exp(rng.normal(np.log(100_000), 0.6, n)), 2)
    book['tax_basis_pp_init'] = book['premium']
    # the withdrawal programmes are fixed amounts (4,000 at month 12, 20,000 at month 29):
    # kept only where the premium is at least 60,000, so no account value goes negative
    book.loc[book['premium'] < 60_000, 'wd_schedule_id'] = 'none'
    book['guar_period'] = rng.choice([3, 5, 7, 10], n, p=[0.2, 0.4, 0.2, 0.2])
    book['declared_rate_initial'] = np.round(rng.uniform(0.025, 0.06, n), 4)
    book['gmir'] = np.round(rng.uniform(0.0025, 0.02, n), 4)
    book['mva_ref_yield_at_issue'] = np.round(book['declared_rate_initial'] + rng.uniform(0.005, 0.015, n), 4)
    book['policy_count'] = 1.0
    book['duration_mth'] = 0
    for c in OPEN_COLS:
        if c != 'tax_basis_pp_init':
            book[c] = 0.0
    book['row_kind'] = 'hetero'
    book['source_policy_id'] = book['policy_id']
    book['source_mth'] = 0
    book['provenance'] = 'X-LIAB heterogeneous book (generated)'
    u = rng.uniform(size=n)
    dur = np.where(u < 0.15, -rng.integers(1, 25, n), np.where(u < 0.30, 0, rng.integers(1, 120, n)))
    return book, dur


def restate(book, dur, model):
    """In-force rows: each new-business point projected on scen_id 0 to its duration."""
    out = book.copy()
    actual = model.Actual
    for i in range(len(book)):
        d = int(dur[i])
        if d < 0:
            out.loc[i, 'duration_mth'] = d
            continue
        if d == 0:
            continue
        a = actual[i, 0]
        out.loc[i, 'policy_count'] = float(a.pols_if_open(d))
        for col, cell in zip(OPEN_COLS, OPEN_CELLS):
            out.loc[i, col] = float(getattr(a, cell)(d))
        out.loc[i, 'duration_mth'] = d
        out.loc[i, 'source_mth'] = d
        del a, actual[i, 0]
    return out


def hetero(n, folder, seed=20261201, build=None):
    """Write the heterogeneous book into ``folder``; restated by the compiled model in
    ``build`` if given, else by live modelx (slow)."""
    folder = Path(folder)
    copy_tables(folder)
    nb, dur = hetero_nb(n, seed)
    nb.to_csv(folder / 'model_point_table_sec.csv', index=False)
    if build:
        from build import load
        model = load(build, folder)
        book = restate(nb, dur, model)
    else:
        from xliab.model import build_model
        model = build_model(input_dir=folder, with_k=False)
        book = restate(nb, dur, model)
        model.close()
    book.to_csv(folder / 'model_point_table_sec.csv', index=False)
    return book


if __name__ == '__main__':
    kind, n, folder = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    if kind == 'twins':
        twins(n, folder)
    else:
        seed = int(sys.argv[sys.argv.index('--seed') + 1]) if '--seed' in sys.argv else 20261201
        build = sys.argv[sys.argv.index('--build') + 1] if '--build' in sys.argv else None
        hetero(n, folder, seed, build)
    print('wrote', folder)
