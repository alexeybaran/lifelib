"""Tables (markdown) from the raw JSONL of a results directory.  usage: summarize.py DIR"""
import json
import os
import sys

D = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'results', 'raw')


def rows(name):
    p = os.path.join(D, name)
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def ms(x, k='median'):
    return f"{x[k] * 1e3:.1f}"


out = []
L = rows('layers.jsonl')
if L:
    out += ['## Modelling layers on the X-OPT mandate (grouped sells; median of repeats, ms)', '',
            '| N held | M pool | library | build | solve call | total | total min | objective - layer | duals by name | user lines | model RSS MB | peak RSS MB |',
            '|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|']
    for r in L:
        d = r['obj_diff']
        out.append(f"| {r['N']} | {r['M']} | {r['lib']} | {ms(r['build'])} | {ms(r['solve'])} | "
                   f"{ms(r['total'])} | {ms(r['total'], 'min')} | {'-' if d is None else f'{d:.1e}'} | "
                   f"{r['n_duals']} ({', '.join(r['dual_names'][:2])}) | {r['user_lines']} | "
                   f"{r['model_rss_mb']:.0f} | {r['peak_rss_mb']:.0f} |")
    out.append('')
K = rows('decision.jsonl')
if K:
    ks = ['pool_eval', 'state', 'data', 'model', 'compile', 'solve', 'extract', 'apply', 'total']
    out += ['## One decision, phase by phase (median ms; fresh process, warm-up + repeats, core 0)', '',
            '| N | M | pricing k0 | sells | HiGHS | ' + ' | '.join(ks) + ' | total min | layer | rows | cols | buys | sells | rounds | identical | traced MB |',
            '|' + '---:|' * 3 + '---|---|' + '---:|' * (len(ks) + 2) + '---:|' * 5 + '---|---:|']
    for r in K:
        ph = r['phases']
        out.append(f"| {r['N']} | {r['M']} | {r['k0']} | {r['gran']} | {r['options']} | " +
                   ' | '.join(ms(ph[k]) for k in ks) + f" | {ms(ph['total'], 'min')} | {ms(ph['layer'])} | "
                   f"{r['rows']} | {r['cols']} | {r['n_buy']} | {r['n_sell']} | "
                   f"{r['pricing'].get('rounds', '-')} | {r['plans_identical']} | {r['decision_peak_traced_mb']:.0f} |")
    out.append('')
X = rows('extra.jsonl')
for r in X:
    if r['what'] == 'warm':
        out += [f"## Basis reuse (N={r['N']}, M={r['M']}): the same decision under a changed target", '',
                '| change | full LP cold ms | full LP warm ms | iters cold / warm | decision, pricing cold ms | decision, pricing warm ms | solve cold / warm ms | same plan (max diff) |',
                '|---|---:|---:|---|---:|---:|---|---|']
        for x in r['results']:
            out.append(f"| {x['change']} | {ms(x['cold'])} | {ms(x['warm'])} | {x['cold_iters']} / {x['warm_iters']} | "
                       f"{ms(x['decision_with_pricing'])} | {ms(x['decision_pricing_warm'])} | "
                       f"{x['pricing_cold_solve'] * 1e3:.1f} / {x['pricing_warm_solve'] * 1e3:.1f} | "
                       f"{x['pricing_warm_same_buys']} ({x['pricing_warm_max_diff']:.1e}) |")
        out.append('')
    elif r['what'] == 'parallel':
        out += [f"## Parallel decisions across scenarios (N={r['N']}, M={r['M']}, {r['decisions']} decisions, "
                f"BLAS threads {r.get('blas_threads', 'default')}; median s)", '',
                '| serial | 2 threads | 4 threads | 2 processes | 4 processes | same plans |', '|---:|---:|---:|---:|---:|---|',
                f"| {r['serial']['median']:.3f} | {r['threads2']['median']:.3f} | {r['threads4']['median']:.3f} | "
                f"{r['processes2']['median']:.3f} | {r['processes4']['median']:.3f} | {r['same_plans4']} |", '']
    elif r['what'] == 'prescreen':
        out += [f"## Pool pre-screening on terms (N={r['N']}, M={r['M']}; exact decision with pricing {ms(r['full'])} ms)", '',
                '| best K per currency x tenor x rating x kind | kept | screen ms (ahead, per path) | decision ms | loss, bp of liabilities |',
                '|---:|---:|---:|---:|---:|']
        for x in r['results']:
            out.append(f"| {x['K']} | {x['kept']} | {ms(x['screen'])} | {ms(x['decision'])} | {x['loss_bp']:.4f} |")
        out.append('')
R = rows('rules.jsonl')
if R:
    out += ['## Inner rule that sells versus the LP (same mandate; checker = the LP\'s named rows, per-unit sells)', '',
            '| N | M | cash | method | ms | objective | costs | KR gap (scaled) | % of liab. KR | rows violated | trades % of assets | buys | sells |',
            '|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|']
    for r in R:
        for x in r['results']:
            v = ', '.join(f'{k} {n}' for k, n in x['by_group'].items()) or 'none'
            out.append(f"| {r['N']} | {r['M']} | {r['cash_share']:.1%} | {x['method']} | {ms(x['time'])} | "
                       f"{x['objective']:.3f} | {x['parts']['cost']:.3f} | {x['kr_gap']:.0f} | "
                       f"{x['kr_gap_pct_liab_kr']:.1f} | {v} | {x['traded_pct']:.1f} | {x['n_buy']} | {x['n_sell']} |")
    out.append('')
P = rows('portfolio.jsonl')
if P:
    out += ['## Portfolio runs (live modelx, 600 months, 50 decisions)', '',
            '| N | M | method | sells | terms cached | wall s | decisions s | prepare / pool / state / layer / solve s | other recursion s | held d=1/25/50 | buys / sells per decision | funding months | id cash | id value | min holding | replay cash rel | replay units | stray books | peak RSS MB |',
            '|---:|---:|---|---|---|---:|---:|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in P:
        sp = r['decision_split']
        lay = sum(sp.get(k, 0.0) for k in ('data', 'model', 'compile', 'extract'))
        h = r['held_at_decisions']
        meth = r['method'] + (f" ({r['sale_mode']})" if r['method'] == 'rule' else '')
        out.append(f"| {r['N']} | {r['M']} | {meth} | {r['gran']} | {r.get('cache_terms', True)} | "
                   f"{r['wall']:.2f} | {r['decision_total']:.2f} | {sp['prepare']:.2f} / {sp['pool']:.2f} / "
                   f"{sp['state']:.2f} / {lay:.2f} / {sp['solve']:.2f} | {r['recursion_other']:.2f} | "
                   f"{h[0]}/{h[24]}/{h[-1]} | {sum(r['buys']) / 50:.1f} / {sum(r['sells_per_decision']) / 50:.0f} | "
                   f"{r['fund_months']} | {r['id_cash']:.1e} | {r['id_value']:.1e} | {r['min_cash_instrument_holding']:.1e} | "
                   f"{r['replay']['cash_rel']:.1e} | {r['replay']['units']:.0f} | {r['retained']['stray_books']} | "
                   f"{r['peak_rss_mb']:.0f} |")
    out.append('')
T = rows('runtimes.jsonl')
if T:
    out += ['## Runtimes (600 months, same model; parity in results/parity.txt)', '',
            '| N | M | runtime | wall s | decisions s |', '|---:|---:|---|---:|---:|']
    for r in T:
        out.append(f"| {r['N']} | {r['M']} | {r['runtime']} | {r['wall']:.2f} | {r['decisions']:.2f} |")
    out.append('')
print('\n'.join(out))
