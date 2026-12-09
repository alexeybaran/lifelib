"""Round 2: build a SEC model with the incumbent's tool (upstream build_sec_cy.py, unchanged, loaded
from where it sits) but with the export's Data Space locked, as the project's own DV01 build does
(dv01_sec/compiled.py: export(..., locked_spaces=[...])). Tests whether the first review timed the
incumbent's best configuration.
Usage: /root/.venv-alm/bin/python build_locked.py LIB(uslib|uklib) PRODUCT OUT_DIR [LOCKED,SPACES]"""
import importlib.util, sys, time
lib, product, out = sys.argv[1:4]
locked = sys.argv[4].split(",") if len(sys.argv) > 4 and sys.argv[4] else []
path = f"/root/alm_build/upstream-lifelib/x/lifelib/libraries/{lib}/build_sec_cy.py"
spec = importlib.util.spec_from_file_location("build_sec_cy", path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
if locked:
    m._EXPORT = ("import sys, modelx; model = modelx.read_model(sys.argv[1]); "
                 f"model.export(sys.argv[2], locked_spaces={locked!r}); model.close()")
t0 = time.time()
print("compiled:", m.build(m.LIBRARY / "products" / product, out=out))
print(f"build wall {time.time() - t0:.0f} s; locked spaces {locked}")
