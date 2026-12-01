"""Independent re-projection of calibrated premiums.

    python verify.py RUNTIME BUILD_DIR RESULTS_JSONL [--max N]

For every line of RESULTS_JSONL that carries ``results`` (per-point roots), project each
point again on a fresh model instance at its calibrated premium, through PricingR (the
unknown as a Reference, set before the item is made: a different Space and code path from
the one that solved it), read the monthly net_cf(t) and premiums(t), and recompute the target
with numpy, not with the model's pv cells nor with premsolve:

* margin targets: margin = sum(net_cf * v^t) / sum(premiums * v^t), v = 1.08^(-1/12),
  compared with 0.05;
* IRR targets: NPV of net_cf at the hurdle 10% (should be ~0) and the IRR found by a plain
  bisection on NPV written here.

Prints one JSON line per configuration with the worst deviations.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from bench import load  # noqa: E402
from model_refs import set_refs  # noqa: E402


def npv(cf, r):
    v = (1.0 + r) ** (-1.0 / 12.0)
    return float(np.sum(cf * v ** np.arange(len(cf))))


def bisect_irr(cf, lo=-0.95, hi=5.0):
    flo, fhi = npv(cf, lo), npv(cf, hi)
    if (flo > 0) == (fhi > 0):
        return math.nan
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        fm = npv(cf, mid)
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return 0.5 * (lo + hi)


def reproject(base, runtime, variant, i, prem):
    m = type(base)() if runtime != 'live' else base
    set_refs(m, variant=variant, prem_ref=prem)
    if runtime == 'live':
        m.PricingR.prem_ref = prem
    it = m.PricingR[i]
    n = it.proj_len()
    cf = np.array([it.net_cf(t) for t in range(n)])
    pr = np.array([it.premiums(t) for t in range(n)])
    del m.PricingR[i]
    return cf, pr


def main():
    runtime, build_dir, path = sys.argv[1], sys.argv[2], sys.argv[3]
    cap = int(sys.argv[sys.argv.index('--max') + 1]) if '--max' in sys.argv else 10**9
    sys.setrecursionlimit(20_000)
    base = load(runtime, build_dir)
    v = 1.08 ** (-1.0 / 12.0)
    for line in Path(path).read_text().splitlines():
        rec = json.loads(line)
        if 'results' not in rec or rec.get('shape') in ('cells', 'cells_seq', 'book', 'book_affine'):
            continue
        worst = dict(margin_dev=0.0, npv_rel=0.0, irr_dev=0.0)
        checked, skipped = 0, {}
        for k, (x, fx, status, ev) in list(rec['results'].items())[:cap]:
            if status not in ('converged', 'fallback-converged'):
                skipped[status] = skipped.get(status, 0) + 1
                continue
            cf, pr = reproject(base, runtime, rec['variant'], int(k), x)
            disc = v ** np.arange(len(cf))
            if rec['target'] == 0:
                mg = float(np.sum(cf * disc) / np.sum(pr * disc))
                worst['margin_dev'] = max(worst['margin_dev'], abs(mg - 0.05))
            else:
                scale = float(np.sum(np.abs(cf)))
                worst['npv_rel'] = max(worst['npv_rel'], abs(npv(cf, 0.10)) / scale)
                if rec['target'] == 1:
                    worst['irr_dev'] = max(worst['irr_dev'], abs(bisect_irr(cf) - 0.10))
            checked += 1
        print(json.dumps(dict(runtime_verified=runtime, source_runtime=rec['runtime'],
                              shape=rec['shape'], variant=rec['variant'], target=rec['target'],
                              checked=checked, skipped=skipped, **worst)), flush=True)


if __name__ == '__main__':
    main()
