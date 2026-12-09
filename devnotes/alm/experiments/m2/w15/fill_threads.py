"""The opening fill in 1, 2, 4 threads (months split, the GIL released): the same table (digest)
and its time, on a fresh path item per fill: the base and ir_up (valued), spread (reused from the base).

usage: python fill_threads.py N [REPS]   -> results/fill_threads_<N>.json
"""
import json
import statistics
import sys
import time

import batch_w15 as B

HERE = B.HERE


def main(n, reps):
    inputs, books, steps = B.plan('A', n)
    rows = []
    for nth in (1, 2, 4):
        for rep in range(reps):
            X = B.Ctx('A', n, 0, False)          # nth 0: path_item leaves the fill to us
            X.attach(inputs, books)
            X.w14path.load_sec(X.w14path.LIAB14, X.w14path.BOOKS[14])
            rec = {}
            P0 = X.path_item(0, rec)
            a = time.perf_counter()
            X.kr.fill_open(P0.tb, nth)
            t_base = time.perf_counter() - a
            out = dict(nth=nth, rep=rep, base_s=t_base, base_digest=P0.tb.table_digest())
            for p, s in ((1, 'ir_up'), (3, 'spread')):
                P = X.path_item(p, {})
                a = time.perf_counter()
                X.kr.fill_open(P.tb, nth, -1, P0.tb if s == 'spread' else None)
                out[s + '_s'] = time.perf_counter() - a
                out[s + '_digest'] = P.tb.table_digest()
                X.release_path(p)
            X.release_path(0)                    # the compiled model is one per process
            rows.append(out)
            print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in out.items()
                              if 'digest' not in k}), flush=True)
            del X
    ref = rows[0]
    summ = {}
    for nth in (1, 2, 4):
        rr = [r for r in rows if r['nth'] == nth]
        summ[nth] = {k: dict(median=statistics.median(r[k] for r in rr), lo=min(r[k] for r in rr),
                             hi=max(r[k] for r in rr)) for k in ('base_s', 'ir_up_s', 'spread_s')}
        summ[nth]['same_tables'] = all(r[k] == ref[k] for r in rr for k in r if 'digest' in k)
    out = dict(n=n, reps=reps, rows=rows, summary=summ, loadavg=list(__import__('os').getloadavg()))
    (HERE / 'results' / f'fill_threads_{n}.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(summ))


if __name__ == '__main__':
    main(int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 3)
