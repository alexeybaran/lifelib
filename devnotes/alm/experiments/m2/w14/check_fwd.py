"""W14 forward-start check on the compiled model: an inner run started from the outer run's state
at month v with b = 0 (lam = 1) reproduces the outer run's months v .. 599 bit for bit.

Inner kinds: 'share' (the outer's path item and value table, a new run item started at v) and
'copy' (a new path item: the same market regenerated as plain arrays, contexts rebuilt from v,
its own value table filled from v - 1, its own liability item).  Also a generated outer path.
usage: python check_fwd.py N    -> results/check_fwd_<N>.json
"""
import json
import sys
import time
import batch_w14 as B

N = int(sys.argv[1]) if len(sys.argv) > 1 else 100
DATES = (12, 60, 120)


def plan():
    inputs = {0: dict(book=0, liab='sec14s'), 1: dict(book=0, liab='cap', scen=dict(gen=dict(seed=1)))}
    books = {0: dict(capture=None, run=0, n=N, T=600)}
    cases, key = [], 10
    for v in DATES:
        inputs[key] = dict(share=0, start=(0, 0.0, v))
        cases.append((key, 0, v, 'share'))
        inputs[key + 1] = dict(book=0, liab='sec14s', scen=dict(copy=True, v_from=v), start=(0, 0.0, v))
        cases.append((key + 1, 0, v, 'copy'))
        key += 2
    inputs[key] = dict(share=1, start=(1, 0.0, 60))
    cases.append((key, 1, 60, 'share (generated outer)'))
    return inputs, books, cases


def main():
    X = B.Ctx('chk', N, 1, False)
    inputs, books, cases = plan()
    X.attach(inputs, books)
    X.w14path.load_sec(X.w14path.LIAB14, X.w14path.BOOKS[14])
    m = X.m
    outs = {}
    for o in (0, 1):
        rec = {}
        X.outer(o, rec)
        outs[o] = m.Run[o, 0.0]
    rows = []
    for p, o, v, kind in cases:
        rec = {}
        a = time.perf_counter()
        P = X.path_item(p, rec, fill_from=v - 1)
        R = m.Run[p, 0.0]
        R.value(599)
        wall = time.perf_counter() - a
        R0 = outs[o]
        bad, first = 0, -1
        for t in range(v, 600):
            x = (R0.cash_rep(t), R0.value(t), R0.cash(0, t), R0.cash(1, t),
                 *[R0.coll(n, t) for n in range(3)])
            y = (R.cash_rep(t), R.value(t), R.cash(0, t), R.cash(1, t),
                 *[R.coll(n, t) for n in range(3)])
            if x != y:
                bad += 1
                first = t if first < 0 else first
        vs, vb = float(P.v_start()), float(P.v_base)
        rows.append(dict(path=p, outer=o, v=v, kind=kind, months=600 - v, months_differing=bad,
                         first_differing=first, lam=float(R.lam), v_start=vs, v_base=vb,
                         v_start_equal_v_base=vs == vb, inner_s=wall,
                         path_item_s=rec['path_item_s'], fill_s=rec['fill_s'],
                         fill_rows=rec['fill_rows']))
        print(json.dumps(rows[-1]), flush=True)
    out = dict(n=N, all_equal=all(r['months_differing'] == 0 for r in rows), rows=rows)
    with open(B.HERE / 'results' / f'check_fwd_{N}.json', 'w') as f:
        json.dump(out, f, indent=1)
    print('all_equal', out['all_equal'])


if __name__ == '__main__':
    main()
