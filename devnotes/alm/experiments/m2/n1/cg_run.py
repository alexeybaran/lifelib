"""Driver for callgrind: the first run and a repeat of the compiled form, each as one compiled
call (value(599) computes months 0 .. 599 through its precedents), between client requests that
zero the counters and dump them (cgctl.pyx, built in /root/alm_build/m2/n1/cgctl).

usage: valgrind --tool=callgrind --callgrind-out-file=OUT python cg_run.py FORM N
-> OUT.1 (first run: item Run[0]), OUT.2 (repeat: item Run[1]); item creation is outside both.
"""
import sys
import run_model as rm

sys.path.insert(0, '/root/alm_build/m2/n1/cgctl')
import cgctl  # noqa: E402

form, n = sys.argv[1], int(sys.argv[2])
sys.setrecursionlimit(100000)
m, tb, _, _ = rm.load(form, 'cy', n)
for r, name in ((0, 'first'), (1, 'repeat')):
    s = m.Run[r]
    cgctl.zero()
    s.value(599)
    cgctl.dump(name)
print('done', form, n)
