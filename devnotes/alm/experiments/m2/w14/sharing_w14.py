"""W14 sharing analysis from the measured medians (results/summary.json) -> results/sharing.json.

Each entry: what is shared, the measured cost with and without sharing where both were run, or
the saving computed from measured parts (marked inferred where the unshared variant was not run).
"""
import json
from pathlib import Path

R = Path(__file__).resolve().parent / 'results'


def m(d):
    return d['median']


def main():
    s = json.loads((R / 'summary.json').read_text())
    A, B, C = s['A5000_trim'], s['B5000_trim'], s['C5000_trim']
    ka, kb = A['by_kind'], B['by_kind']
    w = json.loads((R / 'warm_vs_cold.json').read_text())
    out = {}
    fill, item = m(ka['base']['fill_s']), m(ka['base']['path_item_s'])
    ntr = m(ka['base']['n_trials'])
    out['trials share the path item and value table'] = dict(
        mark='inferred from measured parts',
        per_valuation_shared_s=fill + item, trials=ntr,
        saving_s=(ntr - 1) * (fill + item),
        note='a trial is 0.036 to 0.042 s; refilling the table per trial would add the fill '
             'and path item to each; lazy valuation in the first trial only (trial valuation_s)')
    tv = [t for t in json.loads(open(R / 'time_A.jsonl').readline())['valuations'][0]['trials']]
    out['trials share the value table: lazy row valuation by trial'] = dict(
        mark='measured', valuation_s=[t['valuation_s'] for t in tv])
    out['liability-only stress (lapse_up) on the base asset path item'] = dict(
        mark='measured', shared_wall_s=m(ka['shared path (lapse_up)']['wall_s']),
        own_path_asset_stress_wall_s=m(ka['asset stress']['wall_s']),
        saving_s=m(ka['asset stress']['wall_s']) - m(ka['shared path (lapse_up)']['wall_s']))
    out['receipts and fixings shared under spread and FX (rebuilt under rate stresses)'] = dict(
        mark='measured', rate_path_item_s=m(ka['rate stress']['path_item_s']),
        asset_path_item_s=m(ka['asset stress']['path_item_s']),
        rate_parts={k: m(v) for k, v in ka['rate stress'].items() if k.startswith('item:')},
        asset_parts={k: m(v) for k, v in ka['asset stress'].items() if k.startswith('item:')})
    out['liability flows shared under asset-only stresses'] = dict(
        mark='measured', base_liab_s=m(ka['base']['liab_s']),
        rate_liab_s=m(ka['rate stress']['liab_s']), asset_liab_s=m(ka['asset stress']['liab_s']),
        package_load_once_s=m(A['process_parts']['liability_package']))
    out['forward base valuations on the outer path item and table'] = dict(
        mark='measured', forward_base_wall_s=m(kb['forward base (outer table)']['wall_s']),
        forward_stress_wall_s=m(kb['forward stress']['wall_s']),
        by_date={i: m(d['wall_s']) for i, d in B['by_valuation'].items()})
    out['contexts before v shared with the base scenario (rebuilt from v)'] = dict(
        mark='measured', contexts_s_by_date={i: m(d['item:contexts']) for i, d in
                                              B['by_valuation'].items() if 'item:contexts' in d},
        a_contexts_s=m(ka['asset stress']['item:contexts']))
    out['value table filled from v - 1 for a forward stress'] = dict(
        mark='measured', fill_s_by_date={i: m(d['fill_s']) for i, d in B['by_valuation'].items()
                                         if not i.endswith('base')},
        fill_from_0_s=m(ka['asset stress']['fill_s']))
    out['warm start of the solve bracket (base BEL scaled)'] = dict(
        mark='measured', rows=w,
        note='every warm x within the 1-unit solve tolerance of the cold x; not bit-equal')
    out['value table under a parallel shift'] = dict(
        mark='inferred', note='not shareable exactly: every row value changes with the curve. '
        'A shifted table could be approximated from the base table with stored durations '
        '(a proxy, not bit-equal); it would save the fill (about 0.36 s) and contexts, fixings, '
        'receipts (about 0.34 s) per rate stress at 5,000')
    out['opening-amount trials'] = dict(
        mark='inferred', note='trials differ only in the opening amount b; the projection is '
        'not linear in b (funding, shortfall and collateral switch with b), so trials cannot be '
        'scaled from one run. The bracket warm start above is the measured saving')
    out['book release after its last outer scenario (WL-C)'] = dict(
        mark='measured', maxrss_mb=C['maxrss_mb'])
    out['glibc: mmap threshold and malloc_trim after release'] = dict(
        mark='measured', default_maxrss_mb=s['A5000_default']['maxrss_mb'],
        trim_maxrss_mb=A['maxrss_mb'], default_total_s=s['A5000_default']['total_batch_s'],
        trim_total_s=A['total_batch_s'])
    (R / 'sharing.json').write_text(json.dumps(out, indent=1))
    for k, v in out.items():
        print(k, json.dumps(v)[:300])


if __name__ == '__main__':
    main()
