"""almcore.mandate: the optimisation layer (X-OPT2's mandate algebra, LP and rule), behind a
thin interface so that another optimisation library can replace it.

The core calls exactly two functions, both ``(mandate, inputs) -> TradePlan`` where
``inputs`` is ``portfoliolib.decision.DecisionInputs`` (framework-neutral arrays) and the
result is ``portfoliolib.TradePlan``:

    lp_decide(mandate, inputs, *, pricing=300, method='lp')    # the mandate optimiser
    rule_decide(mandate, inputs, *, sale_mode='priority', rebalance=True)   # the rule that sells

A replacement library implements these two (or only ``lp_decide``) on the same inputs.
Everything else in this package (``expr``, ``lp``, ``repair``, ``xmandate``, ``rules``) is
the layer's own business.  The mandate is data plus small functions (``Mandate``, ``Params``,
``Limit``); constraints are written as algebra over named blocks (``Model``, ``Index``, ``A``).
"""
from .expr import Model, Index, A, Attr, Expr, INF
from .lp import LP, Solution, Check
from .xmandate import Mandate, Params, Limit, DEFAULT_LIMITS, default_mandate, decision_data

__all__ = ['lp_decide', 'rule_decide', 'Mandate', 'Params', 'Limit', 'DEFAULT_LIMITS',
           'default_mandate', 'Model', 'Index', 'A', 'INF']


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
