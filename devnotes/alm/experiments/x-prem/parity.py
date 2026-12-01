"""Parity of the residual at fixed premiums across runtimes, and of calibrated premiums.

    python parity.py values RUNTIME BUILD_DIR N OUT.json   # pv_net_cf, pv_premiums at fixed rates
    python parity.py compare OUT1.json OUT2.json            # max relative difference
    python parity.py roots A.jsonl B.jsonl                  # calibrated premiums, matched configs
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def values(runtime, build_dir, n, out):
    from bench import load
    from model_refs import set_refs
    sys.setrecursionlimit(20_000)
    base = load(runtime, build_dir)
    res = {}
    for variant in (0, 1):
        m = type(base)() if runtime != 'live' else base
        set_refs(m, variant=variant)
        for i in range(n):
            for p in ((0.45, 0.9) if variant == 0 else (1.5, 4.0, 12.0)):
                it = m.PricingS[i, p]
                res[f'{variant}/{i}/{p}'] = [it.pv_net_cf(), it.pv_premiums(), it.npv_at(0.1)]
                del m.PricingS[i, p]
    Path(out).write_text(json.dumps(res))


def compare(a, b):
    A, B = json.loads(Path(a).read_text()), json.loads(Path(b).read_text())
    worst, nbit, n = 0.0, 0, 0
    for k in A.keys() & B.keys():
        for x, y in zip(A[k], B[k]):
            n += 1
            nbit += x == y
            worst = max(worst, abs(x - y) / max(abs(x), abs(y), 1e-300))
    print(json.dumps(dict(a=a, b=b, values=n, bit_equal=nbit, max_rel=worst)))


def roots(a, b):
    def load(p):
        out = {}
        for line in Path(p).read_text().splitlines():
            d = json.loads(line)
            if 'results' in d:
                out[(d['shape'], d['variant'], d['target'])] = d
        return out
    A, B = load(a), load(b)
    for key in sorted(A.keys() & B.keys()):
        ra, rb = A[key]['results'], B[key]['results']
        common = ra.keys() & rb.keys()
        dx = max((abs(ra[k][0] - rb[k][0]) for k in common), default=float('nan'))
        same = sum(ra[k][0] == rb[k][0] for k in common)
        st = sum(ra[k][2] == rb[k][2] for k in common)
        print(json.dumps(dict(config=key, points=len(common), bit_equal=same, max_abs_dx=dx,
                              same_status=st)))


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'values':
        values(sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5])
    elif cmd == 'compare':
        compare(sys.argv[2], sys.argv[3])
    else:
        roots(sys.argv[2], sys.argv[3])
