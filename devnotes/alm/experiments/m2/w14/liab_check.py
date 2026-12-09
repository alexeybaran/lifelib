"""W14: the compiled liability variant (base and stresses) against the live variant, and its base
against N3's compiled lite model (one per process: the package is ``model_cy`` in both).
usage: python liab_check.py dump BUILD OUT.json   (every shock of the build, or the base of N3's)
       python liab_check.py cmp                    (-> results/liab_check.json)"""
import json
import sys
import time
from pathlib import Path

import w14env  # noqa: F401
import w0path

HERE = Path(__file__).resolve().parent


def dump(build, out):
    a = time.perf_counter()
    m = w0path.load_sec(build, w0path.BOOKS[14])
    load = time.perf_counter() - a
    shocks = (-1, 0, 1, 2) if 'w14' in build else (-1,)
    res = {'load_s': load}
    for s in shocks:
        a = time.perf_counter()
        r = m.Valuation.collect(-1, 1, s).sum
        res[s] = dict(pv=float(r.pv).hex(), cf=[float(r.cf[k]).hex() for k in range(600)],
                      seconds=time.perf_counter() - a)
    Path(out).write_text(json.dumps(res))


def cmp():
    live = json.loads((HERE / 'results' / 'liab_live.json').read_text())
    w = json.loads(Path('/root/alm_build/m2/w14/liab_w14.json').read_text())
    n3 = json.loads(Path('/root/alm_build/m2/w14/liab_n3.json').read_text())
    out = {}
    for s in ('-1', '0', '1', '2'):
        pv = float.fromhex(w[s]['pv'])
        cf = [float.fromhex(x) for x in w[s]['cf']]
        out[s] = dict(pv=pv, pv_live_equal=pv == live[s]['pv'],
                      cf_live_equal=cf == live[s]['cf'], collect_s=w[s]['seconds'],
                      cf_sum=sum(cf))
    out['-1']['n3_pv_equal'] = w['-1']['pv'] == n3['-1']['pv']
    out['-1']['n3_cf_equal'] = w['-1']['cf'] == n3['-1']['cf']
    out['load_s'] = w['load_s']
    (HERE / 'results' / 'liab_check.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    if sys.argv[1] == 'dump':
        dump(sys.argv[2], sys.argv[3])
    else:
        cmp()
