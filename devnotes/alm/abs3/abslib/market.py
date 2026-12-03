"""The rows an ABS reads, built from the core's market contexts (``Market[s, v, shock]``).

ABS-2's loan and waterfall formulas read two month rows over a deal's months w = 0..360:
``mr[w]`` the mortgage market rate observed at w (the refinancing incentive is the note rate
less ``mr[w - 1]``) and ``idx[w]`` the one-month index observed at w (floating loans reset to
``idx[w - 1] + margin``; floating tranches pay ``idx[w - 1] + margin``).  Here both come from
the core's contexts; ABS-2's own rate model is gone:

* observed at core node m (a deal's month w = m - N0): ``idx`` = the one-month zero rate of
  the index role, continuous, ``-12 ln P(m, m + 1 month)``; ``mr`` = the ``mr_tenor``-month
  zero rate of the mortgage role (continuous) + ``mr_spread``;
* a **view** from node v = N0 + a under a shock: months w < a observed on the path (nodes
  before v, unshocked), months w >= a the forward values of the context at v (the shocked one
  for a risk column): ``idx[w] = 12 (ln P(v, h) - ln P(v, h + 1))``, ``mr[w] = -(ln P(v, h +
  T) - ln P(v, h)) / (T / 12) + spread``, h = w - a months.  At w = a and no shock this is the
  observed value, so the base view continues the path where the market after v is the one
  implied at v.  Nothing after v on the path is read (no look-ahead).
"""
import numpy as np


def roles(info, mk):
    return info.role_index[mk['index_role']], info.role_index[mk['mortgage_role']]


def forward(ctx, ki, km, mk, h):
    """(mr, idx) seen at ``ctx`` for the months starting h months after its node (h: int array)."""
    T = int(mk['mr_tenor'])
    li = np.log(np.asarray(ctx.df_table(ki)))
    lm = li if km == ki else np.log(np.asarray(ctx.df_table(km)))
    h = np.asarray(h, dtype=np.int64)
    if len(h) and h.max() + T >= len(lm):
        raise ValueError(f'the context table has {len(lm)} months; the ABS view needs {h.max() + T + 1}')
    idx = 12.0 * (li[h] - li[h + 1])
    mr = -(lm[h + T] - lm[h]) / (T / 12.0) + mk['mr_spread']
    return mr, idx


def observed(ctx, ki, km, mk):
    """(mr, idx) observed at the context's node."""
    mr, idx = forward(ctx, ki, km, mk, np.zeros(1, np.int64))
    return float(mr[0]), float(idx[0])


def view(obs_mr, obs_idx, a, ctx, ki, km, mk):
    """(mr, idx) [NW] of the view from the deal's month a (the context's node): observed
    before a, the context's forward values from a on."""
    mr = np.array(obs_mr, dtype=float)
    idx = np.array(obs_idx, dtype=float)
    nw = len(mr)
    if a < nw:
        f_mr, f_idx = forward(ctx, ki, km, mk, np.arange(nw - a))
        mr[a:] = f_mr
        idx[a:] = f_idx
    return np.ascontiguousarray(mr), np.ascontiguousarray(idx)
