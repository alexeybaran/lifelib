"""Tables from bench JSON lines: python summarize.py results/bench.jsonl"""
import json
import sys
from collections import defaultdict

NAMES = {'fused': '(i) fused', 'tables': '(ii) tables per loan', 'chunked': '(ii-c) tables per chunk',
         'grouped': '(iii) buckets [removed]', 'cells': '(iv) rates from Cells',
         'reference': '(v) reference Cells [removed]', 'user_age': 'user rates by age'}
ORDER = list(NAMES)


def load(path):
    rows = []
    for line in open(path):
        line = line.strip()
        if line.startswith('{'):
            r = json.loads(line)
            if 'failed' not in r:
                rows.append(r)
    return rows


def fmt(x):
    if x is None:
        return '—'
    return '%.3f' % x if x < 10 else '%.1f' % x


def timing_table(rows, tag='313', threads=1, workers=1, revolve=0):
    t = defaultdict(dict)
    for r in rows:
        if r.get('tag') != tag or r.get('revolve', 0) != revolve or 'wall_min' not in r:
            continue
        if r.get('threads', 1) != threads or r.get('workers', 1) != workers:
            continue
        t[(r['variant'], r['n'])][r['what']] = r
    out = ['| variant | loans | path | date (6 views + spread) | 30 dates | ns / loan-month (path, date) |',
           '|---|---:|---:|---:|---:|---:|']
    for v in ORDER:
        for n in (100, 1000, 10000):
            e = t.get((v, n))
            if not e:
                continue
            cell = []
            for w in ('path', 'date', 'dates'):
                r = e.get(w)
                cell.append('%s / %s' % (fmt(r['wall_min']), fmt(r['wall_med'])) if r else '—')
            ns = ', '.join('%.0f' % e[w]['ns_per_loan_month'] for w in ('path', 'date') if w in e)
            out.append('| %s | %d | %s | %s | %s | %s |' % (NAMES[v], n, *cell, ns))
    return '\n'.join(out)


def threads_table(rows):
    t = defaultdict(dict)
    for r in rows:
        if r.get('tag') != '314t' or 'wall_min' not in r or r.get('revolve', 0):
            continue
        k = r['threads'] if r['variant'] not in ('cells', 'reference') else r['workers']
        t[r['variant']][(r['what'], k)] = r['wall_min']
    out = ['| variant (3.14t, 10,000 loans) | path 1 / 4 | date 1 / 4 | 30 dates 1 / 4 |',
           '|---|---:|---:|---:|']
    for v in ORDER:
        if v not in t:
            continue
        e = t[v]
        cells = ['%s / %s' % (fmt(e.get((w, 1))), fmt(e.get((w, 4)))) for w in ('path', 'date', 'dates')]
        out.append('| %s | %s | %s | %s |' % (NAMES[v], *cells))
    return '\n'.join(out)


def memory_table(rows):
    t = defaultdict(dict)
    for r in rows:
        if 'peak_rss' in r and 'wall' in r and r['n'] == 10000 and not r.get('revolve'):
            t[r['variant']][r['what']] = r
    out = ['| variant (10,000 loans, one run) | path peak RSS | date peak RSS | 30 dates peak / after |',
           '|---|---:|---:|---:|']
    for v in ORDER:
        if v not in t:
            continue
        e = t[v]
        d = e.get('dates')
        out.append('| %s | %s | %s | %s |' % (
            NAMES[v], '%.0f MB' % e['path']['peak_rss'] if 'path' in e else '—',
            '%.0f MB' % e['date']['peak_rss'] if 'date' in e else '—',
            '%.0f / %.0f MB' % (d['peak_rss'], d['rss_after']) if d else '—'))
    return '\n'.join(out)


if __name__ == '__main__':
    rows = load(sys.argv[1])
    print('One thread (3.13, core 0); wall min / median, s\n')
    print(timing_table(rows))
    print('\nRevolving pool (24 purchase months), one thread\n')
    print(timing_table(rows, revolve=24))
    print('\nThreads / workers\n')
    print(threads_table(rows))
    print('\nMemory\n')
    print(memory_table(rows))
