"""Tables from the raw JSONL (one.jsonl, seq.jsonl, threads.jsonl, solvers.jsonl).
Usage: summarize.py [raw dir]  -> markdown on stdout.  The last record per key wins."""
import json
import os
import sys

RAW = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), 'results', 'raw')


def load(name, key):
    out = {}
    fn = os.path.join(RAW, name)
    if not os.path.exists(fn):
        return out
    for line in open(fn):
        r = json.loads(line)
        out[key(r)] = r
    return out


def ms(r, k, w='median'):
    v = r.get(k)
    return '–' if not v else f'{1e3 * v[w]:,.1f}'


def one():
    rs = load('one.jsonl', lambda r: (r['lib'], r['N'], r['M']))
    sizes = sorted({(n, m) for _, n, m in rs})
    print('## One decision (ms; median of reps, min in brackets for total)\n')
    for n, m in sizes:
        print(f'\n### {n:,} held / {m:,} candidates\n')
        print('| candidate | build | hand-off | solver | extract | total (min) | rel. obj diff | '
              'repeats bit-equal | non-zero duals | model memory MB |')
        print('|---|---:|---:|---:|---:|---:|---:|---|---:|---:|')
        rows = [r for (l, n_, m_), r in rs.items() if (n_, m_) == (n, m)]
        for r in sorted(rows, key=lambda r: r['total']['median']):
            ho = ms(r, 'handoff') if r.get('handoff') else '–'
            sv = ms(r, 'solver') if r.get('solver') else f"({ms(r, 'call')} call)"
            print(f"| {r['lib']} | {ms(r, 'build')} | {ho} | {sv} | {ms(r, 'extract')} | "
                  f"**{ms(r, 'total')}** ({ms(r, 'total', 'min')}) | {r['obj_rel_diff']:.0e} | "
                  f"{'yes' if r['repeat_bit_equal'] else 'no'} | {r['n_duals']} | "
                  f"{max(r['model_peak_mb'], 0):.0f} |")


def seq():
    rs = load('seq.jsonl', lambda r: (r['lib'], r['N'], r['M']))
    if not rs:
        return
    print('\n## Sequences of decisions with changing data (ms per decision)\n')
    print('| candidate | held / cands | first | later: median (min) | of which build/update '
          '| solve+extract | max rel. obj diff |')
    print('|---|---|---:|---:|---:|---:|---:|')
    for (l, n, m), r in sorted(rs.items(), key=lambda t: (t[0][1], t[0][2], t[1]['later']['median'])):
        print(f"| {l} | {n:,} / {m:,} | {1e3 * r['first']:,.1f} | **{ms(r, 'later')}** "
              f"({ms(r, 'later', 'min')}) | {ms(r, 'later_build_or_update')} | "
              f"{ms(r, 'later_solve_extract')} | {r['max_obj_rel_diff']:.0e} |")


def threads():
    rs = load('threads.jsonl', lambda r: (r['lib'], r['N'], r['M'], r['python'], r['threads']))
    if not rs:
        return
    print('\n## Concurrent decisions on worker threads\n')
    print('| candidate | Python | GIL | held / cands | decisions | serial ms | threaded ms | '
          'speed-up | plans bit-equal |')
    print('|---|---|---|---|---:|---:|---:|---:|---|')
    for (l, n, m, py, t), r in sorted(rs.items()):
        print(f"| {l} | {py} | {'on' if r['gil_enabled'] else 'off'} | {n:,} / {m:,} | "
              f"{r['ndec']} on {t} | {ms(r, 'serial', 'min')} | {ms(r, 'threaded', 'min')} | "
              f"{r['speedup']:.2f} | {'yes' if r['plans_bit_equal'] else 'no'} |")


def solvers():
    rs = load('solvers.jsonl', lambda r: (r['solver'], r['N'], r['M']))
    if not rs:
        return
    print('\n## Solvers on the same LP (ms, median)\n')
    print('| solver | held / cands | solve | rel. obj diff | same purchases | note |')
    print('|---|---|---:|---:|---|---|')
    for (s, n, m), r in sorted(rs.items(), key=lambda t: (t[0][1], t[0][2], t[1]['solve']['median'] if t[1].get('solve') else 1e9)):
        print(f"| {s} | {n:,} / {m:,} | {ms(r, 'solve')} | "
              f"{r['obj_rel_diff']:.0e} | {r.get('same_buys', '')} | {r.get('note', '')} |")


if __name__ == '__main__':
    one()
    seq()
    threads()
    solvers()
