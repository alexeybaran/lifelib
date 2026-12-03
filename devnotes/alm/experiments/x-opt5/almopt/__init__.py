"""almopt -- mandates in PuLP's vocabulary (PuLP 4's spelling) on a vectorised engine.

    from almopt import Table
    from almopt.pulp import *                                  # LpProblem, lpSum, lpDot, ...
    prob = LpProblem('toy', LpMinimize)
    buy = prob.add_variable_dicts('buy', cand, lowBound=0)      # one block over a Table
    prob += lpDot(cand.inv, buy, by=cand.issuer) <= 0.03 * total, 'issuer cap'
    prob += lpDot(cand.cost, buy), 'cost'
    stats = prob.solve()                                       # stats.status, stats.objective
    print(prob.solution.report())                              # rows reported by name[label]

The engine underneath (``almopt.model.Model``, the ``almopt.expr.A`` placeholder) is internal:
not exported here and not part of the documented surface.  Update mode for inner loops:
``Session`` (almopt.session).
"""
from .errors import MandateError, LabelError, ShapeError, NonLinearError, StructureChanged
from .index import Table, Column, TableUnion
from .expr import Expr, Constraint, INF
from .solve import Solution, Check
from .session import Session

__all__ = ['Table', 'Column', 'TableUnion', 'INF', 'Session', 'Solution', 'Check',
           'MandateError', 'LabelError', 'ShapeError', 'NonLinearError', 'StructureChanged',
           'Expr', 'Constraint']
