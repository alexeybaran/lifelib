import sys, time
sys.setrecursionlimit(20000)
from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import compiled
folder = sys.argv[1]
t = time.perf_counter()
print('build seconds', compiled.build(folder), flush=True)
