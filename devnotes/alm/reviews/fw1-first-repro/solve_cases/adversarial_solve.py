"""Adversarial synthetic cases for frameworks/bermuda/solve.funding_solve (no modelx).
usage: ALMCORE_PURE=1 python adversarial_solve.py CORE_DIR"""
import math, sys
sys.path.insert(0, sys.argv[1])
import almcore_path  # noqa
from frameworks.bermuda.solve import TrialSummary, funding_solve

def T(pred, resid):
    def trial(b):
        f = bool(pred(b)); r = float(resid(b))
        return TrialSummary(b, f, -1 if f else 1, 0.0, 0.0, r, 0.0, r)
    return trial

def show(name, r, truth):
    print(f'{name}: x={r.x!r} status={r.status} trials={r.trials} lo={r.lo!r} flags={r.flags} truth={truth} '
          f'err={r.x - truth if not math.isnan(r.x) else "nan"}')

# 1. feasible island below the switch (mid-horizon liquidity driven): true least feasible = 60
pred = lambda b: (60 <= b <= 70) or b >= 100
show('island-below', funding_solve(T(pred, lambda b: b - 100), 100.0, xtol=1e-6), 60.0)

# 2. infeasible hole above the switch, start below it: answer at the switch, the hole is not visited
pred = lambda b: b >= 100 and not (120 < b < 130)
show('hole-above', funding_solve(T(pred, lambda b: b - 100), 90.0, xtol=1e-6), 100.0)

# 3. predicate switch far below the residual root, residual sign agrees except in (80,100):
# infeasible region below 80, feasible above 80, residual root at 100 (mid-horizon not binding)
pred = lambda b: b >= 80
show('residual-root-above-switch', funding_solve(T(pred, lambda b: b - 100), 150.0, xtol=1e-6), 80.0)

# 4. a flat predicate region where feasibility toggles with float noise near the switch
import random
rng = random.Random(1)
pred = lambda b: b >= 100 + (1e-3 if int(b * 1e6) % 2 else 0)
show('noisy-switch', funding_solve(T(pred, lambda b: b - 100), 90.0, xtol=1e-6), 100.0)

# 5. the answer close to 0 (assets hardly needed): feasible everywhere above 1e-3
pred = lambda b: b >= 1e-3
show('tiny-answer', funding_solve(T(pred, lambda b: b - 1e-3), 100.0, xtol=1e-6), 1e-3)

# 6. residual NaN (e.g. selective valuation leaves value NaN): predicate fine
pred = lambda b: b >= 100
show('nan-residual', funding_solve(T(pred, lambda b: math.nan), 90.0, xtol=1e-6), 100.0)
