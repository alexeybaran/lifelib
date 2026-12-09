"""N3: form K linked as a live modelx model (nlink.build_kl, not exported, not compiled), fed the
captured arrays or the compiled liability model, against N1's / N3's references (cash_rep, value
by month, runs 0 and 1).  usage: python check_live3.py FEED N  -> results/check_live_FEED_N.json"""
import json
import pickle
import sys
import threading

import nenv
import numpy as np
from nenv import ref
import nalm
import nlink
import run3


def main(feed, n, out):
    path, spec, S, mis, info = ref.setup(n)
    refs, tb = nalm.path_arrays(path, spec, S)
    src, L = run3.source(feed, path)
    m = nlink.build_kl(refs, tb, run3.AMOUNTS, src, name='NKLlive')
    R = pickle.load(open('/root/alm_build/m2/n1/ref_%d.pkl' % n if feed == 'cap'
                         else f'/root/alm_build/m2/n3/ref_{n}_{feed}.pkl', 'rb'))
    rc = np.array([x['cash_rep'] for x in R['months']])
    rv = np.array([x['value'] for x in R['months']])
    for r in (0, 1):
        cr, v = nalm.run_months(m.Run[r])
        out[f'run{r}'] = dict(months_differing=int(np.sum((cr != rc) | (v != rv))),
                              value_maxabs=float(np.max(np.abs(v - rv))))
    out['liab_cells'] = dict(Liab_pv=m.Liab.pv(), liab_0=m.Run[0].liab(0), liab_pv=m.Run[0].liab_pv())


if __name__ == '__main__':
    sys.setrecursionlimit(100000)
    threading.stack_size(268_435_455)
    feed, n = sys.argv[1], int(sys.argv[2])
    out = dict(feed=feed, n=n, kind='live modelx')
    th = threading.Thread(target=main, args=(feed, n, out))
    th.start()
    th.join()
    (nenv.HERE / 'results' / f'check_live_{feed}_{n}.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out))
