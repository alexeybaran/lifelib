"""X1, A2s: memory of the monthly loop at 120, 300 and 600 months, and rows over time.

usage: /root/.venv-alm/bin/python memory_a2s.py RUN N [--emit none|full]   (one process per N)
Appends one JSON line to results/memory_a2s.jsonl; with N = 600 also writes
results/rows_over_time_<RUN>.json (per month: cohorts held, package rows held, rows with nonzero
units, live rows (nonzero and not yet past their last payment), rows valued).

Memory: tracemalloc peak during the loop (numpy allocations included), what the loop retains at
the end (traced: allocations made in the loop and still alive -- the carry's new cohorts), the
carry's receipts tables and book arrays (all cohorts, including the opening one allocated
before the loop), and the process peak RSS before and after the loop. Captured plans replayed;
month inputs streamed (built as the loop reaches them, dropped after; ``--prebuilt`` keeps all
N contexts, as time_a2s.py does: a context caches per-curve tables on first use, so prebuilt
contexts grow with N); pools attached before the loop.
"""
import json
import resource
import sys
import tracemalloc
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
import env  # noqa: E402
env.setup()
import numpy as np  # noqa: E402
import step as st  # noqa: E402
from identity import setup_run  # noqa: E402


def _nbytes(o, seen=None):
    """Bytes of the numpy arrays reachable from a book's attributes (one level of dicts)."""
    n = 0
    for v in vars(o).values():
        if isinstance(v, np.ndarray):
            n += v.nbytes
        elif isinstance(v, dict):
            n += sum(x.nbytes for x in v.values() if isinstance(x, np.ndarray))
    return n


def main():
    a = sys.argv[1:]
    run = int(a[0]) if a[0].isdigit() else a[0]
    N = int(a[1])
    emit = a[a.index('--emit') + 1] if '--emit' in a else 'none'
    path, spec, S, P, strat = setup_run(env.CAPTURE, run, 'replay')
    months = list(path.cap.months)[:N]
    lazy = '--prebuilt' not in a

    def stream():
        # month inputs built as the loop reaches them and dropped after: a context caches
        # per-curve tables on first use (about 0.7 MB a month on W1), which is path-level input,
        # not the loop's state
        for t in months:
            yield path.month_inputs(t, spec)
            path._ctx.pop(t, None)
    mis = stream() if lazy else [path.month_inputs(t, spec) for t in months]
    for dm in path.cap.manifest['decisions']:
        if dm in set(months):
            path.pool(dm)
    c0, _ = st.opening_carry(path, spec, P)
    rows = []

    def keep(t, em):
        pass

    def emit_rows(M):
        date = M.ctx_date
        r = dict(t=M.t, cohorts=len(M.qty), rows=0, nonzero=0, live=0)
        for d, u in M.qty.items():
            b = M.books[d]
            r['rows'] += int(b.npkg)
            nz = u != 0
            r['nonzero'] += int(nz.sum())
            r['live'] += int((nz & (b.book.pk_last_pay > date)).sum())
        rows.append(r)
        return None
    full = []
    if emit == 'full':
        P.emit = None
        keep = lambda t, em: full.append(em)     # noqa: E731
    elif N == 600:
        P.emit = emit_rows
    else:
        P.emit = st.emit_none
    _step = st.step

    def step(c, mi, P_, s):
        nv = st.KERNEL.rows_values
        c2, em = _step(c, mi, P_, s)
        if rows and rows[-1]['t'] == mi.t:
            rows[-1]['valued'] = st.KERNEL.rows_values - nv
        return c2, em
    st.step = step

    def _date(M):
        return path.ctx(M.t).date
    st.Month.ctx_date = property(_date)

    rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    tracemalloc.start()
    base = tracemalloc.get_traced_memory()[0]
    carry, _, _ = st.run_loop(c0, mis, P, strat, keep=keep)
    cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    res = dict(run=run, months=N, emit=emit, month_inputs='streamed' if lazy else 'prebuilt', loop_peak_mb=(peak - base) / 2**20,
               end_retained_mb=(cur - base) / 2**20,
               held_cohorts_end=len(carry.qty),
               carry_receipts_tables_mb=sum(r.nbytes for r in carry.R.values()) / 2**20,
               carry_book_arrays_mb=sum(_nbytes(carry.books[d].book) for d in carry.qty) / 2**20,
               held_rows_end=int(sum(carry.books[d].npkg for d in carry.qty)),
               maxrss_before_mb=rss0 / 1024,
               maxrss_after_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
    with open(HERE / 'results' / 'memory_a2s.jsonl', 'a') as f:
        f.write(json.dumps(res) + '\n')
    print(json.dumps(res))
    if rows:
        (HERE / 'results' / f'rows_over_time_{run}.json').write_text(json.dumps(rows))
        tot = {k: sum(r[k] for r in rows) for k in ('rows', 'nonzero', 'live', 'valued')}
        print(json.dumps(dict(totals=tot, first=rows[0], last=rows[-1])))


if __name__ == '__main__':
    main()
