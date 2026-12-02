"""A compressed book is the weighted sum of its representatives: write the representatives with
policy_count scaled by their weights, value it in the compiled model, and compare with the
offline weighted sum of the seriatim per-policy values (analysis_run.py output).

    python compress_check.py --build DIR --book BOOKDIR --npz FILE --cf0 FILE --k 200 --closes 6 --json OUT
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
import pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from analyze import BASE, select_reps  # noqa: E402
from book import copy_tables  # noqa: E402
from build import load  # noqa: E402
from xliab.model import CLOSES, S5  # noqa: E402

p = argparse.ArgumentParser()
for x in ('--build', '--book', '--npz', '--cf0', '--json'):
    p.add_argument(x)
p.add_argument('--k', type=int, default=200); p.add_argument('--closes', type=int, default=6)
p.add_argument('--features', default='cf_abs')
p.add_argument('--out-book', default='/home/user/alm_build/x-liab/books/compressed')
a = p.parse_args()
d = dict(np.load(a.npz))
book = pd.read_csv(Path(a.book) / 'model_point_table_sec.csv').iloc[d['ids']].reset_index(drop=True)
reps, w = select_reps(d['pv'], book, np.load(a.cf0)[d['ids']], a.k, a.features, strata=True)
cb = book.iloc[reps].copy()
cb['policy_count'] = cb['policy_count'] * w
cb['point_id'] = range(1, len(cb) + 1)
copy_tables(a.out_book)
cb.to_csv(Path(a.out_book) / 'model_point_table_sec.csv', index=False)
m = load(a.build, a.out_book)
m.Actual.collect(1)
V = m.Valuation
rows = []
for ci, v in enumerate(CLOSES[:a.closes]):
    for sid in (-1,) + S5:
        model = V.collect(v, 1, sid).sum.pv
        col = BASE if sid == -1 else sid
        offline = float((d['pv'][reps, ci, col] * w).sum())
        rows.append(abs(model - offline) / abs(offline))
out = {'features': a.features + '+strata', 'book_out': a.out_book, 'representatives': int(len(reps)), 'policies': int(len(book)), 'closes': a.closes,
       'max_rel_diff_model_vs_offline': max(rows)}
print(out)
Path(a.json).write_text(json.dumps(out, indent=1))
