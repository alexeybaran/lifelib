"""almopt -- the X-OPT2 mandate modelling layer, decision kernels and rules.

    from almopt import Model, Index, A
    m = Model('toy')
    buy = m.var('buy', cand)                                  # a block over an Index
    m.subject_to('issuer cap', (A.inv * buy).sum(by='issuer') <= 0.03 * total)
    m.minimize(cost=(A.cost * buy).sum())
    sol = m.solve()                                           # Solution, rows reported by name
"""
from .expr import Model, Index, A, Attr, Expr, INF
from .lp import LP, Solution, Check
