"""Generate typed input constructors, edit exactly one native relationship, verify shipped VA."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import numpy as np

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1]
NATIVE = STUDY / "native-study"
BOOK = STUDY / "round2/va-inputs"
SOURCE = NATIVE / "julia/models/va.jl"
JULIA = os.getenv("JULIA", "julia")


def constructors():
    refs = json.loads((BOOK / "refs.json").read_text())["refs"]
    values = {k:float.fromhex(v["value"]) if v["kind"] == "float" else v["value"]
              for k,v in refs.items()}
    values.update(json.loads((NATIVE / "fixtures/va.json").read_text())["assumptions"])
    fields = {}
    for key,v in json.loads((BOOK / "data.json").read_text()).items():
        if v["kind"] == "scalar":
            fields[key] = str(v["value"])
        else:
            dtype = {"float64":"Float64", "int64":"Int64"}[v["dtype"]]
            fields[key] = f'reshape(copy(reinterpret({dtype}, read(joinpath(ARGS[2], "{key}.bin")))), {tuple(v["shape"])})'
    def expr(name, mapping):
        return f'{name} = (' + ','.join(f'{k}={v}' for k,v in mapping.items()) + ')\n'
    return expr("values", values) + expr("fields", fields)


def main():
    old = "return (acq + per_contract + per_av) * pols_if(t)"
    src = SOURCE.read_text()
    if src.count(old) != 1:
        raise ValueError("unrecognized VA expression")
    edit = src.replace(old, old + " + " + (HERE / "fee.txt").read_text().strip().replace("LAG", "2"))
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        (root / "va.jl").write_text(edit)
        (root / "inputs.jl").write_text(constructors())
        (root / "slice.jl").write_bytes((HERE / "slice.jl").read_bytes())
        (root / "compiler.jl").write_bytes((HERE / "compiler.jl").read_bytes())
        start = time.perf_counter()
        subprocess.run([JULIA, "--startup-file=no", "slice.jl",
                               NATIVE / "julia", BOOK / "data"], cwd=root,
                              check=True, capture_output=False)
        result = np.fromfile(root/"out.bin", "<f8").reshape(23, 2, 735)
        shipped = np.fromfile(BOOK/"results_shipped.bin", "<f8").reshape(23,20,735)
        quantities = json.loads((BOOK/"results.json").read_text())["quantities"]
        index = [quantities.index(k) for k in ("premiums", "expenses")]
        expected = shipped[:,index,:].copy()
        active = np.fromfile(root/"active.bin", "|b1").reshape(23,735)
        expected[:,1,2:] += np.where(active[:,2:], .01 * shipped[:,index[0],:-2], 0.)
        err = np.abs(expected - result)
        if not (np.isfinite(result).all() and (err <= 1e-6 + 1e-10*np.abs(expected)).all()
                and (result[expected == 0] == 0).all() and np.any(expected[:,1] != shipped[:,index[1]])):
            raise ValueError(f"strict mismatch {err.max()}")
        print(json.dumps(dict(status="PASS", launch_to_verified_s=time.perf_counter()-start,
                              edited_sha256=hashlib.sha256(edit.encode()).hexdigest(),
                              values=result.size, max_abs=err.max(),
                              changed=int(np.count_nonzero(expected[:,1] != shipped[:,index[1]])))))


if __name__ == "__main__":
    main()
