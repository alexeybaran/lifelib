"""A2w with the platform spike's conditions (PC1): decisions in their own Cell, the carry an
object value, checkpoints chosen from the carry's size.

Space ``Run``:

    decision(t)   kept (no window): at a decision month, the step from ``state(t - 1)`` with
                  the run's strategy (the solve happens here and only here); returns a
                  ``Decided`` record: the month's plan, the new cohorts, the decision state, and
                  the step's result, handed over once to ``state(t)`` and then released (the
                  record keeps only plan, new cohorts and decision state)
    state(t)      windowed (``set_retention(window=1, every=E)``): ``(carry after month t,
                  emitted)``; at a decision month it takes the result from ``decision(t)`` on
                  the first pass, and on a re-read steps again with the recorded plan
                  (``FromCell``: no solve); between decisions, the step with the strategy slot
                  never called

``INLINE`` (the hazard PC1 measured): one windowed Cell whose formula solves at decision
months; a re-read of a dropped month re-solves.
"""
import step as st


class Decided:
    __slots__ = ('plan', 'new', 'dec', 'result')

    def __init__(self, plan, new, dec, result):
        self.plan, self.new, self.dec, self.result = plan, new, dec, result


class _Capture:
    """Strategy slot around the run's strategy: records the plan it returns."""

    def __init__(self, inner):
        self.inner = inner
        self.got = None

    def plan(self, c, mi, M, P):
        self.got = self.inner.plan(c, mi, M, P)
        return self.got

    def after(self, c, mi, M, P, qty, books):
        if hasattr(self.inner, 'after'):
            return self.inner.after(c, mi, M, P, qty, books)
        return st.decision_state(self.got[0], mi, M, P, qty, books)


class FromCell:
    """Strategy slot replaying a ``Decided`` record (a re-read: nothing solved)."""

    def __init__(self, rec):
        self.rec = rec

    def plan(self, c, mi, M, P):
        return self.rec.plan, self.rec.new

    def after(self, c, mi, M, P, qty, books):
        return self.rec.dec


def _mi(t, mis, path, spec):
    return mis[t - spec.v0] if mis is not None else path.month_inputs(t, spec)


def _done(t, mis, path):
    if mis is None:
        path._ctx.pop(t, None)


def is_decision(t, mis, path, spec):
    return _mi(t, mis, path, spec).is_decision


def decide(c, t, mis, path, spec, P, strat):
    mi = _mi(t, mis, path, spec)
    cap = _Capture(strat)
    out = st.step(c, mi, P, cap)
    _done(t, mis, path)
    pl, new = cap.got
    return Decided(pl, new, out[0].dec, out)


def advance(c, t, rec, mis, path, spec, P, strat):
    """state(t) from state(t - 1)'s carry ``c``; ``rec`` the month's ``Decided`` or None."""
    if rec is not None and rec.result is not None:
        out, rec.result = rec.result, None          # the first pass: hand over, release
        return out
    mi = _mi(t, mis, path, spec)
    out = st.step(c, mi, P, FromCell(rec) if rec is not None else strat)
    _done(t, mis, path)
    return out


DECISION = '''def decision(t):
    return A.decide(state(t - 1)[0], t, MIS, path, spec, P, strat)
'''

STATE = '''def state(t):
    if t < v0:
        return (c0, None)
    c = state(t - 1)[0]
    rec = decision(t) if A.is_decision(t, MIS, path, spec) else None
    return A.advance(c, t, rec, MIS, path, spec, P, strat)
'''

INLINE = '''def state(t):
    if t < v0:
        return (c0, None)
    return A.inline(state(t - 1)[0], t, MIS, path, spec, P, strat)
'''


def inline(c, t, mis, path, spec, P, strat):
    mi = _mi(t, mis, path, spec)
    out = st.step(c, mi, P, strat)
    _done(t, mis, path)
    return out


def build(name, window=1, every=None, inline_=False):
    import modelx as mx
    import a2w as A
    m = mx.new_model(name)
    s = m.new_space('Run')
    s.A = A
    for r in ('c0', 'MIS', 'path', 'spec', 'P', 'strat'):
        setattr(s, r, None)
    s.v0 = 0
    if inline_:
        s.new_cells('state', INLINE)
    else:
        s.new_cells('decision', DECISION)
        s.new_cells('state', STATE)
    if window:
        if every:
            s.state.set_retention(window=window, every=every)
        else:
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
