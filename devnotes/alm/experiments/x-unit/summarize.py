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


if __name__ == '__main__':
    main = [r for r in load('bench_313.jsonl') if not r.get('_key', '').endswith('--mem"]]')]
    timing_table([r for r in main if 'error' not in r and '--mem' not in r['_key']] +
                 [r for r in main if 'error' in r], 'Timings, CPython 3.13, taskset -c 0')
    timing_table(load('bench_ft.jsonl'), 'Timings, free-threaded 3.14t')
    timing_table(load('bench_headline.jsonl'), 'Headline re-runs')
    mem_table(load('mem_313.jsonl'))
    for name in ('cohort_a_313.json', 'cohort_b_313.json', 'cohort_c_313.json'):
        p = RES / name
        if p.exists():
            r = json.loads(p.read_text())
            print(f"\n### Evolving universe, rep {r['rep']} (N={r['n_book']}, date {r['date']}, "
                  f"live rows {r['live_rows']}, load {r['load_before'][0]:.1f})\n")
            print('| case | live | dead | total rows | wall min ms | wall median ms | CPU min ms |')
            print('|---|---:|---:|---:|---:|---:|---:|')
            for d in r['dead_rows']:
                print(f"| dead rows, domain {d['domain']} | {d['live']} | {d['dead']} | {d['total']} | "
                      f"{d['min_s']*1e3:.1f} | {d['median_s']*1e3:.1f} | {d.get('cpu_min_s', float('nan'))*1e3:.1f} |")
            co = r['cohorts']
            for k in ('one_table', 'per_cohort', 'R_one_table', 'R_per_cohort_50'):
                if k in co:
                    print(f"| {k} ({co['rows_created']} rows created, {co['blocks']} blocks) | | | | "
                          f"{co[k]['min_s']*1e3:.1f} | {co[k]['median_s']*1e3:.1f} | {co[k].get('cpu_min_s', float('nan'))*1e3:.1f} |")
