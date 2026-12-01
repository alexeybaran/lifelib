"""X-COST parametric cost model for workloads W1-W5 (PLAN.md section 2).

    python cost_model.py [--units unit_costs.json] [--set name=value ...] [--json OUT]

Inputs: measured unit costs (a JSON file written by make_unit_costs.py from results/*.json, each
with an optimistic 'best' and a pessimistic 'worst' value) and workload parameters (defaults
below, override with --set).  Prints, per workload and per method, single-thread and
worker-scaled time and a memory estimate, both for best-case and worst-case unit costs.

Every formula is a product of measured unit costs and counts; nothing here is fitted.
Quantities NOT measured by X-COST (LP solve, proxy fitting, BSCR/RM method) are explicit
placeholder parameters, flagged in the output.
"""
import argparse, json, math
from pathlib import Path

HERE = Path(__file__).resolve().parent

# ---------------------------------------------------------------- workload parameters
PARAMS = {
    # book and horizon
    'catalog_instruments': 10_000, 'active_instruments': 5_000, 'flows_per_instrument': 31.5,
    'months': 600, 'decision_dates': 50, 'risk_shocks': 14,
    'policies': 10_000, 'policy_remaining_months': 468,       # liabilities: avg months to maturity
    # outer / stochastic
    'scenarios': 100, 'workers': 4,
    # EBS nesting
    'valuation_points': 30, 'paths': 9, 'trials_best': 2, 'trials_worst': 40,
    'inner_months': 480,                                        # inner run length at t0 (PLAN: ~480)
    'w5_runoff_shrinks': 1,       # 1: at annual point v the inner run and the liabilities have 12 v fewer
                                  #    months (closed liability book); 0: every point runs inner_months (PLAN)
    'inner_active_instruments': 5_000,
    'liab_shocks_per_decision_date': 0,                         # extra liability revaluations per date (W1)
    # proxy
    'proxy_fraction': 0.05, 'proxy_fit_hours': 0.1,             # PLACEHOLDER: fitting cost not measured
    # regulatory parameters from R1 (research/R1-bermuda-ebs-requirements.md, section 10):
    # 9 prescribed paths [verified]; stressed SBA reruns for the BSCR = 2.6x (with base-scenario
    # simplifications, 23 path-solves) to 7x (63 path-solves) the base BEL per point, INCLUDING
    # the base BEL [R1 estimate, tagged I]. RM = 6% CoC on ModECR_t projected annually to run-off;
    # proxies for ModECR_t are permitted [verified S6 266-270].
    'bscr_multiplier_low': 2.6, 'bscr_multiplier_high': 7.0,
    # RM case (b) 'recompute': at each future year y of the run-off from a point, ModECR_y is a
    # nested capital calculation = bscr_multiplier x a BEL on the remaining months (12 y less).
    # Case (a) 'proxy': ModECR_y from a driver, no nested runs (cost 0 here).
    # budgets
    'budget_W1_s': 5.0, 'budget_W2_ms': 25.0, 'budget_W3_s': 10.0, 'budget_W4_min': 15.0,
    'budget_W5_hours_on_workers': 24.0,                         # PLACEHOLDER "acceptable" for H9
    'lp_seconds_per_decision': 0.0,                             # PLACEHOLDER: X-OPT measures it
}


def load_units(path):
    return json.loads(Path(path).read_text())


def u(units, key, case):
    v = units[key]
    return v[case] if isinstance(v, dict) else v


def scaled(seconds, p, units):
    """Wall seconds on p['workers'] workers with the measured scaling (interpolated in log)."""
    w = p['workers']
    sc = units['scaling_collect_by_workers']
    if str(w) in sc:
        return seconds / sc[str(w)]
    return seconds / min(w, max(float(x) for x in sc.values()))


def asset_pass1_outer(p, units, case):
    """W1 assets: unit values and 14-shock risk at the decision dates (+ receipts build)."""
    flows = p['active_instruments'] * p['flows_per_instrument']
    v = flows * u(units, 'ns_per_flow_value', case) * 1e-9
    k = flows * u(units, 'ns_per_flow_risk14', case) * 1e-9
    return p['decision_dates'] * (v + k)


def portfolio_months(p, units, case, n_active, months):
    """Portfolio recursion: per month a compiled-Cell step, linear in active instruments."""
    per = u(units, 'trial_month_us_fixed', case) + n_active / 1000 * u(units, 'trial_month_us_per_1000', case)
    return months * per * 1e-6


def liab_projection(p, units, case, n_proj_per_policy, months):
    return p['policies'] * n_proj_per_policy * months * u(units, 'us_per_policy_month', case) * 1e-6


def runoff_active_fraction(months, lo=12, hi=360):
    """Average over months 0..months-1 of the share of a run-off book's flows still to come, for
    remaining terms uniform on lo..hi months and evenly spaced coupons (the X-COST sample book)."""
    terms = range(lo, hi + 1)
    mean_t = sum(terms) / len(terms)
    acc = 0.0
    for m in range(int(months)):
        acc += sum(max(0, t - m) for t in terms) / len(terms) / mean_t
    return acc / max(1, int(months))


def path_pass1(p, units, case, months):
    """Per regulatory path: monthly unit values along the path (value matrix) for the inner trials;
    the inner book runs off (no reinvestment), so each month values only the flows still to come."""
    flows = p['inner_active_instruments'] * p['flows_per_instrument']
    return months * flows * runoff_active_fraction(months) * u(units, 'ns_per_flow_value_matrix', case) * 1e-9


def bel_point(p, units, case, trials, reuse_liab, months):
    """One BEL at one point: paths x (path pass 1 + liabilities + trials x inner run)."""
    trial = portfolio_months(p, units, case, p['inner_active_instruments'], months)
    liab = liab_projection(p, units, case, 1, min(months, p['policy_remaining_months']))
    per_path = path_pass1(p, units, case, months) + trials * trial + (liab if reuse_liab else trials * liab)
    return p['paths'] * per_path


def rm_recompute(p, units, case, trials, reuse, months, mult):
    """RM case (b): a nested capital calculation (mult x BEL) at each future year of the run-off."""
    return sum(mult * bel_point(p, units, case, trials, reuse, months - 12 * y)
               for y in range(1, int(months // 12)))


def mem_bytes(p, units, n, months, kind):
    if kind == 'W1':
        R = p['catalog_instruments'] * months * 8
        VK = p['catalog_instruments'] * p['decision_dates'] * (1 + p['risk_shocks']) * 8
        qty = p['catalog_instruments'] * months * 8
        return R + VK + qty + units['dv01_peak_rss_mb'] * 2**20
    if kind == 'trial':   # shared path R, V (monthly) + one trial's retained qty
        return 3 * n * months * 8 + units['dv01_peak_rss_mb'] * 2**20


def fmt_t(s):
    if s < 1:
        return f'{s * 1e3:9.2f} ms'
    if s < 120:
        return f'{s:9.2f} s '
    if s < 7200:
        return f'{s / 60:9.2f} min'
    return f'{s / 3600:9.2f} h '


def run(p, units):
    rows = []
    for case in ('best', 'worst'):
        trials = p['trials_best'] if case == 'best' else p['trials_worst']
        # W1
        a = asset_pass1_outer(p, units, case) + portfolio_months(p, units, case, p['active_instruments'], p['months']) \
            + p['decision_dates'] * p['lp_seconds_per_decision']
        # liabilities: one actual projection to maturity + at each annual decision date d an
        # in-force revaluation of the remaining max(0, R - 12 d) months (x (1 + shocks))
        rem = p['policy_remaining_months']
        reval_months = sum(max(0, rem - 12 * d) for d in range(int(p['decision_dates'])))
        l = liab_projection(p, units, case, 1, min(p['months'], rem)) + \
            liab_projection(p, units, case, 1 + p['liab_shocks_per_decision_date'], reval_months)
        rows.append(('W1', case, 'assets+portfolio, 1 thread', a, p['budget_W1_s']))
        rows.append(('W1', case, 'liabilities, 1 thread', l, None))
        rows.append(('W1', case, 'peak memory GB (est.)', mem_bytes(p, units, 0, p['months'], 'W1') / 2**30, 1.0))
        # W2
        flows = p['catalog_instruments'] * p['flows_per_instrument']
        w2 = flows * u(units, 'ns_per_flow_risk14', case) * 1e-9
        rows.append(('W2', case, 'risk snapshot (base+14 shocks), 1 thread', w2, p['budget_W2_ms'] / 1e3))
        # W3 (t0): BEL alone, x capital multiplier, and + RM recomputed annually
        w3a = p['paths'] * (path_pass1(p, units, case, p['months']) + trials *
                            portfolio_months(p, units, case, p['inner_active_instruments'], p['months']))
        rows.append(('W3', case, f'assets only (path pass 1 + {trials} trials/path), 1 thread', w3a, None))
        for label, reuse in (('(a) full nesting', False), ('(b) liabilities reused across trials', True)):
            w3 = bel_point(p, units, case, trials, reuse, p['months'])
            rows.append(('W3', case, f'{label}, trials/path={trials}, BEL only, 1 thread', w3, p['budget_W3_s']))
            for mult in (p['bscr_multiplier_low'], p['bscr_multiplier_high']):
                rows.append(('W3', case, f'{label}, BEL+BSCR x{mult}, RM proxy, 1 thread', w3 * mult, None))
                rm = rm_recompute(p, units, case, trials, reuse, p['months'], mult)
                rows.append(('W3', case, f'{label}, BEL+BSCR x{mult}, RM recomputed yearly, 1 thread',
                             w3 * mult + rm, None))
        rows.append(('W3', case, 'peak memory GB (est.)',
                     mem_bytes(p, units, p['inner_active_instruments'], p['months'], 'trial') / 2**30, 1.0))
        # W4
        w4 = p['scenarios'] * (a + l)
        rows.append(('W4', case, f"{p['scenarios']} scen, 1 thread", w4, None))
        rows.append(('W4', case, f"{p['scenarios']} scen, {p['workers']} workers (measured scaling)",
                     scaled(w4, p, units), p['budget_W4_min'] * 60))
        # W5: scenarios x points; each point BEL (x capital multiplier) (+ RM recomputed)
        pts = p['scenarios'] * p['valuation_points']
        B = p['budget_W5_hours_on_workers'] * 3600
        vpts = range(int(p['valuation_points']))
        mv = [max(12, p['inner_months'] - 12 * v) if p['w5_runoff_shrinks'] else p['inner_months'] for v in vpts]

        def avg_point(fn):
            return sum(fn(m) for m in mv) / len(mv)
        for label, reuse in (('(a) full nesting', False), ('(b) liabilities reused', True)):
            per_pt = avg_point(lambda m: bel_point(p, units, case, trials, reuse, m))
            rows.append(('W5', case, f'{label}, BEL only, 1 thread', pts * per_pt, None))
            rows.append(('W5', case, f'{label}, BEL only, {p["workers"]} workers', scaled(pts * per_pt, p, units), B))
            for mult in (p['bscr_multiplier_low'], p['bscr_multiplier_high']):
                rows.append(('W5', case, f'{label}, BEL+BSCR x{mult}, RM proxy, {p["workers"]} workers',
                             scaled(pts * per_pt * mult, p, units), B))
                rm = avg_point(lambda m: rm_recompute(p, units, case, trials, reuse, m, mult))
                rows.append(('W5', case, f'{label}, BEL+BSCR x{mult}, RM recomputed yearly, {p["workers"]} workers',
                             scaled(pts * (per_pt * mult + rm), p, units), B))
        per_pt = avg_point(lambda m: bel_point(p, units, case, trials, True, m))
        n_pilot = math.ceil(pts * p['proxy_fraction'])
        for mult in (1.0, p['bscr_multiplier_low'], p['bscr_multiplier_high']):
            prox = n_pilot * per_pt * mult
            rows.append(('W5', case, f"(c) proxy fitted on {p['proxy_fraction']:.0%} = {n_pilot} points, liab reused, "
                         f"x{mult}, RM proxy, {p['workers']} workers (+fit placeholder)",
                         scaled(prox, p, units) + p['proxy_fit_hours'] * 3600, B))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--units', default=str(HERE / 'results' / 'unit_costs.json'))
    ap.add_argument('--set', nargs='*', default=[], help='name=value overrides of PARAMS')
    ap.add_argument('--json')
    a = ap.parse_args()
    p = dict(PARAMS)
    for kv in a.set:
        k, v = kv.split('=')
        if k not in p:
            raise SystemExit(f'unknown parameter {k}')
        p[k] = type(p[k])(float(v)) if not isinstance(p[k], str) else v
    units = load_units(a.units)
    rows = run(p, units)
    print('parameters:', json.dumps(p))
    print(f"{'W':3} {'case':5} {'what':78} {'estimate':>12}  vs budget")
    for w, case, what, val, budget in rows:
        if 'memory' in what:
            print(f'{w:3} {case:5} {what:78} {val:9.2f} GB   {"<= %.0f GB" % budget}')
            continue
        verdict = '' if budget is None else ('within' if val <= budget else f'OVER x{val / budget:,.1f}')
        print(f'{w:3} {case:5} {what:78} {fmt_t(val)}  {verdict}')
    if a.json:
        Path(a.json).write_text(json.dumps({'params': p, 'rows': rows}, indent=1))
    return rows


if __name__ == '__main__':
    main()
