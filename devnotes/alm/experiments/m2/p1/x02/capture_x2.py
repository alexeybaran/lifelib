"""X2: further captures of Milestone I runs for the item-by-item coverage (the P0 capture
procedure, p0/capture/capture.py, with three additions).

usage (environment as p0/capture/capture.py):
    taskset -c 1 /root/.venv-alm/bin/python capture_x2.py WHAT [OUT]

WHAT
  run3     W1 run 3 (rule, cohorts merged at decisions)            -> OUT/run3
  run4     W1 run 4 (LP annually, monthly reinvestment, merging above 12 cohorts) -> OUT/run4
  run2x    W1 run 2 with reproducibility 'exact' (the LP solved cold) -> OUT/run2x
  enc      run 0's opening as a Position, half the units of 1,000 cash-part packages
           encumbered, the rule, cohorts merged above 12          -> OUT/runenc
  gm       W1 run 0 with buffer_mode 'gross' and buffer_use 'margin' (items 8 and 11, which no
           W1 run exercises)                                         -> OUT/rungm
  berm     a Bermuda-style funding trial on W1's base path: opening Scaled(amount=b) with b =
           1.10 x the liability value at the opening, the framework's D&D haircuts
           (frameworks/bermuda/assumptions.dd_haircuts: receipts and sales, holding-period
           clock 'run'), the framework's strategy parameters (SBA_PARAMS: operating cash 0,
           operating base 'decision', no buffer, investment-grade candidates) on W1's, the
           core rule with sale mode 'priority' (= the framework's kind 'llsba', LLSBA code '1',
           which only sets that mode), merging above 12 cohorts, report month 599,
           valuation 'all'                                            -> OUT/runberm

Additions to the P0 procedure: (1) a run spec may be registered in the loaded model before the
run (``Runs.specs`` is a plain dict; ids 20+); (2) the candidate templates of every decision
month are written once to OUT/path0/templates.pkl (monthly reinvestment reads them); (3) the run
directory is named by WHAT.  Not the framework's own model: the Bermuda paths (shifted views),
its trial Space and its kind 'llsba' are not used (see x02/RECORD.md).
"""
import dataclasses
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
P0 = HERE.parents[1] / 'p0' / 'capture'
sys.path.insert(0, str(P0))
import capture as cp  # noqa: E402  (sets up the Milestone I core and its compiled kernels)

import numpy as np  # noqa: E402
from model import export, replay  # noqa: E402

SPEC_IDS = {'run3': 3, 'run4': 4, 'run2x': 20, 'berm': 21, 'enc': 22, 'gm': 23}


def berm_spec(m, R0):
    from almcore.portfoliolib import RunSpec, Scaled, MergePolicy, StrategySpec
    sys.path.insert(0, str(Path(cp.M1_CORE)))
    from frameworks.bermuda.assumptions import dd_haircuts, SBA_PARAMS
    base = dict(m.Runs.specs[0].strategy.params)
    base.update(dict(SBA_PARAMS))
    base['sale_mode'] = 'priority'
    b = 1.10 * float(m.Path[0].liab_value(-1))
    spec = RunSpec(horizon=600, opening=Scaled(amount=b), strategy=StrategySpec('rule', tuple(base.items())),
                   valuation='all', report_months=(599,), merge=MergePolicy(threshold=12),
                   haircuts=dd_haircuts(), label='Bermuda-style trial on W1 path 0, rule, priority')
    return spec, b


def enc_spec(m):
    """Run 0's opening as an explicit Position with half the units of the first 1,000
    packages with a cash part encumbered (pledged); the rule (W1), cohorts merged above 12."""
    from almcore.portfoliolib import RunSpec, Position, MergePolicy
    s0 = m.Runs.specs[0]
    R0 = m.Path[0].Run[0]
    u = np.array(R0.qty(-1)[0], float)
    book = m.Universe.opening_book
    cash_part = np.array([np.any(np.asarray(book.pk_cash_ratio)[book.pk_lo[p]:book.pk_lo[p + 1]] != 0)
                          for p in range(book.npkg)])
    e = np.zeros_like(u)
    rows = np.nonzero(cash_part & (u > 0))[0][:1000]
    e[rows] = 0.5 * u[rows]
    op = Position(books=((0, book),), units=(u,), encumbered=(e,))
    return RunSpec(horizon=600, opening=op, strategy=s0.strategy, valuation='all',
                   merge=MergePolicy(threshold=12), label='W1 rule, encumbered opening, merged > 12')


def main():
    what = sys.argv[1]
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path('/root/alm_build/m2/capture')
    run = SPEC_IDS[what]
    rd = out / ('run' + what[3:] if what.startswith('run') else 'run' + what)
    rd.mkdir(parents=True, exist_ok=True)
    man = dict(run=run, what=what, m1_core=cp.M1_CORE, m1_w1=cp.M1_W1,
               alm_build=os.environ.get('ALM_BUILD'), compiled=str(export.compiled_dir()),
               python=sys.version, started=time.strftime('%Y-%m-%d %H:%M:%S'), files={},
               seconds={})
    t_all = time.perf_counter()
    t0 = time.perf_counter()
    m = export.load(cp.M1_W1, 'core_model_cy')
    man['seconds']['load'] = time.perf_counter() - t0
    if what == 'run2x':
        s2 = m.Runs.specs[2]
        p = dict(s2.strategy.params)
        p['reproducibility'] = 'exact'
        m.Runs.specs[run] = dataclasses.replace(
            s2, strategy=dataclasses.replace(s2.strategy, params=tuple(p.items())),
            label='W1 mandate, exact')
    elif what == 'berm':
        spec, b = berm_spec(m, None)
        m.Runs.specs[run] = spec
        man['b'] = b
    elif what == 'enc':
        m.Runs.specs[run] = enc_spec(m)
    elif what == 'gm':
        s0 = m.Runs.specs[0]
        p = dict(s0.strategy.params)
        p.update(buffer_mode='gross', buffer_use='margin')
        m.Runs.specs[run] = dataclasses.replace(
            s0, strategy=dataclasses.replace(s0.strategy, params=tuple(p.items())),
            label='W1 rule, gross buffer, buffer used for margin')
    T = int(m.Path.horizon)
    P = m.Path[0]
    R = P.Run[run]
    man['spec'] = repr(R.run_spec())
    man['seconds'].update(cp.run_phases(m, R, T))
    v0, last = R.v0(), R.last()
    months = list(range(v0, last + 1))
    decisions = [t for t in months if R.is_decision(t)]
    man.update(v0=v0, last=last, T=T, decisions=decisions, C=int(R.C), REP=int(R.REP),
               NS=int(R.NS))
    t0 = time.perf_counter()
    log = replay.trade_log(R)
    man['files']['log.pkl'] = cp.dump(log, rd / 'log.pkl')
    rep = replay.replay(log)
    man['replay'] = {k: v for k, v in rep.items() if k not in ('closing_cash',)}
    man['seconds']['trade_log_and_replay'] = time.perf_counter() - t0
    t0 = time.perf_counter()
    man['files'].update(cp.capture_path(m, R, T, out, log))
    sz, pools_name = cp.capture_pools(m, R, out, decisions)
    man['files'].update(sz)
    man['pools_file'] = pools_name
    tf = out / 'path0' / 'templates.pkl'
    if not tf.exists():
        tpl = {dm: m.Universe.template(dm) for dm in decisions}
        man['files']['templates.pkl'] = cp.dump(tpl, tf)
    man['seconds']['path_level'] = time.perf_counter() - t0
    t0 = time.perf_counter()
    seen = set(R.qty(v0 - 1))
    for t in months:
        seen |= set(R.qty(t)) | set(R.trades(t)['dq']) | set(R.new_cohorts(t))
    books = {d: R.cohort(d).book for d in sorted(seen)}
    man['cohorts'] = sorted(int(d) for d in seen)
    man['files']['books.pkl'] = cp.dump(books, rd / 'books.pkl')
    man['seconds']['books'] = time.perf_counter() - t0
    t0 = time.perf_counter()
    o = R.opening()
    opening = dict(q={d: cp.arr(u) for d, u in R.qty(v0 - 1).items()},
                   enc={d: cp.arr(u) for d, u in R.enc(v0 - 1).items()},
                   cash=cp.arr(R.cash(v0 - 1)), coll=cp.arr(R.coll(v0 - 1)),
                   free_cash=cp.arr(o['cash']), coll_cash=bool(o['coll_cash']),
                   stated=o['stated'], value=float(R.value(v0 - 1)), shared=bool(o['shared']))
    vals = {v0 - 1: {d: cp.unit_values(R.val(d, v0 - 1)) for d in R.qty(v0 - 1)}}
    monthly, plans = {}, {}
    dropped = set()
    for t in months:
        tr = R.trades(t)
        pl = tr['plan']
        plans[t] = dataclasses.replace(pl, diagnostics=cp.picklable(
            dict(pl.diagnostics), f'plan[{t}].diagnostics', dropped))
        new = R.new_cohorts(t)
        rec, lost = R.receipts_detail(t)
        sw, swc = R.sweep(t)
        ids = R.merge_ids(t)
        rowmap = None
        if ids:
            rowmap = [(int(i), int(r_)) for i, r_ in R.merged(R.pf.MERGE_BASE + t + 1)['rowmap']]
        rec_t = dict(
            decision=bool(R.is_decision(t)), plan=cp.plan_dict(pl),
            new_cohorts={d: cp.arr(u) for d, u in new.items()},
            dq={d: cp.arr(u) for d, u in tr['dq'].items()},
            trade_cash=cp.arr(tr['trade_cash']), haircut=cp.arr(tr['haircut']),
            conv=cp.arr(tr['conv']), cost=cp.arr(tr['cost']), cost_rep=float(tr['cost_rep']),
            entry_cost=float(tr['entry_cost']), trade_cash_total=cp.arr(tr['cash']),
            receipts=cp.arr(rec), receipts_haircut=cp.arr(lost), cash_pre=cp.arr(R.cash_pre(t)),
            coll_pre=cp.arr(R.coll_pre(t)), vm_pre=cp.arr(R.vm_pre(t)),
            cash_call=cp.arr(R.cash_call(t)), mtm_pre=cp.arr(R.mtm(t, False)),
            mtm_post=cp.arr(R.mtm(t, True)), vm=cp.arr(R.vm(t)), sweep=cp.arr(sw),
            sweep_cost=float(swc), liquidity_pre=float(R.liquidity_pre(t)),
            cash_floor=float(R.cash_floor(t)), operating_base=float(R.operating_base(t)),
            funding_need=float(R.funding_need(t)), value_pre=float(R.value_pre(t)),
            merge_ids=tuple(int(i) for i in ids), merge_rowmap=rowmap,
            q={d: cp.arr(u) for d, u in R.qty(t).items()},
            enc={d: cp.arr(u) for d, u in R.enc(t).items()},
            cash=cp.arr(R.cash(t)), coll=cp.arr(R.coll(t)),
            shortfall=float(R.shortfall(t)))
        if R.is_decision(t):
            dd = R.decision(t)
            rec_t['decision_record'] = dict(
                plan=cp.plan_dict(dd['plan']), buffer=float(dd['buffer']),
                floor=float(dd['floor']), n_offered=int(dd['n_offered']),
                gap_pre=cp.arr(dd['gap_pre']), gap_post=cp.arr(dd['gap_post']),
                reinvest_sold=float(dd['reinvest_sold']),
                liquidity_after_decision=float(R.liquidity_after_decision(t)),
                buffer_after=float(R.buffer_after(t)))
        monthly[t] = rec_t
        vals[t] = {d: cp.unit_values(R.val(d, t))
                   for d in set(R.qty(t - 1)) | set(tr['dq']) | set(new)}
    man['seconds']['monthly'] = time.perf_counter() - t0
    man['files']['opening.pkl'] = cp.dump(opening, rd / 'opening.pkl')
    man['files']['monthly.pkl'] = cp.dump(monthly, rd / 'monthly.pkl')
    man['files']['plans.pkl'] = cp.dump(plans, rd / 'plans.pkl')
    man['plan_parts_not_picklable'] = sorted({__import__('re').sub(r'plan\[\d+\]', 'plan[*]', x)
                                              for x in dropped})
    man['files']['values.pkl'] = cp.dump(vals, rd / 'values.pkl')
    run_info = dict(spec=R.run_spec(), strategy_params=dict(R.strategy().params),
                    strategy_kind=R.strategy().kind)
    man['files']['run_spec.pkl'] = cp.dump(run_info, rd / 'run_spec.pkl')
    t0 = time.perf_counter()
    rows = [R.month_row(t) for t in months]
    with open(rd / 'month_rows.json', 'w') as f:
        json.dump(rows, f, default=float)
    man['seconds']['month_rows'] = time.perf_counter() - t0
    man['seconds']['total'] = time.perf_counter() - t_all
    man['peak_rss_mb'] = cp.rss_mb()
    with open(rd / 'manifest.json', 'w') as f:
        json.dump(man, f, indent=1, default=str)
    print(json.dumps(dict(what=what, replay=man['replay'], seconds=man['seconds'],
                          peak_rss_mb=man['peak_rss_mb']), default=str))


if __name__ == '__main__':
    sys.setrecursionlimit(100_000)
    main()
