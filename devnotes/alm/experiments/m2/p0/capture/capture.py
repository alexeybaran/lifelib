"""P0 A3: capture one Milestone I W1 run for the Milestone II X1 harness (spec: ../X1-SPEC.md §3).

usage:
    HOME=/root PYTHONPATH=/home/user/alm_build/review-plat1 ALM_BUILD=/root/alm_build/core1 \
    taskset -c 1 /root/.venv-alm/bin/python capture.py RUN OUT [--decision-inputs 11,299,587]

RUN  W1 run id on path 0 (0 = rule, 2 = LP; any run of bench/w1_build.py's specs works)
OUT  capture root (default /root/alm_build/m2/capture); writes OUT/path0/ (shared by every run on
     path 0: market, liabilities, struck candidate pools; written once) and OUT/run<RUN>/

Runs the Milestone I compiled build unchanged: the core is imported from the tree the build was
made from (M1_CORE, default /home/user/alm_build/integ/devnotes/alm/core: almcore_path's guard
refuses any other tree), the W1 inputs from M1_W1 (default /root/alm_build/core1/w1), bound to the
one compiled model (ALM_BUILD/small) by ``model.export.load(W1, 'core_model_cy')`` -- exactly as
perf/full_run.py does.  The run is evaluated month by month (cash, coll), then everything below is
read back from the model's cached Cells (reads only; nothing is re-decided).  Files are pickles
(protocol 5) of plain dicts, lists and NumPy arrays; a few hold almcore objects (books, plans, the
scenario set) and need almcore importable to load.  See MANIFEST.md beside this file.
"""
import dataclasses
import json
import os
import pickle
import platform
import sys
import time
from pathlib import Path

M1_CORE = os.environ.get('M1_CORE', '/home/user/alm_build/integ/devnotes/alm/core')
M1_W1 = os.environ.get('M1_W1', '/root/alm_build/core1/w1')
sys.path.insert(0, M1_CORE)
import almcore_path  # noqa: E402,F401  (guard: the build must come from M1_CORE)
almcore_path.setup()
import numpy as np  # noqa: E402

from almcore import assetlib  # noqa: E402
import almcore.marketlib as mkl  # noqa: E402
from model import export, replay  # noqa: E402
from model import helpers as mh  # noqa: E402


def dump(obj, path):
    tmp = Path(str(path) + '.tmp')
    with open(tmp, 'wb') as f:
        pickle.dump(obj, f, protocol=5)
    tmp.replace(path)
    return path.stat().st_size


def arr(x):
    return np.array(x, dtype=float, copy=True)


def rss_mb():
    with open('/proc/self/status') as f:
        for line in f:
            if line.startswith('VmHWM'):
                return int(line.split()[1]) / 1024
    return float('nan')


def n_table(m):
    """The market contexts' table length (a Reference of Path[s].Market; build.py: 1801)."""
    for get in (lambda: m.Path[0].Market[1, -1].n_table, lambda: m.Path.Market.n_table):
        try:
            return int(get())
        except Exception:                               # noqa: BLE001
            pass
    return 1801


def run_phases(m, R, T):
    """As perf/full_run.py's 'plain' mode: market, liabilities at the closes, opening receipts,
    the month loop (cash and collateral of every month).  Seconds per phase (informational:
    this capture process is not the timing protocol of X1-SPEC §6)."""
    P = m.Path[0]
    L = P.Liabilities
    ph = {}
    t0 = time.perf_counter()
    P.scen_path()
    P.fixings()
    for a in range(T + 1):
        P.Market[a, -1].context()
    ph['market'] = time.perf_counter() - t0
    t0 = time.perf_counter()
    if hasattr(L, 'actual_sums'):
        L.actual_sums()
    for v in [t for t in range(-1, T - 1) if (t + 1) % 12 == 0]:
        L.value(v, -1)
        L.sensitivities(v)
        L.expected_flows(v)
    ph['liabilities'] = time.perf_counter() - t0
    t0 = time.perf_counter()
    if 0 in R.opening()['q'] and R.shared(0):
        P.opening_R()
    ph['opening_R'] = time.perf_counter() - t0
    t0 = time.perf_counter()
    for t in range(R.v0(), R.last() + 1):
        R.cash(t)
        R.coll(t)
    ph['run'] = time.perf_counter() - t0
    return ph


def unit_values(v):
    return dict(pv=arr(v.pv), pvc=arr(v.pvc), pvd=arr(v.pvd), lv=arr(v.lv))


def picklable(x, path, dropped):
    """``x`` with every part that does not pickle replaced by its type name; the key paths
    replaced are added to ``dropped`` (the LP plans' diagnostics hold HiGHS objects)."""
    if isinstance(x, dict):
        return {k: picklable(v, f'{path}/{k}', dropped) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        y = [picklable(v, f'{path}[{i}]', dropped) for i, v in enumerate(x)]
        return type(x)(y) if isinstance(x, list) else tuple(y)
    try:
        pickle.dumps(x, protocol=5)
        return x
    except Exception:                                   # noqa: BLE001
        dropped.add(f'{path}: {type(x).__module__}.{type(x).__qualname__}')
        return f'<not picklable: {type(x).__module__}.{type(x).__qualname__}>'


def plan_dict(pl):
    """A TradePlan as a plain dict (the object itself is pickled too, in plans.pkl)."""
    out = {}
    for k in ('as_of', 'status', 'method', 'ncur', 'fx_cost_rate', 'objective', 'inputs_digest'):
        out[k] = getattr(pl, k)
    for k in ('buy_rows', 'buy_units', 'buy_price', 'buy_cash', 'buy_ccy', 'sell_cohort',
              'sell_row', 'sell_units', 'sell_dq', 'sell_price', 'sell_cash', 'sell_ccy',
              'fx_from', 'fx_to', 'fx_amount', 'fx_rate', 'cost', 'cash_delta'):
        out[k] = np.array(getattr(pl, k), copy=True)
    out['objective_parts'] = dict(pl.objective_parts)
    return out


def capture_path(m, R, T, out, log):
    """Path-level inputs, identical for every run on path 0 (written once)."""
    P = m.Path[0]
    d = out / 'path0'
    d.mkdir(parents=True, exist_ok=True)
    sizes = {}
    if not (d / 'market.pkl').exists():
        S = m.Scenarios
        mk = P.Market[1, -1]
        market = dict(
            set_info=P.set_info(), scen_path=P.scen_path(), fixings=P.fixings(),
            n_table=n_table(m), shock_list=list(S.shock_list),
            shock_names=[s.name() for s in S.shock_list],
            # per month t of the run: acc(t) (cash accrual over month t), fxv(t) (close t), the
            # close's date; node t + 1 is the close of month t (ctx(t) = Market[t + 1, -1])
            acc={t: arr(P.acc(t)) for t in range(0, T)},
            fxv={t: arr(P.fxv(t)) for t in range(-1, T)},
            date={t: int(P.ctx(t).date) for t in range(-1, T)},
            cash_rate={t: arr(P.Market[t, -1].context().cash) for t in range(0, T)},
            how=('ctx(t) = marketlib.make_context(set_info, scen_path, t + 1, Shock("none"), '
                 'n_table, fixings); shocked: shock_list[j] in place of Shock("none")'))
        sizes['market.pkl'] = dump(market, d / 'market.pkl')
    if not (d / 'liabilities.pkl').exists():
        closes = [c for c in m.Path.closes if c < T]
        L = P.Liabilities
        liab = dict(payment={t: float(L.payment(t)) for t in range(0, T)},
                    closes=closes,
                    expected_flows={c: arr(L.expected_flows(c)) for c in closes},
                    value={c: float(P.liab_value(c)) for c in closes},
                    kr={c: arr(P.liab_kr(c)) for c in closes},
                    REP=int(R.REP), C=int(R.C))
        sizes['liabilities.pkl'] = dump(liab, d / 'liabilities.pkl')
    if not (d / 'universe.pkl').exists():
        U = m.Universe
        uni = dict(csas=U.csas, codes=U.codes, opening_book=U.opening_book,
                   opening_weights=arr(U.opening_weights),
                   strategy_defaults=dict(m.Strategy.defaults))
        sizes['universe.pkl'] = dump(uni, d / 'universe.pkl')
    return sizes


def capture_pools(m, R, out, decisions):
    """The candidate pools struck at each decision (path-level, shared by runs with the same
    strike costs; one file per cost key)."""
    P = m.Path[0]
    key = mh.pool_key(R.param('swap_cost_bp_yr'), R.param('fx_cost'), R.param('xccy_cost_bp_yr'))
    import hashlib
    f = out / 'path0' / f'pools_{hashlib.md5(repr(key).encode()).hexdigest()[:8]}.pkl'
    if f.exists():
        return {}, f.name
    pools = {'key': key}
    for dm in decisions:
        pool, dcost = P.pool_struck(dm, key)
        pools[dm] = dict(book=pool.book, dcost=arr(dcost))
    return {f.name: dump(pools, f)}, f.name


def main():
    a = sys.argv[1:]
    run = int(a[0])
    out = Path(a[1] if len(a) > 1 and not a[1].startswith('--') else '/root/alm_build/m2/capture')
    dec_in = (11, 299, 587)
    if '--decision-inputs' in a:
        s = a[a.index('--decision-inputs') + 1]
        dec_in = tuple(int(x) for x in s.split(',') if x)
    rd = out / f'run{run}'
    rd.mkdir(parents=True, exist_ok=True)
    man = dict(run=run, m1_core=M1_CORE, m1_w1=M1_W1, alm_build=os.environ.get('ALM_BUILD'),
               compiled=str(export.compiled_dir()), python=sys.version, host=platform.node(),
               started=time.strftime('%Y-%m-%d %H:%M:%S'), files={}, seconds={})
    t_all = time.perf_counter()
    t0 = time.perf_counter()
    m = export.load(M1_W1, 'core_model_cy')
    man['seconds']['load'] = time.perf_counter() - t0
    T = int(m.Path.horizon)
    P = m.Path[0]
    R = P.Run[run]
    man['spec'] = repr(R.run_spec())
    man['seconds'].update(run_phases(m, R, T))
    v0, last = R.v0(), R.last()
    months = list(range(v0, last + 1))
    decisions = [t for t in months if R.is_decision(t)]
    man.update(v0=v0, last=last, T=T, decisions=decisions, C=int(R.C), REP=int(R.REP),
               NS=int(R.NS))

    # 1. the independent replay's trade log and its result (the A3 pass condition)
    t0 = time.perf_counter()
    log = replay.trade_log(R)
    man['files']['log.pkl'] = dump(log, rd / 'log.pkl')
    rep = replay.replay(log)
    man['replay'] = {k: v for k, v in rep.items() if k not in ('closing_cash',)}
    man['seconds']['trade_log_and_replay'] = time.perf_counter() - t0

    # 2. path-level inputs (market, liabilities, universe, struck pools)
    t0 = time.perf_counter()
    man['files'].update(capture_path(m, R, T, out, log))
    sz, pools_name = capture_pools(m, R, out, decisions)
    man['files'].update(sz)
    man['pools_file'] = pools_name
    man['seconds']['path_level'] = time.perf_counter() - t0

    # 3. books of every cohort the run held or bought (unattached; attach with set_info, csas)
    t0 = time.perf_counter()
    seen = set(R.qty(v0 - 1))
    for t in months:
        seen |= set(R.qty(t)) | set(R.trades(t)['dq']) | set(R.new_cohorts(t))
    books = {d: R.cohort(d).book for d in sorted(seen)}
    man['cohorts'] = sorted(int(d) for d in seen)
    man['files']['books.pkl'] = dump(books, rd / 'books.pkl')
    man['seconds']['books'] = time.perf_counter() - t0

    # 4. per month: plan, trades, new cohorts, merges, the month's intermediate quantities and
    #    the closing state (the carry); per-unit values of every cohort valued in the month
    t0 = time.perf_counter()
    o = R.opening()
    opening = dict(q={d: arr(u) for d, u in R.qty(v0 - 1).items()},
                   enc={d: arr(u) for d, u in R.enc(v0 - 1).items()},
                   cash=arr(R.cash(v0 - 1)), coll=arr(R.coll(v0 - 1)),
                   free_cash=arr(o['cash']), coll_cash=bool(o['coll_cash']),
                   stated=o['stated'], value=float(R.value(v0 - 1)),
                   shared=bool(o['shared']))
    vals = {v0 - 1: {d: unit_values(R.val(d, v0 - 1)) for d in R.qty(v0 - 1)}}
    monthly, plans = {}, {}
    dropped = set()
    for t in months:
        tr = R.trades(t)
        pl = tr['plan']
        plans[t] = dataclasses.replace(pl, diagnostics=picklable(
            dict(pl.diagnostics), f'plan[{t}].diagnostics', dropped))
        new = R.new_cohorts(t)
        rec, lost = R.receipts_detail(t)
        sw, swc = R.sweep(t)
        ids = R.merge_ids(t)
        rowmap = None
        if ids:
            rowmap = [(int(i), int(r_)) for i, r_ in R.merged(R.pf.MERGE_BASE + t + 1)['rowmap']]
        rec_t = dict(
            decision=bool(R.is_decision(t)), plan=plan_dict(pl),
            new_cohorts={d: arr(u) for d, u in new.items()},
            dq={d: arr(u) for d, u in tr['dq'].items()},
            trade_cash=arr(tr['trade_cash']), haircut=arr(tr['haircut']), conv=arr(tr['conv']),
            cost=arr(tr['cost']), cost_rep=float(tr['cost_rep']),
            entry_cost=float(tr['entry_cost']), trade_cash_total=arr(tr['cash']),
            receipts=arr(rec), receipts_haircut=arr(lost), cash_pre=arr(R.cash_pre(t)),
            coll_pre=arr(R.coll_pre(t)), vm_pre=arr(R.vm_pre(t)), cash_call=arr(R.cash_call(t)),
            mtm_pre=arr(R.mtm(t, False)), mtm_post=arr(R.mtm(t, True)), vm=arr(R.vm(t)),
            sweep=arr(sw), sweep_cost=float(swc), liquidity_pre=float(R.liquidity_pre(t)),
            cash_floor=float(R.cash_floor(t)), operating_base=float(R.operating_base(t)),
            funding_need=float(R.funding_need(t)), value_pre=float(R.value_pre(t)),
            merge_ids=tuple(int(i) for i in ids), merge_rowmap=rowmap,
            # closing state after month t (the carry fields of X1-SPEC §1)
            q={d: arr(u) for d, u in R.qty(t).items()},
            enc={d: arr(u) for d, u in R.enc(t).items()},
            cash=arr(R.cash(t)), coll=arr(R.coll(t)))
        if R.is_decision(t):
            dd = R.decision(t)
            rec_t['decision_record'] = dict(
                plan=plan_dict(dd['plan']), buffer=float(dd['buffer']), floor=float(dd['floor']),
                n_offered=int(dd['n_offered']), gap_pre=arr(dd['gap_pre']),
                gap_post=arr(dd['gap_post']), reinvest_sold=float(dd['reinvest_sold']),
                liquidity_after_decision=float(R.liquidity_after_decision(t)),
                buffer_after=float(R.buffer_after(t)))
        monthly[t] = rec_t
        vals[t] = {d: unit_values(R.val(d, t))
                   for d in set(R.qty(t - 1)) | set(tr['dq']) | set(new)}
    man['seconds']['monthly'] = time.perf_counter() - t0
    man['files']['opening.pkl'] = dump(opening, rd / 'opening.pkl')
    man['files']['monthly.pkl'] = dump(monthly, rd / 'monthly.pkl')
    man['files']['plans.pkl'] = dump(plans, rd / 'plans.pkl')
    # what the plans carried that does not pickle (with the month replaced by *)
    man['plan_parts_not_picklable'] = sorted({__import__('re').sub(r'plan\[\d+\]', 'plan[*]', x)
                                              for x in dropped})
    man['files']['values.pkl'] = dump(vals, rd / 'values.pkl')
    run_info = dict(spec=R.run_spec(), strategy_params=dict(R.strategy().params),
                    strategy_kind=R.strategy().kind)
    man['files']['run_spec.pkl'] = dump(run_info, rd / 'run_spec.pkl')

    # 5. the read-back aggregates (month_row) as the Milestone I report produces them
    t0 = time.perf_counter()
    rows = [R.month_row(t) for t in months]
    with open(rd / 'month_rows.json', 'w') as f:
        json.dump(rows, f, default=float)
    man['files']['month_rows.json'] = (rd / 'month_rows.json').stat().st_size
    man['seconds']['month_rows'] = time.perf_counter() - t0

    # 6. a context rebuilt from the captured market equals the model's (unit values bit-equal)
    t0 = time.perf_counter()
    info, sp, fx = P.set_info(), P.scen_path(), P.fixings()
    nt = n_table(m)
    chk = {}
    for t in (v0, 11, 300, last):
        c = mkl.make_context(info, sp, t + 1, mkl.Shock('none'), nt, fx)
        d = min(R.qty(t - 1))
        got = assetlib.values(R.cohort(d), c).pv
        ref = R.val(d, t).pv
        chk[t] = dict(cohort=int(d), max_abs=float(np.max(np.abs(got - ref))) if len(ref) else 0.0,
                      bit_equal=bool(np.array_equal(got, ref)))
    man['context_rebuild_check'] = chk
    man['seconds']['context_check'] = time.perf_counter() - t0

    # 7. decision inputs at a few decisions (the inputs a strategy sees; for X10 / X4 timing).
    #    Decision[dm] was released by the run; reading it again recomputes its inputs from the
    #    cached state (the plan is not re-decided here).
    t0 = time.perf_counter()
    di = {}
    for dm in dec_in:
        if dm in decisions:
            try:
                di[dm] = R.Decision[dm].inputs()
            except Exception as e:                      # noqa: BLE001
                man.setdefault('decision_inputs_error', {})[dm] = repr(e)[:300]
    if di:
        man['files']['decision_inputs.pkl'] = dump(di, rd / 'decision_inputs.pkl')
    man['seconds']['decision_inputs'] = time.perf_counter() - t0

    man['seconds']['total'] = time.perf_counter() - t_all
    man['peak_rss_mb'] = rss_mb()
    with open(rd / 'manifest.json', 'w') as f:
        json.dump(man, f, indent=1, default=str)
    print(json.dumps(dict(run=run, replay=man['replay'], seconds=man['seconds'],
                          peak_rss_mb=man['peak_rss_mb'], ctx=chk), default=str))


if __name__ == '__main__':
    sys.setrecursionlimit(100_000)
    main()
