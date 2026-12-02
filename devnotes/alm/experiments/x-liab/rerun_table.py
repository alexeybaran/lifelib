"""Print rerun.sh's headline numbers next to REPORT.md's."""
import json, sys
from pathlib import Path
O = Path(sys.argv[1])
ex = json.loads((O / 'exact_hetero2000.json').read_text())['results']
print('exactness:', {k: f"{v['not_bit_equal']} of {v['values']} differ" for k, v in ex.items()})
for f in sorted(O.glob('*.json')):
    if f.name.startswith(('twins', 'hetero_')):
        d = json.loads(f.read_text())
        print(f"{f.stem:22s} {d['policies']} pol x {d['closes']} closes x {d['curves']} curves, "
              f"w{d['workers']}: {d['sweep_s']:.2f} s ({d['per_valuation_us']:.1f} us/valuation)")
acc = json.loads((O / 'accuracy_hetero2000.json').read_text())
bk = acc['decomposition']['book_by_key']
print('t0 parallel: full %.0f, discount-only %.0f' % (bk['parallel']['close_-1']['full'], bk['parallel']['close_-1']['discount_only']))
for name, e in acc['estimators'].items():
    print(f"estimator {name:20s} worst key error / |parallel|: max {e['max_abs_err_over_abs_parallel']:.3f}, median {e['median_abs_err_over_abs_parallel']:.4f}")
pe = acc['span_5_vs_12']['pnl_explain_g2pp']
print('5 vs 12 keys, G2++ P&L explain RMS error: t0 %.3f, median %.3f, max %.3f' % (
    pe['rms_err_over_rms_pnl_close_-1'], pe['rms_err_over_rms_pnl_median_over_closes'], pe['rms_err_over_rms_pnl_max_over_closes']))
c = json.loads((O / 'compression_hetero10000.json').read_text())['compression']['cf_abs+strata']
for k, v in c.items():
    worst = max(v[p]['sens_err_over_parallel_max_big_closes'] for p in v if isinstance(v[p], dict))
    val = max(v[p]['value_err_over_t0_value_max'] for p in v if isinstance(v[p], dict))
    print(f"compression 10,000 -> {v['representatives']}: value err <= {val:.3f} of t0 value, sens err <= {worst:.3f} of |parallel| (3 paths)")
