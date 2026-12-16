"""Disposable PoC 3 reproduction. This negative control is never a PoC 4 route."""
import tempfile
from pathlib import Path
import numpy as np
import json
from reference import BOOKS, GOLD, VA, annual, e, errors, require
import lower, worker


def main():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        e.stage(root, 'va', 'base')
        cells = e.read(root/'formulas.json')['Projection']
        edited = annual(cells['is_wd_year'])
        cells['is_wd_year'] = edited
        lower.prepare(root, {k:cells[k] for k in lower.ROOTS})
        build = e.build(root, 'va')
        exe = root/'cpp/build/va/f64/bin/pilot'
        identity = worker.identity(root, exe)
        print(json.dumps(dict(old=identity, build=build['build'], flags=e.RULES['compiler_flags'],
                              lowered=e.read(root/'adjustments.json')['cells']['wd_in_year'])))
        for width, book in [(2, VA),(3, BOOKS/'3')]:
            dest = root/str(width)
            result,inputs = worker.execute(root,exe,book,dest,identity)
            with np.load(GOLD/f'annual-{width}.npz') as arrays:
                raw = arrays['values']
                actual = np.fromfile(dest/'va_results.bin','<f8').reshape(raw.shape)
                discrete = np.fromfile(dest/'discrete_shipped.bin','<i8').reshape(raw.shape)
                diff = errors(raw,actual)
                mismatch = int(diff[:,:20].sum())
                affected = int(diff[:,:20].any((1,2)).sum())
                print(json.dumps(dict(width=width, inputs=inputs, exe=e.digest(exe), run=result,
                                      mismatch=mismatch, policies=affected, raw=raw[0,0,1],
                                      observed=actual[0,0,1], lapse=int(diff[:,20].sum()),
                                      bonus=int(diff[:,21].sum()), published=False,
                                      discrete=int((discrete!=arrays['discrete']).sum()))))
                require((mismatch,affected)==((0,0) if width==2 else (57380,10)), 'old regression')


if __name__ == '__main__':
    main()
