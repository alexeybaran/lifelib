"""PC1 toy: a recursive state(t) carrying ~1 MB of arrays, with a decision every 12 months.

state(t) = step(state(t-1), ret[t], decision(t - t % 12))
decision(d): a warm-started Newton solve whose start is the previous solve's answer, held in
the Reference ``warm`` (a list mutated by the formula). It is deterministic for a given order of
calls, but a solve repeated later starts elsewhere and lands ~1e-10 away: an order-sensitive
calculation, like a warm-started optimiser.

Variants (``build``):
  window=None            keep every month (A2c)
  window=(1, 12)         keep the latest month and every 12th (A2w)
  window=(1, None)       keep the latest month only
  inline=True            the solve is done inside state(t) (no decision Cell): the hazard
"""
import numpy as np
import modelx as mx

N = 65_536          # elements per array; state = 2 arrays of float64 = 1 MiB


def _state(t):
    if t == 0:
        return (qty0 * 1.0, val0 * 1.0)
    q, v = state(t - 1)
    d = decision(t - t % 12)
    q2 = q * (1.0 + 1e-3 * d)
    v2 = v * (1.0 + ret[t]) + 1e-4 * q2
    return (q2, v2)


def _state_inline(t):
    if t == 0:
        return (qty0 * 1.0, val0 * 1.0)
    q, v = state(t - 1)
    if t % 12 == 0 or t == 1:
        target = float(v.mean())
        x = warm[0]
        for _ in range(50):
            fx = x * x * x + x - target
            dx = fx / (3.0 * x * x + 1.0)
            x -= dx
            if abs(dx) < 1e-6:
                break
        warm[0] = x
        lastd[0] = x
    d = lastd[0]
    q2 = q * (1.0 + 1e-3 * d)
    v2 = v * (1.0 + ret[t]) + 1e-4 * q2
    return (q2, v2)


def _decision(d):
    # Solve x**3 + x = target by Newton from the previous answer; stop at |dx| < 1e-6, so the
    # result carries the starting point's footprint at about 1e-10.
    target = float(state(d - 1)[1].mean()) if d > 0 else float(val0.mean())
    x = warm[0]
    for _ in range(50):
        fx = x * x * x + x - target
        dx = fx / (3.0 * x * x + 1.0)
        x -= dx
        if abs(dx) < 1e-6:
            break
    warm[0] = x
    ncalls[0] += 1
    return x


def _total(t):
    return float(state(t)[1].sum())


def build(name, T=600, window=None, inline=False, n=N):
    m = mx.new_model(name)
    s = m.new_space('Run')
    rng = np.random.default_rng(20261208)
    s.qty0 = rng.uniform(0.5, 1.5, n)
    s.val0 = rng.uniform(90.0, 110.0, n)
    s.ret = rng.normal(0.003, 0.01, T + 1)
    s.warm = [1.0]
    s.ncalls = [0]
    s.lastd = [0.0]
    if inline:
        s.new_cells('state', formula=_state_inline)
    else:
        s.new_cells('state', formula=_state)
        s.new_cells('decision', formula=_decision)
    s.new_cells('total', formula=_total)
    if window is not None:
        w, every = window
        s.state.set_retention(window=w, every=every)
    return m
