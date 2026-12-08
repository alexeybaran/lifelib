"""X17 (vi): candidate selection from the path's universe, (a) new issues, (b) plus seasoned
bonds at market price, (c) new issues only where no seasoned bond within a tenor tolerance.

usage:
  /root/.venv-alm/bin/python selection_runs.py MODE [--run runberm] [--tol 6] [--check]
  /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python selection_runs.py MODE --time
MODE: new | seasoned | tenor

One run (strategy mode, the rule or optimiser unchanged apart from the candidate set), valued
from the path's universe (``universe.Shared``, one month's tables kept).  Recorded:
  - per decision: candidates offered (new, seasoned), created, bought (of them seasoned);
  - per month: rows held (lots), cohorts, instruments held (distinct universe rows);
  - accounting identities per month (functional runs):
      cash      cash_t = cash_{t-1} acc_t + receipts_t - pay_t + trade cash + FX conversion
                + variation margin + sweep, from the path's inputs
      trades    trade cash (rep.) = sale proceeds - purchase price paid - costs - haircut,
                proceeds and price paid at the month's per-unit values
      book      BV_t = BV_{t-1} + purchases at price paid - cost of units sold - cost of units
                matured; BV = sum over lots of units x price paid (after merges)
      price     price paid per unit = the instrument's value in the purchase month
      value     (with --check) the run again with each cohort valued on its own book
                (``valuers.Rows``): every figure equal
  - time: loop, valuation, decisions; memory: peak RSS, universe tables, candidate books.
Results: results/selection_<run>_<mode>.json (functional), results/selection_timing.jsonl.
"""
import json
import os
import resource
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
sys.path.insert(0, str(HERE.parent / 'x01'))
import env  # noqa: E402
env.setup()
import numpy as np  # noqa: E402
import pathdata  # noqa: E402
import selection  # noqa: E402
import step as st  # noqa: E402
import universe  # noqa: E402
import valuers  # noqa: E402

_pc = time.perf_counter


class Timed:
    """Strategy wrapper: time in decisions (plan) and the decision records."""

    def __init__(self, inner):
        self.inner = inner
        self.t_plan = 0.0
        self.per = {}

    def plan(self, c, mi, M, P):
        t0 = _pc()
        out = self.inner.plan(c, mi, M, P)
        dt = _pc() - t0
        self.t_plan += dt
        self.per[mi.t] = dt
        return out

    def __getattr__(self, k):
        return getattr(self.inner, k)


class Acct:
    """Emit: the month's accounting identities and sizes (state kept between months)."""

    def __init__(self, P, mis, valuer, sel):
        self.P = P
        self.mi = {mi.t: mi for mi in mis}
        self.valuer = valuer
        self.sel = sel
        self.prev_q = None
        self.prev_books = None
        self.prev_cash = None
        self.bv = None
        self.rows = []
        self.open_cost = None           # opening lots: price = the opening valuation per unit

    def cost(self, att):
        b = att.book
        c = np.asarray(b.pk_cost, float)
        m = np.isnan(c)
        if m.any():
            org = np.asarray(b.pk_origin)[m]
            if np.any(org[:, 0] != 0):
                raise ValueError('a lot without a price that is not from the opening book')
            c = c.copy()
            c[m] = self.open_cost[org[:, 1]]
        return c

    def __call__(self, M):
        P, t = self.P, M.t
        mi = self.mi[t]
        f = mi.fxv
        q, books, vals = M.qty, M.books, M.vals
        cost = {d: self.cost(books[d]) for d in q}
        bv = float(sum(q[d] @ cost[d] for d in q))
        r = dict(t=t, rows=int(sum(np.count_nonzero(u) for u in q.values())), cohorts=len(q),
                 bv=bv, value=M.value)
        q0 = self.prev_q or {}
        # cash roll-forward from the path's inputs
        if self.prev_cash is not None:
            exp_cash = (self.prev_cash * mi.acc + M.receipts - mi.pay + M.trade_cash + M.conv
                        + M.vm.sum(axis=0) + M.sweep)
            r['cash_res'] = float(np.max(np.abs(M.cash - exp_cash)) / max(1.0, abs(M.value)))
        # trades: proceeds and price paid at the month's values; lots' cost
        dq = M.dq or {}
        purch = sold_cost = mat_cost = proceeds = realised = 0.0
        price_res = 0.0
        for d, x in dq.items():
            x = np.asarray(x, float)
            pv = vals[d].pv
            if d in q0:
                c = self.cost(self.prev_books[d])
                s = np.minimum(x, 0.0)
                proceeds += float(-s @ pv)
                sold_cost += float(-s @ c)
                realised += float(-s @ (pv - c))
                b = np.maximum(x, 0.0)
                purch += float(b @ c)            # (a top-up of an existing lot: none expected)
                r.setdefault('topups', 0)
                r['topups'] += int(np.count_nonzero(b))
            else:
                bk = M.books.get(d) if d in M.books else None
                c = self.cost(bk) if bk is not None else pv
                purch += float(x @ c)
                pr = np.abs(c - pv) / np.maximum(np.abs(pv), 1e-300)
                price_res = max(price_res, float(np.max(pr[x != 0])) if np.any(x != 0) else 0.0)
        for d, u in q0.items():
            lp = np.asarray(self.prev_books[d].book.pk_last_pay)
            m = lp <= mi.date
            if m.any():
                c = self.cost(self.prev_books[d])
                left = u + (np.asarray(dq[d], float) if d in dq else 0.0)
                mat_cost += float(left[m] @ c[m])
        if self.bv is not None:
            exp_bv = self.bv + purch - sold_cost - mat_cost
            r['bv_res'] = abs(bv - exp_bv) / max(1.0, abs(bv))
        if dq:
            tc = float(M.trade_cash @ f)
            exp_tc = proceeds - purch - float(np.asarray(M.cost, float) @ f) \
                - float(np.asarray(M.haircut, float) @ f)
            r['trade_res'] = abs(tc - exp_tc) / max(1.0, abs(M.value))
            r.update(purchases=purch, proceeds=proceeds, realised=realised, price_res=price_res)
        if mi.is_decision:
            r['instruments_held'] = self._instruments(q, books)
        self.prev_q = {d: np.array(u) for d, u in q.items()}
        self.prev_books = dict(books)
        self.prev_cash = np.array(M.cash)
        self.bv = bv
        self.rows.append(r)
        return None

    def _instruments(self, q, books):
        if not isinstance(self.valuer, universe.Shared):
            return None
        seen = set()
        for d, u in q.items():
            h = np.asarray(u) != 0
            for s, cpk, spk in self.valuer.groups(books[d]):
                for x in spk[h[cpk]]:
                    seen.add((s, int(x)))
        return len(seen)


def run_one(path, spec, mis, mode, tol, valuer_kind, acct):
    import decide
    import reinvest
    run_id = int(path.cap.manifest['run'])
    sel = selection.Selection(path, mode, tol)
    S = st.strategy_object(path, spec)
    P = st.make_policies(path, spec, S.params, S, trial=run_id)
    P.reinvest_policy = reinvest.reinvest
    strat = Timed(decide.Deciding(S, trial=run_id))
    U = None
    if valuer_kind == 'universe':
        U = universe.Universe(path, keep=False)
        P.valuer = universe.Shared(U)
        strat_ = universe.Recording(strat, P.valuer)
    else:
        P.valuer = valuers.Rows()
        strat_ = strat
    A = Acct(P, mis, P.valuer, sel) if acct else None
    if A is not None:
        A.open_cost = np.asarray(st.kvalues(path.opening_book(), path.ctx(spec.v0 - 1)).pv)
    P.emit = A if acct else st.emit_none
    st.KERNEL.reset()
    st.KERNEL.timing = True
    c0, _ = st.opening_carry(path, spec, P)
    t0 = _pc()
    carry, _, _ = st.run_loop(c0, mis, P, strat_)
    t_loop = _pc() - t0
    K = st.KERNEL.as_dict()
    recs = strat.inner.records
    dec = []
    for dm in sorted(sel.stats):
        e = dict(dm=dm, **sel.stats[dm], plan_s=strat.per.get(dm))
        rm = P.valuer.rowmap.get(dm + 1) if U is not None else None
        if rm is not None:
            src = rm[0] if isinstance(rm, tuple) else np.full(len(rm), dm + 1)
            e['bought'] = int(len(src))
            e['bought_seasoned'] = int(np.count_nonzero(src != dm + 1))
        if dm in recs:
            e['n_offered_rule'] = recs[dm].get('n_offered')
        dec.append(e)
    out = dict(mode=mode, tol=tol, valuer=valuer_kind, loop_s=t_loop, values_s=K['t_values'],
               plan_s=strat.t_plan, rows_valued=K['rows_values'],
               kernel=K, decisions=dec, universe_size=sel.universe_size(),
               maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
    if U is not None:
        out['universe'] = U.stats()
    # restore the path
    path.pool, path.drop_pool = sel.orig_pool, sel.orig_drop
    for k in ('new_issues', 'cand_source'):
        delattr(path, k)
    return out, (A.rows if A else None), carry


def summarise_acct(rows):
    g = lambda k: [r[k] for r in rows if k in r]   # noqa: E731
    return dict(cash_res_max=max(g('cash_res')), bv_res_max=max(g('bv_res')),
                trade_res_max=max(g('trade_res')) if g('trade_res') else None,
                price_res_max=max(g('price_res')) if g('price_res') else None,
                topups=sum(g('topups')), realised_total=sum(g('realised')),
                purchases_total=sum(g('purchases')), proceeds_total=sum(g('proceeds')))


def main():
    a = sys.argv[1:]
    mode = a[0]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d   # noqa: E731
    run = opt('--run', 'runberm')
    run = int(run) if run.isdigit() else run
    tol = int(opt('--tol', '6'))
    load = os.getloadavg()
    path = pathdata.PathData(env.CAPTURE, run)
    spec = path.cap.run_spec['spec']
    mis = [path.month_inputs(t, spec) for t in path.cap.months]
    for mi in mis:
        mi.ctx
    if '--time' in a:
        res, _, _ = run_one(path, spec, mis, mode, tol, 'universe', acct=False)
        res.update(run=run, loadavg_start=load)
        res.pop('decisions')
        with open(HERE / 'results' / 'selection_timing.jsonl', 'a') as f:
            f.write(json.dumps(res) + '\n')
        print(json.dumps({k: v for k, v in res.items() if k != 'kernel'}))
        return
    res, rows, carry = run_one(path, spec, mis, mode, tol, 'universe', acct=True)
    res['accounting'] = summarise_acct(rows)
    res['months'] = [{k: v for k, v in r.items() if k in ('t', 'rows', 'cohorts', 'bv', 'value',
                                                          'instruments_held')} for r in rows]
    if '--check' in a:
        res2, rows2, carry2 = run_one(path, spec, mis, mode, tol, 'rows', acct=True)
        diffs = []
        for x, y in zip(rows, rows2):
            for k in ('bv', 'value'):
                if not (x[k] == y[k] or (x[k] != x[k] and y[k] != y[k])):
                    diffs.append((x['t'], k, x[k], y[k]))
        same_cash = bool(np.array_equal(carry.cash, carry2.cash)) and \
            set(carry.qty) == set(carry2.qty) and \
            all(np.array_equal(carry.qty[d], carry2.qty[d]) for d in carry.qty)
        res['check_vs_own_book_valuation'] = dict(months_differing=len(diffs),
                                                  first=diffs[:3], final_carry_equal=same_cash,
                                                  loop_s_rows=res2['loop_s'])
    res.update(run=run, loadavg_start=load)
    (HERE / 'results' / f'selection_{run}_{mode}.json').write_text(json.dumps(res, indent=1,
                                                                             default=str))
    print(json.dumps({k: v for k, v in res.items() if k not in ('months', 'decisions', 'kernel')},
                     default=str)[:3000])
    print(json.dumps(res['decisions'][:3] + res['decisions'][-2:], default=str))


if __name__ == '__main__':
    main()
