"""Why the IRR target is ill-posed here: annual profit signature at the NPV(10%) = 0 premium."""
import json, sys
import numpy as np
sys.path.insert(0, '.')
from bench import load
from model_refs import set_refs
sys.setrecursionlimit(20000)
rec = [json.loads(l) for l in open('results/export.jsonl')]
rec = [d for d in rec if d.get('shape') == 'calib' and d.get('target') == 2][0]
base = load('export', '/home/user/alm_build/x-prem/b313x')
out = {}
counts = {}
for k, (x, fx, st, ev) in list(rec['results'].items()):
    m = type(base)(); set_refs(m, variant=1)
    it = m.PricingS[int(k), x]
    cf = np.array([it.net_cf(t) for t in range(it.proj_len())])
    ann = np.add.reduceat(cf, np.arange(0, len(cf), 12))
    s = np.sign(ann[np.abs(ann) > 1e-9])
    changes = int(np.sum(s[1:] != s[:-1]))
    counts[changes] = counts.get(changes, 0) + 1
    if int(k) < 3:
        npv = {r: float(np.sum(cf * (1 + r) ** (-np.arange(len(cf)) / 12))) for r in (-0.5, 0.0, 0.1, 0.5, 2.0)}
        out[k] = dict(premium=x, signs=''.join('+' if v > 0 else '-' for v in s), npv=npv)
print(json.dumps(dict(sign_changes_of_annual_signature=counts, examples=out), indent=1))
