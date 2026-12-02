"""Stress path (scenario 9001: deterministic path, then from node 30 USD -150bp, EUR -100bp,
EUR +8%, spreads +50bp, persistent) under different liquidity-buffer policies, on a fresh
compiled (or exported) instance per policy.  Prints JSON.
usage: python bench/stress.py MODEL_DIR buffer_mult [buffer_mode] [--runtime export]"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import almcore_path  # noqa: E402,F401

from model import export  # noqa: E402


def main():
    folder, bm = sys.argv[1], float(sys.argv[2])
    mode = sys.argv[3] if len(sys.argv) > 3 and not sys.argv[3].startswith('--') else 'net'
    rt = sys.argv[sys.argv.index('--runtime') + 1] if '--runtime' in sys.argv else 'compiled'
    m = export.load(folder, 'xint_model_cy' if rt == 'compiled' else 'xint_model')
    m.Strategy.buffer_mult = bm
    m.Strategy.buffer_mode = mode
    s, R, P = 9001, m.Results[9001], m.Portfolio[9001]
    months = {}
    for t in range(24, 34):
        r = R.month_row(t)
        months[t] = {k: r[k] for k in ('cash_usd', 'call_pre', 'liquidity_pre', 'units_sold',
                                      'liab_payment', 'shortfall', 'cost', 'value')}
        months[t]['sale_liquidity'] = float(P.fund(t, m.Strategy.min_cash)['raised']) if not P.is_decision(t) else None
    d = R.decision_row(23)
    out = dict(buffer_mult=bm, buffer_mode=mode, decision_23={k: d[k] for k in (
        'buffer', 'floor', 'stressed_dmtm_up', 'stressed_dmtm_down', 'budget', 'sold_for_floor')},
        months=months, total_sale_cost=sum(R.month_row(t)['cost'] for t in range(24, 60)
                                           if not P.is_decision(t)))
    print(json.dumps(out, default=float))


if __name__ == '__main__':
    main()
