"""F6: summaries of results/analytics.jsonl and results/budget*.jsonl (medians and minima over
processes) -> results/summary_analytics.json, results/summary_budget*.json; tables printed."""
import json
import statistics as stt
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent / 'results'


def lines(name):
    p = HERE / name
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def med(xs):
    return stt.median(xs) if xs else None


def analytics():
    rows = lines('analytics.jsonl')
    out = {}
    for run in (0, 2):
        for tab in (False, True):
            R = [r for r in rows if r['run'] == run and r['tab'] == tab]
            if not R:
                continue
            for i, which in enumerate(('first', 'repeat')):
                items = sorted({k for r in R for k in r['runs'][i]['items']})
                d = {k: med([r['runs'][i]['items'].get(k, 0.0) for r in R]) for k in items}
                key = f'run{run}.{"tab" if tab else "before"}.{which}'
                out[key] = dict(
                    processes=len(R), items=d,
                    decision_total=dict(median=med([r['runs'][i]['decision_total_s'] for r in R]),
                                        min=min(r['runs'][i]['decision_total_s'] for r in R)),
                    wall=dict(median=med([r['runs'][i]['wall_s'] for r in R]),
                              min=min(r['runs'][i]['wall_s'] for r in R),
                              spread=max(r['runs'][i]['wall_s'] for r in R)
                              - min(r['runs'][i]['wall_s'] for r in R)),
                    cpu=med([r['runs'][i]['cpu_s'] for r in R]),
                    kernel=med([r['runs'][i]['kernel_s'] for r in R]),
                    dectab=R[0]['runs'][i].get('dectab'))
    (HERE / 'summary_analytics.json').write_text(json.dumps(out, indent=1))
    keys = sorted({k for v in out.values() for k in v['items']},
                  key=lambda k: -max(v['items'].get(k, 0) for v in out.values()))
    cols = list(out)
    print('item'.ljust(42) + ''.join(c.replace('run', 'r').ljust(16) for c in cols))
    for k in keys:
        print(k[:41].ljust(42) + ''.join(f'{out[c]["items"].get(k, 0.0):<16.3f}' for c in cols))
    print('decision total'.ljust(42) + ''.join(f'{out[c]["decision_total"]["median"]:<16.3f}' for c in cols))
    print('wall (median)'.ljust(42) + ''.join(f'{out[c]["wall"]["median"]:<16.3f}' for c in cols))
    print('wall spread'.ljust(42) + ''.join(f'{out[c]["wall"]["spread"]:<16.3f}' for c in cols))


def budget(name):
    rows = lines(name)
    out = {}
    for r in rows:
        k = f"{r['policy']}.{r['funding']}.{r['book']}"
        out.setdefault(k, []).append(r)
    summ = {}
    for k, R in out.items():
        s = dict(processes=len(R), load=med([r['interpreter_start_s'] + r['imports_s'] for r in R]),
                 interpreter_start=med([r['interpreter_start_s'] for r in R]),
                 imports=med([r['imports_s'] for r in R]), path=med([r['path_s'] for r in R]),
                 unattributed=med([r['unattributed_s'] for r in R]),
                 process_wall=med([r['process_wall_s'] for r in R]),
                 maxrss_mb=med([r['maxrss_mb'] for r in R]))
        for i, w in enumerate(('first', 'repeat')):
            parts = sorted(R[0]['runs'][i]['parts'])
            s[w] = dict(wall=med([r['runs'][i]['wall_s'] for r in R]),
                        wall_min=min(r['runs'][i]['wall_s'] for r in R),
                        wall_spread=max(r['runs'][i]['wall_s'] for r in R)
                        - min(r['runs'][i]['wall_s'] for r in R),
                        cpu=med([r['runs'][i]['cpu_s'] for r in R]),
                        parts={p: med([r['runs'][i]['parts'][p] for r in R]) for p in parts},
                        rows_valued=R[0]['runs'][i]['rows_valued'],
                        n_dec=R[0]['runs'][i]['n_dec'], n_fund=R[0]['runs'][i]['n_fund'],
                        end_value=R[0]['runs'][i]['end_value'])
        summ[k] = s
    (HERE / f'summary_{name.replace(".jsonl", "")}.json').write_text(json.dumps(summ, indent=1))
    for k, s in summ.items():
        print(f"== {k}: n={s['processes']} load {s['load']:.3f} (interp {s['interpreter_start']:.3f} "
              f"imports {s['imports']:.3f}) path {s['path']:.3f} unattr {s['unattributed']:.3f} "
              f"process {s['process_wall']:.3f} rss {s['maxrss_mb']:.0f}")
        for w in ('first', 'repeat'):
            x = s[w]
            print(f"  {w:6s} wall {x['wall']:.3f} (min {x['wall_min']:.3f} spread {x['wall_spread']:.3f}) "
                  + ' '.join(f"{p} {v:.3f}" for p, v in x['parts'].items()))


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else 'analytics'
    if what == 'analytics':
        analytics()
    else:
        budget(what)
