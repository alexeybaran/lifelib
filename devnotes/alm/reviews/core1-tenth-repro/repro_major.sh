# Tenth check, major finding: strategy-supplied economics still taken as given (each pair: attack, then
# the same (path, run) untouched in a fresh process).  ~3 min.  Output: repro_major.out
source /home/user/alm_build/rev10-scratch/env.sh
cd /home/user/alm_build/rev10-scratch
for c in fx_fake_rate fund_negative_cost reinvest_bad buffer_after_neg; do nice -n 19 $PY attacks.py $c; done 2>/dev/null | grep '^{' > repro_major.out
nice -n 19 $PY attacks.py base_1_0 base_9001_15 base_9001_31 overbuy_0_70 2>/dev/null | grep '^{' >> repro_major.out
$PY -c "
import json
for l in open('repro_major.out'):
    d = json.loads(l); print(d['case'], d['s'], d['r'], d['result'], 'value_end', round(d.get('value_end', float('nan')), 2), 'id_value_rel', d.get('id_value_rel'), 'shortfall', round(d.get('shortfall_max', 0), 1), 'floor_gap', {k: round(v, 1) for k, v in d.get('floor_gap', {}).items()}, 'replay cash', d.get('replay', {}).get('monthly_cash_rel'))
"
