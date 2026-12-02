"""Mkt: the scenario set (market paths), read by Path[s] and its dates.

lnp(s) = ln P(t, t + tau) on path s (one-factor Hull-White, market.py); a path given in
``override`` (a dict {s: array}) replaces the generated one (used by the no-look-ahead test).
"""


def lnp(s):
    if s in override:
        return override[s]
    return market.curves(s)
