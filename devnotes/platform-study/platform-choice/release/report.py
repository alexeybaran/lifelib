"""Recompute the release screen from retained process timings."""
from collections import defaultdict
import json
import math
from pathlib import Path
from statistics import median
import sys


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        key = (r['lang'],r['mode'],r['workers'])
        if r['policies'] != 11200:
            raise ValueError('wrong workload')
        for side in ('candidate','control'):
            cell = r[side]
            if (cell['strict_errors'] or cell['values'] != 16*495 or
                    not all(math.isfinite(x) and x > 0 for x in cell['runs']) or
                    cell['seconds'] != min(cell['runs'])):
                raise ValueError((key, side))
        groups[key].append(r)
    if set(groups) != {(l,m,w) for l in ('cs','jl') for m in ('cpu','recursive') for w in (1,4)}:
        raise ValueError('incomplete matrix')
    for key, group in sorted(groups.items()):
        orders = [r['order'] for r in group]
        if (len(group) < 2 or sorted(r['pair'] for r in group) != list(range(len(group))) or
                orders.count(['candidate','control'])*2 != len(group) or
                orders.count(['control','candidate'])*2 != len(group)):
            raise ValueError(('unbalanced pairs', key))
        def rate(side):
            return 11200/median(r[side]['seconds'] for r in group)
        paired = [r['control']['seconds']/r['candidate']['seconds'] for r in group]
        yield (*key, rate('control'), rate('candidate'), rate('candidate')/rate('control'), min(paired), max(paired))


if __name__ == '__main__':
    source = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent/'evidence/pairs.jsonl'
    ok = True
    print('| Platform | Mode | Workers | Handover/s | Native/s | Recovery | Pair range |')
    print('|---|---|---:|---:|---:|---:|---:|')
    for lang,mode,w,a,b,r,lo,hi in summarize(map(json.loads,source.read_text().splitlines())):
        label = 'C#' if lang == 'cs' else 'Julia'
        kind = 'Loop' if mode == 'cpu' else 'Recursive'
        print(f'| {label} | {kind} | {w} | {a:,.0f} | {b:,.0f} | {r:.1%} | {lo:.1%}–{hi:.1%} |')
        ok &= r >= .90
    sys.exit(0 if ok else 1)
