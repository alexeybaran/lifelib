"""P0 A2 §5: the Milestone I components that count as "the monthly loop" for the 3x rule, with their
measured seconds (perf/REPORT.md, read from perf/results/attribution.json and the Cell counts of
perf/results/full/w1_ex_r{0,2}_cells_1.json).  No new measurement: arithmetic on committed files.

usage: python monthly_loop_components.py  ->  results/monthly_loop_components.json (and stdout)

Rule for each component (stated in X1-SPEC §5):
  monthly     runs once per month (or per cohort per month) outside the decision: counted whole
  share       runs both monthly and at decisions: counted in the share of its calls that are
              monthly, from call counts (``monthly_calls`` / observed calls)
  decision    runs only at decisions: not counted (decisions are compared separately)
  path        per path, shared by every run on it (market, liabilities): not counted
  readback    after the run (month_row): not counted; reported beside it
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PERF = HERE.parents[2] / 'perf' / 'results'

RB = {'month_row', 'id_cash', 'id_units', 'id_value', 'limit_breaches', 'mv', 'value',
      'shortfall', 'live_packages', 'floor_gap', 'kr_gap_left', 'valued'}
DEC = {'rval', 'window_receipts', 'expected_receipts', 'buffer_cf', 'buffer_on', 'stress_dmtm',
       'stress_fx_ratio', 'stressed_change', 'after_decision', 'buffer', 'buffer_after',
       'decision', 'decision_index', 'floor_close', 'held_after_decision', 'liab_window',
       'liquidity_after_decision', 'reinvest_born', 'cohort', 'cohort_R', 'deriv_cohort',
       'shared', 'sale_haircuts', 'fund_where'}
PATH_MONTHLY = {'Path.ctx', 'Path.fxv', 'Path.acc', 'Path.liab_payment', 'Path.opening_val'}


def cell_split(run):
    """Cell evaluations of the run phase by class (exported twin; equal counts compiled)."""
    d = json.loads((PERF / 'full' / f'w1_ex_r{run}_cells_1.json').read_text().splitlines()[0])
    out = dict(monthly=0, decision=0, readback=0, path_monthly=0)
    for k, v in d['instr']['records'].items():
        if not k.startswith('cell:'):
            continue
        n = k[5:]
        if n.startswith('Path.Run.'):
            m = n[len('Path.Run.'):]
            if m in RB:
                out['readback'] += v['calls']
            elif m in DEC or m.startswith('Decision.'):
                out['decision'] += v['calls']
            else:
                out['monthly'] += v['calls']
        elif n in PATH_MONTHLY:
            out['path_monthly'] += v['calls']
    return out


def main():
    a = json.loads((PERF / 'attribution.json').read_text())
    res = {}
    for run, tag in ((0, 'w1_r0_compiled'), (2, 'w1_r2_compiled')):
        x = a['tables'][tag]
        st = x['structure']
        cm = st['cohort_months']
        rows = {r['component']: r for r in x['rows']}
        cs = cell_split(run)
        in_run = cs['monthly'] + cs['decision'] + cs['path_monthly']
        cell_share = (cs['monthly'] + cs['path_monthly']) / in_run
        months = st['months']
        spec = [
            ('Monthly valuation of the book', 'monthly', 1.0,
             'assetlib.values per held cohort per month (val(d, t)); every cohort every month '
             'under valuation all'),
            ('Receipts per cohort per month', 'monthly', 1.0, 'portfoliolib.receipts_ccy'),
            ('Collateral and netting', 'share', min(1.0, 2 * cm / rows['Collateral and netting']['calls_observed']),
             'mtm_by_netting: mtm(t, False) and mtm(t, True) per cohort per month are monthly; '
             'the rest (stress revaluation at decisions) is not'),
            ('Trade application', 'share', months / rows['Trade application']['calls_observed'],
             'portfoliolib.apply in qty_pre every month; once more per decision '
             '(held_after_decision)'),
            ('Plan checks', 'share', months / rows['Plan checks']['calls_observed'],
             'check_applied every month; take_plan at decisions'),
            ('Funding sale', 'monthly', 1.0, 'strategy.fund in funding months'),
            ('Model code in the run (Cells)', 'share', cell_share,
             f'Cell evaluations of the run phase: monthly {cs["monthly"]} + path per month '
             f'{cs["path_monthly"]} of {in_run} (decision Cells {cs["decision"]}); read-back '
             f'Cells ({cs["readback"]}) are in the report phase'),
            ('Derivative valuation (margin, stresses)', 'decision', 0.0,
             'helpers.dval: in valuation all only the stresses at decisions call it (bins: 4 '
             'calls per 12-month block on the opening cohort); monthly margin reads val.pvd'),
            ('Cohort creation and merging', 'decision', 0.0, 'new cohort per decision'),
            ('Scenario path, fixings, market Cells', 'path', 0.0, 'per path; an input of the step'),
            ('Market contexts', 'path', 0.0, 'per node / shock; an input of the step'),
            ('Read-back: Cells (limit check and the rest)', 'readback', 0.0,
             'month_row after the run; reported beside'),
            ('Read-back: library', 'readback', 0.0, 'month_row after the run'),
        ]
        comp, tot_m, tot_p = [], 0.0, 0.0
        for name, cls, share, why in spec:
            r = rows[name]
            m = r['measured_s'] * share
            p = r['predicted_s'] * share
            comp.append(dict(component=name, cls=cls, share=round(share, 4),
                             measured_s=r['measured_s'], counted_measured_s=m,
                             counted_predicted_s=p, why=why))
            tot_m += m
            tot_p += p
        res[run] = dict(components=comp, monthly_loop_measured_s=tot_m,
                        monthly_loop_predicted_s=tot_p, run_phase_s=x['phase_plain']['run'],
                        readback_s=x['phase_plain']['report'],
                        whole_run_median_s=x['measured_total']['median'], cells=cs,
                        cohort_months=cm, package_months=st['package_months'])
    out = HERE / 'results' / 'monthly_loop_components.json'
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(res, indent=1))
    for run, v in res.items():
        print(f'run {run}: monthly loop {v["monthly_loop_measured_s"]:.2f} s measured '
              f'({v["monthly_loop_predicted_s"]:.2f} predicted); run phase {v["run_phase_s"]:.2f}; '
              f'read-back {v["readback_s"]:.2f}; whole run {v["whole_run_median_s"]:.2f}')
        for c in v['components']:
            print(f'   {c["component"]:45s} {c["cls"]:9s} share {c["share"]:.3f} '
                  f'measured {c["measured_s"]:.3f} counted {c["counted_measured_s"]:.3f}')


if __name__ == '__main__':
    main()
