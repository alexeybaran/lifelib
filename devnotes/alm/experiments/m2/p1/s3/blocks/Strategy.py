"""Block Strategy: fixed proportions, or shares from ``problem`` (PuLP syntax) if given.
References: core, problem, weights."""
import stubcore

REFS = dict(core=stubcore, problem=None, weights=None)


def strategy():
    return core.Optimised(problem) if problem is not None else core.FixedProportions(weights)
