"""solverlib.root_affine's check on synthetic residuals: what it accepts.
usage: ALMCORE_PURE=1 python affine_check_synthetic.py CORE_DIR"""
import sys
sys.path.insert(0, sys.argv[1])
import almcore_path  # noqa
from almcore import solverlib as S
# 1. non-affine (kink at 105 between x0 = 100 and x1 = 110), root at 100.5: rejected
f = lambda p: (p - 100.5) + (0.5 * (p - 105) if p > 105 else 0.0)
print('kink inside [x0,x1]:', S.root_affine(f, 100.0, 110.0))
# 2. non-affine with the kink outside the three points: accepted, and the root is right
f = lambda p: (p - 100.5) + (0.5 * (p - 120) if p > 120 else 0.0)
print('kink outside:', S.root_affine(f, 100.0, 110.0))
# 3. two roots (a residual that is not monotone): affine accepts one, Brent on [50, 150] another
f = lambda p: (p - 90.0) * (p - 130.0) / 100.0 if p < 110 else -(p - 130.0) * 0.4
a = S.root_affine(f, 80.0, 95.0)
b = S.root(f, 50.0, 150.0, xtol=1e-9)
print('two roots: affine', a, '| Brent', b)
# 4. the check's tolerance is relative to |f(x0)|, |f(x1)|: far starting points loosen it
f = lambda p: (p - 100.0) + 1e-3 * (p - 100.0) ** 2
r = S.root_affine(f, 1e3, 1e7)
print('far start, curvature:', r, 'tolerance', 1e-9 * max(abs(f(1e3)), abs(f(1e7))))
