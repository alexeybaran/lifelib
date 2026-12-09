"""The 1,000-instrument stratified sample of the reference book (run 0's 5,000-instrument opening
book), made as f6 made the 100 sample (``p1/f6/booksample.py``: strata family x currency x
term bucket, proportional allocation by largest remainder, every family at least one row,
systematic rows within a stratum by last payment, weights scaled by N_k / n_k), and its
reference: the simple policy on f8's table host (N1's ``ref.py`` set-up and run), a first run
and a repeat.

usage: python sample1000.py [N]   -> results/sample_N.json (rows, scale, mix),
                                     /root/alm_build/m2/w0/ref_N.pkl (the repeat, as N1's ref_N)
"""
import json
import pickle
import sys
from pathlib import Path

import w0env
HERE = w0env.HERE
sys.path.insert(0, str(HERE.parent / 'n1'))
import ref  # noqa: E402  (N1's reference: f8's table host; inserts p1/f8, p1/f6)
import booksample  # noqa: E402
import numpy as np  # noqa: E402

OUT = Path('/root/alm_build/m2/w0')


def main(n):
    path, spec, S, mis, info = ref.setup(n)
    b = path.cap.universe['opening_book'] if 'opening_book' in path.cap.universe else None
    import pathdata, env
    full = pathdata.PathData(env.CAPTURE, 0)
    B = full.cap.universe['opening_book']
    rows, scale = booksample.sample_rows(B, n)
    keys, fam = booksample.strata(B)
    w = np.asarray(full.cap.universe['opening_weights'], float)
    mix = {}
    for f in np.unique(fam):
        sel = fam == f
        mix[str(f)] = dict(book_rows=int(sel.sum()), sample_rows=int(np.isin(rows, np.nonzero(sel)[0]).sum()))
    nk = ref.nhost.load()
    r1 = ref.run(path, spec, S, mis, nk)
    r2 = ref.run(path, spec, S, mis, nk)
    same = all(a['cash_rep'] == c['cash_rep'] and a['value'] == c['value']
               for a, c in zip(r1['months'], r2['months']))
    r2['first_equals_repeat'] = same
    r2['sample'] = info
    r2['first_wall'] = r1['wall']
    with open(OUT / f'ref_{n}.pkl', 'wb') as f:
        pickle.dump(r2, f)
    rec = dict(n=n, book_rows=int(B.npkg), strata=int(len(np.unique(keys))),
               strata_sampled=int(len(np.unique(keys[rows]))), rows=rows.tolist(),
               scale=scale.tolist(), family_mix=mix, info=info, first_equals_repeat=same,
               ref_first_wall=r1['wall'], ref_repeat_wall=r2['wall'],
               end_value=r2['months'][-1]['value'], reference=str(OUT / f'ref_{n}.pkl'))
    (HERE / 'results' / f'sample_{n}.json').write_text(json.dumps(rec, indent=1, default=str))
    print(json.dumps({k: v for k, v in rec.items() if k not in ('rows', 'scale')}, default=str))


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1000)
