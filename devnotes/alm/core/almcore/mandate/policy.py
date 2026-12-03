"""almopt.policy -- which decisions of an inner loop use the optimiser.

    loop = InnerLoop(mandate, use_optimiser=FIRST_OF_TRIAL, reproducibility='fast')
    for trial, b in enumerate(funding_amounts):
        for k, (state, cands, liab, mkt) in enumerate(projection(b)):
            plan = loop.decide(state, cands, liab, mkt, trial=trial, k=k)   # a TradePlan

``use_optimiser(trial, k, as_of) -> bool`` is the policy: ``trial`` the funding trial (or
scenario) number, ``k`` the decision's index within it, ``as_of`` the decision month.  Three
ready-made settings:

* ``OPTIMISER`` -- the LP mandate at every decision;
* ``RULE`` -- the predetermined selling rule (``almopt.rules``) at every decision;
* ``FIRST_OF_TRIAL`` -- the LP at the first decision of each trial, the rule after it.

Any other predicate works, e.g. ``lambda trial, k, as_of: as_of % 60 == 0`` (the LP every five
years).  Every decision returns the same ``TradePlan`` through the same boundary; the plan's
``method`` says which made it.  ``loop.counts`` counts decisions by method.
"""
from . import rules, xmandate


def OPTIMISER(trial, k, as_of):
    return True


def RULE(trial, k, as_of):
    return False


def FIRST_OF_TRIAL(trial, k, as_of):
    return k == 0


PRESETS = {'optimiser': OPTIMISER, 'rule': RULE, 'first_of_trial': FIRST_OF_TRIAL}


class InnerLoop:
    """Decisions of an inner loop, each by the optimiser or the rule as the policy says.
    The optimiser side is a ``xmandate.Decider`` (``reproducibility``, ``mode``, ``pricing``
    passed through); the rule side is ``rules.decide`` with ``sale_mode``."""

    def __init__(self, mandate, use_optimiser=OPTIMISER, *, sale_mode='priority', rebalance=True,
                 **decider):
        if isinstance(use_optimiser, str):
            use_optimiser = PRESETS[use_optimiser]
        self.mandate, self.use_optimiser, self.sale_mode = mandate, use_optimiser, sale_mode
        self.rebalance = rebalance                 # CORE-1: the rule's rebalancing switch
        self.decider = xmandate.Decider(mandate, **decider)
        self.counts = dict(lp=0, rule=0)
        self._trial, self._k = None, 0

    def decide(self, state, cands, liab, mkt, *, trial=0, k=None, timings=None):
        if k is None:                              # count decisions within the trial
            self._k = 0 if trial != self._trial else self._k + 1
            k = self._k
        self._trial = trial
        if self.use_optimiser(trial, k, int(mkt.as_of)):
            self.counts['lp'] += 1
            return self.decider.decide(state, cands, liab, mkt, timings=timings)
        self.counts['rule'] += 1
        return rules.decide(self.mandate, state, cands, liab, mkt, sale_mode=self.sale_mode,
                            rebalance=self.rebalance)
