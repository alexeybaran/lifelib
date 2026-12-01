"""Tables for REPORT.md from results/*.jsonl and results/counts.json.

usage: python summarize.py  -> prints markdown
"""
import json
from collections import defaultdict
from pathlib import Path

RES = Path(__file__).resolve().parent / 'results'
counts = {int(k): v for k, v in json.loads((RES / 'counts.json').read_text()).items() if k.isdigit()}


def load(name):
    p = RES / name
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def fmt(x, nd=3):
    if x is None:
        return '-'
    if x >= 100:
        return f'{x:.0f}'
    if x >= 10:
        return f'{x:.1f}'
    return f'{x:.{nd}f}'


def timing_table(rows, title):
    print(f'\n### {title}\n')
    print('| rep | runtime | N | what | workers | wall min s | wall median s | CPU min s | CPU median s | warm-up s | reps | load (1m) | ns/unit (CPU min) |')
    print('|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for r in sorted(rows, key=lambda r: (r['rep'], r['runtime'], r['n'], r['what'], r['workers'])):
        if 'error' in r:
            print(f"| {r.get('_key')} | ERROR | | | | | | | | | |")
            continue
        c = counts.get(r['n'], {})
        unit = None
        best = r.get('cpu_min_s', r['min_s'])
        if r['workers'] != 1:
            best = r['min_s']
        if r['what'] == 'R' and c:
            unit = best / c['flows_R'] * 1e9
        elif r['what'] in ('V', 'K', 'total', 'collect') and c:
            unit = best / c['flow_date_visits'] * 1e9
        print(f"| {r['rep']} | {r['runtime']} | {r['n']} | {r['what']} | {r['workers']} | "
              f"{fmt(r['min_s'])} | {fmt(r['median_s'])} | {fmt(r.get('cpu_min_s'))} | {fmt(r.get('cpu_median_s'))} | {fmt(r['warmup_s'])} | {len(r['times'])} | "
              f"{r['load_before'][0]:.1f}-{r['load_after'][0]:.1f} | {fmt(unit, 1)} |")


def mem_table(rows):
    print('\n### Memory (fresh process, one total run)\n')
    print('| rep | runtime | N | run s | peak RSS MB | RSS before run MB | retained after run MB | load |')
    print('|---|---|---:|---:|---:|---:|---:|---:|')
    for r in sorted(rows, key=lambda r: (r['rep'], r['runtime'], r['n'])):
        if 'error' in r:
            print(f"| {r.get('_key')} | ERROR | | | | | | |")
            continue
        print(f"| {r['rep']} | {r['runtime']} | {r['n']} | {fmt(r['seconds'])} | {r['peak_rss_mb']:.0f} | "
              f"{r['rss_before_mb']:.0f} | {r['retained_mb']:.0f} | {r['load_before'][0]:.1f} |")


def cohort_tables(recs):
    by = {}
    for r in recs:
        by.setdefault(r['rep'], []).append(r)
    for rep, rs in sorted(by.items()):
        r0 = rs[0]
        print(f"\n### Evolving universe, rep {rep} (N={r0['n_book']}, date {r0['date']}, live rows {r0['live_rows']})\n")
        print('| case | live | dead | total rows | wall min ms | wall median ms | CPU min ms | lock load |')
        print('|---|---:|---:|---:|---:|---:|---:|---:|')
        for r in rs:
            ll = (r.get('lock_load_at_start') or [float('nan')])[0]
            for d in r['dead_rows']:
                print(f"| one valuation, domain {d['domain']} | {d['live']} | {d['dead']} | {d['total']} | "
                      f"{d['min_s']*1e3:.1f} | {d['median_s']*1e3:.1f} | {d['cpu_min_s']*1e3:.1f} | {ll:.1f} |")
            co = r['cohorts']
            for k in ('one_table', 'per_cohort', 'R_one_table', 'R_per_cohort_50'):
                if k in co:
                    print(f"| {k} ({co['rows_created']} rows created by date, {co['blocks']} blocks) | | | | "
                          f"{co[k]['min_s']*1e3:.1f} | {co[k]['median_s']*1e3:.1f} | {co[k]['cpu_min_s']*1e3:.1f} | {ll:.1f} |")


if __name__ == '__main__':
    import sys
    recs = load(sys.argv[1] if len(sys.argv) > 1 else 'locked.jsonl')
    ok = [r for r in recs if 'error' not in r]
    for r in recs:
        if 'error' in r:
            print('ERROR', r['_key'], r['error'][-300:])
    bench = [r for r in ok if r['_script'] == 'bench.py']
    for r in bench:
        r['load_before'] = r.get('lock_load_at_start') or r['load_before']
    timing_table([r for r in bench if 'times' in r and r['python'] == '313'], 'Timings, CPython 3.13 (locked)')
    timing_table([r for r in bench if 'times' in r and r['python'] == '314t'], 'Timings, free-threaded 3.14t (locked)')
    mem_table([r for r in bench if 'seconds' in r])
    cohort_tables([r for r in ok if r['_script'] == 'bench_cohort.py'])
