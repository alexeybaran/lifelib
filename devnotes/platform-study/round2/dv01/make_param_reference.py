"""Round 2: reference for the pilot's parameter re-run C2: the report with the key-rate bump shock_bp = 2 bp
(the Market Reference shock_bp set to 2e-4 instead of 1e-4), computed with the round-2 Julia translation.
Usage: python make_param_reference.py PACK_DIR WORK_DIR JULIA_EXE"""
import json, os, shutil, subprocess, sys
import numpy as np
PACK, WORK, JULIA = sys.argv[1:4]; HERE = os.path.dirname(os.path.abspath(__file__))
shutil.rmtree(WORK, ignore_errors=True); shutil.copytree(PACK, WORK)
R = json.load(open(WORK + "/refs.json")); assert float.fromhex(R["refs"]["shock_bp"]["value"]) == 1e-4
R["refs"]["shock_bp"]["value"] = (2e-4).hex(); json.dump(R, open(WORK + "/refs.json", "w"), indent=1)
subprocess.run([sys.executable, HERE + "/gen_dv01.py", WORK, WORK + "/formulas.json", WORK + "/p.jl"], check=True, stdout=subprocess.DEVNULL)
subprocess.run([JULIA, "-t", "1", HERE + "/run_dv01.jl", WORK + "/p.jl", WORK, "nocheck", "1"], check=True, env=dict(os.environ, DV01_OUT=WORK + "/out"), stdout=subprocess.DEVNULL)
dv = np.fromfile(WORK + "/out.dv01.bin").reshape(3, 12); cs = np.fromfile(WORK + "/out.cs01.bin").reshape(3, 12)
json.dump(dict(parameter="shock_bp = 2e-4", provenance="round-2 Julia translation; not run in live modelx", dv01=dv.tolist(), cs01=cs.tolist(),
               dv01_hex=[[x.hex() for x in r] for r in dv], cs01_hex=[[x.hex() for x in r] for r in cs], dv01_total=float(dv.sum()), cs01_total=float(cs.sum())),
          open(PACK + "/expected_param_C2.json", "w"), indent=1)
print("shock_bp 2e-4: dv01_total", float(dv.sum()), "cs01_total", float(cs.sum()))
