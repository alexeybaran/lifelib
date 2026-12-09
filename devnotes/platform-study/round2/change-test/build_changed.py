"""Round 2 change test: build the changed VA model with the incumbent's own tool (upstream build_sec_cy.py, unchanged).
Usage: /root/.venv-alm/bin/python build_changed.py PRODUCT_DIR OUT_DIR"""
import importlib.util, sys, time
spec = importlib.util.spec_from_file_location("build_sec_cy", "/root/alm_build/upstream-lifelib/x/lifelib/libraries/uslib/build_sec_cy.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
t0 = time.time(); print("compiled:", m.build(sys.argv[1], out=sys.argv[2])); print(f"build wall {time.time() - t0:.0f} s")
