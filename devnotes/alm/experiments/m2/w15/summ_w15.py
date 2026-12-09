"""Summarise W15 timing records (W14's summ_w14.py): median and range over the processes of one
tag, keyed ``<which>:<tag>`` (``which`` from the file name time_<which>_<WL>.jsonl: w14 before, w15
after).

usage: python summ_w15.py [FILE ...]   (default results/time_w1*_*.jsonl) -> results/summary.json
Levels: process (imports, liability package), book, outer scenario, valuation (path item:
contexts, fixings, receipts, value table, lists; fill; liability; solve), trial (item, months,
read, release) and the kernel parts within a trial; per month = a trial's months / its months.
"""
import glob
import json
import statistics as S
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def mr(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    return dict(median=S.median(xs), min=min(xs), max=max(xs), n=len(xs))


def kind(v):
    s, fwd = v['stress'], v.get('v', 0) > 0
    if s == 'lapse_up':
        return 'shared path (lapse_up)'
    if fwd:
        return 'forward base (outer table)' if s == 'base' else 'forward stress'
    return 'base' if s == 'base' else ('rate stress' if s.startswith('ir') else 'asset stress')


PARTS = ('valuation_s', 'receipts_margin', 'decisions_funding', 'book_update')


def summarise(rows):
    out = dict(runs=len(rows), loadavg_start=[r['loadavg_start'][0] for r in rows],
               affinity=rows[0]['affinity'], mmap_threshold=rows[0]['mmap_threshold'],
               trim=rows[0]['trim'], warm=rows[0]['warm'], n=rows[0]['n'], wl=rows[0]['wl'])
    nv = len(rows[0]['valuations'])
    out['valuations'] = nv
    out['total_batch_s'] = mr([r['total_batch_s'] for r in rows])
    out['before_batch_s'] = mr([r['before_batch_s'] for r in rows])
    out['vals_per_s_batch'] = mr([nv / r['total_batch_s'] for r in rows])
    out['vals_per_s_process'] = mr([nv / (r['total_batch_s'] + r['before_batch_s']) for r in rows])
    out['maxrss_mb'] = mr([r['maxrss_mb'] for r in rows])
    out['rss_end_mb'] = mr([r['rss_end'] / 2**20 for r in rows])
    pp = defaultdict(list)
    for r in rows:
        for k, v in r['process_parts'].items():
            pp[k].append(v)
    out['process_parts'] = {k: mr(v) for k, v in pp.items()}
    bk = defaultdict(list)
    for r in rows:
        for b in r['books'].values():
            bk['seconds'].append(b['seconds'])
            bk['rss_delta_mb'].append(b['rss_delta'] / 2**20)
            for k, v in b['parts'].items():
                bk['part:' + k].append(v)
    out['book'] = {k: mr(v) for k, v in bk.items()}
    oc = defaultdict(list)
    for r in rows:
        for o in r['outers']:
            for k in ('wall_s', 'path_item_s', 'fill_s', 'outer_run_s', 'outer_months_s',
                      'liab_s', 'release_s'):
                oc[k].append(o.get(k))
            oc['rss_delta_mb'].append((o['rss_after'] - o['rss_before']) / 2**20)
    out['outer'] = {k: mr(v) for k, v in oc.items()} if oc else None
    byid, bykind = defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(list))
    tr = defaultdict(list)
    for r in rows:
        for v in r['valuations']:
            d = dict(wall_s=v['wall_s'], path_item_s=v['path_item_s'], fill_s=v['fill_s'],
                     liab_s=v.get('liab_s'), solve_s=v['solve_s'], n_trials=v['n_trials'],
                     release_s=v.get('release_s'),
                     rss_delta_mb=(v['rss_after'] - v['rss_before']) / 2**20)
            for k, x in v.get('path_parts', {}).items():
                if k != 'total':
                    d['item:' + k] = x
            for k, x in d.items():
                byid[v['id']][k].append(x)
                bykind[kind(v)][k].append(x)
            byid[v['id']]['x'] = v['x']
            for t in v['trials']:
                months = 600 - v.get('v', 0)
                tr['wall_s'].append(t['wall_s'])
                for k in ('item_s', 'months_s', 'read_s', 'release_s') + PARTS:
                    tr[k].append(t.get(k))
                tr['per_month_us'].append(t['months_s'] / months * 1e6)
                tr['book_bytes_mb'].append(t['book_bytes'] / 2**20)
    out['by_valuation'] = {i: {k: (mr(x) if k != 'x' else x) for k, x in d.items()}
                           for i, d in byid.items()}
    out['by_kind'] = {i: {k: mr(x) for k, x in d.items()} for i, d in bykind.items()}
    out['trial'] = {k: mr(v) for k, v in tr.items()}
    return out


def main(files):
    files = files or sorted(glob.glob(str(HERE / 'results' / 'time_w1*_*.jsonl')))
    tags = defaultdict(list)
    for f in files:
        which = Path(f).name.split('_')[1]
        with open(f) as fh:
            for line in fh:
                r = json.loads(line)
                tags[which + ':' + r['tag']].append(r)
    out = {t: summarise(rs) for t, rs in tags.items()}
    with open(HERE / 'results' / 'summary.json', 'w') as f:
        json.dump(out, f, indent=1, default=float)
    for t, s in out.items():
        print(t, s['runs'], 'load', s['loadavg_start'], 'total',
              round(s['total_batch_s']['median'], 3), [round(s['total_batch_s'][k], 3)
                                                       for k in ('min', 'max')],
              'vals/s', round(s['vals_per_s_batch']['median'], 2), 'maxrss',
              round(s['maxrss_mb']['median']))


if __name__ == '__main__':
    main(sys.argv[1:])
