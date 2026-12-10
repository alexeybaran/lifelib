"""Route a: kernel throughput against chunk size (policies per launch), with each kernel's registers and local
memory. Uses the runner's own generation, compile and run code; changes nothing.
    python chunk_sweep.py OUT.json"""
import json, os, sys, time
import numpy as np

PILOT = r"C:\claude\lifelib\devnotes\platform-study\gpu-pilot"
sys.path.insert(0, os.path.join(PILOT, "gpu"))
sys.path.insert(0, PILOT)
from gpu_build import generate
from gpu_routes import open_device, GpuModel, Inputs, calibrate_chunk
from pilot.models import spec

dev = open_device("cupy")
info = dev.info()
print(info)
CASES = [  # (model, precision, book size, chunks); chunk sizes kept so one launch stays well under 2 s
    ("myga", "float", 1000000, [2560, 5120, 10240, 20480, 40960, 81920, 163840, 262144]),
    ("ulsg", "float", 1000000, [2560, 5120, 10240, 20480, 40960, 81920, 163840, 262144]),
    ("va", "float", 1000000, [2560, 5120, 10240, 20480, 40960, 81920, 131072]),
    ("myga", "double", 100000, [2560, 5120, 10240, 20480, 40960, 100096]),
    ("ulsg", "double", 100000, [2560, 5120, 10240, 20480, 40960, 100096]),
    ("va", "double", 100000, [2560, 5120, 10240, 20480, 40960, 100096]),
]
out = {"device": info, "cases": []}
for model, prec, N, chunks in CASES:
    sp = spec(model)
    inp = Inputs(sp.input_dir)
    d, meta = generate(sp.name, prec, os.path.join(PILOT, "gpu", "build-run", "gpu"))
    gm = GpuModel(dev, open(os.path.join(d, "kernel.cu")).read(), meta)
    k = gm.k_main
    attrs = {a: getattr(k, a, None) for a in ("num_regs", "local_size_bytes", "shared_size_bytes",
                                                "max_threads_per_block", "binary_version")}
    gm.upload(inp, N, True)
    gm.run(inp.T, 10240)                                  # warm-up: module load, local memory
    cal = [calibrate_chunk(gm, inp.T) for _ in range(3)]  # what the runner would pick, three times
    rows = []
    for c in chunks:
        best = None
        for r in range(3):
            _t, err, _p, x = gm.run(inp.T, c)
            if best is None or x["kernel_s"] < best["kernel_s"]:
                best = x
        rows.append({"chunk": c, "blocks_per_launch": -(-c // gm.block), "launches": best["launches"],
                     "kernel_s": best["kernel_s"], "max_launch_s": best["max_launch_s"],
                     "policies_per_s": N / best["kernel_s"], "errors": err.tolist()})
        print(f"{model} {prec} N={N:,} chunk {c:>7} ({rows[-1]['blocks_per_launch']:>5} blocks): "
              f"{best['kernel_s']:.3f} s, {N / best['kernel_s']:>11,.0f} pol/s, max launch {best['max_launch_s']:.3f} s",
              flush=True)
    case = {"model": model, "precision": prec, "N": N, "T": inp.T, "P": inp.P, "kernel_attrs": attrs,
            "calibrate_chunk_3x": [[int(c), float(dt)] for c, dt in cal], "rows": rows}
    print(f"   attrs {attrs}; runner's calibration (chunk, trial s) x3: {case['calibrate_chunk_3x']}", flush=True)
    out["cases"].append(case)
    gm.free_all()
json.dump(out, open(sys.argv[1], "w"), indent=1)
