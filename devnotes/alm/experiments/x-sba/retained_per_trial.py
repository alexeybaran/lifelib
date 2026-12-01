"""What one solver iterate leaves behind: Python heap retained per Trial.collect result.

    python retained_per_trial.py --runtime live|export [--n 200]

Path data is prepared first; then n trials on one path; tracemalloc's current size after
gc is compared between 10 and n trials.  Also counts trace-graph edges in live modelx.
"""
import argparse
import gc
import json
import os
import sys
import tracemalloc

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--runtime', default='live')
    ap.add_argument('--n', type=int, default=200)
    ap.add_argument('--n-bonds', type=int, default=500)
    ap.add_argument('--out')
    a = ap.parse_args()
    strat, params = build.case_params('cert_kink', a.n_bonds)
    m = build.load(a.runtime, params)
    p = m.Path[0]
    p.unit_receipts(), p.liab(), p.cash_growth(), p.borrow_growth(), p.deflator()
    m.Data.book(), m.Data.v0(), m.Data.order()
    pv = p.pv_liab()
    tracemalloc.start()
    sizes = {}
    edges = {}
    for j in range(a.n):
        m.Trial.collect(0, pv * (0.9 + 0.2 * j / a.n), strat).sum.min_liq
        if j + 1 in (10, a.n):
            gc.collect()
            sizes[j + 1] = tracemalloc.get_traced_memory()[0]
            if hasattr(m, '_impl'):
                g = m._impl.tracegraph
                edges[j + 1] = {'tracegraph_nodes': g.number_of_nodes(),
                                'tracegraph_edges': g.number_of_edges(),
                                'refgraph_edges': m._impl.refgraph.number_of_edges()}
    per = (sizes[a.n] - sizes[10]) / (a.n - 10)
    out = {'runtime': a.runtime, 'n_bonds': a.n_bonds, 'traced_bytes': sizes,
           'bytes_per_iterate': per, 'graph': edges}
    s = json.dumps(out, indent=1)
    if a.out:
        open(a.out, 'w').write(s)
    print(s)


if __name__ == '__main__':
    main()
