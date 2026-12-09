"""F9 B1: kernel seconds when each month computes only what is read, from the measured
whole-run stage times (results/summary.json: inl0 = pv, pvc, pvd of every held row; inl2 = pvd
of derivative rows only) shared out over months in proportion to live flows (all rows for inl0,
derivative-family rows for inl2; results/months_<run>.json).  An estimate, not a timing.
Months that read values: decisions, funding months, output months (monthly / quarterly /
annual); every other month reads only derivative rows' pvd (margin) and the receipts."""
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent / 'results'
S = json.loads((HERE / 'summary.json').read_text())
DER = [0, 3, 4]          # ASSET_SWAP, HEDGED_FX_BOND, IRS: the packages with a netting set
out = {}
for run in ('rule', 'simple'):
    m = json.loads((HERE / f'months_{run}.json').read_text())
    t = np.array(m['t'])
    live = np.array(m['live'])
    fl = np.array(m['fam_live'])
    der = fl[:, DER].sum(axis=1)
    fg = np.array(m['flags']).astype(bool)
    r = {}
    for tag in ('warm', 'cold'):
        full = S[run]['median_s'][f'inl0.O3.{tag}']
        dsec = S[run]['median_s'][f'inl2.O3.{tag}']
        kf = full / live.sum()
        kd = dsec / der.sum()
        for name, outm in (('monthly', np.ones_like(t, bool)), ('quarterly', t % 3 == 2),
                           ('annual', t % 12 == 11), ('none', np.zeros_like(t, bool))):
            need = fg[:, 0] | fg[:, 1] | outm
            r[f'{name}.{tag}'] = dict(months_full=int(need.sum()),
                                      seconds=float(kf * live[need].sum() + kd * der[~need].sum()),
                                      all_full_seconds=full)
    out[run] = r
    print(run, {k: (v['months_full'], round(v['seconds'], 3)) for k, v in r.items()},
          'derivative share of live flows', round(der.sum() / live.sum(), 3))
(HERE / 'b1_estimate.json').write_text(json.dumps(out, indent=1))
