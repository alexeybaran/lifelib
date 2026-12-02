"""Tables from results/raw*/ JSONL files.  Usage: summarize.py RAWDIR > summary.md"""
import json
import os
import sys

D = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'results', 'raw')


def load(name):
    p = os.path.join(D, name)
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def ms(x):
    return f"{x * 1e3:.1f}"


print('## Decision phases (median ms; fresh process per row, 1 warm-up, taskset -c 0)\n')
print('| held N | pool M | C | B | pricing | sells | pool | state | assemble | solve | extract+apply | total | x50 s | rows | cols | nnz | buys | sells | binding | traced MB | load |')
print('|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
for r in load('decision.jsonl'):
    ph = r['phases']; g = lambda k: ph[k]['median']
    print(f"| {r['N']} | {r['M']} | {r['C']} | {r['B']} | {r['pricing']} | {r['gran']} | {ms(g('pool_terms') + g('pool_eval'))} | "
          f"{ms(g('state'))} | {ms(g('assemble'))} | {ms(g('solve'))} | {ms(g('extract') + g('apply'))} | "
          f"{ms(g('total'))} | {50 * g('total'):.2f} | {r['rows']} | {r['cols']} | {r['nnz']} | {r['n_buy']} | "
          f"{r['n_sell']} | {r['n_binding']} | {r['decision_peak_traced_mb']:.0f} | {r['load']:.2f} |")

cmp_ = load('compare.jsonl')
print('\n## Solvers (N = 5,000)\n')
print('| pool M | variant | solve ms | iterations | objective | buys (>1e-9) | buys (>1e-6) | cols |')
print('|---:|---|---:|---:|---:|---:|---:|---:|')
for r in cmp_:
    if r['section'] == 'solvers':
        it = r['iters']['simplex'] or r['iters']['ipm']
        print(f"| {r['M']} | {r['variant']} | {ms(r['solve'])} | {it} | {r['objective']:.6f} | {r['n_buy']} | {r['n_buy_1e6']} | {r['cols']} |")
print('\n## Warm start vs stateless (10 re-solves, key-rate targets moved ~0.2%)\n')
for r in cmp_:
    if r['section'] == 'warm':
        print(f"* M={r['M']}: warm {ms(r['warm']['median'])} ms (iterations {sorted(r['iters_warm'])[len(r['iters_warm'])//2]}), "
              f"stateless {ms(r['cold']['median'])} ms (iterations {sorted(r['iters_cold'])[len(r['iters_cold'])//2]}); same solution {r['same_solution']}/10")
print('\n## Decomposition\n')
for r in cmp_:
    if r['section'] == 'decompose':
        if 'whole' in r:
            print(f"* M={r['M']}, {r['variant']} ({r['cols']} cols): whole {ms(r['whole']['median'])} ms, components {ms(r['components']['median'])} ms, separate LPs {ms(r['separate_sum']['median'])} ms; objective diff {abs(r['obj_whole'] - r['obj_comp']):.2e}")
        else:
            print(f"* M={r['M']}, {r['variant']}: {r['components']} component(s), largest {r['largest_cols']} columns")
print('\n## Subset selection (lots, minimum tickets, at most K new names)\n')
print('| pool M | method | K | status | wall s | buys | objective loss (bp of assets) | MIP gap | violations |')
print('|---:|---|---:|---|---:|---:|---:|---:|---|')
for r in cmp_:
    if r['section'] == 'select':
        if r['variant'] == 'lp':
            print(f"| {r['M']} | LP (no integrality) | - | optimal | {r['solve']:.3f} | {r['n_buy']} | 0 | - | rows {r['rows']}, binding {r['n_binding']} |")
        else:
            gap = r.get('mip_gap')
            print(f"| {r['M']} | {r['variant']} | {r['K']} | {r['status']} | {r['wall']:.2f} | {r['n_buy']} | {r['loss_bp']:.3f} | {'' if gap is None else f'{gap:.3f}'} | {r['violations'] or 'none'} |")
print('\n## Rules vs LP (same mandate, objective with the LP cost vector)\n')
print('| pool M | method | ms | objective | costs | buys | sells | KR gap (1e4 x per bp) | rows violated |')
print('|---:|---|---:|---:|---:|---:|---:|---:|---|')
for r in cmp_:
    if r['section'] == 'rules':
        print(f"| {r['M']} | {r['variant']} | {ms(r['wall']['median'])} | {r['objective']:.3f} | {r['cost']:.3f} | {r['n_buy']} | {r['n_sell']} | {r['kr_gap']:.1f} | {r['violations'] or 'none'} |")
print('\n## QP (OSQP) vs LP\n')
for r in cmp_:
    if r['section'] == 'qp':
        print(f"* M={r['M']}, {r['variant']}: {r['wall']:.2f} s, {r['status']}, {r['iters']} iterations, buys {r['n_buy']} (>1e-3: {r['n_buy_1e3']}), KR gap {r['kr_gap']:.1f} vs LP {r['kr_gap_lp']:.1f}, costs {r['cost']:.3f} vs LP {r['cost_lp']:.3f}, violations {r['violations'] or 'none'}")
print('\n## Determinism and stability (Jaccard overlap of purchases by terms; L1 change / size)\n')
print('| pool M | method | deterministic | buys | liab KR x(1+1e-4) | pool re-ordered | values +-1e-7 | liab KR x(1+1e-2) |')
print('|---:|---|---|---:|---|---|---|---|')
for r in load('stability.jsonl'):
    p = r['perturbations']
    f = lambda k: f"{p[k]['jaccard']:.2f} / {p[k]['l1_rel']:.1e}"
    print(f"| {r['M']} | {r['method']} | {r['deterministic_in_process']} | {r['n_buy']} | {f('liab_kr_1e-4')} | {f('pool_reordered')} | {f('values_1e-7')} | {f('liab_kr_1e-2')} |")
print('\n## Portfolio runs (live modelx, 600 months, 50 decisions)\n')
print('| N | pool M | method | sells | wall s | decisions s | pool | state | assemble | solve | other recursion s | held at d=1/25/50 | buys/decision | id cash | id value | replay cash rel | stray books | peak RSS MB |')
print('|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|')
for r in load('portfolio.jsonl'):
    s = r['decision_split']
    h = r['held_at_decisions']
    rep = r.get('replay', {})
    print(f"| {r['N']} | {r['M']} | {r['method']}{'+pricing' if r['pricing'] else ''} | {r['gran']} | {r['wall']:.2f} | {r['decision_total']:.2f} | {s.get('pool', 0):.2f} | {s.get('state', 0):.2f} | "
          f"{s.get('assemble', 0):.2f} | {s.get('solve', 0):.2f} | {r['recursion_other']:.2f} | {h[0]}/{h[24]}/{h[-1]} | {sum(r['buys']) / len(r['buys']):.1f} | "
          f"{r.get('id_cash', float('nan')):.1e} | {r.get('id_value', float('nan')):.1e} | {rep.get('cash_rel', float('nan')):.1e} | {r['retained']['stray_books']} | {r['retained']['peak_rss_mb']:.0f} |")
