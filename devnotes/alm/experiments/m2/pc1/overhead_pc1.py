"""Bookkeeping cost of the window alone: the toy with 8-element arrays (memory effects vanish),
600 months on a fresh model instance, minimum of 20 repeats.

  python overhead_pc1.py export DIR
  python overhead_pc1.py run DIR PKG
"""
import importlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
    cmd, d = sys.argv[1], Path(sys.argv[2]).resolve()
    if cmd == 'export':
        import modelx as mx
        import toy
        for name, w in (('SmallFull', None), ('SmallW12', (1, 12))):
            m = toy.build(name, window=w, n=8)
            mx.export_model(m, d / (name + '_nomx'))
            m.close()
        return
    sys.path.insert(0, str(d))
    pkg = sys.argv[3]
    cls = type(importlib.import_module(pkg).mx_model)
    best = []
    for _ in range(20):
        m = cls()
        run = m.Run
        t0 = time.perf_counter()
        for t in range(601):
            run.state(t)
        best.append(time.perf_counter() - t0)
    print(json.dumps(dict(pkg=pkg, python=sys.version.split()[0], min_s=min(best),
                          us_per_month=min(best) / 601 * 1e6)))


if __name__ == '__main__':
    main()
