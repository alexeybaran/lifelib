"""F9: summary of results/stages_<run>.jsonl (5 processes each) with the counts of
results/check_<run>.json -> results/summary.json and the tables printed for the record.
Medians and minima over processes; ns per live flow-month = seconds / live flow-months."""
import json
import statistics as stt
from pathlib import Path

HERE = Path(__file__).resolve().parent / 'results'


def load(run):
    rows = [json.loads(x) for x in (HERE / f'stages_{run}.jsonl').read_text().splitlines()
            if x.strip()]
    ck = json.loads((HERE / f'check_{run}.json').read_text())
    return rows, ck


def main():
    out = {}
    for run in ('rule', 'simple'):
        rows, ck = load(run)
        keys = rows[0]['seconds'].keys()
        med = {k: stt.median(r['seconds'][k] for r in rows) for k in keys}
        mn = {k: min(r['seconds'][k] for r in rows) for k in keys}
        spread = {k: max(r['seconds'][k] for r in rows) - mn[k] for k in keys}
        live = ck['totals']['live_flow_months']
        rowm = ck['totals']['row_months']
        ns_flow = {k: 1e9 * v / live for k, v in med.items()}
        ns_row = {k: 1e9 * v / rowm for k, v in med.items()}
        inc = {}
        for tag in ('warm', 'cold'):
            g = lambda k: med[f'{k}.O3.{tag}']  # noqa: E731
            inc[tag] = dict(
                scan_and_day_test=g('sched'),
                df_day_per_live_flow=g('df') - g('sched'),
                zspread_exp=g('dfz') - g('df'),
                floating_and_leg_rest=g('leg') - g('dfz'),
                package_sums_pv_pvc_pvd=g('full') - g('leg'),
                receipts=med['rec'], margin=med['mar'], bind=med[f'bind.{tag}'],
                production_total=g('cohort_month') + med[f'bind.{tag}'])
        out[run] = dict(processes=len(rows), loadavg=[r['loadavg_start'][0] for r in rows],
                        median_s=med, min_s=mn, spread_s=spread, ns_per_live_flow=ns_flow,
                        ns_per_row_month=ns_row, increments_s=inc,
                        noise_band_full_warm_s=spread['full.O3.warm'],
                        noise_band_full_cold_s=spread['full.O3.cold'],
                        live_flow_months=live, row_months=rowm,
                        memo_cells=rows[0]['memo_cells'])
        print(f'== {run}: {len(rows)} processes, live flow-months {live:.4g}, row-months {rowm:.4g}')
        print(f'{"stage":24s} {"med s":>8s} {"min s":>8s} {"spread":>8s} {"ns/flow":>8s} {"ns/row":>8s}')
        for k in keys:
            print(f'{k:24s} {med[k]:8.4f} {mn[k]:8.4f} {spread[k]:8.4f} {ns_flow[k]:8.2f} '
                  f'{ns_row[k]:8.1f}')
        for tag in ('warm', 'cold'):
            print(tag, {k: round(v, 4) for k, v in inc[tag].items()})
    (HERE / 'summary.json').write_text(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
