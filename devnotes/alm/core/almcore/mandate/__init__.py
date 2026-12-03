"""almcore.mandate: the mandate layer (X-OPT4's ``almopt``), behind a thin interface so that
another optimisation library can replace it.

The core reads ``portfoliolib.decision.DecisionInputs`` (framework-neutral arrays) and gets a
``portfoliolib.TradePlan`` back, through one of:

    d = Decisions(mandate, use_optimiser='optimiser' | 'rule' | 'first_of_trial' | predicate,
                  reproducibility='fast' | 'exact', pricing=300, sale_mode=..., rebalance=...)
    plan = d.decide(inputs, trial=0, k=0)          # the run's decisions, in order
    plan = lp_decide(mandate, inputs, pricing=300)  # one stateless optimiser decision
    plan = rule_decide(mandate, inputs, sale_mode='priority', rebalance=True)   # the rule

``Decisions`` is X-OPT4's inner loop (``policy.InnerLoop``): the predicate
``use_optimiser(trial, k, as_of) -> bool`` chooses the optimiser (an ``xmandate.Decider`` with
the reproducibility setting) or the rule per decision.  A replacement library implements these
on the same inputs.  Everything else in this package is the layer's own business: mandates as
linear algebra over named blocks of variables on labelled index sets (``Model``, ``Index``,
``A``), the X-OPT mandate (``xmandate``: ``Mandate``, ``Params``, ``Limit``), the rule
(``rules``), repeated decisions (``Session``, ``xmandate.Decider``), the policy (``policy``).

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

__all__ = ['Decisions', 'lp_decide', 'rule_decide', 'Mandate', 'Params', 'Limit',
           'DEFAULT_LIMITS', 'default_mandate', 'Model', 'Index', 'A', 'INF', 'Session',
           'Solution', 'Check', 'MandateError', 'LabelError', 'ShapeError', 'NonLinearError',
           'StructureChanged', 'Attr', 'Expr', 'Constraint', 'LP']


def _objects(inputs):
    from ..portfoliolib.decision import to_mandate_objects
    return to_mandate_objects(inputs)


def _finish(plan, inputs):
    """The floor contract checked on the plan: ``diagnostics['floor_gap']`` > 0 when the plan
    leaves less than floor + buffer (the free units could not raise more), with the liquidity
    and the post-plan buffer."""
    from ..portfoliolib.decision import liquidity_after
    chk = liquidity_after(inputs, plan)
    gap = chk['gap'] if chk['gap'] > 1e-9 * max(1.0, chk['required']) else 0.0
    plan.diagnostics.update(floor=float(inputs.floor), buffer_after=chk['buffer'],
                            liquidity_after=chk['liquidity'], floor_gap=gap)
    return plan


def _checked(plan, mandate, objs, inputs, pricing, options=None, timings=None):
    """An optimiser plan, or the full LP when column pricing failed; raises if that fails."""
    from . import xmandate
    if plan.status.startswith('failed') and pricing:
        # column pricing can stall on a degenerate restricted problem: solve the full LP
        plan = xmandate.decide(mandate, *objs, pricing=0, options=options, timings=timings)
        plan.diagnostics['retried_without_pricing'] = True
    if plan.status.startswith('failed'):
        raise RuntimeError(f'mandate optimiser failed at month {inputs.as_of}: {plan.status}')
    return plan


def lp_decide(mandate, inputs, *, pricing=300, method='lp', options=None, timings=None):
    """The mandate optimiser, one stateless decision: LP on units of tradable units (grouped
    sells by default)."""
    from . import xmandate
    objs = _objects(inputs)
    plan = xmandate.decide(mandate, *objs, method=method, pricing=pricing, options=options,
                           timings=timings)
    return _finish(_checked(plan, mandate, objs, inputs, pricing, options, timings), inputs)


def rule_decide(mandate, inputs, *, sale_mode='priority', rebalance=True):
    """The rule that sells: shortfall sales by priority or pro rata, rebalancing sales to the
    mandate's limits and key-rate bands, ladder purchases, FX hedge, swap overlay."""
    from . import rules
    return _finish(rules.decide(mandate, *_objects(inputs), sale_mode=sale_mode,
                                rebalance=rebalance), inputs)


class Decisions:
    """The decisions of one run (or inner loop) with one mandate: X-OPT4's ``InnerLoop`` on
    ``DecisionInputs``.  ``use_optimiser``: a preset name ('optimiser', 'rule',
    'first_of_trial') or a predicate ``(trial, k, as_of) -> bool``; ``reproducibility``:
    'exact' (every optimiser decision a cold solve, bit-equal on any rerun) or 'fast' (updated
    in place from the previous decision's basis and active columns; equal to ~1e-8, bit-equal
    for the same sequence of decisions).  Decisions must be asked in the order they occur."""

    def __init__(self, mandate, use_optimiser='optimiser', *, reproducibility='fast',
                 pricing=300, sale_mode='priority', rebalance=True):
        from .policy import InnerLoop, PRESETS
        if isinstance(use_optimiser, str) and use_optimiser not in PRESETS:
            raise ValueError(f'use_optimiser must be one of {tuple(PRESETS)} or a predicate '
                             f'(trial, k, as_of) -> bool, not {use_optimiser!r}')
        if not isinstance(use_optimiser, str) and not callable(use_optimiser):
            raise TypeError(f'use_optimiser must be a preset name or a callable, not '
                            f'{use_optimiser!r}')
        self.mandate, self.pricing = mandate, pricing
        self.loop = InnerLoop(mandate, use_optimiser, sale_mode=sale_mode, rebalance=rebalance,
                              reproducibility=reproducibility, pricing=pricing)

    @property
    def counts(self):
        return self.loop.counts

    def decide(self, inputs, *, trial=0, k=0):
        objs = _objects(inputs)
        plan = self.loop.decide(*objs, trial=trial, k=k)
        if plan.method != 'rule':
            plan = _checked(plan, self.mandate, objs, inputs, self.pricing)
        plan.diagnostics.update(trial=trial, k=k)
        return _finish(plan, inputs)
