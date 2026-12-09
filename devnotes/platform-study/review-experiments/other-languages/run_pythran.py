"""Usage: python run_pythran.py BUILD_DIR N S T [engine_output.bin]"""
import sys, time
import numpy as np
sys.path.insert(0, sys.argv[1])
sys.path.insert(0, __file__.rsplit("/", 2)[0] + "/backends")
import liab_seq_pythran as k
from graph import data, compare
N, S, T = (int(x) for x in sys.argv[2:5])
cols, rates = data(N, S, T)
a = [cols[c] for c in ("av0", "guar", "sc0", "qx", "lapse0")]
best = 1e9
for _ in range(3):
    t0 = time.perf_counter()
    res = [k.scenario(*a, rates[s], T) for s in range(S)]
    best = min(best, time.perf_counter() - t0)
print(f"liab-seq-pythran N={N} S={S} T={T} threads=1 compute_s={best:.4f} ns_per_variable_value={best * 1e9 / (N * S * T * 19):.3f}")
if len(sys.argv) > 5:
    compare(np.array([[r[0][1:] for r in res], [r[1][1:] for r in res]]), sys.argv[5])
