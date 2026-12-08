"""Adapters; importing this module registers them in ``m2opt.protocol.BACKENDS``."""
from . import highs, conic, scip, routes  # noqa: F401
