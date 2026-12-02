"""One fresh-process measurement of a Market variant of dv01_sec (PLAN section 1 protocol:
call this once per repeat, pinned with taskset by the driver).

    bench_market.py RUNTIME VARIANT OUT_JSONL [--liab]

RUNTIME: live | export | compiled.  VARIANT: scalarA | scalarB | context | context_std.
live builds the model with build_mkt; export imports the exported package and compiled the
compiled one, both from ~/alm_build/x-mkt/models/VARIANT (compile_model.py).

Phases (each timed with perf_counter; RSS from /proc/self/status):
* setup: ESG factors for path 1 (scalar: ESG.x/y for every month; context: Scenarios.path(1),
  which reads the same factors and builds the path's curves);
* curves: 480 Market items (as_of 0, 2, .., 238 x shock -1, 0, 5, 11), each building its
  361-month discount curve inside the model (Market.df_curve(361): 361 scalar price calls);
  bytes per item = RSS growth / 480;
* table (context only): the same items' curves from the per-month table in one call;
* liab (--liab): Outer.base_liability_pv(11, 1) and dv01(11, 1, k) for k in 0, 5, 11 on the
  shipped 14-point book; values are kept for parity.
"""
import gc
import json
import os
import resource
import sys
import time
from pathlib import Path

sys.setrecursionlimit(20_000)
HERE = Path(__file__).resolve().parent
XMKT = HERE.parent
runtime, variant, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
liab = '--liab' in sys.argv
BUILD = Path(os.environ.get('XMKT_MODELS', '~/alm_build/x-mkt/models')).expanduser()
sys.path.insert(0, os.path.expanduser(os.environ.get('XMKT_PATH', str(XMKT))))


def rss():
    for line in open('/proc/self/status'):
        if line.startswith('VmRSS'):
            return int(line.split()[1]) * 1024
    return 0


T = {}
t0 = time.perf_counter()
if runtime == 'live':
    sys.path.insert(0, str(XMKT / 'model'))
    import build_mkt
    market = 'scalar' if variant.startswith('scalar') else 'context'
    grid = 'standard' if variant == 'context_std' else 'monthly'
    m = build_mkt.build_model(market, grid)
else:
    folder = BUILD / variant
    sys.path.insert(0, str(folder))
    if runtime == 'export':
        import model as pkg
    else:
        import importlib
        pkg = importlib.import_module('model_cy')
        cls = importlib.import_module('model_cy._mx_classes')
        assert Path(cls.__file__).suffix == '.so', cls.__file__
    m = pkg.mx_model
    m.path = folder / 'model'
    for table in ('model_point_table', 'mort_table', 'surr_charge_table',
                  'surr_charge_age_cap_table', 'rate_scenario', 'withdrawal_table',
                  'mva_factor_table', 'shock_key_months'):
        getattr(m.Data, table)()
m.ESG.param_table()
m.ESG.curve_knots()
T['load'] = time.perf_counter() - t0
import marketlib  # noqa: E402  (the module the context variant's Cells use)
T['marketlib'] = marketlib.context.__file__

gc.collect()
r0 = rss()
t0 = time.perf_counter()
if variant.startswith('scalar'):
    for i in range(int(m.ESG.step_size()) + 1):
        m.ESG.x(i)
        m.ESG.y(i)
else:
    m.Scenarios.path(1)
T['setup'] = time.perf_counter() - t0
T['setup_bytes'] = rss() - r0

items = [(a, k) for a in range(0, 240, 2) for k in (-1, 0, 5, 11)]
gc.collect()
r0 = rss()
t0 = time.perf_counter()
chk = 0.0
for a, k in items:
    chk += float(m.Market[a, 1, k].df_curve(361)[360])
T['curves'] = time.perf_counter() - t0
gc.collect()
T['curve_bytes_per_item'] = (rss() - r0) / len(items)
T['n_items'] = len(items)
T['chk'] = chk
if not variant.startswith('scalar'):
    t0 = time.perf_counter()
    chk2 = 0.0
    for a, k in items:
        chk2 += float(m.Market[a, 1, k].df_table(361)[360])
    T['table'] = time.perf_counter() - t0
    T['chk_table'] = chk2
    # a context alone, outside modelx: build + one 361-point table
    # live modelx: Space.info is a property, so the Cell named 'info' is reached via .cells
    # (formulas see the Cell; exported and compiled models expose it as an attribute)
    cell = (lambda n: m.Scenarios.cells[n]) if runtime == 'live' else (
        lambda n: getattr(m.Scenarios, n))
    info = cell('info')()
    p = cell('path')(1)
    sh = cell('shock_def')(5)
    t0 = time.perf_counter()
    for a, k in items:
        ctx = marketlib.make_context(info, p, a, sh if k >= 0 else None, 361)
        ctx.df_table(0)
    T['context_direct'] = time.perf_counter() - t0
    gc.collect()
    r0 = rss()
    ctxs = [marketlib.make_context(info, p, a, sh if k >= 0 else None, 1801)
            for a, k in items * 10]
    T['context_bytes_per_item_no_table'] = (rss() - r0) / len(ctxs)
    r0 = rss()
    for c in ctxs:
        c.df_table(0)
    T['table_bytes_per_item'] = (rss() - r0) / len(ctxs)
    del ctxs

if liab:
    t0 = time.perf_counter()
    vals = [m.Outer.base_liability_pv(11, 1)] + [m.Outer.dv01(11, 1, k) for k in (0, 5, 11)]
    T['liab'] = time.perf_counter() - t0
    T['liab_values'] = [float(v) for v in vals]
T['peak_rss'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
T.update(runtime=runtime, variant=variant, python=sys.version.split()[0],
         load_avg=os.getloadavg()[0])
with open(out, 'a') as fh:
    fh.write(json.dumps(T) + '\n')
print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in T.items()
                  if k != 'liab_values'}))
