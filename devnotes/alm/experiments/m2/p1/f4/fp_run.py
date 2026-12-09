"""F4: fixed proportions that sells and buys, tops up holdings, keeps cash at the floor
(``m2/fixedprop2.py``), on W1 run 0's path, against the run's rule.

usage:
  python fp_run.py check [RUN]              functional: identities, shares, floor, rows over
                                            time -> results/check_<run>.json
  quiet-run taskset -c 3 python fp_run.py time RUN fixed|rule [m1|py]  -> results/timing.jsonl
      m1: Milestone I kernel entry, every row of a cohort valued (rows as today);
      py: F2's native entry, zero-unit rows skipped
  quiet-run taskset -c 3 python fp_run.py scale [REPEATS]                -> results/scale.jsonl
      cost per decision on synthetic books: 1k/5k/20k/50k held rows x 100/1k/10k candidates
Strategy mode; between decisions the run's own funding rule (as every strategy).
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
sys.path.insert(0, str(HERE.parent / 'x01'))
import env  # noqa: E402
env.setup()
import numpy as np  # noqa: E402
import fixedprop2 as fp  # noqa: E402
import step as st  # noqa: E402
from almcore import portfoliolib as pf, assetlib  # noqa: E402
from model import helpers as mh  # noqa: E402
from identity import setup_run  # noqa: E402

_pc = time.perf_counter


def setup(run, strat_name):
    path, spec, S, P, strat = setup_run(env.CAPTURE, run, 'strategy')
    if strat_name == 'fixed':
        strat = fp.FixedProportions2(S.params, P=P)      # funding between decisions: pro rata
    elif strat_name == 'fixed-m1fund':
        strat = fp.FixedProportions2(S.params)            # funding: the run's Milestone I rule
    return path, spec, S, P, strat


class Obs:
    """Functional observer (the step's emit): rows over time, identities."""

    def __init__(self, path, P, strat):
        self.path, self.P, self.strat = path, P, strat
        self.rows, self.live = [], []
        self.prev_q = None
        self.worst = dict(cash_rollforward=0.0, trade_cash=0.0, units_rollforward=0.0,
                          shares_after=0.0, floor_gap_rel=0.0, book_value=0.0)
        self.dec = []
        self.bv = None
        self.lots = {}          # cohort -> average price paid per unit (array)
        self.nfund = 0
        self.fund_gap = []

    def __call__(self, M):
        P, t = self.P, M.t
        f = self.path.fxv[t]
        self.rows.append(int(sum(len(u) for u in M.qty.values())))
        self.live.append(int(sum(int(np.count_nonzero(u)) for u in M.qty.values())))
        # cash roll-forward: cash = carried x accrual + receipts - payment + trades + margin + sweep
        r = M.cash - (M.cash_pre + M.trade_cash + M.conv + M.vm.sum(axis=0) + M.sweep)
        self.worst['cash_rollforward'] = max(self.worst['cash_rollforward'],
                                             float(np.abs(r).max()) / max(1.0, abs(M.value)))
        # units roll-forward: q(t) = q(t-1) + dq, matured rows zeroed (no merges in run 0)
        q0 = self.prev_q
        if q0 is not None:
            for d, u in M.qty.items():
                base = q0.get(d, np.zeros(len(u))) + M.dq.get(d, 0.0)
                if d in M.new and d not in M.dq:
                    base = base + np.asarray(M.new[d], float)
                lp = M.books[d].pk_last_pay
                base = np.where(lp <= self.path.date[t] if hasattr(self.path, 'date') else False,
                                0.0, base)
                self.worst['units_rollforward'] = max(self.worst['units_rollforward'],
                                                      float(np.max(np.abs(u - base), initial=0.0)))
        # book value at price paid, average-cost lots: purchases at value, relief at average
        bought = relieved = 0.0
        for d, u in M.qty.items():
            a = self.lots.get(d)
            prev = (q0 or {}).get(d)
            if d in M.new:
                a = np.asarray(M.books[d].pk_cost, float).copy()
                bought += float(np.asarray(M.new[d], float) @ a)
            elif prev is not None:
                dq = u - prev
                p = M.vals[d].pvc
                up = dq > 0
                if up.any():
                    bought += float(dq[up] @ p[up])
                    a = a.copy()
                    a[up] = (prev[up] * a[up] + dq[up] * p[up]) / u[up]
                dn = dq < 0
                relieved += float(-dq[dn] @ a[dn])
            self.lots[d] = a
        for d in (q0 or {}):
            if d not in M.qty:
                relieved += float(q0[d] @ self.lots.pop(d))
        bv = sum(float(u @ self.lots[d]) for d, u in M.qty.items())
        if self.bv is not None:
            e = abs(bv - (self.bv + bought - relieved)) / max(1.0, abs(bv))
            self.worst['book_value'] = max(self.worst['book_value'], e)
        self.bv = bv
        if M.plan.method == 'prorata_funding':
            self.nfund += 1
            liq = float(mh.liquidity(M.cash, f, P.REP, P.param('fx_cost')))
            self.fund_gap.append((liq - M.cash_floor) / max(1.0, M.cash_floor))
        if M.plan.method == 'fixed':
            # trade cash = -(value bought - value sold) - cost (reporting currency)
            traded = sum(float(dq @ M.vals[d].pvc) for d, dq in M.dq.items())
            traded += sum(float(np.asarray(u, float) @ M.vals[d].pvc) for d, u in M.new.items()
                          if d not in M.dq)
            tcr = float(M.trade_cash @ f)
            e = abs(tcr - (-traded - M.cost_rep)) / max(1.0, abs(traded))
            self.worst['trade_cash'] = max(self.worst['trade_cash'], e)
            # shares after and liquidity against the floor
            cls_v = np.zeros(fp.G)
            for d, u in M.qty.items():
                cl, hs, lp, cash, ccy = fp.attrs(M.books[d])
                ok = cash & (u > 0) & (lp > self.path.date[t])
                cls_v += np.bincount(cl[ok], (u * M.vals[d].pvc)[ok], minlength=fp.G)
            sh = cls_v / cls_v.sum()
            ds = float(np.abs(sh - self.strat.w).max())
            liq = float(mh.liquidity(M.cash, f, P.REP, P.param('fx_cost')))
            gap = (liq - M.cash_floor) / max(1.0, M.cash_floor)
            self.worst['shares_after'] = max(self.worst['shares_after'], ds)
            self.worst['floor_gap_rel'] = max(self.worst['floor_gap_rel'], abs(gap))
            rec = self.strat.records[t]
            self.dec.append(dict(t=t, shares_dev=ds, floor=M.cash_floor, liquidity_after=liq,
                                 gap_rel=gap, rows=self.rows[-1], new_rows=rec['new_rows'],
                                 n_cohorts_traded=len(M.dq), x=rec['x']))
            # the existing plan check on the sales (a TradePlan of the negative changes)
            sc, sr, sd = [], [], []
            for d, dq in M.dq.items():
                if d in M.new:
                    continue
                i = np.flatnonzero(dq < 0)
                sc.append(np.full(len(i), d)), sr.append(i), sd.append(dq[i])
            if sc:
                from dataclasses import replace
                sdq = np.concatenate(sd)
                pl = replace(pf.empty_plan(t, P.C), sell_cohort=np.concatenate(sc),
                             sell_row=np.concatenate(sr), sell_dq=sdq, sell_units=-sdq)
                pf.check_applied(pl, self.prev_q, {}, {}, P.C, f'F4 sales at {t}')
        self.prev_q = {d: np.array(u) for d, u in M.qty.items()}
        return None


def cmd_check(a):
    run = int(a[0]) if a else 0
    path, spec, S, P, strat = setup(run, 'fixed')
    mis = [path.month_inputs(t, spec) for t in path.cap.months]
    obs = Obs(path, P, strat)
    P.emit = obs
    c0, _ = st.opening_carry(path, spec, P)
    obs.prev_q = {d: np.array(u) for d, u in c0.qty.items()}
    obs.lots = {d: np.asarray(c0.books[d].pk_cost, float) if c0.books[d].pk_cost is not None
                else np.zeros(c0.books[d].npkg) for d in c0.qty}
    t0 = _pc()
    st.run_loop(c0, mis, P, strat)
    res = dict(run=run, seconds=_pc() - t0, worst=obs.worst, decisions=obs.dec,
               rows_over_time=obs.rows, live_rows_over_time=obs.live,
               funding_months=obs.nfund, funding_gap_rel=obs.fund_gap,
               weights=strat.w.tolist(), tenor=strat.tau.tolist(), times=fp.TIMES,
               note='functional run (plan checks of the sales via portfoliolib.check_applied)')
    (HERE / 'results' / f'check_{run}.json').write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(dict(worst=obs.worst, rows=[obs.rows[i] for i in (0, 119, 299, 599)],
                          live=[obs.live[i] for i in (0, 119, 299, 599)],
                          max_rows=max(obs.rows), n_dec=len(obs.dec), n_fund=obs.nfund,
                          fund_gap=[min(obs.fund_gap, default=0), max(obs.fund_gap, default=0)]),
                     default=float))


def cmd_time(a):
    run = int(a[0])
    which = a[1]
    load = os.getloadavg()
    host = a[2] if len(a) > 2 else 'm1'
    path, spec, S, P, strat = setup(run, which)
    if host != 'm1':
        import nhost
        nhost.install(P, nhost.PyHost(nhost.load(), P.C, P.NS, host.endswith('-all')))
    mis = [path.month_inputs(t, spec) for t in path.cap.months]
    for dm in path.cap.manifest['decisions']:
        path.pool(dm)
    if which.startswith('fixed'):
        for dm in path.cap.manifest['decisions']:      # instrument attributes: path-level
            fp.attrs(path.pool(dm)[0])
    P.emit = st.emit_none
    c0, _ = st.opening_carry(path, spec, P)
    fp.attrs(c0.books[0]) if which.startswith('fixed') else None
    dt = [0.0]
    inner = strat.plan

    def timed(*x):
        t1 = _pc()
        try:
            return inner(*x)
        finally:
            dt[0] += _pc() - t1
    strat.plan = timed
    st.KERNEL.reset()
    st.KERNEL.timing = True
    for k in fp.TIMES:
        fp.TIMES[k] = 0
    t0 = _pc()
    carry, _, _ = st.run_loop(c0, mis, P, strat)
    loop = _pc() - t0
    K = st.KERNEL.as_dict()
    res = dict(run=run, strategy=which, host=host, loadavg_start=load, loop_s=loop,
               kernel_s=K['t_values'] + K['t_receipts'] + K['t_mtm'], rows_valued=K['rows_values'],
               decision_s=dt[0], fp_times=dict(fp.TIMES),
               rows_end=int(sum(len(u) for u in carry.qty.values())),
               outside_s=loop - (K['t_values'] + K['t_receipts'] + K['t_mtm']) - dt[0])
    with open(HERE / 'results' / 'timing.jsonl', 'a') as f:
        f.write(json.dumps(res, default=float) + '\n')
    print(json.dumps(res, default=float))


class _Ns:
    def __init__(self, **k):
        self.__dict__.update(k)


def cmd_scale(a):
    """Cost of one decision against held rows N and candidates K on synthetic books: rows of
    run 0's opening book (cash packages) repeated to N, in cohorts of 5,000 rows (a decision's
    loop is over cohorts); candidates: rows of the month-11 pool repeated to K.  The strategy's
    own code (``FixedProportions2.plan``) and the step's array trade application
    (``apply_array_plan``), with the run's values; timers: gather / arithmetic / new issue /
    checks / application."""
    reps = int(a[0]) if a else 20
    path, spec, S, P, strat0 = setup(0, 'fixed')
    mis = {t: path.month_inputs(t, spec) for t in path.cap.months}
    c0, _ = st.opening_carry(path, spec, P)
    t = 11
    mi = mis[t]
    ctx = path.ctx(t)
    b0 = c0.books[0]
    cls0, hs0, lp0, cash0, _ = fp.attrs(b0)
    good = np.flatnonzero(cash0 & (lp0 > mi.date + 400))
    pool0, _ = path.pool(t)
    pc, _, plp, pcash, _ = fp.attrs(pool0)
    pgood = np.flatnonzero(pcash & (plp > mi.date) & fp_elig(pool0, S.params))
    rng = np.random.default_rng(7)
    out = []
    for N in (1000, 5000, 20000, 50000):
        sizes = [min(5000, N - i) for i in range(0, N, 5000)]
        qty, books, vals = {}, {}, {}
        for j, n in enumerate(sizes):
            rows = np.sort(rng.choice(good, n, replace=n > len(good)))
            b = path.attach(assetlib.take(b0.book, rows), f'scale {N} {j}')
            books[j] = b
            vals[j] = assetlib.values(b, ctx)
            qty[j] = rng.uniform(1.0, 100.0, n)
        for K in (100, 1000, 10000):
            prow = np.sort(rng.choice(pgood, K, replace=K > len(pgood)))
            pool = path.attach(assetlib.take(pool0.book, prow), f'pool {K}')
            object.__setattr__(pool, '_m2_fp_elig', np.ones(K, bool))
            fp.attrs(pool)
            for d, b in books.items():
                fp.attrs(b)
            mi2 = _Ns(t=t, date=mi.date, fxv=mi.fxv, ctx=ctx,
                      path=_Ns(pool=lambda _t, p=pool: (p, None), drop_pool=lambda _t: None,
                               attach=path.attach, ctx=path.ctx))
            H = sum(float(q @ vals[d].pvc) for d, q in qty.items())
            tm = dict(gather=[], arith=[], new_issue=[], checks=[], apply=[], plan=[])
            nnew = 0
            for r in range(reps + 2):
                strat = fp.FixedProportions2(S.params)
                strat.w = np.array([0.4, 0, 0.1, 0.3, 0.2, 0, 0, 0, 0])
                # first decision sets tau; time the second (tau set, top-ups and new issues)
                c = _Ns(qty=qty, enc={}, books=books)
                M = _Ns(vals=vals, liquidity_pre=0.05 * H, cash_floor=0.02 * H)
                strat.plan(c, mi2, M, P)
                strat.tau[[0, 4]] += 600.0     # two classes with nothing at their tenor: new issues
                for k in fp.TIMES:
                    fp.TIMES[k] = 0
                t1 = _pc()
                plan, new = strat.plan(c, mi2, M, P)
                t2 = _pc()
                bk = dict(books)
                v2 = dict(vals)
                for d, (b, u) in new.items():
                    bk[d] = b
                    v2[d] = assetlib.values(b, ctx)
                M2 = _Ns()
                fp.apply_array_plan(c, mi2, M2, P, plan, {d: u for d, (b, u) in new.items()},
                                    bk, v2)
                if r >= 2:
                    for k in ('gather', 'arith', 'new_issue', 'checks', 'apply'):
                        tm[k].append(fp.TIMES[k])
                    tm['plan'].append(t2 - t1)
                    nnew = len(new)
            med = {k: float(np.median(v)) for k, v in tm.items()}
            dec = med['plan'] + med['apply']
            res = dict(N=N, K=K, cohorts=len(sizes), reps=reps, median_s=med,
                       decision_s=dec, ns_per_row=dec / N * 1e9, new_cohorts=nnew)
            out.append(res)
            print(json.dumps(res, default=float), flush=True)
    with open(HERE / 'results' / 'scale.jsonl', 'a') as f:
        for r in out:
            f.write(json.dumps(r, default=float) + '\n')


def fp_elig(pool, params):
    return mh.eligible(pool, params.get('eligible', ()))


if __name__ == '__main__':
    cmd, rest = sys.argv[1], sys.argv[2:]
    {'check': cmd_check, 'time': cmd_time, 'scale': cmd_scale}[cmd](rest)
