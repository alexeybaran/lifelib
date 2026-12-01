"""Print the compact table of rerun.sh outputs."""
import json
import os
import statistics as st

O = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results', 'rerun')


def j(name):
    p = os.path.join(O, name)
    return json.load(open(p)) if os.path.exists(p) else None


rows = []
for rt in ('live', 'export', 'compiled'):
    d = j('trial_%s.json' % rt)
    if d:
        r = d['result']
        rows.append(('trial ms (min/median), %s' % rt, '%.1f / %.1f' % (1e3 * r['trial_min_s'], 1e3 * r['trial_median_s'])))
for rt in ('live', 'export', 'compiled'):
    for c in ('cert', 'hom'):
        d = j('solve_%s_%s.json' % (rt, c))
        if d:
            r = d['result']
            rows.append(('9-path solve %s %s: total s, trials, prep share' % (c, rt),
                         '%.2f, %d, %.0f%%' % (r['total_s'], r['trials'], 100 * r['prep_s'] / r['total_s'])))
for mode in ('collect', 'collect+del'):
    d = j('mem_%s.json' % mode)
    if d:
        r = d['result']
        rows.append(('peak RSS MB, 9 paths x 40 trials, %s' % mode, '%.0f' % (r['peak_rss'] / 1e6)))
d = j('oracle_cert_500.json')
if d:
    rows.append(('oracle: feasible at b*, infeasible at b*(1-1e-6), max diff', '%d/9, %d/9, %.1e' % (
        sum(r['feasible_at_b'] for r in d['rows']), sum(r['infeasible_below'] for r in d['rows']),
        max(r['min_liq_diff_rel_to_b'] for r in d['rows']))))
d = j('grid_lots_path6.json')
if d:
    p = d['result']['paths'][0]
    rows.append(('lots path 6: fine-grid switches, feasible above-bisect misses', '%d, %d' % (
        p['fine']['switches'], p['fine']['infeasible_above_bisect'])))
w1, w4 = j('lockstep_w1.json'), j('lockstep_w4.json')
if w1 and w4:
    rows.append(('lockstep 3.14t solve s, 1 / 4 workers (speedup)', '%.2f / %.2f (%.2fx)' % (
        w1['solve_s'], w4['solve_s'], w1['solve_s'] / w4['solve_s'])))
print('| measure | value |\n|---|---|')
for a, b in rows:
    print('| %s | %s |' % (a, b))
