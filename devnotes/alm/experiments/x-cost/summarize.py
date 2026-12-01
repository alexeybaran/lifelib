"""Print the X-COST headline table from a results directory (default: results/).

    python summarize.py [RESULTS_DIR]
"""
import json, statistics, sys
from pathlib import Path

D = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / 'results'
VM = 13 * (480 + 468 + 456)   # valuation policy-months per policy (39 valuations)


def j(n):
    p = D / n
    return json.loads(p.read_text()) if p.exists() else None


def row(*c):
    print(' | '.join(str(x) for x in c))


def dv01(name, label):
    d = j(name)
    if not d:
        return {}
    g = {}
    for r in d['runs']:
        if 'failed' not in r:
            g.setdefault((r['route'], r['workers']), []).append(r)
    out = {}
    for (route, w), rs in sorted(g.items()):
        s = [r['seconds'] for r in rs]; pol = rs[0]['policies']; med = statistics.median(s)
        out[route, w] = med
        row(f'dv01 {label}', f'{route} w={w}', f'n={len(s)}', f'wall s min {min(s):.2f} med {med:.2f}',
            f'ms/policy {med * 1e3 / pol:.3f}', f'us/policy-val {med * 1e6 / pol / 39:.1f}',
            f'us/policy-month {med * 1e6 / pol / VM:.3f}',
            f'RSS {max(r["peak_rss_mb"] for r in rs):.0f} MB',
            f'load {min(r["load_before"][0] for r in rs):.1f}-{max(r["load_before"][0] for r in rs):.1f}',
            f'DV01 tot {rs[0]["dv01_total"]:.6f}')
    # paired ratios: runs of one locked invocation (same 'round' block), 1 worker vs w workers
    for route in ('collect', 'direct'):
        for w in (2, 4):
            pairs = []
            ones = sorted((r['round'], r) for r in d['runs'] if 'failed' not in r and r['route'] == route and r['workers'] == 1)
            ws = sorted((r['round'], r) for r in d['runs'] if 'failed' not in r and r['route'] == route and r['workers'] == w)
            for (ra, a), (rb, b) in zip(ones, ws):
                pairs.append((a['seconds'] / b['seconds'], b['load_before'][0]))
            if pairs:
                rat = [x for x, _ in pairs]
                row(f'dv01 {label}', f'{route} 1->{w} per-round ratios', ' '.join(f'{x:.2f}@{l:.1f}' for x, l in pairs),
                    f'median {statistics.median(rat):.2f} max {max(rat):.2f}')
    for route in ('collect', 'direct'):
        if (route, 1) in out:
            for w in (2, 4):
                if (route, w) in out:
                    row(f'dv01 {label}', f'{route} speed-up 1->{w}', f'{out[route, 1] / out[route, w]:.2f}x')
    return out


print('# X-COST headline numbers from', D)
dv01('dv01_ft.json', '3.14t'); dv01('dv01_313.json', '3.13')
_runs = [(lab, r) for lab, n in (('3.14t', 'dv01_ft.json'), ('3.13', 'dv01_313.json')) if j(n)
         for r in j(n)['runs'] if 'failed' not in r]
if _runs:
    ref = _runs[0][1]
    def _rel(a, b):
        fa = [x for row_ in a['dv01'] + a['cs01'] for x in row_]; fb = [x for row_ in b['dv01'] + b['cs01'] for x in row_]
        return max(abs(x - y) / max(abs(y), 1e-300) for x, y in zip(fa, fb))
    worst = {}
    for lab, r in _runs:
        k = (lab, r['route'], r['workers'])
        worst[k] = max(worst.get(k, 0.0), _rel(r, ref))
    row('dv01 parity', 'max rel diff of all 72 DV01/CS01 entries vs first run', ' '.join(f'{a}/{b}/w{c}:{v:.1e}' for (a, b, c), v in sorted(worst.items())))
for v in ('ft', '313'):
    b = j(f'boundary_{v}.json')
    if b:
        ns = b['ns_per_call']
        for rt in ('cimport_caller', 'compiled_cell', 'exported_python'):
            row(f'boundary {v}', rt, ' '.join(f'{k}={x["median"]:.1f}/{x["min"]:.1f}' for k, x in ns[rt].items()),
                f'load {b["env"]["loadavg_start"][0]:.1f}')
        c, h = ns['compiled_cell'], ns['cimport_caller']
        row(f'boundary {v}', 'saved by cimport (compiled - cimport, median ns)',
            ' '.join(f'{k}={c[k]["median"] - h[k]["median"]:.1f}' for k in ('dd', 'mv', 'meth', 'attr', 'make')),
            ' '.join(f'{k}_f={c[k + "_f"]["median"] - h[k]["median"]:.1f}' for k in ('dd', 'mv', 'meth', 'attr', 'make')))
    k = j(f'kernel_{v}.json')
    if k:
        for n, d in k['books'].items():
            row(f'kernel {v}', f'N={n} flows={d["flows"]}',
                ' '.join(f'{m}: {d[m]["ms"]["median"]:.3f} ms ({d[m]["ns_per_flow"]["median"]:.2f} ns/flow, err {d[m]["max_rel_err_vs_oracle"]:.1e})'
                         for m in ('values', 'risk', 'values_tab', 'risk_tab')))
            for cl in ('cell_compiled', 'cell_exported'):
                row(f'kernel {v}', f'N={n} {cl}', ' '.join(f'{m}: {x["ms"]["median"]:.3f} ms' for m, x in d[cl].items()))
    c = j(f'collect_{v}.json')
    if c:
        for rt in ('compiled', 'exported'):
            d = c[rt]
            row(f'collect {v}', rt, 'us/item ' + ' '.join(f'{n}:{d[f"Trivial_{n}"]["us_per_item"]["median"]:.3f}' for n in (1, 10, 100, 1000, 10000, 100000)),
                f'fit fixed {d["Trivial_fit"]["fixed_us"]:.2f} us + {d["Trivial_fit"]["per_item_us"]:.3f} us/item',
                f'individual fit {d["TrivialInd_fit"]["fixed_us"]:.2f} + {d["TrivialInd_fit"]["per_item_us"]:.3f}',
                f'trial 1-elem {d["trial_one_element"]["us_per_call"]["median"]:.2f} us/call')
    for n in (1000, 5000):
        i = j(f'inner_{v}_{n}.json')
        if i:
            row(f'inner {v}', f'N={n} months={i["months"]}',
                ' '.join(f'{rt}: {i[rt]["us_per_month"]["median"]:.2f} us/month ({i[rt]["ms_per_trial"]["median"]:.2f} ms/trial)'
                         for rt in ('native', 'native_alloc', 'compiled', 'exported') if rt in i),
                f'value_matrix {i["value_matrix_s"]:.3f} s ({i["value_matrix_ns_per_active_flow"]:.2f} ns/flow)',
                f'parity {i["compiled"]["max_rel_diff_vs_native"]:.1e}', f'load {i["env"]["loadavg_start"][0]:.1f}')
