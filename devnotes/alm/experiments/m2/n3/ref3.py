"""N3 reference: N1's plain reference (``n1/ref.py``: m2/step.py's month loop, fixedprop2's simple
policy, f8's table host) on W1 run 0's path, with the liability payments and the liability value
at close -1 replaced by the SEC vector the link reads.

usage:  python ref3.py N FEED      -> /root/alm_build/m2/n3/ref_N_FEED.pkl
FEED: cap (the captured arrays: N1's reference, rerun), sec7 / sec14 (results/sec_liab_P_<build>.json
of liab_vectors.py, build $N3_LIAB).  The payments enter the step through ``MonthInputs.pay``
(``path.liab_payment``), the value through ``path.liab_value(-1)`` (the opening target); the
simple policy reads no other liability figure (step.py:572).
"""
import json
import pickle
import sys

import nenv
from nenv import ref
from simple_run import st  # noqa: F401
import pathdata
import universe
import env
import booksample


def sec_vector(pol, build=None):
    build = build or nenv.LIAB_BUILD.name
    d = json.load(open(nenv.HERE / 'results' / f'sec_liab_{pol}_{build}.json'))
    return float.fromhex(d['pv']), [float.fromhex(x) for x in d['cf']]


def setup(n, feed, run=0):
    path = pathdata.PathData(env.CAPTURE, run)
    if feed != 'cap':
        pv, cf = sec_vector(int(feed[3:]))
        path.payment = {t: -cf[t] for t in range(len(cf))}
        path.liab_val = {**path.liab_val, -1: pv}
    info = booksample.apply(path, n) if n < 5000 else None
    spec = path.cap.run_spec['spec']
    S = ref.st.strategy_object(path, spec)
    mis = [path.month_inputs(t, spec) for t in path.cap.months]
    for dm in path.cap.manifest['decisions']:
        path.pool(dm)
    universe.share_decisions(path)
    return path, spec, S, mis, info


def main(n, feed):
    path, spec, S, mis, info = setup(n, feed)
    nk = ref.nhost.load()
    r1 = ref.run(path, spec, S, mis, nk)
    r2 = ref.run(path, spec, S, mis, nk)
    same = all(a['cash_rep'] == b['cash_rep'] and a['value'] == b['value']
               for a, b in zip(r1['months'], r2['months']))
    r2['first_equals_repeat'] = same
    r2['sample'] = info
    r2['feed'] = feed
    r2['liab_build'] = nenv.LIAB_BUILD.name
    with open(nenv.OUT / f'ref_{n}_{feed}.pkl', 'wb') as f:
        pickle.dump(r2, f)
    ms = r2['months']
    print(json.dumps(dict(n=n, feed=feed, first_equals_repeat=same,
                          funding=sum(m['method'] == 'prorata_funding' for m in ms),
                          decisions=sum(m['method'] == 'fixed' for m in ms),
                          end_value=ms[-1]['value'], end_cash=ms[-1]['cash_rep'])))


if __name__ == '__main__':
    main(int(sys.argv[1]), sys.argv[2])
