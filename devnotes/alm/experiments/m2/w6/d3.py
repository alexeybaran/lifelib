"""D3 applied mechanically (PLAN-M2 W6 item 7) from the campaign summary (tag TAG):
the kernel form (K) against the formula form (C), compiled, at 5,000; ratios also at 100, for
K+ and for the exported and live models, so that other thresholds can be applied.
  repeat ratio, whole run   = whole_repeat(C) / whole_repeat(K)   (path and load included)
  repeat ratio, run alone   = repeat(C) / repeat(K)
  first-run saving          = (whole_first(C) - whole_first(K)) / whole_first(C)
Medians of 5 processes; [lo, hi] from the ranges (worst and best pairing).
-> results/d3_TAG.json"""
import json
import sys
from pathlib import Path

R = Path(__file__).resolve().parent / 'results'
tag = sys.argv[1]
S = json.loads((R / f'summary_{tag}.json').read_text())


def g(cfg, q):
    d = S[cfg][q]
    return d['median'], d['min'], d['max']


out = {}
for kind in ('cy', 'ex', 'live'):
    for n in (100, 5000):
        c = f'C/{kind}/{n}/False'
        if c not in S:
            continue
        for kf in ('K', 'KP'):
            k = f'{kf}/{kind}/{n}/False'
            r = {}
            for name, q in (('repeat_ratio_whole', 'whole_repeat'), ('repeat_ratio_run', 'repeat'),
                            ('first_ratio_whole', 'whole_first'), ('first_ratio_run', 'first')):
                cm, cl, ch = g(c, q)
                km, kl, kh = g(k, q)
                r[name] = [cm / km, cl / kh, ch / kl]
            cm, cl, ch = g(c, 'whole_first')
            km, kl, kh = g(k, 'whole_first')
            r['first_saving_whole'] = [(cm - km) / cm, (cl - kh) / cl, (ch - kl) / ch]
            r['seconds'] = dict(whole_first=[cm, km], whole_repeat=[g(c, 'whole_repeat')[0], g(k, 'whole_repeat')[0]],
                                run_first=[g(c, 'first')[0], g(k, 'first')[0]],
                                run_repeat=[g(c, 'repeat')[0], g(k, 'repeat')[0]])
            out[f'{kf}_vs_C/{kind}/{n}'] = r
m = out['K_vs_C/cy/5000']
out['D3'] = dict(
    rule='kernel form wins only if the whole run (path and load included) is >= 2x faster on the '
         'repeat at 5,000 AND saves >= 5% of first-run wall time',
    repeat_ratio_whole=m['repeat_ratio_whole'][0], first_saving=m['first_saving_whole'][0],
    passes_2x_whole=m['repeat_ratio_whole'][0] >= 2.0, passes_5pct=m['first_saving_whole'][0] >= 0.05,
    outcome_whole_reading=bool(m['repeat_ratio_whole'][0] >= 2.0 and m['first_saving_whole'][0] >= 0.05),
    repeat_ratio_run_alone=m['repeat_ratio_run'][0],
    outcome_run_alone_reading=bool(m['repeat_ratio_run'][0] >= 2.0 and m['first_saving_whole'][0] >= 0.05))
(R / f'd3_{tag}.json').write_text(json.dumps(out, indent=1))
for k, v in out.items():
    if k == 'D3':
        print(json.dumps(v, indent=1))
        continue
    print(k, {a: [round(x, 3) for x in b] for a, b in v.items() if a != 'seconds'})
