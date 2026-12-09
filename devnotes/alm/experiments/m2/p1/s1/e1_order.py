"""E1 hazard: with blocks that define the same name, base order decides silently.
Run from this directory: PYTHONPATH=.:user python e1_order.py -> results/e1_order.json"""
import json

import modelx as mx
import numpy as np

import lib_e1
import stubcore as core

m = mx.new_model('Order')
lib = lib_e1.install(m)
out = {}
# MultiPath after Run: Run.rates (one path) wins; every item space runs path 0
R = m.new_space('R', bases=[lib.Run, lib.FixedProportions, lib.ProRataFunding, lib.Aggregated,
                            lib.MultiPath], formula=lambda path: None)
R.book = core.read_book('data/book.csv')
R.liab_cf = np.load('data/liab.npy')
res = [R[p].result() for p in range(3)]
out['multipath_after_run_paths_identical'] = bool(
    np.array_equal(res[0]['cash'], res[1]['cash']) and np.array_equal(res[0]['cash'], res[2]['cash']))
out['multipath_after_run_rates_cell_from'] = str(R[1].rates.formula.source).split('\n')[0]
# Aggregated and Detail both listed: the first listed wins, no error
S = m.new_space('S', bases=[lib.Run, lib.FixedProportions, lib.ProRataFunding, lib.Aggregated,
                            lib.Detail])
S.book, S.liab_cf, S.detail_year = R.book, R.liab_cf, 11
out['aggregated_and_detail_listed_detail_present'] = 'detail_value' in S.result()
json.dump(out, open('results/e1_order.json', 'w'), indent=1)
print(json.dumps(out, indent=1))
