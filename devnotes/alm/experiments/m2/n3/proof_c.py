"""N3 proof (c) summary: the link's vectors (results/sec_liab_P_<build>.json) against the full
dv01_sec model (results/full_dv01_P.json), and the captured payments for information.
-> results/proof_c.json"""
import json
import pickle
import numpy as np
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = HERE / 'results'
h = lambda xs: np.array([float.fromhex(x) for x in xs])
bits = lambda a: a.view(np.int64)
out = {}
cap = pickle.load(open('/root/alm_build/m2/capture/path0/liabilities.pkl', 'rb'))
cap_pay = np.array([cap['payment'][t] for t in range(600)])
for pol in (7, 14):
    f = json.load(open(R / f'full_dv01_{pol}.json'))
    end = f['book_projection_end']
    full_direct = h(f['direct_cf'])
    full_col = np.zeros(600)
    keys = sorted(int(k) for k in f['collect_cf'])
    for k in keys:
        full_col[k] = float.fromhex(f['collect_cf'][str(k)])
    actual = h(f['actual_net_cf'])
    for build in ('liab_O3', 'liab_clangO0'):
        s = json.load(open(R / f'sec_liab_{pol}_{build}.json'))
        link = h(s['cf'])
        pv = float.fromhex(s['pv'])
        d = dict(book_projection_end=end, full_collect_keys=[keys[0], keys[-1], len(keys)],
                 pv_equal_full_collect=pv == float.fromhex(f['collect_pv']),
                 pv_equal_full_direct=pv == float.fromhex(f['direct_pv']),
                 cf_bits_equal_full_direct_0_599=bool(np.array_equal(bits(link), bits(full_direct))),
                 cf_bits_equal_full_collect_within_book=bool(np.array_equal(bits(link[:end]), bits(full_col[:end]))),
                 cf_after_book_all_zero=bool(np.all(link[end:] == 0.0)),
                 cf_after_book_signs=sorted(set(np.signbit(link[end:]).tolist())),
                 vs_actual_path_projection=dict(
                     months_equal=int(np.sum(link == actual)),
                     max_abs=float(np.max(np.abs(link - actual))),
                     max_rel_nonzero=float(np.max(np.abs(link - actual)[actual != 0] / np.abs(actual[actual != 0]))),
                     first_month_differing=int(np.flatnonzero(link != actual)[0]) if np.any(link != actual) else None))
        if pol == 14:
            pay = -link
            d['vs_captured_payments'] = dict(
                months_bit_equal=int(np.sum(bits(pay) == bits(cap_pay))),
                months_value_equal=int(np.sum(pay == cap_pay)),
                max_abs=float(np.max(np.abs(pay - cap_pay))),
                max_rel_nonzero=float(np.max(np.abs(pay - cap_pay)[cap_pay != 0] / np.abs(cap_pay[cap_pay != 0]))),
                pv_equal_captured_value=pv == cap['value'][-1],
                within_book_months=end,
                within_book_bit_equal=int(np.sum(bits(pay[:end]) == bits(cap_pay[:end]))),
                after_book_value_equal=int(np.sum(pay[end:] == cap_pay[end:])),
                after_book_bit_equal=int(np.sum(bits(pay[end:]) == bits(cap_pay[end:]))),
                captured_after_book_signbit=sorted(set(np.signbit(cap_pay[end:]).tolist())),
                link_pay_after_book_signbit=sorted(set(np.signbit(pay[end:]).tolist())))
        out[f'{pol}/{build}'] = d
(R / 'proof_c.json').write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
