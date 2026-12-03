"""Input fingerprint of an ABS-3 model, so that two machines can prove they ran the same inputs
(and locate the first item that differs).  One JSON line per item: sha256 of its bytes
(float64 / int64, C order) and its sum (repr).

  python bench/fingerprint.py run DIR PACKAGE [OUT.jsonl]   (an exported / compiled model)
  python bench/fingerprint.py compare A.jsonl B.jsonl       (items whose sha256 differ, in order)

Items, inputs first: the deal specifications (ids, kinds, cut-offs, loans, seeds, prices), the
behaviour coefficients and deal terms, the run specs' opening units, the core's opening book
and templates (every array), the market rows each opening deal reads (observed mr / idx), each
deal's tape (coupons set on the path's market), then outputs before the first decision: each
opening deal's V, E, K at nodes 0 and 12 and R of months 0-11.
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import abs3_path  # noqa: E402,F401

import numpy as np  # noqa: E402


def line(item, x):
    a = np.ascontiguousarray(np.asarray(x, dtype=np.int64 if np.asarray(x).dtype.kind in 'biu'
                                        else np.float64))
    return dict(item=item, sha256=hashlib.sha256(a.tobytes()).hexdigest(),
                sum=repr(float(np.nansum(a))), shape=list(a.shape))


def book_arrays(name, b):
    out = []
    for k in sorted(getattr(b, 'a', {})):
        out.append(line(f'{name}.a.{k}', b.a[k]))
    for k in ('pk_lo', 'pk_leg', 'pk_ratio'):
        if hasattr(b, k):
            out.append(line(f'{name}.{k}', getattr(b, k)))
    return out


def run(folder, pkg):
    from absmodel import compile as cmp
    m = cmp.load(folder, pkg)
    S = m.Path.Supplier
    deals = S.deals
    out = []
    for i in sorted(deals):
        d = deals[i]
        out.append(line(f'deal[{i}].spec', [d['N0'], d['n'], d['seed'], *d['price'],
                                             1 if d['kind'] == 'new' else 0]))
    for j, c in enumerate(S.absp['coefs']):
        out.append(line(f'coefs[{j}]', c))
    T = m.AbsTerms
    for k in ('tr_share', 'tr_float', 'tr_group', 'tr_coupon', 'cumloss_limit'):
        out.append(line(f'terms.{k}', getattr(T, k)))
    for r, sp in sorted(m.Runs.specs.items()):
        o = sp.opening
        if o is not None and hasattr(o, 'units'):
            for n, u in enumerate(o.units):
                out.append(line(f'run[{r}].opening.units[{n}]', u))
    out += book_arrays('opening_book', m.Universe.opening_book)
    for t in sorted(m.Universe.templates)[:3]:
        out += book_arrays(f'template[{t}]', m.Universe.templates[t])
    P = m.Path[0]
    for i in sorted(deals):
        if deals[i]['kind'] != 'opening':
            continue
        D = P.Supplier.Deal[i]
        out.append(line(f'deal[{i}].obs_rows', D.obs_rows()))
        for k, v in sorted(D.tape().items()):
            out.append(line(f'deal[{i}].tape.{k}', v))
    for i in sorted(deals):
        if deals[i]['kind'] != 'opening':
            continue
        fb = P.Supplier.flowbook(i)
        for node in (0, 12):
            out.append(line(f'deal[{i}].V[{node}]', fb.V[:, node]))
            out.append(line(f'deal[{i}].E[{node}]', fb.E[:, node]))
            out.append(line(f'deal[{i}].K[{node}]', fb.K[:, node]))
        out.append(line(f'deal[{i}].R[0:12]', fb.R[:, :12]))
    return out


def compare(a, b):
    A = [json.loads(x) for x in open(a)]
    B = {x['item']: x for x in map(json.loads, open(b))}
    diff = [x['item'] for x in A if B.get(x['item'], {}).get('sha256') != x['sha256']]
    print(json.dumps(dict(items=len(A), differ=len(diff), first=diff[:10])))
    return 1 if diff else 0


if __name__ == '__main__':
    sys.setrecursionlimit(100_000)
    if sys.argv[1] == 'compare':
        sys.exit(compare(sys.argv[2], sys.argv[3]))
    rows = run(sys.argv[2], sys.argv[3])
    out = open(sys.argv[4], 'w') if len(sys.argv) > 4 else sys.stdout
    for r in rows:
        out.write(json.dumps(r) + '\n')
