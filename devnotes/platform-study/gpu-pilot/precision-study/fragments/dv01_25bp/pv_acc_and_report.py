"""DV01: the three changes that are not single-formula rewrites (reference code; measured in experiments.py).

1. pv_acc with a compensated (Kahan) add. Model formula unchanged:
       pv_acc(t) = prev + net_cf(t) * mkt_price(vm + 1, shock, t + 1)
   Schedule: the return's `add` becomes {"op": "add_comp", "a": prev, "b": term, "acc": "pv_acc", "kind": "kahan"},
   one float32 compensation value `c` carried per item (reset when the item starts). Per month, 3 extra float32 ops:
"""


def kahan_add(s, x, c):
    y = x - c
    t = s + y
    c = (t - s) - y
    return t, c


"""
2. CS01 in the report from one route only. Original (BACKEND-SPEC section 10):
       cs01[m][k] = base[m] + sum_j cf[m][j] * mkt_price(m + 1, k, m + j + 2)
   where base[m] = -(sum over policies of the in-loop pv_acc): two routes (in-loop float32 accumulator, and the report's
   float64 sum), whose difference enters the total 12 times. Consistent form (identical in exact arithmetic):
       cs01[m][k] = sum_j cf[m][j] * (mkt_price(m + 1, k, m + j + 2) - mkt_price(m + 1, -1, m + j + 2))
   and with the price difference itself computed without cancellation (method 1):
       P_k - P_base = P_base * expm1(-(n/12) * log1p(bump * P_base ** (12/n)))       n = maturity - as_of
"""
import math


def price_delta(p_base, bump, n):
    if n == 0 or bump == 0.0:
        return 0.0
    return p_base * math.expm1(-(n / 12.0) * math.log1p(bump * p_base ** (12.0 / n)))


def cs01_consistent(cf, p_base, bumps, as_of):
    """cf[j], p_base[j] for maturities as_of + 1 + j; bumps[k][j] = shock_bp * weight_k(tenor)."""
    return [sum(cf[j] * price_delta(p_base[j], bumps[k][j], j + 1) for j in range(len(cf))) for k in range(len(bumps))]


"""
3. Tangent (forward-mode) valuation: one item per close instead of 13. Every floating value carries a vector of 12
   tangents d/ds_k (key-rate shock s_k at 0). Seed (the only model-specific line): in mkt_price,
       dP/ds_k = -(n/12) * P ** (1 + 12/n) * weight_k(n)
   Rules: (u + v)' = u' + v'; (u v)' = u' v + u v'; (u / v)' = (u' - (u/v) v') / v; (u ** c)' = c u ** (c-1) u';
   max/min/select/if take the tangent of the branch taken; comparisons use values only.
   Outputs: dv01_k(h) = h * sum_i d pv_acc_i / ds_k ;  cs01_k(h) = h * sum_j cf_j * dP_k(j)/ds_k  (h = 1 bp).
   Implemented in xinterp.py (class Dual, tangent_market); measured in experiments.py groups dv01, dv01_25bp,
   shock_sweep.
"""
