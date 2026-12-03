"""almopt -- mandates in PuLP's vocabulary on a vectorised engine.

    from almopt import Index
    from almopt.pulp import *                                  # LpProblem, LpVariable, lpSum, ...
    prob = LpProblem('toy', LpMinimize)
    buy = LpVariable.dicts('buy', cand, lowBound=0)             # one block over an Index
    prob += lpDot(cand.inv, buy, by=cand.issuer) <= 0.03 * total, 'issuer cap'
    prob += lpDot(cand.cost, buy), 'cost'
    prob.solve()                                               # rows reported by name[label]
    print(prob.solution.report())

The engine underneath (``Model``, ``A``, ``m.var``, ``m.subject_to``) is X-OPT4's surface, kept
for the engine's own tests.  Update mode for inner loops: ``Session`` (almopt.session).
"""
from .errors import MandateError, LabelError, ShapeError, NonLinearError, StructureChanged
from .index import Index, Column, IndexUnion
from .expr import A, Attr, Expr, Constraint, INF
from .model import Model
from .lp import LP
from .solve import Solution, Check
from .session import Session

__all__ = ['Model', 'Index', 'Column', 'IndexUnion', 'A', 'INF', 'Session', 'Solution', 'Check', 'MandateError',
           'LabelError', 'ShapeError', 'NonLinearError', 'StructureChanged', 'Attr', 'Expr',
           'Constraint', 'LP']
