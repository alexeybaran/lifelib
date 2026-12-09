"""N2: fewer trials for the Bermuda funding solve (the "fewer trials" lever).

``solve(trial, b0, F, mode)`` returns an ``F.FundingResult`` (frameworks/bermuda/solve).

mode ``nov``  f10's ``funding_solve`` with f10's settings except ``verify=()``: the verification
              trial at x (1 + 1e-3) -- a monotonicity check above the answer, which never moves
              the answer -- is dropped.  Same trials before it, so the same x bit for bit.
mode ``sec``  a residual-secant solve to a predicate bracket of rtol * b (rtol 1e-7): secant
              steps on the trial's residual (deflated terminal surplus) from b0, each next
              point the secant root of the last two trials (the first step: slope 1), until a
              trial lands within ``rtol * b`` of the secant's root; one closing trial 0.95 rtol b
              across from that trial towards the root (done if the predicate switches); else
              the predicate is bracketed by one point either side at +-``rtol * b / 2`` (the pair moved
              by its width until the predicate switches between them).  x is the least feasible point seen.
              A different set of points from f10's, so x differs from f10's within f10's own
              bracket width (xtol = 1): stated with its cause where it is used.
"""
import math


def solve(trial, b0, F, mode='nov', rtol=1e-7, max_trials=12):
    if mode == 'nov':
        btol = 1e-9 * b0
        return F.funding_solve(trial, b0, xtol=max(1.0, btol), probe_min=btol, max_trials=8,
                               verify=())
    if mode == 'sec':
        return _secant(trial, b0, F, rtol, max_trials)
    raise ValueError(mode)


def _secant(trial, b0, F, rtol, max_trials):
    cache, order = {}, []

    def ev(b, phase):
        b = float(b)
        s = cache.get(b)
        if s is None:
            s = trial(b)
            cache[b] = s
            order.append((b, bool(s.feasible), float(s.residual), phase, s.digest))
        return s

    def result(status):
        inf = [b for b, s in cache.items() if not s.feasible]
        fea = [b for b, s in cache.items() if s.feasible]
        lo, x = (max(inf) if inf else math.nan), (min(fea) if fea else math.nan)
        if status == 'converged' and inf and fea and lo > x:
            status = 'non_monotone'
        return F.FundingResult(x=x, lo=lo, status=status, trials=len(cache),
                               xtol=rtol * x if fea else math.nan, history=list(order),
                               phases={})

    pts = [(float(b0), ev(b0, 'secant'))]
    b1 = b0 - pts[0][1].residual            # slope 1
    pts.append((b1, ev(b1, 'secant')))
    root = None
    while len(cache) < max_trials:
        (xa, sa), (xb, sb) = pts[-2], pts[-1]
        if sb.residual == sa.residual:
            break
        root = xb - sb.residual * (xb - xa) / (sb.residual - sa.residual)
        if abs(root - xb) <= rtol * abs(xb):
            break
        pts.append((root, ev(root, 'secant')))
    if root is None:
        return result('max_iter')
    # closing: the last trial is within rtol of the residual's root; one trial 0.95 rtol across
    # from it towards the root brackets the predicate's switch within rtol when it lands on the
    # other side (the residual changes sign there)
    xb, sb = pts[-1]
    w = 0.95 * rtol * abs(xb)
    cp = xb + w if not sb.feasible else xb - w
    if (cp - root) * (cp - xb) > 0 and len(cache) < max_trials:   # the root lies between
        sc = ev(cp, 'close')
        if sc.feasible != sb.feasible:
            return result('converged')
    # the predicate's switch near the residual's root: a point either side, moved out x4
    d = 0.5 * rtol * abs(root)
    while len(cache) < max_trials:
        lo_s, hi_s = ev(root - d, 'bracket'), ev(root + d, 'bracket')
        if not lo_s.feasible and hi_s.feasible:
            return result('converged')
        if lo_s.feasible:
            root -= 2.0 * d
        else:
            root += 2.0 * d
    return result('max_iter')
