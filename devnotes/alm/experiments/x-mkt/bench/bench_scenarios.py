"""ScenarioSet sizes and access costs (one fresh process per call).

    bench_scenarios.py OUT_JSONL SET_DIR [N_SCEN]

* lazy path generation, one scenario, from G2++ factors: one currency (1 curve) and two
  currencies (6 curves), on the standard 30-node grid and the monthly 1,201-node grid;
* the dense set 1,000 scenarios x 601 months x 6 curves x 30 tenors written to SET_DIR in the
  directory format (float64, scenario-major), its size, and the time to read one scenario
  back through a memory map (warm page cache: the file was just written);
* make_context from a memory-mapped path (as_of 300, no shock; and a key-rate shock).
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.path.expanduser(os.environ.get('XMKT_PATH', str(HERE.parent))))
import marketlib  # noqa: E402
from scenariolib import schema as sc, g2pp  # noqa: E402

out, set_dir = Path(sys.argv[1]), Path(sys.argv[2]).expanduser()
NS = int(sys.argv[3]) if len(sys.argv) > 3 else 1000
LIFELIB = HERE.parents[4]
XLSX = LIFELIB / 'lifelib' / 'libraries' / 'economic' / 'g2pp_input.xlsx'
par = dict(a=0.773, b=0.082, sigma=0.022, eta=0.0104, rho=-0.7)
dom = g2pp.G2ppFactors.simulate('USD', *g2pp.read_knots(XLSX, 'USD_BASE'), n_steps=600,
                                n_scen=NS, seed=1, **par)
fo = g2pp.G2ppFactors.simulate('EUR', *g2pp.read_knots(XLSX, 'EUR_BASE'), n_steps=600,
                               n_scen=NS, seed=2, **par)


def best(fn, reps=7):
    fn()
    ts = []
    for _ in range(reps):
        t0 = time.perf_counter()
        fn()
        ts.append(time.perf_counter() - t0)
    return min(ts), float(np.median(ts))


R = {'n_scen': NS}
for gname, grid in (('standard_30', sc.standard_grid()), ('monthly_1201', sc.monthly_grid(1200))):
    s1 = g2pp.one_currency(dom, grid)
    s2 = g2pp.two_currency(dom, fo, grid)
    R[f'path_1ccy_{gname}'] = best(lambda: s1.path(7))
    R[f'path_2ccy_{gname}'] = best(lambda: s2.path(7))
    R[f'path_2ccy_{gname}_bytes'] = int(s2.path(7).zero.nbytes)

s2 = g2pp.two_currency(dom, fo, sc.standard_grid())
R['dense_bytes_formula'] = s2.nbytes()
shutil.rmtree(set_dir, ignore_errors=True)
t0 = time.perf_counter()
sc.write(s2, set_dir)
R['write_seconds'] = time.perf_counter() - t0
R['file_bytes'] = sum(f.stat().st_size for f in set_dir.iterdir())
rd = sc.read(set_dir)
info = marketlib.SetInfo(rd)
R['mmap_path_read'] = best(lambda: np.array(rd.path(min(511, NS - 1)).zero))
p_mm = rd.path(min(511, NS - 1))
p_gen = s2.path(min(511, NS - 1))
R['mmap_equals_generated'] = bool(np.array_equal(np.asarray(p_mm.zero), p_gen.zero))
R['make_context_mmap'] = best(lambda: marketlib.make_context(info, p_mm, 300, None, 0), 50)
sh = marketlib.Shock('keyrate', key=2)
R['make_context_mmap_keyrate'] = best(lambda: marketlib.make_context(info, p_mm, 300, sh, 0), 50)
R['marketlib'] = marketlib.context.__file__
R['load_avg'] = os.getloadavg()[0]
with open(out, 'a') as fh:
    fh.write(json.dumps(R) + '\n')
print(json.dumps(R))
shutil.rmtree(set_dir, ignore_errors=True)
