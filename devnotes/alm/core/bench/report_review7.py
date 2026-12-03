"""The seventh check's fixture tables, printed from results/seventh_check/ (bench/rule_gaps.py on
a50f502 and on this tree): the key-rate gap the rule leaves beyond the band, by run and cause,
and the decisions the review named.  usage: python bench/report_review7.py"""
import collections
import json
from pathlib import Path

R = Path(__file__).resolve().parent.parent / 'results' / 'seventh_check'


def _ld(name):
    # rule decisions only (eighth check m-7: run 19's LP decisions after its first were counted)
    return {(d['s'], d['run'], d['t']): d for d in map(json.loads, open(R / name))
            if d.get('mode') is not None}


def main():
    b, a = _ld('gaps_a50f502.jsonl'), _ld('gaps_after.jsonl')
    print('| run | setting | gap left, a50f502 | now | of which ladder / notional / no swap / '
          'margin room / other | purchases held back | turnover (sum of shares) a50f502 / now |')
    print('|---|---|---|---|---|---|---|')
    runs = sorted({k[1] for k in a})
    for r in runs:
        ks = [k for k in a if k[1] == r]
        cause = collections.Counter()
        for k in ks:
            for key, v in a[k]['gap_left'].items():
                cause[a[k]['gap_cause'][key]] += v
        print(f"| {r} | {a[ks[0]]['mode']} | {sum(b[k]['gap_left_sum'] for k in ks):,.0f} | "
              f"{sum(a[k]['gap_left_sum'] for k in ks):,.0f} | "
              + ' / '.join(f"{cause.get(c, 0.0):,.0f}" for c in
                           ('ladder', 'notional', 'no swap', 'margin room', 'other'))
              + f" | {sum(a[k]['purchases_held_back'] for k in ks):,.0f} | "
              f"{sum(b[k]['turnover_share'] for k in ks):.4f} / "
              f"{sum(a[k]['turnover_share'] for k in ks):.4f} |")
    tb = sum(x['gap_left_sum'] for x in b.values())
    ta = sum(x['gap_left_sum'] for x in a.values())
    print(f'\nAll {len(a)} rule decisions (paths 0, 1, 9003, 9004): {tb:,.0f} -> {ta:,.0f}.')
    worse = [k for k in a if a[k]['gap_left_sum'] > b[k]['gap_left_sum'] + 1.0]
    unexpl = [k for k in worse
              if sum(v for key, v in a[k]['gap_left'].items()
                     if a[k]['gap_cause'][key] not in ('ladder', 'notional'))
              > b[k]['gap_left_sum'] + 1.0]
    kept = [k for k, d in a.items()
            if 'margin room' in d['gap_cause'].values() and d['bond_purchases_kept'] > 1e-9]
    print(f'Decisions with more gap than at a50f502: {len(worse)}; of them beyond what the ladder '
          f'or the notional limit holds: {len(unexpl)}.  Decisions leaving a gap for the margin '
          f'room while keeping bond purchases: {len(kept)}.')
    ls = [d['ladder_short'] for d in a.values()]
    print(f'Ladder left short (rule measure): {sum(x > 1e-6 for x in ls)} decisions, '
          f'sum {sum(ls):,.1f}, worst {max(ls):,.1f}.\n')
    print('Month 11 (same inputs as at a50f502), gap left -- a50f502 / f23970d (as the review gives it) / now '
          '(by cause), purchases held back:\n')
    print('| path | run | a50f502 | f23970d | now | causes | held back |')
    print('|---|---|---|---|---|---|---|')
    # f23970d as the seventh review gives it for path 0 (9003 and 9004 share it), and path 1
    # as the eighth review measured it (eighth check m-7: path 0's were copied to path 1)
    rev = {0: {15: 2312563, 24: 3396672, 38: 425472},
           1: {15: 2457048, 24: 3435472, 38: 326335}}
    for s in (0, 1, 9003, 9004):
        for r in (15, 24, 38):
            k = (s, r, 11)
            d = a[k]
            print(f"| {s} | {r} | {b[k]['gap_left_sum']:,.0f} | "
                  f"{rev[1 if s == 1 else 0][r]:,.0f} | {d['gap_left_sum']:,.0f} | "
                  + (', '.join(f"{key} {v:,.0f} ({d['gap_cause'][key]})"
                               for key, v in d['gap_left'].items()) or '--')
                  + f" | {d['purchases_held_back']:,.0f} |")


if __name__ == '__main__':
    main()
