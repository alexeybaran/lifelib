"""Route a (CuPy/NVRTC) timings at a fixed chunk, with and without the library pow (the same ablation as route b's
"nopow": Powc(a, b) -> a * b; results wrong while ablated). Also dumps route a's PTX for the model.
    python route_a_ablate.py MODEL N CHUNK[,CHUNK] OUTDIR"""
import json, os, sys
PILOT = r"C:\claude\lifelib\devnotes\platform-study\gpu-pilot"
sys.path.insert(0, os.path.join(PILOT, "gpu"))
sys.path.insert(0, PILOT)
from gpu_build import generate
from gpu_routes import open_device, GpuModel, Inputs, NVRTC_OPTIONS
from pilot.models import spec
from run_gpu_pilot import check

model, N, chunks, outdir = sys.argv[1], int(sys.argv[2]), [int(c) for c in sys.argv[3].split(",")], sys.argv[4]
os.makedirs(outdir, exist_ok=True)
dev = open_device("cupy")
sp = spec(model)
inp = Inputs(sp.input_dir)
res = []
for prec in ("double", "float"):
    d, meta = generate(model, prec, os.path.join(PILOT, "gpu", "build-run", "gpu"))
    src0 = open(os.path.join(d, "kernel.cu")).read()
    variants = {"as_run": src0,
                "nopow": src0.replace("PILOT_DEV double Powc(double a, double b) { return pow(a, b); }",
                                      "PILOT_DEV double Powc(double a, double b) { return a * b; }")
                             .replace("PILOT_DEV float Powc(float a, float b) { return powf(a, b); }",
                                      "PILOT_DEV float Powc(float a, float b) { return a * b; }")}
    assert variants["nopow"] != src0
    for vn, src in variants.items():
        gm = GpuModel(dev, src, meta)
        if vn == "as_run":
            ptx = dev.cp.cuda.compiler.compile_using_nvrtc(src, options=tuple(NVRTC_OPTIONS + ["-DPILOT_BLOCK=128", "-arch=compute_86"]))
            open(os.path.join(outdir, f"route_a_{model}_{prec}.ptx"), "wb").write(ptx[0] if isinstance(ptx, tuple) else ptx)
        gm.upload(inp, N, True)
        gm.run(inp.T, chunks[0])
        for c in chunks:
            best = min((gm.run(inp.T, c) for _ in range(3)), key=lambda r: r[3]["kernel_s"])
            tot, err, _p, x = best
            ck = check(tot, inp.expected_totals(N))
            r = {"model": model, "precision": prec, "variant": vn, "N": N, "chunk": c, "best_s": x["kernel_s"],
                 "launches": x["launches"], "regs": gm.k_main.num_regs, "local_bytes": gm.k_main.local_size_bytes,
                 "check_pass": ck["pass"], "max_rel": ck["max_rel_diff_significant"], "errors": err.tolist()}
            res.append(r)
            print(json.dumps(r), flush=True)
        gm.free_all()
json.dump(res, open(os.path.join(outdir, f"route_a_{model}.json"), "w"), indent=1)
