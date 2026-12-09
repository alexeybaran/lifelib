"""Driver for callgrind on form K2 (compiled): path set-up and the opening fill (1 thread)
outside; then three runs, each in two regions between client requests (cgctl): the compiled
call ``Run[b].value(0)`` (opening and month 0) and then ``value(599)`` (months 1 .. 599): 'first' (b = the liability value b0: the first trial, pool rows valued
lazily), 'repeat' (b0 again through a new item: Run[b0 + 0.0 ...] is the same key, so the
second Bermuda amount 531,308.90 is used: an infeasible trial with funding), 'third' (the
seventh amount, 545,879.07).  Item creation is outside the regions.

usage: OPENBLAS_NUM_THREADS=1 valgrind --tool=callgrind --callgrind-out-file=OUT python cg2_run.py N
"""
import json, sys
from pathlib import Path
sys.path.insert(0, '/root/alm_build/m2/n1/cgctl')
import solve
import cgctl  # noqa: E402

n = int(sys.argv[1])
sys.setrecursionlimit(100000)
import nalm2
from simple_run import st
m = solve.load_n2()
path, spec, given = solve.load_given(n)
S = st.strategy_object(path, spec)
refs, tb = nalm2.path_arrays(path, spec, S)
nalm2.attach(m, refs, tb)
nalm2.fill(tb, 1)
B = json.load(open(Path(__file__).resolve().parent / 'results' / 'b_sequence.json'))
for b, name in ((B[0], 'first'), (B[1], 'repeat'), (B[6], 'third')):
    s = m.Run[float(b)]
    cgctl.zero()
    s.value(0)                      # the opening and month 0 (the item's first Cell calls)
    cgctl.dump(name + '_m0')
    s.value(599)                    # months 1 .. 599
    cgctl.dump(name + '_m1_599')
print('done', n)
