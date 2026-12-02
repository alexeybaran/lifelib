"""Tables from results/raw/*.jsonl (min and median over fresh processes).

    summarize.py RAW_DIR
"""
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

raw = Path(sys.argv[1])


def load(name):
    p = raw / name
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def mm(xs, scale=1.0, fmt='{:.3g}'):
    xs = [x * scale for x in xs if x is not None]
    if not xs:
        return '-'
    return f"{fmt.format(min(xs))} / {fmt.format(st.median(xs))}"


m = load('market.jsonl')
groups = defaultdict(list)
for r in m:
    groups[(r['runtime'], r['variant'])].append(r)
print('## Market: 480 items (as_of 0..238 step 2 x shock -1/0/5/11), path 1, 361-month curves\n')
print('min / median over fresh processes; times per item unless stated\n')
print('| runtime | variant | n | load s | setup s | curve via 361 price() ms | curve via table ms | '
      'context alone µs | MB per item (curves) | KB per context alone + its 1,801-month table | liab s | peak RSS MB |')
print('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
order = {'compiled': 0, 'export': 1, 'live': 2}
for (rt, v), rs in sorted(groups.items(), key=lambda x: (order[x[0][0]], x[0][1])):
    n = rs[0]['n_items']
    print(f"| {rt} | {v} | {len(rs)} | {mm([r['load'] for r in rs])} | {mm([r['setup'] for r in rs])} | "
          f"{mm([r['curves'] / n for r in rs], 1e3)} | "
          f"{mm([r.get('table') and r['table'] / n for r in rs], 1e3)} | "
          f"{mm([r.get('context_direct') and r['context_direct'] / n for r in rs], 1e6)} | "
          f"{mm([r['curve_bytes_per_item'] for r in rs], 1e-6)} | "
          f"{mm([r.get('context_bytes_per_item_no_table') for r in rs], 1e-3)} + {mm([r.get('table_bytes_per_item') for r in rs], 1e-3)} | "
          f"{mm([r.get('liab') for r in rs])} | {mm([r['peak_rss'] for r in rs], 1e-6, '{:.0f}')} |")
print('\n### Liability values (Outer.base_liability_pv(11, 1), dv01(11, 1, k) k = 0, 5, 11)\n')
ref = None
for (rt, v), rs in sorted(groups.items(), key=lambda x: (order[x[0][0]], x[0][1])):
    vals = rs[0].get('liab_values')
    if not vals:
        continue
    if ref is None and v == 'scalarB' and rt == 'compiled':
        ref = vals
    same = all(r.get('liab_values') == vals for r in rs)
    print(f'* {rt} {v}: {vals} (repeats identical: {same})')
if ref:
    print('\nRelative difference to compiled scalarB (PV; DV01 entries relative to PV):\n')
    for (rt, v), rs in sorted(groups.items(), key=lambda x: (order[x[0][0]], x[0][1])):
        vals = rs[0].get('liab_values')
        if vals:
            d = [abs(a - b) / abs(ref[0]) for a, b in zip(vals, ref)]
            print(f'* {rt} {v}: ' + ', '.join(f'{x:.2e}' for x in d))

k = load('kernel.jsonl')
ku = load('kernel_uncompiled.jsonl')
if k:
    r0 = k[0]
    print(f"\n## Asset kernel on MarketContext (compiled): {r0['n_bonds']} bonds, {r0['n_flows']} flows, "
          f"{r0['n_shocks']} contexts in the risk set\n")
    print('min / median of the in-process minimum over fresh processes\n')
    print('| measure | ms | ns per flow |')
    print('|---|---:|---:|')
    for key in ('ctx_build', 'npv_table', 'ctx_plus_table_valuation', 'npv_interp',
                'npv_table_disc_only', 'npv_interp_disc_only', 'npv_dates_spread',
                'risk_11_contexts'):
        xs = [r[key][0] for r in k if key in r]
        if not xs:
            continue
        per = f"{mm([x / r0['n_flows'] for x in xs], 1e9)}" if key.startswith('npv') else ''
        print(f'| {key} | {mm(xs, 1e3)} | {per} |')
    print(f"\ntable vs per-flow interpolation, max relative difference: {r0['table_vs_interp_max_rel']:.1e}; "
          f"sum of five key-rate DV01s / parallel DV01 - 1: {r0['dv01_sum_keyrates'] / r0['dv01_sum_parallel'] - 1:.1e}")
if ku:
    r0 = ku[0]
    print(f"\nUncompiled (plain Python), {r0['n_bonds']} bonds, {r0['n_flows']} flows: npv_table "
          f"{mm([r['npv_table'][0] for r in ku], 1e3)} ms, ctx_build {mm([r['ctx_build'][0] for r in ku], 1e3)} ms, "
          f"risk set {mm([r['risk_11_contexts'][0] for r in ku], 1e3)} ms")
sc = load('scenarios.jsonl')
if sc:
    r = sc[-1]
    print('\n## Scenario sets\n')
    for key, v in r.items():
        if isinstance(v, list):
            v = f'{v[0] * 1e3:.3g} ms (min) / {v[1] * 1e3:.3g} ms (median)'
        print(f'* {key}: {v}')
