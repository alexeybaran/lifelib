"""What the opening fill values that a valuation never reads: each valuation run twice, with the
fill (``fill_open``, then the solve's lazy valuation of anything else) and without it (every
row-month valued lazily when a trial first reads it).  The lazy count is what the valuation
reads; if it equals the fill's rows plus the rows the filled run still valued lazily, every
filled row-month is read.

usage: python fill_read.py WL N   -> results/fill_read_<WL>_<N>.json
"""
import json
import subprocess
import sys

import batch_w15 as B

HERE = B.HERE


def run(wl, n, nth, only):
    inputs, books, steps = B.plan(wl, n)
    steps = B.only(steps, only)
    X = B.Ctx(wl, n, nth, False)
    X.attach(inputs, books)
    X.w14path.load_sec(X.w14path.LIAB14, X.w14path.BOOKS[14])
    out = {}
    for st in steps:
        if st[0] == 'outer':
            X.outer(st[1], {})
        else:
            _, vid, p, s, v, bid = st
            rec = {}
            X.valuation(vid, p, s, v, bid, rec)
            tb = X.m.Path[p].tb
            out = dict(fill_rows=rec['fill_rows'], fill_copied=rec.get('fill_copied'),
                       valued_total=tb.n_valued, x=rec['x_hex'])
    return out


def child(wl, n, nth, vid):
    """One run in its own process (the compiled model is one per process)."""
    run_ = subprocess.run([sys.executable, __file__, 'one', wl, str(n), str(nth), vid],
                          capture_output=True, text=True, cwd=HERE)
    line = [x for x in run_.stdout.splitlines() if x.startswith('ONE ')]
    if not line:
        raise SystemExit(run_.stderr[-3000:])
    return json.loads(line[-1][4:])


def main(wl, n):
    ids = dict(A=('A:base', 'A:ir_up', 'A:spread'), B=('B:o0:v60:spread', 'B:o0:v120:fx'))[wl]
    rows = []
    for vid in ids:
        f = child(wl, n, 1, vid)
        z = child(wl, n, 0, vid)
        lazy_after_fill = f['valued_total'] - f['fill_rows']
        rows.append(dict(id=vid, filled=f['fill_rows'], copied=f['fill_copied'],
                         lazy_after_fill=lazy_after_fill, lazy_only=z['valued_total'],
                         unread=f['fill_rows'] + lazy_after_fill - z['valued_total'],
                         same_x=f['x'] == z['x']))
        print(json.dumps(rows[-1]), flush=True)
    (HERE / 'results' / f'fill_read_{wl}_{n}.json').write_text(json.dumps(rows, indent=1))


if __name__ == '__main__':
    if sys.argv[1] == 'one':
        print('ONE ' + json.dumps(run(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])))
    else:
        main(sys.argv[1], int(sys.argv[2]))
