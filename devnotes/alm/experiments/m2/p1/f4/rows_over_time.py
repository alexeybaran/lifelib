"""F4: rows held over time (rows in the cohorts' arrays, rows with units) for the fixed-proportion
policy (fixedprop2, pro-rata funding) and the run's rule, run 0's path -> results/rows_0.json."""
import json
import sys
from fp_run import HERE, setup, st, np  # noqa: E402

out = {}
for which in ('fixed', 'rule'):
    path, spec, S, P, strat = setup(0, which)
    mis = [path.month_inputs(t, spec) for t in path.cap.months]
    rows, live, coh = [], [], []

    def emit(M):
        rows.append(int(sum(len(u) for u in M.qty.values())))
        live.append(int(sum(int(np.count_nonzero(u)) for u in M.qty.values())))
        coh.append(len(M.qty))
    P.emit = emit
    c0, _ = st.opening_carry(path, spec, P)
    st.run_loop(c0, mis, P, strat)
    out[which] = dict(rows=rows, live=live, cohorts=coh, rows_sum=sum(rows), live_sum=sum(live))
    pick = [0, 59, 119, 239, 359, 479, 599]
    print(which, 'rows', [rows[i] for i in pick], 'live', [live[i] for i in pick],
          'cohorts', [coh[i] for i in pick], 'max', max(rows), 'sum rows', sum(rows), 'sum live', sum(live))
(HERE / 'results' / 'rows_0.json').write_text(json.dumps(out))
