"""Part times from the counters of the timing builds (campaign tag TAG, configs with parts):
K: the kernel's own counters (native_t: clock_gettime around each kernel entry's work);
   month layer and Cell overhead = run - sum of the kernel counters.
CT: tstage(t) per month, clock between parts (Cells evaluated part by part in precedent order).
Median over the 5 processes of each part (ms), first run and repeat; the run time of the timing
build and of the plain build (overhead).  -> results/parts_TAG.json"""
import json
import statistics as stt
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = HERE / 'results'
tag = sys.argv[1]
S = json.loads((R / f'summary_{tag}.json').read_text())
K_PARTS = [('valuation, receipts and margin before trades', ['pre']),
           ('decision (fixed proportions)', ['dec']), ('decision trade cash', ['dec_tc']),
           ('funding (pro rata)', ['fund']), ('funding trade cash', ['fund_tc']),
           ('book update (units)', ['close_units']), ('closing sums (MTM, value)', ['close_sums'])]
C_PARTS = ['valuation before trades (pv, pvd of held instruments)',
           'receipts, margin and holdings sums before trades', 'month layer before trades (need)',
           'decision and funding', 'book update, trade cash, cost', 'closing sums (MTM, value)',
           'month layer after trades (value)']
out = {}
for n in (100, 5000):
    for run in ('first', 'repeat'):
        k = S[f'K/cy/{n}/True']
        raw = [p[run]['kernel'] for p in k['parts_raw']]
        runs = k[run]['median']
        d = {}
        for name, keys in K_PARTS:
            d[name] = stt.median([sum(r[x] for x in keys) for r in raw]) / 1e6
        tot = [sum(r.values()) / 1e6 for r in raw]
        d['month layer and Cell calls (run - kernel counters)'] = runs * 1e3 - stt.median(tot)
        out[f'K/{n}/{run}'] = dict(parts_ms=d, run_timing_build_ms=runs * 1e3,
                                   run_plain_build_ms=S[f'K/cy/{n}/False'][run]['median'] * 1e3,
                                   range_run_timing_ms=[k[run]['min'] * 1e3, k[run]['max'] * 1e3])
        c = S[f'CT/cy/{n}/True']
        raw = [p[run]['cnt'][:7] for p in c['parts_raw']]
        d = {nm: stt.median([r[i] for r in raw]) / 1e6 for i, nm in enumerate(C_PARTS)}
        d['item, driver loop, clock reads (run - counters)'] = c[run]['median'] * 1e3 - stt.median(
            [sum(r) / 1e6 for r in raw])
        out[f'C/{n}/{run}'] = dict(parts_ms=d, run_timing_build_ms=c[run]['median'] * 1e3,
                                   run_ct_value599_ms=S[f'CT/cy/{n}/False'][run]['median'] * 1e3,
                                   run_plain_build_ms=S[f'C/cy/{n}/False'][run]['median'] * 1e3,
                                   range_run_timing_ms=[c[run]['min'] * 1e3, c[run]['max'] * 1e3])
(R / f'parts_{tag}.json').write_text(json.dumps(out, indent=1))
for k, v in out.items():
    print(k, {a: round(b, 3) for a, b in v['parts_ms'].items()},
          {a: (round(b, 2) if isinstance(b, float) else [round(x, 2) for x in b]) for a, b in v.items() if a != 'parts_ms'})
