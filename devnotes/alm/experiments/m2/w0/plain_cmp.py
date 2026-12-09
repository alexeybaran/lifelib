"""Contract (b), plain order: the base model's plain runs (``W0_PLAIN=1``) live, exported and
compiled are bit-equal to each other (the library's own plain reference is the live run), and
against Milestone I's order (N1's reference) by a stated tolerance per quantity.

usage: python plain_cmp.py N   (after check_w0.py simple KIND N with W0_PLAIN=1 for each KIND)
-> results/plain_cmp_N.json
"""
import json
import sys
from pathlib import Path

import numpy as np

RES = Path(__file__).resolve().parent / 'results'


def main(n):
    L = np.load(RES / f'months_simple_{n}_live_plain.npz')
    out = {}
    for kind in ('nomx', 'cy'):
        p = RES / f'months_simple_{n}_{kind}_plain.npz'
        if not p.exists():
            continue
        K = np.load(p)
        out[f'{kind}_vs_live'] = {k: int(np.sum(np.asarray(K[k]).view(np.int64) !=
                                               np.asarray(L[k]).view(np.int64))) for k in L.files}
    E = np.load(RES / f'months_simple_{n}_live.npz')        # Milestone I's order (= N1's ref)
    rel = {}
    for k in L.files:
        a, b = np.asarray(L[k], float), np.asarray(E[k], float)
        scale = np.abs(np.asarray(E[k.split('_')[0] + '_value'], float))
        while scale.ndim < b.ndim:
            scale = scale[..., None]
        d = np.abs(a - b) / np.maximum(np.maximum(np.abs(b), scale), 1e-300)
        rel[k] = dict(max_rel_to_value=float(d.max()), months_differing=int(np.sum(
            (a != b).reshape(len(a), -1).any(axis=1))))
    out['plain_vs_milestone_order'] = rel
    out['all_kinds_bit_equal'] = all(v == 0 for k, d in out.items() if k.endswith('_vs_live')
                                     for v in d.values())
    (RES / f'plain_cmp_{n}.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out))


if __name__ == '__main__':
    main(int(sys.argv[1]))
