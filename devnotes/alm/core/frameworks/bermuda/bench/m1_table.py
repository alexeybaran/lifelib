"""Milestone 1's table from ``rerun.sh``'s solves: required assets per path (trials) for each
inner strategy, then per strategy the BEL, binding path, status, trials, wall time on the
workers, seconds per trial and peak worker memory.
usage: python bench/m1_table.py SOLVE.json [SOLVE.json ...]"""
import json
import sys


def _load(f):
    return [json.loads(ln) for ln in open(f) if ln.startswith('{')][-1]


def main(files):
    ds = [_load(f) for f in files]
    head = ' | '.join(f"{d['inner']}: required assets (trials)" for d in ds)
    print(f'| path | name | {head} |')
    print('|---|---|' + '---|' * len(ds))
    for i, (s, name, *_r) in enumerate(ds[0]['rows']):
        cells = []
        for d in ds:
            _, _, x, st, n, _ = d['rows'][i]
            mark = '**' if s == d['binding'] else ''
            flag = '' if st == 'converged' else f' [{st}]'
            cells.append(f'{mark}{x:,.4f}{mark} ({n}){flag}')
        print(f"| {s} | {name} | {' | '.join(cells)} |")
    print()
    print('| inner | BEL | binding path | status | trials | wall, 4 workers (s) | s / trial '
          '| max worker RSS (MB) |')
    print('|---|---|---|---|---|---|---|---|')
    for d in ds:
        ws = d.get('workers_info') or []
        busy = sum(w['solve_s'] for w in ws) if ws else d['solve_s']
        rss = max((w['peak_rss_mb'] for w in ws), default=d['peak_rss_mb'])
        st = 'converged' if d['all_converged'] else 'incomplete'
        print(f"| {d['inner']} | {d['bel']:,.4f} | {d['binding']} | {st} | {d['trials_total']} | "
              f"{d['solve_s']:.1f} | {busy / max(1, d['trials_total']):.2f} | {rss:,.0f} |")
    print('\ns / trial: the workers\' summed path solve times over the trials (no loading, no '
          'idle time); wall: from the pool\'s start, loading and binding included.')


if __name__ == '__main__':
    main(sys.argv[1:])
