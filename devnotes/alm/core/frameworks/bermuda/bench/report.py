"""Tables from the bench outputs (plain text / markdown).

  python bench/report.py nine A.json [B.json ...]      # the nine-path table of each solve
  python bench/report.py timing F.jsonl ...            # min / median per (strategy, workers)
"""
import json
import statistics
import sys


def _load(f):
    out = []
    for line in open(f):
        line = line.strip()
        if line.startswith('{'):
            out.append(json.loads(line))
    return out


def nine(files):
    for f in files:
        for d in _load(f):
            print(f"\n{f}: inner {d['inner']}, procs {d['procs'] or 1}, wall {d['solve_s']:.1f} s, "
                  f"trials {d['trials_total']}, BEL {d['bel']:.4f} (path {d['binding']}), "
                  f"all converged {d['all_converged']}, peak RSS parent {d['peak_rss_mb']:.0f} MB")
            print('| path | name | required assets | status | trials | xtol |')
            print('|---|---|---|---|---|---|')
            for s, name, x, st, n, xt in d['rows']:
                mark = ' **' if s == d['binding'] else ''
                print(f'| {s} | {name} | {x:,.4f}{mark} | {st} | {n} | {xt:.4f} |')
            if d.get('workers_info'):
                ws = d['workers_info']
                print('per path (worker, solve s):',
                      ', '.join(f"{w['path']}:{w['worker']}/{w['solve_s']:.1f}" for w in
                                sorted(ws, key=lambda w: w['path'])),
                      '| max worker RSS', round(max(w['peak_rss_mb'] for w in ws)), 'MB')


def timing(files):
    rows = {}
    for f in files:
        for d in _load(f):
            rows.setdefault((d['inner'], d['procs'] or 1), []).append(d)
    print('| inner | workers | n | wall min (s) | median (s) | trials | s / trial | BEL | max RSS (MB) |')
    print('|---|---|---|---|---|---|---|---|---|')
    for (inner, w), ds in sorted(rows.items()):
        ws = [d['solve_s'] for d in ds]
        tr = ds[0]['trials_total']
        rss = max(max((x['peak_rss_mb'] for x in (d.get('workers_info') or [])), default=0)
                  for d in ds)
        print(f'| {inner} | {w} | {len(ds)} | {min(ws):.1f} | {statistics.median(ws):.1f} | '
              f'{tr} | {min(ws) * w / tr:.2f} | {ds[0]["bel"]:,.4f} | {rss:.0f} |')
        if len({d['bel'] for d in ds}) != 1:
            print('  BEL differs between repeats:', sorted({d['bel'] for d in ds}))


def combined(files):
    """One table of the nine paths for several inner strategies (the first solve in each
    file): required assets (trials), per-path solve time."""
    ds = [_load(f)[0] for f in files]
    head = ' | '.join(f"{d['inner']}: required (trials) | s" for d in ds)
    print(f'| path | name | {head} |')
    print('|---|---|' + '---|---|' * len(ds))
    for i, (s, name, *_r) in enumerate(ds[0]['rows']):
        cells = []
        for d in ds:
            _, _, x, st, n, _ = d['rows'][i]
            w = {str(w_['path']): w_['solve_s'] for w_ in (d.get('workers_info') or [])}
            mark = ' **' if s == d['binding'] else ''
            cells.append(f"{x:,.4f}{mark} ({n}{'' if st == 'converged' else ', ' + st}) | "
                         f"{w.get(str(s), float('nan')):.1f}")
        print(f"| {s} | {name} | " + ' | '.join(cells) + ' |')
    print('| | **BEL** | ' + ' | '.join(f"**{d['bel']:,.4f}** ({d['trials_total']}) | {d['solve_s']:.1f}"
                                        for d in ds) + ' |')


if __name__ == '__main__':
    {'nine': nine, 'timing': timing, 'combined': combined}[sys.argv[1]](sys.argv[2:])
