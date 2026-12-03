"""Liabilities alone: the product model (dv01_sec MYGA) at a stated policy count, every annual
close, base + five key rates, with and without model-point compression (compiled model).
usage: python bench/liab.py book N DIR             (a heterogeneous new-business book)
       python bench/liab.py run MODEL_DIR PACKAGE RATIO T"""
import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import almcore_path  # noqa: E402
almcore_path.setup()

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

OPEN_COLS = ('av_pp_init', 'mgsv_pp_init', 'prem_accum_gmir_pp_init', 'interest_credited_pp_init',
             'interest_credited_pp_prev_anniv_init', 'free_wd_allow_init', 'free_wd_remain_init',
             'credit_rate_init', 'mva_ref_yield_locked_init')


def book(n, folder, seed=20261201):
    """X-LIAB's heterogeneous draw (conventions of the seven new-business twins, issue age
    40-80, log-normal premium, guarantee period 3/5/7/10, declared rate 2.5-6%, ...): 85% new
    business at t0, 15% issued 1-24 months later (no in-force restatement)."""
    from model import build
    rng = np.random.default_rng(seed)
    tw = pd.read_csv(build.PRODUCT / 'model_point_table_sec.csv')
    tw = tw[tw['row_kind'] == 'twin'].reset_index(drop=True)
    b = tw.iloc[rng.integers(0, len(tw), n)].reset_index(drop=True).copy()
    b['point_id'] = range(1, n + 1)
    b['policy_id'] = [f'HET-{i:06d}' for i in range(1, n + 1)]
    b['age_at_entry'] = rng.integers(40, 81, n)
    b['sex'] = rng.choice(['M', 'F'], n)
    b['premium'] = np.round(np.exp(rng.normal(np.log(100_000), 0.6, n)), 2)
    b['tax_basis_pp_init'] = b['premium']
    b.loc[b['premium'] < 60_000, 'wd_schedule_id'] = 'none'
    b['guar_period'] = rng.choice([3, 5, 7, 10], n, p=[0.2, 0.4, 0.2, 0.2])
    b['declared_rate_initial'] = np.round(rng.uniform(0.025, 0.06, n), 4)
    b['gmir'] = np.round(rng.uniform(0.0025, 0.02, n), 4)
    b['mva_ref_yield_at_issue'] = np.round(b['declared_rate_initial'] + rng.uniform(0.005, 0.015, n), 4)
    b['policy_count'] = 1.0
    b['duration_mth'] = np.where(rng.uniform(size=n) < 0.15, -rng.integers(1, 25, n), 0)
    for c in OPEN_COLS:
        b[c] = 0.0
    b['row_kind'] = 'hetero'
    b['source_policy_id'] = b['policy_id']
    b['source_mth'] = 0
    b['provenance'] = 'CORE-1 heterogeneous new-business book (generated, X-LIAB draw)'
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    b.to_csv(folder / 'model_point_table_sec.csv', index=False)
    return len(b)


def run(folder, pkg, ratio, T):
    from model import export
    import runlib as RL
    m = export.load(folder, pkg)
    if ratio > 1:
        m.Compression.ratio = float(ratio)
    L = m.Path[0].Liabilities
    t0 = time.perf_counter()
    pts = len(m.Compression.points())
    t_sel = time.perf_counter() - t0
    t0 = time.perf_counter()
    L.actual_sums()
    t_act = time.perf_counter() - t0
    closes = [t for t in range(-1, T - 1) if (t + 1) % 12 == 0]
    t0 = time.perf_counter()
    vals = [L.value(v, -1) for v in closes]
    sens = [L.sensitivities(v).tolist() for v in closes]
    t_val = time.perf_counter() - t0
    err = L.compression_error() if ratio > 1 else None
    print(json.dumps(dict(pkg=pkg, ratio=ratio, points=pts, policies=len(m.Compression.full_indices()),
                          closes=len(closes), select_s=t_sel, actual_s=t_act, valuation_s=t_val,
                          total_s=t_sel + t_act + t_val, value0=vals[0], sens0=sens[0],
                          error=err, peak_rss_mb=RL.peak_rss_mb())))


if __name__ == '__main__':
    if sys.argv[1] == 'book':
        print('policies', book(int(sys.argv[2]), sys.argv[3]))
    else:
        run(sys.argv[2], sys.argv[3], float(sys.argv[4]), int(sys.argv[5]))
