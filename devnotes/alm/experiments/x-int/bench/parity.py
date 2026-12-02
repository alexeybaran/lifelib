"""Runtime parity (live == exported == compiled) and model-level no look-ahead, from the
pickles written by runcheck.py.  usage: python bench/parity.py live.pkl export.pkl [compiled.pkl]"""
import json
import pickle
import sys

import numpy as np

KEYS = ('cash', 'coll', 'value', 'liab_value', 'liab_sens', 'liab_pay')


def rel(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    scale = max(np.abs(a).max(), 1e-300)
    return float(np.abs(a - b).max() / scale)


def compare(x, y):
    out = {}
    for s in [k for k in x if isinstance(k, int)]:
        ox, oy = x[s]['out'], y[s]['out']
        d = {k: rel(ox[k], oy[k]) for k in KEYS}
        q = max(rel(ox['qty_last'][c], oy['qty_last'][c]) for c in ox['qty_last'])
        d['qty_last'] = q
        d['same_cohorts'] = sorted(ox['qty_last']) == sorted(oy['qty_last'])
        d['same_selections'] = all(a['rows'] == b['rows'] for a, b in zip(ox['decisions'], oy['decisions']))
        out[s] = d
    return out


def no_lookahead(res, base=0, stressed=9001, jump_node=30):
    """Every month whose close is before the jump must be identical on the two paths."""
    a, b = res[base]['out'], res[stressed]['out']
    last = jump_node - 2                     # month t closes at node t + 1 <= jump_node - 1
    ca, cb = a['cash'][1:last + 2], b['cash'][1:last + 2]
    same = bool(np.array_equal(ca, cb)) and bool(np.array_equal(a['coll'][1:last + 2], b['coll'][1:last + 2]))
    first_diff = next((t for t in range(len(a['cash']) - 1) if not np.array_equal(a['cash'][t + 1], b['cash'][t + 1])), None)
    return dict(identical_through_month=last, identical=same, first_month_that_differs=first_diff)


def main():
    files = sys.argv[1:]
    res = [pickle.load(open(f, 'rb')) for f in files]
    out = {'files': files}
    for i in range(1, len(res)):
        out[f'{files[0]} vs {files[i]}'] = compare(res[0], res[i])
    out['no_lookahead'] = [no_lookahead(r) for r in res]
    out['identities_and_replay'] = {f: {s: dict(r[s]['summary'], **{'replay_' + k: v for k, v in r[s]['replay'].items() if k != 'closing_cash'})
                                        for s in r if isinstance(s, int)} for f, r in zip(files, res)}
    print(json.dumps(out, indent=1, default=float))


if __name__ == '__main__':
    main()
