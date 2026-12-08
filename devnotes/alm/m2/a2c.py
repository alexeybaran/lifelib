"""Loop placement A2c / A2w (X1): the step as one Cell per month of a modelx model.

A Space ``Run`` holds one Cell ``state(t) -> (carry after month t, emitted)`` whose formula is
``A.advance(state(t - 1)[0], t, ...)``; the References are bound at load (the path, policies,
strategy and opening carry are Python objects, not exported).  With A2w the Cell carries
worker B's retention declaration (``Run.state.set_retention(window=1)``, modelx fork
``alm/m2-platform``), so only the latest month is kept.

``advance`` is the same ``step`` as A2s; it builds the month's inputs (or takes them from a
prebuilt list) and drops the month's context after the step.
"""
import step as st


def advance(c, t, mis, path, spec, P, strat):
    if mis is not None:
        return st.step(c, mis[t - spec.v0], P, strat)
    mi = path.month_inputs(t, spec)
    out = st.step(c, mi, P, strat)
    path._ctx.pop(t, None)
    return out


STATE = '''def state(t):
    if t < v0:
        return (c0, None)
    return A.advance(state(t - 1)[0], t, MIS, path, spec, P, strat)
'''


def build(name='A2c', window=None):
    """The live model (modelx; the fork for ``window``)."""
    import modelx as mx
    import a2c as A
    m = mx.new_model(name)
    s = m.new_space('Run')
    s.A = A
    for r in ('c0', 'MIS', 'path', 'spec', 'P', 'strat'):
        setattr(s, r, None)
    s.v0 = 0
    s.new_cells('state', STATE)
    if window:
        s.state.set_retention(window=window)
    return m


def bind(space, c0, mis, path, spec, P, strat):
    space.c0 = c0
    space.MIS = mis
    space.path = path
    space.spec = spec
    space.P = P
    space.strat = strat
    space.v0 = int(spec.v0)
