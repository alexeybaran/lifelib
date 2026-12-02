"""almcore.mandate: the mandate layer (X-OPT4's ``almopt``), behind a thin interface so that
another optimisation library can replace it.

The core calls exactly two functions, both ``(mandate, inputs) -> TradePlan`` where ``inputs``
is ``portfoliolib.decision.DecisionInputs`` (framework-neutral arrays) and the result is
``portfoliolib.TradePlan``:

    lp_decide(mandate, inputs, *, pricing=300, method='lp')    # the mandate optimiser
    rule_decide(mandate, inputs, *, sale_mode='priority', rebalance=True)   # the rule that sells

A replacement library implements these two on the same inputs.  Everything else in this
package is the layer's own business: mandates as linear algebra over named blocks of
variables on labelled index sets (``Model``, ``Index``, ``A``), the X-OPT mandate
(``xmandate``: ``Mandate``, ``Params``, ``Limit``), the rule (``rules``), repeated decisions
(``Session``, ``xmandate.Decider``) and the inner-loop policy (``policy``).

    from almcore.mandate import Model, Index, A
    m = Model('toy')
    buy = m.var('buy', cand)                                   # a block over an Index
    m.subject_to('issuer cap', (A.inv * buy).sum(by='issuer') <= 0.03 * total)
    m.minimize(cost=(A.cost * buy).sum())
    sol = m.solve()                                            # rows reported by name[label]
"""
from .errors import MandateError, LabelError, ShapeError, NonLinearError, StructureChanged
from .index import Index
from .expr import A, Attr, Expr, Constraint, INF
from .model import Model
from .lp import LP
from .solve import Solution, Check
from .session import Session
from .xmandate import Mandate, Params, Limit, DEFAULT_LIMITS, default_mandate, decision_data

__all__ = ['lp_decide', 'rule_decide', 'Mandate', 'Params', 'Limit', 'DEFAULT_LIMITS',
           'default_mandate', 'Model', 'Index', 'A', 'INF', 'Session', 'Solution', 'Check',
           'MandateError', 'LabelError', 'ShapeError', 'NonLinearError', 'StructureChanged',
           'Attr', 'Expr', 'Constraint', 'LP']


def _objects(inputs):
    from ..portfoliolib.decision import to_mandate_objects
    state, cands, liab, mkt = to_mandate_objects(inputs)
    liab.policy_buffer = float(inputs.buffer)
    return state, cands, liab, mkt


def lp_decide(mandate, inputs, *, pricing=300, method='lp', options=None, timings=None):
    """The mandate optimiser: LP on units of tradable units (grouped sells by default)."""
    from . import xmandate
    state, cands, liab, mkt = _objects(inputs)
    plan = xmandate.decide(mandate, state, cands, liab, mkt, method=method, pricing=pricing,
                           options=options, timings=timings)
    if plan.status.startswith('failed') and pricing:
        # column pricing can stall on a degenerate restricted problem: solve the full LP
        plan = xmandate.decide(mandate, state, cands, liab, mkt, method=method, pricing=0,
                               options=options, timings=timings)
        plan.diagnostics['retried_without_pricing'] = True
    if plan.status.startswith('failed'):
        raise RuntimeError(f'mandate optimiser failed at month {inputs.as_of}: {plan.status}')
    return plan


def rule_decide(mandate, inputs, *, sale_mode='priority', rebalance=True):
    """The rule that sells: shortfall sales by priority or pro rata, rebalancing sales to the
    mandate's limits and key-rate bands, ladder purchases, FX hedge, swap overlay."""
    from . import rules
    state, cands, liab, mkt = _objects(inputs)
    return rules.decide(mandate, state, cands, liab, mkt, sale_mode=sale_mode,
                        rebalance=rebalance)
