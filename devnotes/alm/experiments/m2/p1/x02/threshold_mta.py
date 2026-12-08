"""X2 item 20: CSA threshold and minimum transfer amount (new in M2; Milestone I reserves the
fields).  Checked against a hand-built fixture and by accounting identities on W1 run 0
(captured plans replayed), since Milestone I has no reference.

usage: /root/.venv-alm/bin/python threshold_mta.py   -> results/threshold_mta.json

1. hand cases: three netting sets (CSAs in USD, USD, EUR), exposures, balances, thresholds and
   MTAs written out with the expected collateral computed by hand;
2. W1 run 0 with threshold = MTA = 0 given explicitly (the general branch): bit-equal to the
   capture (the M1 identity);
3. W1 run 0 with thresholds of 2 % and MTAs of 0.5 % of each netting set's largest |MTM|:
   every month (a) the collateral equals the rule applied by an independent scalar loop to the
   month's exposure and the balance carried in; (b) cash = cash_pre + trade cash + FX + VM +
   sweep; (c) value moves only by costs and haircuts (Milestone I's id_value); (d) collateral
   carried = collateral after the month x accrual; counts of months where the MTA suppressed a
   call and where the threshold reduced the collateral.
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
sys.path.insert(0, str(HERE.parent / 'x01'))
import env  # noqa: E402
env.setup()
import compare  # noqa: E402
import step as st  # noqa: E402
from identity import setup_run  # noqa: E402


def hand():
    class P:  # the policy method on a minimal object
        NS, C = 3, 2
        csa_ccy = np.array([0, 0, 1])
        csa_threshold = np.array([10.0, 0.0, 5.0])
        csa_mta = np.array([1.0, 2.0, 0.5])
    P.collateral = st.Policies.collateral
    fc = np.array([1.0, 1.0, 1.1])               # EUR worth 1.1 USD
    cases = [
        # (mtm reporting [NS], balance carried in [NS] (CSA ccy), expected [NS] (CSA ccy))
        # ns0: E=25 -> 15 (H 10), call 15-12=3 >= MTA 1 -> 15
        # ns1: E=-7 -> -7, call -7-(-6)=-1 < MTA 2 -> stays -6
        # ns2: E=11/1.1=10 -> 5, call 5-4.8=0.2 < MTA 0.5 -> stays 4.8
        ([25.0, -7.0, 11.0], [12.0, -6.0, 4.8], [15.0, -6.0, 4.8]),
        # ns0: E=8 within threshold -> 0, call -12 -> 0; ns1: E=-9 call -3 >= 2 -> -9;
        # ns2: E=-6.6/1.1=-6 -> -1, call -1-0.2=-1.2 -> -1
        ([8.0, -9.0, -6.6], [12.0, -6.0, 0.2], [0.0, -9.0, -1.0]),
    ]
    out = []
    for mtm, bal, want in cases:
        coll_pre = np.zeros((3, 2))
        coll_pre[np.arange(3), P.csa_ccy] = bal
        got = P.collateral(P, np.array(mtm), coll_pre, fc)[np.arange(3), P.csa_ccy]
        out.append(dict(mtm=mtm, balance=bal, expected=want, got=got.tolist(),
                        max_abs=float(np.max(np.abs(got - np.array(want))))))
    return out


def scalar_rule(E, bal, H, A):
    out = []
    for e, b, h, a in zip(E, bal, H, A):
        tgt = (1.0 if e > 0 else -1.0 if e < 0 else 0.0) * max(abs(e) - h, 0.0)
        out.append(b if abs(tgt - b) < a else tgt)
    return np.array(out)


def run(H, A, check=False):
    path, spec, S, P, strat = setup_run(env.CAPTURE, 0, 'replay')
    P.csa_threshold, P.csa_mta = H, A
    c0, _ = st.opening_carry(path, spec, P)
    cap = path.cap
    mis = [path.month_inputs(t, spec) for t in cap.months]
    _, em, _ = st.run_loop(c0, mis, P, strat)
    if not check:
        return em, None
    w = dict(rule=0.0, cash=0.0, value=0.0, carry=0.0)
    n_mta = n_thr = 0
    prev = None
    for e in em:
        t = e['t']
        f = path.fxv[t]
        fc = f[P.csa_ccy]
        E = e['mtm_post'] / fc
        bal = e['coll_pre'][np.arange(P.NS), P.csa_ccy]
        want = scalar_rule(E, bal, H, A)
        got = e['coll'][np.arange(P.NS), P.csa_ccy]
        scale = max(1.0, float(np.abs(E).max()))
        w['rule'] = max(w['rule'], float(np.max(np.abs(got - want))) / scale)
        tgt = np.sign(E) * np.maximum(np.abs(E) - H, 0.0)
        n_mta += int(np.sum((np.abs(tgt - bal) < A) & (tgt != bal)))
        n_thr += int(np.sum(np.abs(E) > 0) - np.sum(np.abs(tgt) == np.abs(E)))
        rc = e['cash_pre'] + (e['trade_cash'] + e['conv']) + e['vm'].sum(axis=0) + e['sweep']
        w['cash'] = max(w['cash'], float(np.max(np.abs(e['cash'] - rc))) / max(1.0, float(np.abs(e['cash']).max())))
        idv = e['value'] - e['value_pre'] + e['cost_rep'] + e['sweep_cost'] + float(e['haircut'] @ f)
        w['value'] = max(w['value'], abs(idv) / abs(e['value']))
        if prev is not None:
            acc = path.acc[t][P.csa_rate_ccy][:, None]
            w['carry'] = max(w['carry'], float(np.max(np.abs(prev['coll'] * acc - e['coll_pre']))))
        prev = e
    return em, dict(worst=w, netting_set_months_mta_suppressed=n_mta,
                    netting_set_months_threshold_reduced=n_thr)


def main():
    res = dict(hand=hand())
    path, spec, S, P, strat = setup_run(env.CAPTURE, 0, 'replay')
    NS = P.NS
    em0, _ = run(np.zeros(NS), np.zeros(NS))
    res['zero_threshold_identity'] = compare.compare(path.cap, em0)[0]['worst']
    big = np.zeros(NS)
    for e in em0:
        big = np.maximum(big, np.abs(e['mtm_post'] / path.fxv[e['t']][P.csa_ccy]))
    H, A = 0.02 * big, 0.005 * big
    res['threshold'] = H.tolist()
    res['mta'] = A.tolist()
    _, res['with_threshold_mta'] = run(H, A, check=True)
    out = HERE / 'results' / 'threshold_mta.json'
    out.write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, default=float)[:2500])


if __name__ == '__main__':
    main()
