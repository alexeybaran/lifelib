"""Summaries of the W1 raw results (results/*.json, *.jsonl) as the RECORD's tables.
usage: python summ_w1.py [TAG]   -> results/summary_TAG.json, prints markdown tables"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
R = HERE / 'results'
TAPES = ('0_replay_5000', 'run2_replay_5000', 'run2x_replay_5000', 'run3_replay_5000',
         'run4_replay_5000', 'runberm_replay_5000', 'runenc_replay_5000', 'rungm_replay_5000',
         '0_rule_5000', '0_fixed_5000', '0_fixedm_5000', '0_rule_100', '0_fixed_100',
         '0_fixedm_100')


def med(xs):
    xs = sorted(xs)
    return dict(median=float(np.median(xs)), lo=float(xs[0]), hi=float(xs[-1]), n=len(xs))


def proof():
    out = {}
    for t in TAPES:
        row = {}
        for k in ('live', 'nomx', 'cy'):
            f = R / f'check_{t}_{k}.json'
            if f.exists():
                o = json.loads(f.read_text())
                row[k] = o['bit_equal']
        f = R / f'check_{t}_live_plain.json'
        if f.exists():
            o = json.loads(f.read_text())
            bm = {k: np.array(v) for k, v in o['rel_by_month'].items()}
            row['plain'] = dict(
                value_max=float(bm['value'].max()), value_median=float(np.median(bm['value'])),
                cash_max=float(bm['cash'].max()), coll_max=float(bm['coll'].max()),
                class_max=float(bm['class_value'].max()),
                order_months=o['bad'].get('order', 0), holdings_bad=o['holdings']['bad'],
                kind_months=o['bad'].get('kind', 0))
        out[t] = row
    return out


def timing(tag):
    rows = [json.loads(l) for l in open(R / 'timing.jsonl')]
    out = {}
    for t in TAPES:
        for tg in (tag, tag + '_plain'):
            rs = [r for r in rows if r['tape'] == t and r['tag'] == tg]
            if not rs:
                continue
            d = {}
            for run in ('first', 'repeat'):
                d[run] = {k: med([r[run][k] for r in rs]) for k in (
                    'wall', 'valuation', 'receipts_margin', 'decisions_funding', 'book_update',
                    'month_layer', 'ns_per_held_month')}
                d[run]['held_months'] = rs[0][run]['held_months']
                d[run]['book_bytes'] = rs[0][run]['book_bytes']
            d['setup_total'] = med([r['setup']['total'] + r['setup']['open_path'] for r in rs])
            d['table_bytes'] = rs[0]['table_bytes']
            d['rows_valued'] = rs[0]['rows_valued']
            d['rss_mb'] = {k: med([r['rss'][k] / 1e6 for r in rs]) for k in (
                'after_setup', 'after_first', 'after_repeat')}
            d['maxrss_mb'] = med([r['rss']['maxrss_kb'] / 1e3 for r in rs])
            # scaling: per-month seconds against rows held (repeat run, first run)
            sc = {}
            for key in ('permonth_repeat', 'permonth_first'):
                a = np.array([[m[0] for m in r[key]] for r in rs])        # [proc, month]
                held = np.array([m[2] for m in rs[0][key]])
                rows_ = np.array([m[1] for m in rs[0][key]])
                pm = np.median(a, axis=0)
                bins = []
                for lo, hi in ((0, 2500), (2500, 5000), (5000, 7500), (7500, 10000),
                               (10000, 15000), (15000, 20000), (20000, 25000), (25000, 31000)):
                    sel = (rows_ >= lo) & (rows_ < hi)
                    if sel.sum():
                        bins.append(dict(rows=[lo, hi], months=int(sel.sum()),
                                         us_per_month=float(np.median(pm[sel]) * 1e6),
                                         held=float(np.median(held[sel])),
                                         ns_per_held=float(np.median(pm[sel] / np.maximum(held[sel], 1)) * 1e9)))
                sc[key] = bins
            d['scaling'] = sc
            out[f'{t}{"_plain" if tg.endswith("_plain") else ""}'] = d
    st = [json.loads(l) for l in open(R / 'timing_step.jsonl')] if (R / 'timing_step.jsonl').exists() else []
    out['step'] = {r: med([x['loop_s'] for x in st if x['run'] == r and x['tag'] == tag])
                   for r in sorted({x['run'] for x in st if x['tag'] == tag})}
    return out


def main(tag='c1'):
    s = dict(proof=proof(), timing=timing(tag), lines=json.loads((R / 'lines.json').read_text()))
    (R / f'summary_{tag}.json').write_text(json.dumps(s, indent=1))
    print('| tape | live | exported | compiled | plain: value max | plain: value median | order months |')
    for t, r in s['proof'].items():
        p = r.get('plain', {})
        print(f"| {t} | {r.get('live')} | {r.get('nomx')} | {r.get('cy')} | "
              f"{p.get('value_max', float('nan')):.1e} | {p.get('value_median', float('nan')):.1e} | {p.get('order_months')} |")
    print()
    print('| tape | first s | repeat s | val | rec+margin | dec+fund | update | month layer | ns/held-month first | repeat | table MB | book MB | RSS MB |')
    for t, d in s['timing'].items():
        if t == 'step':
            continue
        f, r = d['first'], d['repeat']
        print(f"| {t} | {f['wall']['median']:.3f} ({f['wall']['lo']:.3f}-{f['wall']['hi']:.3f}) | "
              f"{r['wall']['median']:.3f} ({r['wall']['lo']:.3f}-{r['wall']['hi']:.3f}) | "
              f"{f['valuation']['median']:.3f} | {f['receipts_margin']['median']:.3f}/{r['receipts_margin']['median']:.3f} | "
              f"{f['decisions_funding']['median']:.4f}/{r['decisions_funding']['median']:.4f} | "
              f"{f['book_update']['median']:.3f}/{r['book_update']['median']:.3f} | "
              f"{f['month_layer']['median']:.4f}/{r['month_layer']['median']:.4f} | "
              f"{f['ns_per_held_month']['median']:.0f} | {r['ns_per_held_month']['median']:.1f} | "
              f"{d['table_bytes'] / 1e6:.0f} | {r['book_bytes'] / 1e6:.1f} | {d['maxrss_mb']['median']:.0f} |")
    print('step', s['timing'].get('step'))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'c1')
