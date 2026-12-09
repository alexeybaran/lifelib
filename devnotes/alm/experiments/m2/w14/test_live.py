"""W14 live check of the forward start (development; the compiled checks are check_w14.py).
usage: python test_live.py N   (ALM_NATIVE: the kernel build)"""
import sys
import time
import w14env  # noqa: F401
import numpy as np
import w14alm

N = int(sys.argv[1]) if len(sys.argv) > 1 else 100
V = 12
inputs = {
    0: dict(book=0, liab='cap'),
    1: dict(share=0, start=(0, 0.0, V)),
    2: dict(book=0, liab='cap', scen=dict(stress='spread', v_from=V), start=(0, 0.0, V)),
    3: dict(book=0, liab='cap', scen=dict(stress='spread', v_from=V, on=None), start=(0, 0.0, V)),
}
books = {0: dict(capture=None, run=0, n=N, T=600)}
m = w14alm.build(inputs)
w14alm.attach(m, inputs, books)
a = time.perf_counter()
R0 = m.Run[0, 0.0]
R0.value(599)
print('outer', time.perf_counter() - a, R0.value(599))
R1 = m.Run[1, 0.0]
a = time.perf_counter()
R1.value(599)
print('inner share', time.perf_counter() - a, R1.value(599), m.Path[1].v_start(), m.Path[1].v_base)
bad = 0
for t in range(V, 600):
    x = (R0.cash_rep(t), R0.value(t), R0.cash(0, t), R0.cash(1, t), *[R0.coll(n, t) for n in range(3)])
    y = (R1.cash_rep(t), R1.value(t), R1.cash(0, t), R1.cash(1, t), *[R1.coll(n, t) for n in range(3)])
    if x != y:
        bad += 1
        if bad < 4:
            print('diff', t, x, y)
print('continuation months differing:', bad)
R2 = m.Run[2, 0.0]
print('inner spread lam=1', R2.value(599), m.Path[2].v_start(), m.Path[2].v_base)
b = m.Path[2].v_start() * 1.1
R2b = m.Run[2, b]
print('inner spread b=1.1 v_start', R2b.value(599), R2b.lam)
print('cash_rep at V', R2.cash_rep(V), R2b.cash_rep(V))
