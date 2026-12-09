"""Driver for callgrind on a compiled W6 form: path set-up and the opening fill (1 thread)
outside; then two runs (Run[0.0] first run on the path, Run[ratio * liab0] a repeat, the same
amount), each in two regions between client requests (N1's cgctl): ``value(0)`` (opening and
month 0, the item's first Cell calls) and ``value(599)`` (months 1 .. 599).  Item creation is
outside the regions.
usage: OPENBLAS_NUM_THREADS=1 valgrind --tool=callgrind --callgrind-out-file=OUT python cg_run.py FORM N
"""
import sys
sys.path.insert(0, '/root/alm_build/m2/n1/cgctl')
import check
import cgctl  # noqa: E402
import w6alm

form, n = sys.argv[1], int(sys.argv[2])
m, refs, tb = check.load(form, 'cy', n)
w6alm.fill(tb, 1)
b0 = refs['ratio'] * refs['liab0']
for b, name in ((0.0, 'first'), (b0, 'repeat')):
    s = m.Run[b]
    cgctl.zero()
    s.value(0)
    cgctl.dump(name + '_m0')
    s.value(599)
    cgctl.dump(name + '_m1_599')
print('done', form, n)
