"""almopt -- mandates as linear algebra over named blocks of variables on labelled index sets.

    from almopt import Model, Index, A
    m = Model('toy')
    buy = m.var('buy', cand)                                   # a block over an Index
    m.subject_to('issuer cap', (A.inv * buy).sum(by='issuer') <= 0.03 * total)
    m.minimize(cost=(A.cost * buy).sum())
    sol = m.solve()                                            # rows reported by name[label]
    print(sol.report())

Update mode for inner loops: ``Session`` (almopt.session).
"""
from .errors import MandateError, LabelError, ShapeError, NonLinearError, StructureChanged
from .index import Index
from .expr import A, Attr, Expr, Constraint, INF
from .model import Model
from .lp import LP
from .solve import Solution, Check
from .session import Session

__all__ = ['Model', 'Index', 'A', 'INF', 'Session', 'Solution', 'Check', 'MandateError',
           'LabelError', 'ShapeError', 'NonLinearError', 'StructureChanged', 'Attr', 'Expr',
           'Constraint', 'LP']
