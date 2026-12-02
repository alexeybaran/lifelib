"""Tables of results/summary.md from the raw JSONL.  Usage: summarize.py RAWDIR > summary.md"""
import json
import os
import sys

RAW = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..',
                                                         'results', 'raw')


def load(name):
    p = os.path.join(RAW, name)
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def f(x, d=1):
    return '–' if x is None else f'{x:.{d}f}'


def decisions():
    rows = load('decision.jsonl')
    print('## One decision, phase by phase (ms, median of 7; min in brackets for the total)\n')
    print('| N / M | layer | LP | data | build | compile | hand-off | HiGHS | extract | '
          'total | peak RSS MB | status |')
    print('|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|')
    for r in rows:
        ph = r['phases_ms']
        g = lambda k: ph.get(k, {}).get('median')
        what = {'lp': 'full' if r['k0'] == 0 else f'pricing {r["k0"]}', 'round': 'round-and-repair',
                'rule': 'selling rule'}[r['method']]
        if r['method'] == 'rule':
            print(f"| {r['N']:,} / {r['M']:,} | rule | – | | | | | | | **{f(g('total'), 2)}** "
                  f"({f(ph['total']['min'], 2)}) | {r['peak_rss_mb']:.0f} | {r['status']} |")
            continue
        solve_other = (g('solve') or 0) - (g('highs') or 0) - (g('handoff') or 0) - (g('fill') or 0)
        hi = g('highs') if r['method'] == 'lp' else g('solve')
        print(f"| {r['N']:,} / {r['M']:,} | {r['layer']} | {what} | {f(g('data'))} | {f(g('model'))} | "
              f"{f(g('compile'))} | {f(g('handoff')) if r['k0'] == 0 and r['method'] == 'lp' else '–'} | "
              f"{f(hi)} | {f((g('extract') or 0) + (g('fill') or 0))} | **{f(g('total'))}** "
              f"({f(ph['total']['min'])}) | {r['peak_rss_mb']:.0f} | {r['status']} |")
    print()


def ab():
    rows = load('ab.jsonl')
    if not rows:
        return
    print("## New layer against X-OPT2's, alternating fresh processes (ms; median of the "
          'per-process medians, min of mins)\n')
    print('| N / M | LP | layer | rows | cols | nnz | iterations | data | build | compile | HiGHS | '
          'total median | total min | per-process medians |')
    print('|---|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|')
    for r in rows:
        for L in ('new', 'xopt2'):
            x = r[L]
            ph = x['phases_ms']
            print(f"| {r['N']:,} / {r['M']:,} | {'full' if r['k0'] == 0 else 'pricing'} | {L} | "
                  f"{x['rows']} | {x['cols']} | {x['nnz']} | {x['iters']} | "
                  f"{f(ph['data']['median'])} | {f(ph['model']['median'])} | "
                  f"{f(ph['compile']['median'])} | {f(ph['highs']['median'])} | "
                  f"{f(ph['total']['median'])} | {f(ph['total']['min'])} | "
                  f"{x['per_process_total_median']} |")
        print(f"| | | **ratio new / xopt2** | | | | | | | | | {r['ratio_median']:.2f} | "
              f"{r['ratio_min']:.2f} | |")
    print()


def sequences():
    rows = load('seq.jsonl')
    print('## Sequences of decisions (ms per decision; decisions 2..50 mean, median [min] of 7 '
          'repeats; first decision separately)\n')
    print('| sequence | N / M | mode | LP | first | later | how | max unit diff vs cold | '
          'objective rel. diff | bit-equal to cold | repeat bit-equal | peak RSS MB |')
    print('|---|---|---|---|---:|---:|---|---:|---:|---:|---|---:|')
    for r in rows:
        hows = ', '.join(f'{k} {v}' for k, v in sorted(r['hows'].items()))
        print(f"| {r['seq']} | {r['N']:,} / {r['M']:,} | {r['mode']} | "
              f"{'full' if r['k0'] == 0 else 'pricing'} | {f(r['first_ms']['median'])} | "
              f"**{f(r['later_ms']['median'])}** [{f(r['later_ms']['min'])}] | {hows} | "
              f"{r['max_unit_diff']:.1e} | {r['max_obj_rel_diff']:.1e} | "
              f"{r['bit_equal_to_cold']}/{r['decisions']} | {r['repeat_bit_equal']} | "
              f"{r['peak_rss_mb']:.0f} |")
    print()
    print('Held units and pool size along the projection (every 8th decision): ')
    for r in rows:
        if r['seq'] == 'proj' and r['mode'] == 'cold' and r['k0'] == 0:
            print(f"{r['N']:,} / {r['M']:,}: held {r['held']}, pool {r['pool']}  ")
    print()


def highs():
    rows = load('highs.jsonl')
    print('## HiGHS options on the compiled LP (ms, median of 7; warm = basis of a neighbouring '
          'decision)\n')
    print('| N / M | options | cold | iterations | warm | iterations | max |x - x_ref| |')
    print('|---|---|---:|---:|---:|---:|---:|')
    for r in rows:
        c, w = r.get('cold', {}), r.get('warm', {})
        ci = (c.get('iters') or {}).get('simplex') or (c.get('iters') or {}).get('ipm')
        wi = (w.get('iters') or {}).get('simplex')
        print(f"| {r['N']:,} / {r['M']:,} | {r['options']} | "
              f"{f(c['ms']['median']) if 'ms' in c else c.get('error', '–')[:40]} | {ci} | "
              f"{f(w['ms']['median']) if 'ms' in w else '–'} | {wi if wi is not None else '–'} | "
              f"{c.get('max_x_diff', float('nan')):.1e} |")
    print()


def policies():
    rows = load('policy.jsonl')
    if not rows:
        return
    print('## Inner-loop policies (one trial = the 49 recorded projection decisions; the opening '
          'amount scaled over 0.9..1.1 across the trials; nine-path = 9 x the trials measured, one '
          'core; fast = update in place)\n')
    print('| N / M | policy | reproducibility | trials | LP / rule decisions | first trial s | later '
          'trial s (median) | nine-path s (9 x trials) |')
    print('|---|---|---|---:|---|---:|---:|---:|')
    for r in rows:
        mt = r['methods']
        rep = r['reproducibility'] + (f" (pricing k0={r['k0']})" if r.get('k0') else '')
        print(f"| {r['N']:,} / {r['M']:,} | {r['policy']} | {rep} | {r['trials']} | "
              f"{mt.get('lp', 0)} / {mt.get('rule', 0)} | {r['trial_s']['first']:.2f} | "
              f"{r['trial_s']['median']:.2f} | **{r['nine_path_s']:.0f}** |")
    print()


def workers():
    rows = load('threads.jsonl')
    print('## Many decisions in parallel (8 decisions; speed-up over serial in the same process; '
          'process workers spawned)\n')
    print('| N / M | work | Python | GIL | serial ms | 2 threads | 4 threads | 2 processes | '
          '4 processes | plans equal |')
    print('|---|---|---|---|---:|---:|---:|---:|---:|---|')
    for r in rows:
        same = all(v for k, v in r.items() if k.endswith('_same'))
        print(f"| {r['N']:,} / {r['M']:,} | {r['work']} | {r['python']} | {r['gil']} | "
              f"{f(r['serial_ms']['median'], 0)} | {f(r.get('threads2_speedup'), 2)} | "
              f"{f(r.get('threads4_speedup'), 2)} | {f(r.get('processes2_speedup'), 2)} | "
              f"{f(r.get('processes4_speedup'), 2)} | {same} |")
    print()


if __name__ == '__main__':
    print('# X-OPT4 results (generated by bench/summarize.py)\n')
    for fn in (decisions, ab, sequences, policies, highs, workers):
        fn()
