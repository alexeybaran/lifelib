"""Machine-speed probe: a fixed piece of work (a pure-Python loop and a numpy sum), timed
just before a measurement job, to tell a slow machine from a slow model.  Appends one JSON
line {label, time, python_s, numpy_s} to OUT.

usage: python probe.py OUT.jsonl LABEL
"""
import json
import sys
import time

import numpy as np

pc = time.perf_counter


def best(fn, reps=5):
    out = []
    for _ in range(reps):
        t0 = pc()
        fn()
        out.append(pc() - t0)
    return min(out), float(np.median(out))


def py_loop():
    s = 0
    for i in range(2_000_000):
        s += i * i
    return s


A = np.ones(4_000_000)


def np_sum():
    return float(A.sum() + (A * 1.5).sum())


if __name__ == '__main__':
    out, label = sys.argv[1], sys.argv[2]
    p = best(py_loop)
    n = best(np_sum)
    with open(out, 'a') as f:
        f.write(json.dumps(dict(label=label, time=time.strftime('%H:%M:%S'), python_s=p, numpy_s=n)) + '\n')
