"""Block Market: the path's rates; ``path`` is the run Space's parameter.
References: core, npaths, seed."""
import stubcore

REFS = dict(core=stubcore, npaths=1, seed=7)


def rates():
    return core.paths(npaths, seed)[path]
