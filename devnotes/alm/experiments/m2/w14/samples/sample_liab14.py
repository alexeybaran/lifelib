"""W14: N3's sample with the cash flows read under every shock (stress)."""
"""N3: S0a sample_lite.py with the direct route reading cashflow_at_offset over the asset horizon (cf_horizon).
S0a sample for the lite DV01 model without Actual (dv01_sec_lite, keep_actual=False): one path,
the valuation date (valuation_month -1), the base curve and every shock of the book's
shock_steps.csv; the direct route (an item per policy, its PV and base cash flows) and then the
collect route (Valuation.collect). $S0A_ROUTES=collect traces the collect route alone."""
import os
import sys

sys.setrecursionlimit(20_000)

from model import mx_model  # noqa: E402

valuation = mx_model.Valuation
ids = valuation.point_indices()
keys = (-1, *range(len(mx_model.Data.shock_key_months())))
ROUTES = (os.environ.get('S0A_ROUTES') or 'direct,collect').split(',')
if 'direct' in ROUTES:
    for key in keys:
        for i in ids:
            v = valuation[-1, i, 1, key]
            v.liability_pv()
            for k in range(valuation.cf_horizon):     # W14: cash flows under every stress
                v.cashflow_at_offset(k)
            del v, valuation[-1, i, 1, key]
if 'collect' in ROUTES:
    for key in keys:
        valuation.collect(-1, 1, key)
