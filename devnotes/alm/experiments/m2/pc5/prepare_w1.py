"""PC5: export the W1 model with its trace runs, spec and sample exactly as the core's
model.compile.compile_model does, without compiling (mx2cy is run by measure_pc5.sh, with -j 2
and --incremental, which compile_model does not pass).
  python prepare_w1.py DIR"""
import sys
import time
from pathlib import Path

import os
# the core tree the compiled kernels in ~/alm_build/core1/pkg were built from (almcore_path
# refuses another checkout); identical to this branch's devnotes/alm/core (diff -r: no difference)
CORE = Path(os.environ.get('PC5_CORE', '/home/user/alm_build/integ/devnotes/alm/core'))
sys.path.insert(0, str(CORE))
sys.path.insert(0, str(CORE / 'bench'))
import almcore_path  # noqa: E402
almcore_path.setup()
import w1_build  # noqa: E402
from model import build, export  # noqa: E402
from model import compile as cmp  # noqa: E402
from model import universe as U  # noqa: E402

folder = Path(sys.argv[1]).resolve()
folder.mkdir(parents=True, exist_ok=True)
T = w1_build.T
kw = w1_build.kw()
t0 = time.perf_counter()
ob = kw.get('opening_book')
ow = kw.get('opening_weights')
specs = dict(kw.pop('specs'))
specs.update(cmp.trace_specs(T, ob, ow))
ex = export.export(folder, T, specs=specs, **kw)
n_shocks = build.N_RISK + 2
(folder / 'spec.py').write_text(repr(cmp.spec(T, n_shocks, float(kw.get('compression', 0)) > 1)) + '\n')
(folder / 'sample.py').write_text(cmp.SAMPLE.format(root=str(CORE), stress_id=build.STRESS_ID))
(folder / 'entry.py').write_text(cmp._ENTRY.format(root=str(CORE)))
print(f'export {ex:.1f} s, package {export.PKG}, total {time.perf_counter() - t0:.1f} s')
