"""Tables from results/*.json of run_demo.sh, with X-SBA's wave-1 figures for comparison."""
import glob
import json
import os
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, 'results')
W1 = os.path.join(HERE, '..', 'x-sba', 'results', 'memory')
MB = 1e6


def load(path):
    with open(path) as f:
        return json.load(f)


def memory_rows():
    print('Memory (live modelx, 5,000 bonds, 9 paths; fresh process per row)')
    print('%-34s %8s %8s %8s %10s  %s' % ('run', 'peak MB', 'end MB', 'arrays', 'array MB',
                                          'retained (items/results/cached values)'))
    for name in ('collect_5', 'collect+del_5', 'collect_40', 'collect+del_40'):
        for rt in ('live', 'export'):
            p = os.path.join(W1, '%s_5000_%s.json' % (rt, name))
            if os.path.exists(p):
                d = load(p)
                r = d['result']
                print('%-34s %8.0f %8.0f %8d %10.0f  %s' % (
                    'wave 1 %s %s' % (rt, name), d['meta']['peak_rss'] / MB, r['rss_end'] / MB,
                    r['alive_end'][0], r['alive_end'][1] / MB,
                    {k: (v['items'], v['collect_results']) for k, v in r['retained'].items()
                     if k in ('Path', 'Trial')}))
    for p in sorted(glob.glob(os.path.join(R, 'memory_*.json'))):
        r = load(p)['result']
        ret = r['retained']
        print('%-34s %8.0f %8.0f %8d %10.0f  %s graph=%d' % (
            'p-scope ' + os.path.basename(p)[7:-5], r['peak_rss'] / MB, r['rss_end'] / MB,
            r['alive_end'][0], r['alive_end'][1] / MB,
            {k: (v['items'], v['collect_results'], v['cells_values']) for k, v in ret.items()
             if k != 'graph_nodes'}, ret['graph_nodes']))


def timing_rows():
    files = sorted(glob.glob(os.path.join(R, 'solve_*.json')))
    if not files:
        return
    print('\nWhole solve (bisection, 9 paths), seconds; taskset -c 0 under quiet-run')
    groups = {}
    for p in files:
        d = load(p)
        tag = os.path.basename(p)[6:-7]
        groups.setdefault(tag, []).append(d)
    xs = {}
    for tag, ds in sorted(groups.items()):
        t = [d['result']['total_s'] for d in ds]
        trials = ds[0]['result']['trials']
        xs[tag] = [q['x'] for q in ds[0]['result']['paths']]
        print('%-22s min %.2f median %.2f  trials %d  load %s  peak %.0f MB' % (
            tag, min(t), statistics.median(t), trials,
            ' / '.join('%.1f' % d['meta']['loadavg'][0] for d in ds),
            ds[0]['result']['peak_rss'] / MB))
    ref = next(iter(xs.values()))
    print('answers bit-equal across styles:', all(v == ref for v in xs.values()))
    b = os.path.join(R, 'bench.json')
    if os.path.exists(b):
        r = load(b)['result']
        print('\nPer trial on path 0 (%d trials per style, interleaved): E1 min %.1f ms median %.1f ms;'
              ' scoped min %.1f ms median %.1f ms' % (
                  r['trials_per_style'], 1e3 * r['e1_min'], 1e3 * r['e1_median'],
                  1e3 * r['scoped_min'], 1e3 * r['scoped_median']))


def core_rows():
    p = os.path.join(R, 'core.jsonl')
    if not os.path.exists(p):
        return
    rows = [json.loads(line) for line in open(p)]
    print('\nModels that do not use scoped calls (bench_core.py, min of 7 per process, 5 processes)')
    for label, key in (('prototype', 'p-scope'), ('baseline', '/home/user/modelx/')):
        sel = [r for r in rows if key in r['modelx']]
        for w in ('cells', 'collect'):
            v = [r[w] for r in sel]
            print('  %-10s %-8s min %.4f s median %.4f s' % (label, w, min(v), statistics.median(v)))


if __name__ == '__main__':
    memory_rows()
    timing_rows()
    core_rows()
