"""Cost of the prototype's executor changes to models that do not use them.

    python bench_core.py      # prints JSON: seconds (min of repeats) for two workloads

* ``cells``: 100,000 cached Cells calls (50,000 evaluations, 50,000 hits), no collect.
* ``collect``: a plain collect over 2,000 items of 60 months each (no scoped calls).
Run it with the baseline modelx and with the prototype, under quiet-run, pinned to one core.
"""
import json
import os
import sys
import time

import modelx as mx


def build():
    m = mx.new_model()
    s = m.new_space('S')
    s.new_cells('h', lambda j: j * 2)
    s.new_cells('g', lambda: sum(h(j) for j in range(50_000)) + sum(h(j) for j in range(50_000)))
    p = m.new_space('P', formula=lambda i: None, refs={'n': 2000, 'T': 60})
    p.new_cells('ids', lambda: tuple(range(n)))
    p.new_cells('cf', lambda t: i * 0.001 + (cf(t - 1) if t else 0.0))
    p.new_cells('pv', lambda: sum(cf(t) * 0.99 ** t for t in range(T)))
    p.set_collect(over={'i': 'ids'}, outputs=lambda: {'sum': {'pv': pv()}})
    return m, s, p


def main():
    sys.setrecursionlimit(200_000)
    m, s, p = build()
    out = {'modelx': os.path.dirname(mx.__file__), 'loadavg': os.getloadavg()}
    for name, run, clear in (
            ('cells', lambda: s.g(), lambda: (s.g.clear(), s.h.clear())),
            ('collect', lambda: p.collect(), lambda: p.clear_items())):
        times = []
        for _ in range(7):
            clear()
            t = time.perf_counter()
            run()
            times.append(time.perf_counter() - t)
        out[name] = min(times)
    print(json.dumps(out))


if __name__ == '__main__':
    main()
