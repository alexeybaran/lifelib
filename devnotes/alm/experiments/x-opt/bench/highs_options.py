"""HiGHS option sweep on one decision LP (results/raw/highs_options_N5000_M10000.txt).
Usage: highs_options.py N M   (PDLP takes ~100 s at N=5,000, M=10,000)"""
import os, sys, time; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, highspy
import optlib
from optlib.solve import highs_solve, _clip
from optlib.problem import build
from xo import gen
N, M = int(sys.argv[1]), int(sys.argv[2])
inst = gen.Instance(N=N, M=M, ncur=2, B=12)
st = inst.state(); ca = inst.cands(); lt = inst.target(); mk = inst.mkt()
md = optlib.default_mandate(carry_weight=0.2)
lp, lay = build(md, st, ca, lt, mk); arr = lp.arrays(); A = lp.matrix()
def run(opts):
    h = highspy.Highs(); h.setOptionValue('output_flag', False); h.setOptionValue('threads', 1)
    for k, v in opts.items(): h.setOptionValue(k, v)
    t0 = time.perf_counter()
    h.passModel(int(A.shape[1]), int(A.shape[0]), int(A.nnz), 1, 1, 0.0, _clip(arr['cost']), _clip(arr['col_lb']), _clip(arr['col_ub']), _clip(arr['row_lo']), _clip(arr['row_hi']), A.indptr[:-1].astype(np.int32), A.indices.astype(np.int32), A.data, np.zeros(A.shape[1], np.int32))
    t1 = time.perf_counter(); h.run(); t2 = time.perf_counter()
    info = h.getInfo()
    return t1 - t0, t2 - t1, info.simplex_iteration_count, info.objective_function_value, h.getModelStatus()
for opts in [{}, {'presolve': 'off'}, {'simplex_strategy': 1}, {'simplex_strategy': 4}, {'presolve': 'off', 'simplex_strategy': 4}, {'simplex_scale_strategy': 0}, {'presolve':'off', 'simplex_scale_strategy': 0},
             {'solver': 'ipm'}, {'solver': 'ipm', 'run_crossover': 'off'}, {'solver': 'pdlp'}]:
    r = [run(opts) for _ in range(3)]
    print(opts, 'pass %.4f run %.4f' % (min(x[0] for x in r), min(x[1] for x in r)), r[0][2:])
