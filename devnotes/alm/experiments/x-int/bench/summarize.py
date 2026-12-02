"""Compact tables from the raw outputs.  usage: summarize.py parity|stress|w2|w1 FILES..."""
import json
import statistics
import sys


def parity(path):
    d = json.load(open(path))
    for k, v in d.items():
        if ' vs ' in k:
            a, b = (x.rsplit('/', 1)[-1] for x in k.split(' vs '))
            for s, r in v.items():
                worst = max(x for q, x in r.items() if isinstance(x, float))
                print(f'  {a} vs {b}  scen {s:>4}: worst rel diff {worst:.1e}  '
                      f'cohorts same {r["same_cohorts"]}  selections same {r["same_selections"]}')
    for f, r in zip(d['files'], d['no_lookahead']):
        print(f'  no look-ahead ({f.rsplit("/", 1)[-1]}): identical through month '
              f'{r["identical_through_month"]}: {r["identical"]}; first difference month {r["first_month_that_differs"]}')
    for f, rr in d['identities_and_replay'].items():
        for s, r in rr.items():
            b = r['balance']
            print(f'  {f.rsplit("/", 1)[-1]:16s} scen {s:>4}: identities / balance: cash {r["id_cash_max"] / b:.1e} '
                  f'value {r["id_value_max"] / b:.1e} parts {r["id_parts_max"] / b:.1e} coll {r["id_coll_max"] / b:.1e} '
                  f'units {r["id_units_max"]:.0e}; replay cash rel {r["replay_cash_rel"]:.1e} units {r["replay_units_abs"]:.0e} '
                  f'coll {r["replay_coll_abs"]:.0e}; shortfall months {r["shortfall_months"]}, sale months {r["sale_months"]}')


def stress(paths):
    print(f'  {"buffer":>12s} {"buffer@23":>10s} {"call m29":>10s} {"liab m29":>9s} {"liq pre m29":>11s} '
          f'{"sold m29":>9s} {"sold m29-33":>11s}')
    for p in paths:
        d = json.loads(open(p).read())
        m = d['months']
        call = sum(m['29']['call_pre'])
        sold = sum(m[str(t)]['units_sold'] for t in range(29, 34))
        print(f'  {d["buffer_mult"]:>6.1f} {d["buffer_mode"]:>5s} {d["decision_23"]["buffer"]:>10.0f} {call:>10.0f} '
              f'{m["29"]["liab_payment"]:>9.0f} {m["29"]["liquidity_pre"]:>11.0f} {m["29"]["units_sold"]:>9.0f} {sold:>11.0f}')


def w2(path):
    d = json.load(open(path))
    print('  book:', d['book'])
    for k, v in d.items():
        if k != 'book':
            print(f'  {k:28s} min {v["min_ms"]:7.2f} ms  median {v["median_ms"]:7.2f} ms  routes {v["routes"]}')


def w1(paths):
    for p in paths:
        rows = [json.loads(x) for x in open(p) if x.strip()]
        if not rows:
            continue
        r0 = rows[0]
        keys = [k for k in r0['phases'] if not k.startswith('_')]
        print(f'  {p.rsplit("/", 1)[-1]}: n_open {r0["n_open"]}, T {r0["T"]}, repeats {len(rows)}, '
              f'max live packages {max(r0["live_packages"])}, live packages at 0/120/240/359 '
              f'{[r0["live_packages"][t] for t in (0, 120, 240, r0["T"] - 1)]}, max live flows {max(r0["live_flows"])}, '
              f'max cohorts {max(r0["cohorts"])}, decisions {r0["decisions"]}, candidates offered/selected '
              f'{r0["offered"]}/{r0["selected"]}, sale months {r0["sale_months"]}')
        for k in keys:
            xs = [r['phases'][k] for r in rows]
            print(f'    {k:14s} min {min(xs):8.3f} s  median {statistics.median(xs):8.3f} s')
        pk = {}
        for r in rows:
            for k, v in r['packages'].items():
                pk.setdefault(k, []).append(v)
        for k, xs in sorted(pk.items(), key=lambda kv: -min(kv[1])):
            print(f'      {k:30s} min {min(xs):7.3f} s  calls {rows[0]["calls"][k]}')
        if '_rss_mb' in r0['phases']:
            print('    RSS after phase (MB):', {k: round(v) for k, v in r0['phases']['_rss_mb'].items()})
        print(f'    peak RSS {min(r["peak_rss_mb"] for r in rows):.0f} MB, RSS after run '
              f'{min(r["rss_after_mb"] for r in rows):.0f} MB (before run {rows[0]["rss_before_run_mb"]:.0f}), '
              f'identities: cash {r0["summary"]["id_cash_max"]:.1e} value {r0["summary"]["id_value_max"]:.1e} '
              f'on balance {r0["summary"]["balance"]:.3e}; shortfall months {r0["summary"]["shortfall_months"]}')


if __name__ == '__main__':
    what, files = sys.argv[1], sys.argv[2:]
    {'parity': lambda: parity(files[0]), 'stress': lambda: stress(files),
     'w2': lambda: w2(files[0]), 'w1': lambda: w1(files)}[what]()
