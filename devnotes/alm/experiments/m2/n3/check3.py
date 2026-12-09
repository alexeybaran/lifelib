"""N3 proofs (a) and (b) from the dumps of run3.py (normal runs, never valgrind).

(a) KL fed the captured arrays through the link (feed cap) against N1's compiled form K (dump
    K_cap_N_n1c2): every month's cash_rep, value, cash(k), coll(n), mv, runs 0 and 1, bit for bit;
    and against N1's reference /root/alm_build/m2/n1/ref_N.pkl (cash_rep, value).
(b) KL fed the SEC liabilities (feeds sec7, sec14) against ref3.py's plain reference fed the same
    vector (/root/alm_build/m2/n3/ref_N_FEED.pkl): cash_rep, value, cash(k), coll(n) by month,
    runs 0 and 1; and liab(t) against the payment vector the reference read.
usage: python check3.py TAG [N ...]   -> results/check_TAG.json  (TAG: the asset build's name)
"""
import json
import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
D = Path('/root/alm_build/m2/n3/dump')
CSA = None          # each netting set's CSA currency (the model's coll(n) is in it)
bits = lambda a: np.asarray(a, float).view(np.int64)


def cmp(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ne = bits(a) != bits(b)
    rel = np.abs(a - b) / np.maximum(np.abs(b), 1e-300)
    return dict(bit_equal=bool(not ne.any()), n_differ=int(ne.sum()),
                max_abs=float(np.max(np.abs(a - b))), max_rel=float(np.max(rel)))


def vs_ref(dmp, refp):
    R = pickle.load(open(refp, 'rb'))
    ms = R['months']
    out = {}
    for r in (0, 1):
        out[f'run{r}'] = dict(
            cash_rep=cmp(dmp[f'r{r}_cash_rep'], [x['cash_rep'] for x in ms]),
            value=cmp(dmp[f'r{r}_value'], [x['value'] for x in ms]),
            cash=cmp(dmp[f'r{r}_cash'], [x['cash'] for x in ms]),
            coll=cmp(dmp[f'r{r}_coll'], [x['coll'][np.arange(len(CSA)), CSA] for x in ms]))
    return out, R


def main(tag, ns):
    global CSA
    import nenv
    import env
    import pathdata
    CSA = np.asarray(pathdata.PathData(env.CAPTURE, 0).csa_ccy, np.int64)
    res = {}
    for n in ns:
        kl = np.load(D / f'KL_cap_{n}_{tag}.npz')
        k1 = np.load(D / f'K_cap_{n}_n1c2.npz')
        a = {f'{key}': cmp(kl[key], k1[key]) for key in k1.files}
        a_ref, _ = vs_ref(kl, f'/root/alm_build/m2/n1/ref_{n}.pkl')
        res[f'a/{n}'] = dict(vs_n1_form_k=a, vs_n1_reference=a_ref,
                             all_bit_equal=all(v['bit_equal'] for v in a.values()))
        for feed in ('sec7', 'sec14'):
            p = D / f'KL_{feed}_{n}_{tag}.npz'
            if not p.exists():
                continue
            d = np.load(p)
            b, R = vs_ref(d, f'/root/alm_build/m2/n3/ref_{n}_{feed}.pkl')
            pol = int(feed[3:])
            sec = json.load(open(HERE / 'results' / f'sec_liab_{pol}_{R["liab_build"]}.json'))
            pay = -np.array([float.fromhex(x) for x in sec['cf']])
            b['liab_vs_fed_vector'] = cmp(d['r0_liab'], pay)
            b['liab_pv_vs_fed'] = bool(d['r0_liab_pv'][0] == float.fromhex(sec['pv']))
            b['ref_liab_build'] = R['liab_build']
            b['all_bit_equal'] = all(v['bit_equal'] for r in ('run0', 'run1') for v in b[r].values()) \
                and b['liab_vs_fed_vector']['bit_equal'] and b['liab_pv_vs_fed']
            res[f'b/{feed}/{n}'] = b
    (HERE / 'results' / f'check_{tag}.json').write_text(json.dumps(res, indent=1))
    for k, v in res.items():
        print(k, 'ALL BIT-EQUAL' if v['all_bit_equal'] else 'DIFFERENCES',
              {r: {q: (x['n_differ'], x['max_rel']) for q, x in v.get(r, {}).items()}
               for r in ('run0',) if r in v} if not v['all_bit_equal'] else '')


if __name__ == '__main__':
    main(sys.argv[1], [int(x) for x in sys.argv[2:]] or [100, 5000])
