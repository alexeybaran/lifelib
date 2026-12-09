"""W1 timing of the compiled model on one tape, one process (the campaign runs 5 per tape).

usage: python time_w1.py TAPE [--tag TAG] [--plain]
In one process: the path-and-tape table (``nalm_w1.path_tab``, parts timed); then on the
compiled model (W1_BUILD):
  first   Run[0.0].value(T - 1): the first run on the path (the value table filled lazily);
  repeat  Run[1.0].value(T - 1): a second run on the same path (table hits);
  permonth Run[2.0].value(t) for t = 0 .. T - 1 one by one (repeat), seconds and rows per month
           (one Python call per month from this driver: the scaling series only);
  first_pm reset_table(), then Run[3.0] month by month (a first run again, per month);
parts per run from the kernel's clocks (valuation = the table's seconds; receipts and margin;
decisions and funding; book update; month layer = the rest: the compiled Cells and calls);
instrument-months held (rows with units before the month's trades, per month, summed);
memory: the value table's bytes, each book's bytes, the process RSS before and after.
Appends a JSON line to results/timing.jsonl.
"""
import json, os, resource, sys, time
from pathlib import Path

import wenv  # noqa: F401
import nalm_w1 as nw

HERE = Path(__file__).resolve().parent
BUILD = Path(os.environ.get('W1_BUILD', '/root/alm_build/m2/w1/cybuild'))
_pc = time.perf_counter


def rss():
    with open('/proc/self/statm') as f:
        return int(f.read().split()[1]) * os.sysconf('SC_PAGE_SIZE')


def run_once(s, tb, T):
    v0 = tb.t_val
    a = _pc()
    s.value(T - 1)
    w = _pc() - a
    bk = s.bk
    p = bk.parts()
    val = tb.t_val - v0
    kern = val + sum(p.values())
    return dict(wall=w, valuation=val, **p, month_layer=w - kern, held_months=bk.held_months,
                book_bytes=bk.nbytes(), ns_per_held_month=w / max(bk.held_months, 1) * 1e9)


def per_month(s, T):
    out = []
    for t in range(T):
        a = _pc()
        s.value(t)
        out.append((_pc() - a, s.rows(t), s.held(t)))
    return out


def main(tape, tag, plain):
    sys.setrecursionlimit(100000)
    r0 = rss()
    rec = nw.load_tape(tape)
    meta = rec['meta']
    a = _pc()
    path = nw.open_path(meta['run'], meta['n'])
    t_path = _pc() - a
    parts = {}
    refs, tb = nw.path_tab(path, rec, parts)
    kr = nw.kernel()
    kr.set_plain(1 if plain else 0)
    sys.path.insert(0, str(BUILD / 'cy'))
    import NW1_nomx_cy
    m = NW1_nomx_cy.mx_model
    nw.attach(m, refs, tb)
    del rec
    T = meta['T']
    r1 = rss()
    first = run_once(m.Run[0.0], tb, T)
    r2 = rss()
    repeat = run_once(m.Run[1.0], tb, T)
    r3 = rss()
    pm = per_month(m.Run[2.0], T)
    tb.reset_table()
    pm1 = per_month(m.Run[3.0], T)
    v0 = [m.Run[0.0].value(t) for t in range(T)]
    same = {str(b): [m.Run[b].value(t) for t in range(T)] == v0 for b in (1.0, 2.0, 3.0)}
    out = dict(tape=tape, tag=tag, plain=int(bool(plain)), n=meta['n'], T=T,
               setup=dict(open_path=t_path, **parts), first=first, repeat=repeat,
               table_bytes=tb.table_bytes(), rows_valued=tb.n_valued,
               rss=dict(start=r0, after_setup=r1, after_first=r2, after_repeat=r3,
                        maxrss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
               permonth_repeat=pm, permonth_first=pm1, runs_equal_first=same,
               cpu=os.sched_getaffinity(0) and sorted(os.sched_getaffinity(0)))
    with open(HERE / 'results' / 'timing.jsonl', 'a') as f:
        f.write(json.dumps(out) + '\n')
    print(tape, tag, 'first %.3f s repeat %.3f s' % (first['wall'], repeat['wall']),
          'ns/held-month first %.1f repeat %.1f' % (first['ns_per_held_month'],
                                                     repeat['ns_per_held_month']))


if __name__ == '__main__':
    a = sys.argv[1:]
    tag = a[a.index('--tag') + 1] if '--tag' in a else 'dev'
    main(a[0], tag, '--plain' in a)
