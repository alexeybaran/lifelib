"""Driver for callgrind (never used for bit-equality: valgrind changes floating point).

usage: valgrind --tool=callgrind --callgrind-out-file=OUT python cg3_run.py FORM FEED N
FORM KL (N3_ASSET, N3_LIAB): regions, each between a zero and a dump of the counters:
  OUT.1 liability   Liab.res() (the liability model's collect)
  OUT.2 link_path   Liab.pv(), Liab.pay_vec()
  OUT.3 first       Run[0].value(599): months 0 .. 599 through the precedents (item made before)
  OUT.4 repeat      Run[1].value(599)
FORM K (N1's compiled form K, FEED cap): OUT.1 first, OUT.2 repeat.
"""
import sys
import threading

import run3

sys.path.insert(0, '/root/alm_build/m2/n3/cgctl')
import cgctl  # noqa: E402


def main(form, feed, n):
    sys.setrecursionlimit(100000)
    m, L, _ = run3.load(form, feed, n)
    if form == 'KL':
        cgctl.zero()
        m.Liab.res()
        cgctl.dump('liability')
        cgctl.zero()
        m.Liab.pv()
        m.Liab.pay_vec()
        cgctl.dump('link_path')
    for r, name in ((0, 'first'), (1, 'repeat')):
        s = m.Run[r]
        cgctl.zero()
        s.value(599)
        cgctl.dump(name)
    print('done', form, feed, n)


threading.stack_size(268_435_455)
th = threading.Thread(target=main, args=(sys.argv[1], sys.argv[2], int(sys.argv[3])))
th.start()
th.join()
