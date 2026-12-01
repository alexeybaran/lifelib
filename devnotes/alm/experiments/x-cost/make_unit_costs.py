"""Derive results/unit_costs.json (the cost model's input) from the raw results/*.json.

best = the lowest measured cost that a design could reach on this machine; worst = the slowest
measured route that the baseline gives.  Every value names the file and field it comes from.
"""
import json, statistics
from pathlib import Path

R = Path(__file__).resolve().parent / 'results'
VAL_MONTHS_PER_POLICY = 13 * (480 + 468 + 456)     # 39 valuations: closes -1, 11, 23 x (base + 12 keys)
VALUATIONS_PER_POLICY = 39


def jl(name):
    p = R / name
    return json.loads(p.read_text()) if p.exists() else None


def dv01_table(d):
    rows = {}
    for r in d['runs']:
        if 'failed' in r:
            continue
        rows.setdefault((r['route'], r['workers']), []).append(r)
    out = {}
    for (route, w), rs in sorted(rows.items()):
        s = [r['seconds'] for r in rs]
        pol = rs[0]['policies']
        out[f'{route}:{w}'] = {
            'runs': len(s), 'policies': pol, 'min_s': min(s), 'median_s': statistics.median(s),
            'max_s': max(s), 'ms_per_policy_median': statistics.median(s) * 1e3 / pol,
            'ms_per_policy_min': min(s) * 1e3 / pol,
            'us_per_policy_valuation_median': statistics.median(s) * 1e6 / pol / VALUATIONS_PER_POLICY,
            'us_per_policy_month_median': statistics.median(s) * 1e6 / pol / VAL_MONTHS_PER_POLICY,
            'us_per_policy_month_min': min(s) * 1e6 / pol / VAL_MONTHS_PER_POLICY,
            'peak_rss_mb_max': max(r['peak_rss_mb'] for r in rs),
            'load1_range': [min(r['load_before'][0] for r in rs), max(r['load_before'][0] for r in rs)],
            'dv01_total_range': [min(r['dv01_total'] for r in rs), max(r['dv01_total'] for r in rs)],
            'cs01_total_range': [min(r['cs01_total'] for r in rs), max(r['cs01_total'] for r in rs)]}
    return out


def main():
    units, src = {}, {}
    ft, g = jl('dv01_ft.json'), jl('dv01_313.json')
    tabs = {}
    if ft:
        tabs['3.14t'] = dv01_table(ft)
    if g:
        tabs['3.13'] = dv01_table(g)
    (R / 'dv01_summary.json').write_text(json.dumps(tabs, indent=1))
    single = [(k, t[f'{route}:1']) for k, t in tabs.items() for route in ('direct', 'collect')
              if f'{route}:1' in t]
    units['us_per_policy_month'] = {'best': min(v['us_per_policy_month_min'] for _, v in single),
                                    'worst': max(v['us_per_policy_month_median'] for _, v in single)}
    src['us_per_policy_month'] = 'dv01 single-worker runs, best=min over routes/runtimes, worst=max median'
    c = tabs.get('3.14t', {})
    base = c.get('collect:1', {}).get('median_s')
    units['scaling_collect_by_workers'] = {str(w): base / c[f'collect:{w}']['median_s']
                                           for w in (1, 2, 4) if f'collect:{w}' in c} if base else {'1': 1.0}
    units['scaling_direct_by_workers'] = {str(w): c['direct:1']['median_s'] / c[f'direct:{w}']['median_s']
                                          for w in (1, 2, 4) if f'direct:{w}' in c} if 'direct:1' in c else {}
    units['dv01_peak_rss_mb'] = max(v['peak_rss_mb_max'] for t in tabs.values() for v in t.values())
    k = jl('kernel_ft.json') or jl('kernel_313.json')
    b10 = k['books']['10000']
    med = lambda name: b10[name]['ns_per_flow']['median']
    units['ns_per_flow_value'] = {'best': med('values_tab'), 'worst': med('values')}
    units['ns_per_flow_risk14'] = {'best': med('risk_tab'), 'worst': med('risk')}
    src['ns_per_flow'] = 'kernel_ft.json books[10000]: best=month-table kernel, worst=per-flow interpolation'
    inn = jl('inner_ft_5000.json'); inn1 = jl('inner_ft_1000.json')
    units['ns_per_flow_value_matrix'] = {'best': inn['value_matrix_ns_per_active_flow'], 'worst': med('values')}
    # trial month = fixed + per-1000-instrument slope from N=1000 and N=5000
    def line(key):
        y1 = inn1[key]['us_per_month']['median']; y5 = inn[key]['us_per_month']['median']
        slope = (y5 - y1) / 4.0
        return max(0.0, y1 - slope), slope
    nf, ns = line('native'); cf, cs = line('compiled')
    units['trial_month_us_fixed'] = {'best': nf, 'worst': cf}
    units['trial_month_us_per_1000'] = {'best': ns, 'worst': cs}
    src['trial_month'] = 'inner_ft_{1000,5000}.json: best=native C loop, worst=compiled Cells via Python calls'
    col = jl('collect_ft.json')
    units['collect_us_per_item'] = col['compiled']['Trivial_fit']['per_item_us']
    units['collect_us_fixed_per_call'] = col['compiled']['Trivial_fit']['fixed_us']
    units['_sources'] = src
    (R / 'unit_costs.json').write_text(json.dumps(units, indent=1))
    print(json.dumps(units, indent=1))
    print(json.dumps(tabs, indent=1))


if __name__ == '__main__':
    main()
