"""The JAX back end's data layer: every input field a schedule names, prepared from the stored model, without modelx.

    python data_layer.py MODEL OUT          (run.sh data-prep MODEL OUT)

The way taken: **the model's own `Data` formulas, run as written under a small memoising evaluator** (no modelx
import; modelx is not installed). The model folder is the toolkit repository's
pilot-package/models/<product>/<MODEL>/ (PILOT_JAX_TOOLKIT, default ../../../../../../modelx-benchmark-toolkit), with
the CSVs beside it:
- `Data/__init__.py` is parsed with `ast`; the `from modelx... import *` line is dropped; every top-level `def` is a
  Cells formula, every top-level assignment a Reference. A Reference written ("Module", "pandas") is that module.
- The formulas run in one namespace in which each Cells name is a memoised wrapper (modelx's cache: each cell is
  computed once), and `_model.path` is the model folder (its `input_dir()` is the folder's parent, the CSVs).
- Each schedule field is the `Data` Cells (called) or Reference of the same name, as the Projection reads it
  (`data.NAME()`), converted to the schedule's dtype and written as before: `data/NAME.bin` little-endian,
  column-major; `data.json` (kind, dtype, shape, value); `results.json` (points, T, timing_policies).
- The formulas' own input checks (the raises that refuse bad files) run as written: all are kept.

DV01 (nested): every field the MYGA data layer also produces is taken from it (values within a CSV parse's last
place of the shipped ones); only the ESG price table (esg_P) and the key months (shock_key_months) stay as shipped
files (models/dv01/inputs), and the item parameters and imports are set at run time. ESG scenarios are not
generated.
"""
import ast, json, os, sys, time, types

HERE = os.path.dirname(os.path.abspath(__file__))
BACK = os.path.dirname(HERE)
TOOLKIT = os.environ.get("PILOT_JAX_TOOLKIT",
                         os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", "..", "..",
                                                       "modelx-benchmark-toolkit")))
MODELS = {"myga": ("fixed_deferred_annuity", "MYGA_US_SEC"),
          "ulsg": ("guaranteed_ul", "ULSG_US_SEC"),
          "va": ("variable_annuity", "VA_US_SEC")}


class DataSpace:
    """A modelx `Data` space evaluated without modelx: formulas as written, memoised."""

    def __init__(self, model_dir):
        import numpy, pandas
        src = open(os.path.join(model_dir, "Data", "__init__.py")).read()
        tree = ast.parse(src)
        body = [n for n in tree.body if not (isinstance(n, ast.ImportFrom) and (n.module or "").startswith("modelx"))]
        self.cells = [n.name for n in body if isinstance(n, ast.FunctionDef)]
        self.refs = [t.id for n in body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)
                     and not t.id.startswith("_")]
        g = {"__name__": "Data", "__builtins__": __builtins__,
             "_model": types.SimpleNamespace(path=_Path(model_dir))}
        exec(compile(ast.Module(body=body, type_ignores=[]), os.path.join(model_dir, "Data", "__init__.py"), "exec"), g)
        mods = {"pandas": pandas, "numpy": numpy}
        for r in self.refs:                                  # ("Module", "pandas") -> the module
            v = g[r]
            if isinstance(v, tuple) and len(v) == 2 and v[0] == "Module":
                g[r] = mods.get(v[1]) or __import__(v[1])
        for c in self.cells:                                 # memoised Cells, called through the namespace
            g[c] = _memo(g[c])
        self.g = g

    def value(self, name):
        v = self.g[name]
        return v() if name in self.cells else v


class _Path(str):
    """The `_model.path` the formulas read: a path with .parent, as pathlib's."""

    @property
    def parent(self):
        import pathlib
        return pathlib.Path(os.path.dirname(os.path.abspath(self)))


def _memo(f):
    cache = {}

    def w(*a):
        if a not in cache:
            cache[a] = f(*a)
        return cache[a]
    w.__name__ = f.__name__
    return w


def prepare(model, out):
    """Write every field of schedule/<model>.json into out/ (data.json, data/NAME.bin, results.json)."""
    import numpy as np
    t0 = time.perf_counter()
    if model.startswith("dv01"):
        return prepare_dv01(model, out)
    S = json.load(open(os.path.join(BACK, "schedule", f"{model}.json")))
    prod, mname = MODELS[model]
    ds = DataSpace(os.path.join(TOOLKIT, "pilot-package", "models", prod, mname))
    t_parse = time.perf_counter() - t0
    os.makedirs(os.path.join(out, "data"), exist_ok=True)
    meta = {}
    for f in S["inputs"]["fields"]:
        nm, dt = f["name"], f["dtype"]
        v = ds.value(nm)
        if f["role"] == "scalar":
            x = v.item() if hasattr(v, "item") else v
            meta[nm] = {"kind": "scalar", "value": float(x) if dt == "f64" else int(x)}
            continue
        a = np.asarray(v)
        if a.dtype == bool:
            a = a.astype(np.int64)
        a = a.astype(np.float64 if dt == "f64" else np.int64)
        if list(a.shape) != list(f["shape"]):
            raise ValueError(f"{nm}: shape {list(a.shape)} for the schedule's {f['shape']}")
        a.flatten(order="F").astype("<f8" if dt == "f64" else "<i8").tofile(os.path.join(out, "data", nm + ".bin"))
        meta[nm] = {"kind": "array", "dtype": "float64" if dt == "f64" else "int64", "shape": list(a.shape)}
    json.dump(meta, open(os.path.join(out, "data.json"), "w"), indent=1)
    json.dump({"points": S["inputs"]["points"], "T": S["inputs"]["T"], "timing_policies": S["inputs"]["timing_policies"],
               "quantities": [q["name"] for q in S["quantities"]]}, open(os.path.join(out, "results.json"), "w"))
    return {"fields": len(meta), "prepare_s": time.perf_counter() - t0, "parse_s": t_parse,
            "data_cells": len(ds.cells), "model_dir": os.path.join(prod, mname), "out": out}


def prepare_dv01(model, out):
    """DV01: the fields MYGA's data layer gives with equal values from it; everything else from the shipped files."""
    import numpy as np, shutil
    t0 = time.perf_counter()
    S = json.load(open(os.path.join(BACK, "schedule", f"{model}.json")))
    ship = os.path.normpath(os.path.join(BACK, "schedule", S["inputs"]["dir"]))
    ds = DataSpace(os.path.join(TOOLKIT, "pilot-package", "models", *MODELS["myga"]))
    if os.path.abspath(out) != os.path.abspath(ship):
        shutil.copytree(ship, out, dirs_exist_ok=True)
    meta = json.load(open(os.path.join(ship, "data.json")))
    from_layer, shipped, diffs = [], [], {}
    fields = {f["name"]: f for f in S["inputs"]["fields"]}
    for f in S["levels"][0]["schedule"]["inputs"]["fields"]:
        fields.setdefault(f["name"], f)
    for nm, f in fields.items():
        if f["role"] in ("item_param", "import") or nm not in ds.cells + ds.refs:
            shipped.append(nm)
            continue
        v = ds.value(nm)
        if f["role"] == "scalar":
            shipped.append(nm) if (v.item() if hasattr(v, "item") else v) != f.get("value") else from_layer.append(nm)
            continue
        a = np.asarray(v).astype(np.float64 if f["dtype"] == "f64" else np.int64)
        old = np.fromfile(os.path.join(ship, "data", nm + ".bin"), "<f8" if f["dtype"] == "f64" else "<i8")
        new = a.flatten(order="F")
        if list(a.shape) == list(f["shape"]):
            # the data layer's value is taken; a CSV number may parse one unit in the last place differently
            fin = ~(np.isnan(new.astype(float)) & np.isnan(old.astype(float)))
            diffs[nm] = float(np.max(np.abs(new.astype(float) - old.astype(float))[fin])) if fin.any() else 0.0
            new.astype(old.dtype).tofile(os.path.join(out, "data", nm + ".bin"))
            from_layer.append(nm)
        else:
            shipped.append(nm)
    return {"fields": len(fields), "from_data_layer": sorted(from_layer), "shipped": sorted(shipped),
            "max_abs_diff_vs_shipped": {k: v for k, v in diffs.items() if v}, "prepare_s": time.perf_counter() - t0,
            "out": out}


def compare(model, out):
    """The prepared fields against the old prepared folder: count, and the largest difference per field."""
    import numpy as np
    S = json.load(open(os.path.join(BACK, "schedule", f"{model}.json")))
    old = os.path.normpath(os.path.join(BACK, "schedule", S["inputs"]["dir"]))
    om, nm_ = json.load(open(os.path.join(old, "data.json"))), json.load(open(os.path.join(out, "data.json")))
    worst, equal, diffs = 0.0, 0, {}
    for f in S["inputs"]["fields"]:
        n = f["name"]
        if f["role"] == "scalar":
            d = abs(float(nm_[n]["value"]) - float(f["value"]))
        else:
            dt = "<f8" if f["dtype"] == "f64" else "<i8"
            a, b = np.fromfile(os.path.join(out, "data", n + ".bin"), dt), np.fromfile(os.path.join(old, "data", n + ".bin"), dt)
            if a.shape != b.shape:
                diffs[n] = f"size {a.size} vs {b.size}"; continue
            fin = ~(np.isnan(a.astype(float)) & np.isnan(b.astype(float)))
            d = float(np.max(np.abs(a.astype(float) - b.astype(float))[fin])) if fin.any() else 0.0
        if d == 0.0:
            equal += 1
        else:
            diffs[n] = d
        worst = max(worst, d) if isinstance(d, float) else worst
    return {"fields": len(S["inputs"]["fields"]), "identical": equal, "max_abs_diff": worst, "differing": diffs}


if __name__ == "__main__":
    m, o = sys.argv[1], sys.argv[2]
    r = prepare(m, o)
    if not m.startswith("dv01"):
        r["compare_with_old"] = compare(m, o)
    print(json.dumps(r))
