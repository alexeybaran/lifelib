"""The fifth review's REPORT tables, printed from the result files in results/fifth_review/
(fifth review F7: every number in REPORT comes from a file a script wrote).  Inputs:
fixture_{reinvest,rule,swaps,relaxed}.json (bench/fixture_review5.py), w1_after_r*.jsonl and
w1_before_r*.jsonl (bench/w1_trading.py on the exported W1 at the stated commits),
fixture_rule_before.json / fixture_swaps_before.json (fixture_review5.py at the earlier
commit).  usage: python bench/report_review5.py > results/fifth_review/tables.md"""
import json
from pathlib import Path

import numpy as np

R = Path(__file__).resolve().parent.parent / 'results' / 'fifth_review'


def _j(name):
    f = R / name
    return json.loads(f.read_text()) if f.exists() else None


def _w1(prefix):
    out = {}
    for f in sorted(R.glob(f'{prefix}_r*.jsonl')):
        for line in f.read_text().splitlines():
            if line.startswith('{'):
                d = json.loads(line)
                out[d['run']] = d
    return out


def fixture_rule():
    print('### F1: the rule at month 23 of path 0 / 9003 (fixture)\n')
    after, before = _j('fixture_rule.json'), _j('fixture_rule_before.json')
    key = lambda x: (x['s'], x['run'], x['t'])
    b = {key(x): x for x in before or []}
    print('| path | run | turnover (before) | sales | purchases | margin sales (before) | '
          'swaps struck / unwound | bid-offer (before) | key-rate gap left beyond band |')
    print('|---|---|---|---|---|---|---|---|---|')
    for x in after:
        if x['t'] != 23:
            continue
        y = b.get(key(x), {})
        k, ky = x['kr'], y.get('kr', {})
        gl = k.get('gap_left', {})
        print(f"| {x['s']} | {x['run']} | {100 * x['turnover_share']:.2f}% "
              f"({100 * y.get('turnover_share', float('nan')):.2f}%) | {x['sales']:,.0f} | "
              f"{x['purchases']:,.0f} | {k.get('margin_sales', 0):,.0f} "
              f"({ky.get('margin_sales', float('nan')):,.0f}) | "
              f"{k.get('swap_notional', 0):,.0f} / {k.get('swap_unwound', 0):,.0f} | "
              f"{x['bidoffer']:,.1f} ({y.get('bidoffer', float('nan')):,.1f}) | "
              f"{', '.join(f'{a} {v:,.0f}' for a, v in gl.items()) or '--'} |")
    print()


def swaps_fixture():
    print('### F1b: swap notional held after each decision, gross / net (receivers +), fixture\n')
    after, before = _j('fixture_swaps.json'), _j('fixture_swaps_before.json')
    b = {(x['s'], x['run'], x['t']): x for x in before or []}
    print('| path | run | month | gross (before) | net (before) | net by key (before) |')
    print('|---|---|---|---|---|---|')
    for x in after:
        y = b.get((x['s'], x['run'], x['t']), {})
        print(f"| {x['s']} | {x['run']} | {x['t']} | {x['gross']:,.0f} "
              f"({y.get('gross', float('nan')):,.0f}) | {x['net']:,.0f} "
              f"({y.get('net', float('nan')):,.0f}) | {x['net_by_key']:,.0f} "
              f"({y.get('net_by_key', float('nan')):,.0f}) |")
    print()


def w1_rule():
    a, b = _w1('w1_after'), _w1('w1_before')
    print('### F1 / F1b on W1 (600 months): the rule\n')
    print('| run | | turnover | sales / purchases | margin sales | swaps struck / unwound '
          '| bid-offer at decisions | trading cost, all months |')
    print('|---|---|---|---|---|---|---|---|')
    for r in (0, 9, 10):
        for tag, d in (('before', b.get(r)), ('after', a.get(r))):
            if d is None:
                continue
            k = d['kr_rebalance']
            print(f"| {r} {d['label']} | {tag} | {100 * d['turnover_share']:.2f}% | "
                  f"{100 * d['sales_share']:.2f} / {100 * d['purchases_share']:.2f}% | "
                  f"{k.get('margin_sales', 0):,.0f} | {k.get('swap_notional', 0):,.0f} / "
                  f"{k.get('swap_unwound', 0):,.0f} | "
                  f"{d['bidoffer_bonds'] + d['bidoffer_derivs']:,.0f} | "
                  f"{d['trading_cost_all_months']:,.0f} |")
    print()
    print('Swap notional held after each decision, W1 runs 0 and 9 -- gross / net (receivers '
          '+) / net by key (sum over currency and key of |net|: what netting at a key can '
          'remove is gross - net by key), every 4th decision and the last:\n')
    for r in (0, 9):
        rows = []
        for tag, d in (('before', b.get(r)), ('after', a.get(r))):
            if d is not None:
                rows.append((tag, {x['t']: x for x in d['per_decision']}))
        if not rows:
            continue
        ts = sorted(rows[0][1])
        pick = ts[::4] + ([ts[-1]] if ts[-1] not in ts[::4] else [])
        print(f"| run {r}, month | " + ' | '.join(f'{tag} gross / net / by key'
                                                   for tag, _ in rows) + ' |')
        print('|---|' + '---|' * len(rows))
        for t in pick:
            print(f'| {t} | ' + ' | '.join(
                (f"{pd[t]['swap_gross']:,.0f} / {pd[t]['swap_net']:,.0f} / "
                 f"{pd[t]['swap_net_by_key']:,.0f}"
                 if t in pd and 'swap_gross' in pd[t] else '--') for _, pd in rows) + ' |')
        for tag, pd in rows:
            g = [x.get('swap_gross', 0.0) for x in pd.values()]
            n = [abs(x.get('swap_net', 0.0)) for x in pd.values()]
            k = [x.get('swap_net_by_key', 0.0) for x in pd.values()]
            print(f'\n{tag}: gross mean {np.mean(g):,.0f}, max {np.max(g):,.0f}; '
                  f'|net| mean {np.mean(n):,.0f}; net by key mean {np.mean(k):,.0f}; '
                  f'offsetting at a key (gross - net by key), mean {np.mean(g) - np.mean(k):,.0f}')
        print()


def reinvest_fixture():
    d = _j('fixture_reinvest.json')
    print('### F2 / F5: what the reinvestment target does (fixture)\n')
    print('| run | decisions | target | source | path | reinvested | share of receipts | '
          'months reinvesting | cash, mean share | forced sales at decisions | sold at the '
          'next decision of what was reinvested |')
    print('|---|---|---|---|---|---|---|---|---|---|---|')
    for x in d:
        kind = 'rule' if x['run'] in (29, 46, 47, 41, 43) else 'LP'
        print(f"| {x['run']} {kind} | every {x['decision_every']} | {x['target']} | "
              f"{x['source']} | {x['s']} | {x['reinvested']:,.0f} | "
              f"{x['reinvested_share_of_receipts'] or 0:.2f} | {x['months_reinvesting']} | "
              f"{100 * x['cash_share_mean']:.2f}% | {x['forced_sales_at_decisions']:,.0f} | "
              f"{x['sold_of_reinvested']:,.0f} |")
    print()
    print('Run 62 (the reviewer\'s 6-monthly case), per decision on path 0: '
          'reinvested since the previous decision, forced need, sales, '
          'of which reinvested units:\n')
    print('| run | target / source | month | reinvested since | forced need | sales | purchases '
          '| sold of reinvested |')
    print('|---|---|---|---|---|---|---|---|')
    for x in d:
        if x['s'] != 0 or x['run'] not in (62, 63, 64, 65, 66):
            continue
        for p in x['per_decision']:
            print(f"| {x['run']} | {x['target']} / {x['source']} | {p['t']} | "
                  f"{p['reinvested_since']:,.0f} | {p['forced_need']:,.0f} | {p['sales']:,.0f} | "
                  f"{p['purchases']:,.0f} | {p['sold_of_reinvested']:,.0f} |")
    print()


def w1_reinvest():
    a = _w1('w1_after')
    print('### F2 / F5 on W1 (600 months, LP annually + monthly reinvestment)\n')
    print('| run | target | source | reinvested | unplaced | cash, mean share | forced sales '
          '(share of base) | turnover | switches > 5% | bid-offer at decisions | trading cost, '
          'all months | drift mean |')
    print('|---|---|---|---|---|---|---|---|---|---|---|---|')
    for r in (4, 14, 13, 11, 12, 2):
        d = a.get(r)
        if d is None:
            continue
        print(f"| {r} | {d['reinvest_target']} | {d['reinvest_source']} | "
              f"{d['reinvested']:,.0f} | {d['unplaced']:,.0f} | "
              f"{100 * (d['cash_share_mean'] or 0):.2f}% | {d['forced_sales']:,.0f} "
              f"({100 * d['forced_share']:.2f}%) | {100 * d['turnover_share']:.2f}% | "
              f"{d['decisions_switch_over_5pct']} | "
              f"{d['bidoffer_bonds'] + d['bidoffer_derivs']:,.0f} | "
              f"{d['trading_cost_all_months']:,.0f} | "
              f"{d['saa_drift_mean'] if d['saa_drift_mean'] is None else round(d['saa_drift_mean'], 3)} |")
    print()


def relaxed():
    d = _j('fixture_relaxed.json')
    if d is None:
        return
    print('### F3: relaxed decisions, run 25 month 23 (fixture)\n')
    print('| path | case | setting | multiplier | rows relaxed (sum of violations) | '
          'purchases\' stressed change | bid-offer | derivative notional traded | plan |')
    print('|---|---|---|---|---|---|---|---|---|')
    dig = {}
    for x in d:
        if x['setting'] == 'range':
            continue
        k = (x['s'], x['case'])
        dig.setdefault(k, {})
        lab = dig[k].setdefault(x['plan_digest'], chr(ord('A') + len(dig[k])))
        rows = ', '.join(f'{a} {v:,.0f}' for a, v in sorted(x['relaxed_rows'].items()))
        print(f"| {x['s']} | {x['case']} | {x['setting']} | {x['mult']:g} | {rows} | "
              f"{' / '.join(f'{g:+,.0f}' for g in x['gains'])} | {x['bidoffer']:,.1f} | "
              f"{x['deriv_notional_traded']:,.0f} | {lab} |")
    print()
    print('The bid-offer term over the minimisers of the weighted relaxation '
          '(`solve.relaxed_range`; multiplier 1):\n')
    print('| path | case | post-trade gains capped | min | max | relative width |')
    print('|---|---|---|---|---|---|')
    for x in d:
        if x['setting'] != 'range':
            continue
        lo, hi = x['bidoffer_term_min'], x['bidoffer_term_max']
        print(f"| {x['s']} | {x['case']} | {x['cap_gains']} | {lo:,.4f} | {hi:,.4f} | "
              f"{(hi - lo) / max(abs(hi), 1e-12):.1e} |")
    print()


if __name__ == '__main__':
    for f in (fixture_rule, swaps_fixture, w1_rule, reinvest_fixture, w1_reinvest, relaxed):
        f()
