"""S0a small sample for the DV01 model: one path, the close before year 0 (month -1), the base
curve and every shock of the book's shock_steps.csv; the direct route (an item per policy,
its PV and base cash flows) and then the collect route (Actual.collect, Valuation.collect);
$S0A_ROUTES=collect traces the collect route alone.
Outer is not called, so its Cells stay Python objects."""
import os
import sys

sys.setrecursionlimit(20_000)

from model import mx_model  # noqa: E402

valuation, actual = mx_model.Valuation, mx_model.Actual
ids = valuation.point_indices()
keys = (-1, *range(len(mx_model.Data.shock_key_months())))
MONTHS = (-1,)
ROUTES = (os.environ.get('S0A_ROUTES') or 'direct,collect').split(',')
if 'direct' in ROUTES:
    for month in MONTHS:
        for key in keys:
            for i in ids:
                v = valuation[month, i, 1, key]
                v.liability_pv()
                if key == -1:
                    for k in valuation.projection_months(month):
                        v.cashflow_at_offset(k)
                del v, valuation[month, i, 1, key]
    for i in ids:
        del actual[i, 1]
if 'collect' in ROUTES:
    actual.opening_months = tuple(m + 1 for m in MONTHS)
    valuation.collect_history = True
    actual.collect(1)
    for month in MONTHS:
        for key in keys:
            valuation.collect(month, 1, key)
    valuation.collect_history = False
