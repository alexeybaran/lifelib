"""Diagnostic trial configurations (not offered modes; orchestrator, 2026-12-03: "keep 'none'
(no decisions) only as a diagnostic").  Nothing here is in ``assumptions.INNER``,
``default_configs`` or a compiled package: build a model with the configuration to use it.

``no_decisions``: the trial with no decision at all -- the book held, cash accumulating, the
funding rule selling for shortfalls (core strategy kind 'none').  Its requirement isolates what
the reinvestment strategy adds to (or saves on) a path's requirement; its trial is cheaper
(no candidate pool, no unit tables), which bounds what any decision-side speed-up can give."""
from __future__ import annotations

from almcore.portfoliolib import StrategySpec

from .assumptions import SBA_PARAMS, TrialConfig, dd_haircuts


def no_decisions(base=(), haircuts=True):
    """A TrialConfig with no decisions (kind 'none'), the SBA overrides and the D&D."""
    p = dict(base)
    p.update(dict(SBA_PARAMS))
    for k in ('llsba_code', 'reproducibility'):
        p.pop(k, None)
    return TrialConfig(name='diag/no-decisions', strategy=StrategySpec('none', tuple(p.items())),
                       haircuts=dd_haircuts() if haircuts else None)
