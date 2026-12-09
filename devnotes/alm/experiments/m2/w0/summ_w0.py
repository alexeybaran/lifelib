"""Median and range of the W0 campaign's processes per configuration (results/time.jsonl and
results/solve.jsonl).

usage: python summ_w0.py PREFIX  -> results/summary_PREFIX.json and tables on stdout
"""
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
pre = sys.argv[1]


def rows(name):
    p = HERE / 'results' / name
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


def mr(v):
    return [round(st.median(v), 4), round(min(v), 4), round(max(v), 4)]


def med_parts(rs, key):
    parts = defaultdict(list)
    for r in rs:
        for k, v in (r.get(key) or {}).items():
            parts[k].append(v)
    return {k: round(st.median(v), 4) for k, v in parts.items()}


out = {'runs': [], 'solve': []}
by = defaultdict(list)
for r in rows('time.jsonl'):
    if r['tag'].startswith(pre + '_'):
        by[(r['tag'], r['n'], r['feed'])].append(r)
print('runs (seconds; median [min, max] of the processes)')
print(f"{'tag':<16} {'N':>5} {'feed':<6} {'n':>2} {'first':<26} {'repeat':<26} {'setup':>7} "
      f"{'fill':>6} {'liab':>6} load")
for (tag, n, feed), rs in sorted(by.items(), key=lambda k: (k[0][2], k[0][1], k[0][0])):
    first = [r['runs'][0]['wall_s'] for r in rs]
    rep = [r['runs'][1]['wall_s'] for r in rs]
    d = dict(tag=tag, n=n, feed=feed, procs=len(rs), first=mr(first), repeat=mr(rep),
             first_item=mr([r['runs'][0]['item_s'] for r in rs]),
             repeat_item=mr([r['runs'][1]['item_s'] for r in rs]),
             setup=mr([r['setup_s'] for r in rs]), fill=mr([r['fill_s'] for r in rs]),
             liability=mr([r['liability_s'] for r in rs]),
             link_path=mr([r['link_path_s'] for r in rs]),
             first_t_val=mr([r['runs'][0]['t_val'] for r in rs]),
             first_parts=med_parts([r['runs'][0] for r in rs], 'parts'),
             repeat_parts=med_parts([r['runs'][1] for r in rs], 'parts'),
             setup_parts=med_parts(rs, 'setup_parts'),
             end_values=sorted({repr(r['runs'][0]['end_value']) for r in rs}),
             first_equals_repeat=all(r['runs'][0]['end_value'] == r['runs'][1]['end_value']
                                     for r in rs),
             loadavg_start=[r['loadavg_start'][0] for r in rs],
             maxrss_mb=mr([r['maxrss_mb'] for r in rs]))
    out['runs'].append(d)
    print(f"{tag:<16} {n:>5} {feed:<6} {len(rs):>2} {str(d['first']):<26} {str(d['repeat']):<26} "
          f"{d['setup'][0]:>7} {d['fill'][0]:>6} {d['liability'][0]:>6} "
          f"{min(d['loadavg_start'])}-{max(d['loadavg_start'])}")

by = defaultdict(list)
for r in rows('solve.jsonl'):
    if r['tag'].startswith(pre + '_'):
        by[(r['tag'], r['n'])].append(r)
print('\nBermuda solve (seconds; median [min, max])')
print(f"{'tag':<22} {'N':>5} {'n':>2} {'total':<26} {'process':<26} {'setup':>7} {'fill':>6} "
      f"{'solve':>6} trials load")
for (tag, n), rs in sorted(by.items(), key=lambda k: (k[0][1], k[0][0])):
    walls = [t['wall_s'] for r in rs for t in r['trials']]
    d = dict(tag=tag, n=n, procs=len(rs), total=mr([r['total_s'] for r in rs]),
             setup=mr([r['setup_s'] for r in rs]), fill=mr([r['fill_s'] for r in rs]),
             solve=mr([r['solve_s'] for r in rs]),
             trial_walls=[round(min(walls), 4), round(max(walls), 4)],
             trial_walls_median_by_index=[round(st.median([r['trials'][i]['wall_s'] for r in rs]), 4)
                                          for i in range(min(len(r['trials']) for r in rs))],
             trials=sorted({r['n_trials'] for r in rs}), x=sorted({repr(r['x']) for r in rs}),
             x_minus_f10=sorted({r['x_minus_f10'] for r in rs}),
             digests_equal_f10=sorted({str(r.get('digests_equal_f10')) for r in rs}),
             histories_identical=len({json.dumps(r['history']) for r in rs}) == 1,
             setup_parts=med_parts(rs, 'setup_parts'),
             loadavg_start=[r['loadavg_start'][0] for r in rs],
             maxrss_mb=mr([r['maxrss_mb'] for r in rs]))
    if rs[0].get('process_parts'):
        d['process_total'] = mr([r['process_total_s'] for r in rs])
        d['before_setup'] = mr([r['before_setup_s'] for r in rs])
        d['process_parts'] = med_parts(rs, 'process_parts')
    else:
        d['given_parts'] = med_parts(rs, 'given')
    out['solve'].append(d)
    print(f"{tag:<22} {n:>5} {len(rs):>2} {str(d['total']):<26} {str(d.get('process_total', '')):<26} "
          f"{d['setup'][0]:>7} {d['fill'][0]:>6} {d['solve'][0]:>6} {d['trials']} "
          f"{min(d['loadavg_start'])}-{max(d['loadavg_start'])}")

# ------------------------------------------------------------------ the batch
by = defaultdict(list)
for r in rows('batch.jsonl'):
    if r['tag'].startswith(pre + '_'):
        by[(r['tag'], r['n'])].append(r)
out['batch'] = []
MB = 2 ** 20
print('\nbatch: N paths in one process (seconds, MB; median [min, max])')
print(f"{'tag':<20} {'N':>3} {'n':>2} {'paths total':<24} {'books':>6} {'per path':>8} "
      f"{'rss end MB':>10} load")
for (tag, n), rs in sorted(by.items(), key=lambda k: (k[0][0], k[0][1])):
    paths = defaultdict(lambda: defaultdict(list))
    for r in rs:
        for q in r['paths']:
            c = 'book_first' if r['books'].get(str(q['book']), {}).get('first_path') == q['p'] \
                else 'stand_in'
            for k in ('path_item_s', 'fill_s', 'liab_s', 'simple_s', 'solve_s', 'wall_s',
                      'path_rss', 'fill_rss', 'simple_rss', 'solve_rss'):
                paths[c][k].append(q[k])
            for k in ('fill_kernel_s', 'fill_wait_s'):
                if k in q:
                    paths[c][k].append(q[k])
            paths[c]['trial_wall_s'] += [t['wall_s'] for t in q['trials']]
            paths[c]['trial_book_bytes'] += [t['book_bytes'] for t in q['trials']]
            paths[c]['n_trials'].append(q['n_trials'])
            for k, v in q['path_parts'].items():
                paths[c]['part_' + k].append(v)
            for k, v in q.get('path_mem', {}).items():
                paths[c]['mem_' + k].append(v)
            paths[c]['table_bytes'].append(q['table_bytes'])
    bk = defaultdict(list)
    for r in rs:
        for v in r['books'].values():
            bk['seconds'].append(v['seconds'])
            bk['rss_delta'].append(v['rss_delta'])
            for k, x in v['parts'].items():
                bk['part_' + k].append(x)
            if v.get('open_path') is not None:
                bk['part_open_path'].append(v['open_path'])
            for k, x in v['bytes'].items():
                bk['bytes_' + k].append(x)
    res = {}
    for r in rs:
        for q in r['paths']:
            res.setdefault(q['p'], set()).add(json.dumps([q['x'], q['status'], q['simple_end_value'],
                                                          [t['digest'] for t in q['trials']]]))
    d = dict(tag=tag, n=n, procs=len(rs), mode=rs[0].get('mode'), nthreads=rs[0]['nthreads'],
             total_paths=mr([r['total_paths_s'] for r in rs]),
             books_s=mr([sum(v['seconds'] for v in r['books'].values()) for r in rs]),
             before_paths=mr([r['before_paths_s'] for r in rs]),
             process_parts=med_parts(rs, 'process_parts'),
             rss_before_paths_mb=mr([r['rss_before_paths'] / MB for r in rs]),
             rss_end_mb=mr([r['rss_end'] / MB for r in rs]),
             maxrss_mb=mr([r['maxrss_mb'] for r in rs]),
             book=({k: round(st.median(v) / (MB if k.startswith('bytes') or k == 'rss_delta' else 1), 4)
                    for k, v in bk.items()}),
             per_path={c: {k: (round(st.median(v) / MB, 2) if ('rss' in k or 'bytes' in k or
                                                              k.startswith('mem_')) else
                               round(st.median(v), 4)) for k, v in kv.items()}
                       for c, kv in paths.items()},
             per_path_count={c: len(kv['wall_s']) // len(rs) for c, kv in paths.items()},
             results_identical_across_procs=all(len(v) == 1 for v in res.values()),
             x_path0=sorted({repr(r['paths'][0]['x']) for r in rs}),
             digests_equal_f10_path0=sorted({str(r['paths'][0].get('digests_equal_f10'))
                                              for r in rs}),
             statuses={str(p): sorted({json.loads(x)[1] for x in v}) for p, v in res.items()},
             loadavg_start=[r['loadavg_start'][0] for r in rs])
    d['_results'] = {str(p): sorted(v) for p, v in res.items()}
    out['batch'].append(d)
    print(f"{tag:<20} {n:>3} {len(rs):>2} {str(d['total_paths']):<24} {d['books_s'][0]:>6} "
          f"{round(d['total_paths'][0] / n, 3):>8} {d['rss_end_mb'][0]:>10.0f} "
          f"{min(d['loadavg_start'])}-{max(d['loadavg_start'])}")
# results of the same path identical across every batch configuration and N
allres = defaultdict(set)
for d in out['batch']:
    for p, v in d.pop('_results').items():
        allres[p].update(v)
out['batch_results_identical_across_configs'] = {p: len(v) == 1 for p, v in allres.items()}
print('batch results identical across configurations:', out['batch_results_identical_across_configs'])
(HERE / 'results' / f'summary_{pre}.json').write_text(json.dumps(out, indent=1))
