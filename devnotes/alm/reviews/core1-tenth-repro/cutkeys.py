"""'closed_by_cut_keys' (ninth check): is each relabelled key's residual explained by the swaps the
margin room cut?  Runs on corecopy with an instrumented rules.py (records, per relabelled key,
plan's simulated kr - final kr and the kr effect of the cut units at that key)."""
import sys, json
from dataclasses import replace
CORE = '/home/user/alm_build/rev10-scratch/corecopy'
sys.path.insert(0, CORE + '/tests'); sys.path.insert(0, CORE)
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
from almcore.portfoliolib import liquidity

m = F.get()
n = 0
for s in (0, 1):
    for r in (28, 0, 24, 3, 15):
        R = m.Path[s].Run[r]
        if R.strategy().kind != 'rule':
            continue
        for t in (11, 23):
            inp = R.Decision[t].inputs()
            for frac in (0.7, 0.9, 0.97):
                tight = replace(inp, floor=inp.floor + frac * (liquidity(inp, inp.cash) - inp.floor))
                k = R.strategy().decide(tight).diagnostics['kr_rebalance']
                for e in k.get('_rev10', []):
                    n += 1
                    e.update(s=s, r=r, t=t, frac=frac, cause=k['gap_cause'].get(e['key']))
                    print(json.dumps(e), flush=True)
print('relabelled keys', n)
