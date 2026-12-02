"""New layer against X-OPT2's, one cold decision, in fresh processes that alternate
(new, xopt2, xopt2, new, new, xopt2, ...), so that machine drift and order effects fall on
both alike.  Each process: bench_decision.py (one warm-up, 7 repeats).  Reports, per layer, the
median over processes of the per-process medians and the min of mins, per phase, with the LP
size and simplex iterations (identical LPs must take identical iterations).
Usage: bench_ab.py N M K0 [pairs]"""
import json
import os
import statistics
import subprocess
import sys
import tempfile

from common import emit, HERE

N, M, K0 = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
PAIRS = int(sys.argv[4]) if len(sys.argv) > 4 else 5
order = []
for i in range(PAIRS):
    order += ['new', 'xopt2'] if i % 2 == 0 else ['xopt2', 'new']
recs = {'new': [], 'xopt2': []}
with tempfile.TemporaryDirectory() as tmp:
    env = dict(os.environ, XOPT4_RAW=tmp)
    for layer in order:
        subprocess.run(['taskset', '-c', '0', sys.executable, '-W', 'ignore',
                        os.path.join(HERE, 'bench_decision.py'), str(N), str(M), str(K0), layer,
                        '7'], env=env, check=True, capture_output=True)
        with open(os.path.join(tmp, 'decision.jsonl')) as f:
            recs[layer].append(json.loads(f.readlines()[-1]))
out = dict(N=N, M=M, k0=K0, pairs=PAIRS, order=order)
for layer, rs in recs.items():
    phases = {}
    for k in rs[0]['phases_ms']:
        phases[k] = dict(median=statistics.median(r['phases_ms'][k]['median'] for r in rs),
                         min=min(r['phases_ms'][k]['min'] for r in rs))
    out[layer] = dict(phases_ms=phases, rows=rs[0]['rows'], cols=rs[0]['cols'],
                      nnz=rs[0]['nnz'], iters=sorted({r['iters']['simplex'] for r in rs}),
                      objective=rs[0]['objective'],
                      per_process_total_median=[round(r['phases_ms']['total']['median'], 2)
                                                for r in rs])
out['ratio_median'] = out['new']['phases_ms']['total']['median'] / \
    out['xopt2']['phases_ms']['total']['median']
out['ratio_min'] = out['new']['phases_ms']['total']['min'] / out['xopt2']['phases_ms']['total']['min']
emit('ab.jsonl', out)
