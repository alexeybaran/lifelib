"""Contract (b) plain reference runs (``m2/w6ref.py``) -> /root/alm_build/m2/w6/refb_N.pkl
usage: python refb.py N"""
import pickle
import sys
import time

import nenv  # noqa: F401
import ref
import w6alm
import w6ref


def main(n):
    path, spec, S, mis, info = ref.setup(n)
    refs, tb = w6alm.path_arrays(path, spec, S)
    w6alm.fill(tb, 1)
    t0 = time.perf_counter()
    out = w6ref.run(refs, tb, 0.0)
    out['seconds'] = time.perf_counter() - t0
    out['b0'] = refs['ratio'] * refs['liab0']
    pickle.dump(out, open(f'/root/alm_build/m2/w6/refb_{n}.pkl', 'wb'))
    m = out['months']
    print(n, 'ref (b) s', round(out['seconds'], 2), 'value599', m[-1]['value'],
          'new issues', len(out['inst']['book']) - refs['nopen'],
          'funding months', sum(1 for x in m if x['kind'] == 2))


if __name__ == '__main__':
    main(int(sys.argv[1]))
