"""Summary of the timing campaign (campaign.jsonl, time.jsonl, campaign_load.jsonl, tag TAG):
median and range (min, max) of the processes of each configuration, the part tables and D3.

Whole run, first:  interpreter start-up (startup.py: fork to the child's first line, median)
                   + imports + path + arrays + load + fill + first run   (a fresh process up to
                   the first run's end; the process's exit is not in it: ``exit`` = external wall
                   - in-process end - start-up, for a live model mostly its teardown)
Whole run, repeat: the same with the repeat run in place of the first run (path and load
                   included, as a fresh process would pay them)
Run alone:         first, repeat (item and value(599) / months in order)
usage: python summ.py TAG     -> results/summary_TAG.json
"""
import json
import statistics as stt
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = HERE / 'results'


def mr(xs):
    return dict(median=stt.median(xs), min=min(xs), max=max(xs), n=len(xs))


def main(tag):
    global STARTUP
    STARTUP = json.loads((R / 'startup.json').read_text())['median']
    camp = [json.loads(x) for x in (R / 'campaign.jsonl').read_text().splitlines()]
    camp = [c for c in camp if c['tag'] == tag]
    tim = [json.loads(x) for x in (R / 'time.jsonl').read_text().splitlines()]
    tim = [t for t in tim if t['tag'] == tag]
    loads = [json.loads(x) for x in (R / 'campaign_load.jsonl').read_text().splitlines()]
    loads = [x for x in loads if x['tag'] == tag]
    # pair the campaign's process records (external wall) with wrun's own, in order per config
    by = defaultdict(list)
    for t in tim:
        by[(t['form'], t['kind'], t['n'], bool(t['parts_build']))].append(t)
    cby = defaultdict(list)
    for c in camp:
        cby[(c['form'], c['kind'], c['n'], bool(c['parts']))].append(c)
    out = {}
    for key, cs in cby.items():
        ts = by.get(key, [])
        ok = [c for c in cs if c['status'] == 0]
        if len(ts) != len(ok):
            print('mismatch', key, len(ts), len(ok))
        rows = []
        for c, t in zip(ok, ts):
            s = t['stages']
            pre = STARTUP
            base = pre + s['start'] + s['imports'] + s['path'] + s['arrays'] + s['load'] + s['fill']
            rows.append(dict(wall=c['wall_s'], startup=pre, exit=c['wall_s'] - s['end'] - pre,
                             imports=s['imports'],
                             path=s['path'] + s['arrays'], path_ref_setup=s['path'],
                             path_arrays=s['arrays'], load=s['load'], fill=s['fill'],
                             first=s['first'], repeat=s['repeat'], whole_first=base + s['first'],
                             whole_repeat=base + s['repeat'],
                             hwm=t['rss']['repeat']['VmHWM'], rss_fill=t['rss']['fill']['VmRSS'],
                             rss_first=t['rss']['first']['VmRSS'], rss_repeat=t['rss']['repeat']['VmRSS'],
                             maxrss=c['maxrss_bytes'],
                             equal=all(v['value'] and v['cash_rep'] for v in t['equal'].values()),
                             parts=t.get('parts')))
        if not rows:
            out['/'.join(map(str, key))] = dict(failed=[c.get('stderr', '')[-400:] for c in cs])
            continue
        d = {k: mr([r[k] for r in rows]) for k in rows[0] if k not in ('equal', 'parts')}
        d['all_equal'] = all(r['equal'] for r in rows)
        d['machine'] = [x for x in loads if tuple(x['config'][:3]) == key[:3] and bool(x['config'][3]) == key[3]]
        if key[3]:
            d['parts_raw'] = [r['parts'] for r in rows]
        out['/'.join(map(str, key))] = d
    (R / f'summary_{tag}.json').write_text(json.dumps(out, indent=1))
    # whole-run table
    print(f"{'config':22s} {'whole1st':>9s} {'wholeRep':>9s} {'run1st':>9s} {'runRep':>9s} "
          f"{'path':>7s} {'load':>7s} {'fill':>7s} {'imp':>6s} {'exit':>6s} {'wall':>7s} {'HWM MB':>7s} eq")
    for k, d in sorted(out.items()):
        if 'failed' in d:
            print(k, 'FAILED')
            continue
        f = lambda q: d[q]['median']  # noqa: E731
        print(f"{k:22s} {f('whole_first'):9.3f} {f('whole_repeat'):9.3f} {f('first'):9.4f} "
              f"{f('repeat'):9.4f} {f('path'):7.3f} {f('load'):7.3f} {f('fill'):7.3f} "
              f"{f('imports'):6.3f} {f('exit'):6.3f} {f('wall'):7.3f} {f('hwm') / 2**20:7.0f} {d['all_equal']}")


if __name__ == '__main__':
    main(sys.argv[1])
