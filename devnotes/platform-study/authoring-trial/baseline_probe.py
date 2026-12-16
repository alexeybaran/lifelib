"""Run against the unmodified handover. Exit 0 means both known bugs reproduced."""
import ast, json, sys, tempfile
from pathlib import Path
import numpy as np

if not __debug__:
    raise RuntimeError("Enable assertions")
sys.path.insert(0, str(Path("devnotes/platform-study/next").resolve()))
from regression import e, Model, errors
import repair, acceptance

def probe(case):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        _, book, schema = e.stage(root, "va", "base")
        file = root / "formulas.json"
        obj = e.read(file)
        cells = obj["Projection"]
        if case == "quarter":
            fn = ast.parse(cells["phi_glwb_vix"]).body[0]
            assert ast.get_docstring(fn)
            fn.body[0] = ast.parse(
                "if k == 1 and subaccount_count() == 3: return phi_glwb_curr + 0.001"
            ).body[0]
            cells[fn.name] = ast.unparse(fn) + "\n"
        else:
            cells["expenses"] = cells["expenses"].rstrip() + (
                " + (fee_helper(premiums(t - 2)) if t >= 2 else 0.0)\n"
            )
            cells["fee_helper"] = f"def fee_helper(x: float) -> float:\n    return {case} * x\n"
        file.write_text(json.dumps(obj))
        repair.prepare(root)
        acceptance.instrument(root)
        e.RULES["compiler_flags"] = "-ffp-contract=off -O1 -fno-lto -DPILOT_CPU_NOFORCEINLINE"
        e.build(root, "va")
        exe = root / "cpp/build/va/f64/bin/pilot"
        binary = e.digest(exe)
        for label in (["shipped", "three"] if case == "quarter" else ["shipped"]):
            data = book if label == "shipped" else repair.fixture(root, book)
            out = root / "out"
            out.mkdir(exist_ok=True)
            for name in ("va_results.bin", "discrete_shipped.bin", "policy.bin"):
                (out / name).unlink(missing_ok=True)
            assert e.digest(exe) == binary
            r = json.loads(e.run(root, exe, "loop-run", "shipped", "1", out,
                                 PILOT_DATA=str(data), PILOT_REPS="1"))
            assert r["ok"] and r["errors"]["flags"] == 0
            oracle = Model(root, data, False)
            raw = oracle.project(schema, [])[0]
            worker = np.fromfile(out / "va_results.bin", "<f8").reshape(23, 20, 735)
            disc = np.fromfile(out / "discrete_shipped.bin", "<i8").reshape(23, 22, 735)
            mismatch = int(errors(raw, worker).sum())
            expected = (3824 if label == "three" else 0) if case == "quarter" else 6
            assert mismatch == expected, (case, label, mismatch)
            if not mismatch:
                acceptance.validate(data, root, oracle, schema, raw, worker, disc)
            ix = (5, schema["quantities"].index("net_cf"), 2)
            print(json.dumps(dict(case=case, book=label, binary=binary,
                                  mismatches=mismatch, flags=r["errors"]["flags"],
                                  raw_id6=float(raw[ix]), worker_id6=float(worker[ix]))))

for variant in ["0.01", "0.02", "quarter"]:
    probe(variant)
