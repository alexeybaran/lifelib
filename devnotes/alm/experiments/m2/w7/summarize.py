"""W7: medians and ranges of the timing files in results/ -> results/summary.json (and printed).

Every group is the set of fresh processes of one configuration; the median, min and max are over
those processes.  Equality flags and digests are collected per group (a group whose processes
disagree, or differ from their pair, is reported).
"""
import collections
import json
import statistics as stt
from pathlib import Path

R = Path(__file__).resolve().parent / 'results'


def rows(name):
    p = R / name
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def stats(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    return dict(n=len(xs), median=stt.median(xs), min=min(xs), max=max(xs))


def group(rs, key, fields):
    g = collections.defaultdict(list)
    for r in rs:
        g[key(r)].append(r)
    out = {}
    for k, v in sorted(g.items()):
        out[' '.join(map(str, k))] = {f: stats([fn(r) for r in v]) for f, fn in fields.items()}
        out[' '.join(map(str, k))]['_rows'] = v
    return out


def nocc():
    rs = rows('time_nocc.jsonl')
    fields = {'first_s': lambda r: r['stages'].get('first'), 'repeat_s': lambda r: r['stages'].get('repeat'),
              'load_and_fill_s': lambda r: r['stages'].get('end', 0) - r['stages'].get('first', 0)
              - r['stages'].get('repeat', 0),
              'loadavg_start': lambda r: float(r['loadavg_start'][0]) if r.get('loadavg_start') else None}
    g = group(rs, lambda r: (r.get('mode', 'nocc'), r['kind'], r['n']), fields)
    for k, v in g.items():
        rr = v.pop('_rows')
        v['all_equal'] = all(e['value'] and e['cash_rep'] for r in rr for e in r['equal'].values())
        v['digests'] = sorted({e['digest'] for r in rr for e in r['equal'].values()})
        v['compilers_on_PATH'] = sorted({str(r.get('where', {}).get('compilers_on_PATH')) for r in rr})
    return g


def zp():
    rs = rows('zpcost.jsonl')
    fields = {'item_s': lambda r: r.get('item', {}).get('median'),
              'rss_per_item_mb': lambda r: r.get('rss_per_item_mb'),
              'run_first_s': lambda r: r.get('run_first'), 'run_repeat_s': lambda r: r.get('run_repeat'),
              'loadavg': lambda r: float(r['loadavg'][0]) if isinstance(r.get('loadavg'), list) else r.get('loadavg')}
    g = group(rs, lambda r: (r['form'], Path(r['build']).name, r['n']), fields)
    for k, v in g.items():
        rr = v.pop('_rows')
        v['equal_first_repeat'] = sorted({str(r.get('equal_first_repeat')) for r in rr})
        v['errors'] = [r['error'] for r in rr if 'error' in r]
    return g


def lock():
    rs = rows('lock_time.jsonl')
    g = group(rs, lambda r: (r['kind'], r['build'], r['book']),
              {'seconds': lambda r: r.get('seconds'), 'load': lambda r: r.get('load')})
    for k, v in g.items():
        rr = v.pop('_rows')
        v['digests'] = sorted({r.get('digest') for r in rr})
        v['errors'] = [r['error'] for r in rr if 'error' in r]
    return g


def ft():
    rs = rows('ft.jsonl')
    out = collections.defaultdict(list)
    for r in rs:
        keys = (('kind', 'build', 'book', 'workers', 'python') if r.get('kind') == 'lite'
                else ('model', 'nkern_variant', 'python', 'n', 'threads'))
        out[' '.join(str(r.get(k))[:12] for k in keys)].append(
            {k: r.get(k) for k in ('first_s', 'four_runs_s', 'gil_after_imports', 'gil_at_end', 'first_equal_ref',
                                   'digests', 'errors', 'import_warnings', 'kind', 'seconds', 'workers',
                                   'digest', 'gil', 'error')})
    return dict(out)


if __name__ == '__main__':
    out = dict(nocc=nocc(), zp=zp(), lock=lock(), ft=ft())
    (R / 'summary.json').write_text(json.dumps(out, indent=1) + '\n')
    for sec, g in out.items():
        print('==', sec)
        for k, v in g.items():
            print(k, json.dumps({f: (round(s['median'], 5), round(s['min'], 5), round(s['max'], 5), s['n'])
                                 if isinstance(s, dict) and 'median' in s else s for f, s in v.items()}
                                if isinstance(v, dict) else v))
