"""W1 at other sizes (the scaling law's validation, and small models of W1's structure):
the W1 export (bench/w1_build.py: strategies, limits, templates, supplier nodes) with the
opening book's size N and the horizon T changed, runs 0 (rule) and 2 (LP) only.

usage: python sizes.py build DIR N T
"""
import sys

import _paths  # noqa: F401


def build(folder, n, T):
    import w1_build as W
    from model import export
    W.T = int(T)
    W.N_OPEN = int(n)
    k = W.kw()
    k['specs'] = {r: k['specs'][r] for r in (0, 2)}
    from dataclasses import replace
    k['specs'] = {r: replace(s, horizon=int(T)) for r, s in k['specs'].items()}
    print('export s', export.export(folder, int(T), **k))


if __name__ == '__main__':
    build(sys.argv[2], sys.argv[3], sys.argv[4])
