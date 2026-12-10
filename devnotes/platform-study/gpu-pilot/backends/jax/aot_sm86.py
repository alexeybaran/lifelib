"""Compile the GPU program for an RTX 3070 Laptop GPU (sm_86) without a GPU: XLA's deviceless compilation.

    python aot_sm86.py MODEL PREC [CHUNK]

Needs the CUDA plugin (jax[cuda13], `PILOT_JAX_CUDA=cuda13 ./setup.sh`) but no driver and no device: the CUDA PJRT
plugin builds a compile-only device from a GpuTargetConfigProto (rtx3070_laptop.txtpb: compute capability 8.6,
40 SMs, 8 GiB). The launch program of jaxrun.Program is lowered and compiled for it exactly as gpu-run would compile
it for the real device; XLA dumps the PTX, and ptxas (from the nvidia-cuda-nvcc wheel) reports registers, stack and
spills per kernel. Prints one JSON line.
"""
import glob, json, os, re, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
model, prec = sys.argv[1], sys.argv[2]
B = int(sys.argv[3]) if len(sys.argv) > 3 else 8192
BUILD = os.environ.get("PILOT_BUILD_DIR", os.path.join(HERE, "build"))
dump = os.path.join(BUILD, "aot", f"{model}_{prec}")
shutil.rmtree(dump, ignore_errors=True)
os.environ["JAX_SKIP_CUDA_CONSTRAINTS_CHECK"] = "1"         # no driver here: skip the plugin's version probes
os.environ["JAX_PLATFORMS"] = "cpu"                          # no CUDA client; the topology is compile-only
os.environ["XLA_FLAGS"] = (os.environ.get("XLA_FLAGS", "") + f" --xla_dump_to={dump} --xla_dump_hlo_as_text"
                           " --xla_dump_emitter_re=.* --xla_gpu_dump_llvmir").strip()   # the PTX is dumped per emitter
sys.path.insert(0, HERE)
import jax
jax.config.update("jax_enable_x64", True)
import numpy as np
from jax.experimental import topologies
import jaxrun

out = {"model": model, "precision": prec, "chunk": B}
try:
    topo = topologies.get_topology_desc("", "cuda", target_config=open(os.path.join(HERE, "rtx3070_laptop.txtpb")).read(),
                                        topology="1x1x1")
    dev = topo.devices[0]
    out["device"] = str(dev)
    sh = jax.sharding.SingleDeviceSharding(dev)   # noqa (deprecated name, still works in 0.12.1)
    s = jaxrun.sched(model)
    if "levels" in s:                               # nested (DV01): chunk of policies, 39 valuation items each
        import nested
        if len(sys.argv) <= 3:
            B = 1024
        out["chunk"] = B
        launch, args = nested.aot_program(jax, model, prec, B, sh)
        t = time.perf_counter()
        lo = launch.lower(*args)
    else:
        M, _g, _p = jaxrun.generated(model, prec)
        inp = jaxrun.Inputs(s, M)
        prog = jaxrun.Program(jax, M, B, 1, False, None, None, "gpu")
        S = lambda a: jax.ShapeDtypeStruct(np.shape(a), np.asarray(a).dtype, sharding=sh)
        book = {k: S(v) for k, v in inp.book(B, B).items()}
        shared = {k: S(v) for k, v in inp.shared.items()}
        acc = {"tot": jax.ShapeDtypeStruct((len(M.QUANTITIES), M.T), np.float64, sharding=sh),
               "stats": jax.ShapeDtypeStruct((4,), np.int64, sharding=sh)}
        i64 = jax.ShapeDtypeStruct((), np.int64, sharding=sh)
        t = time.perf_counter()
        lo = prog.launch.lower(book, shared, acc, i64, i64)
    t1 = time.perf_counter()
    exe = lo.compile()
    t2 = time.perf_counter()
    out.update({"trace_lower_s": t1 - t, "xla_gpu_compile_s": t2 - t1})
    try:
        ma = exe.memory_analysis()
        out["memory"] = {"temp_bytes": int(ma.temp_size_in_bytes), "argument_bytes": int(ma.argument_size_in_bytes),
                         "temp_bytes_per_policy": ma.temp_size_in_bytes / B}
    except Exception as e:
        out["memory"] = f"{type(e).__name__}: {e}"
    hlo = exe.as_text()
    th = glob.glob(os.path.join(dump, "*thunk_sequence_after_thunk_passes.txt"))
    if th:
        txt = open(th[0]).read()
        body = txt[txt.find("body:"):] if "body:" in txt else ""
        out["kernel_launches_total"] = len(re.findall(r"kCustomKernel|kKernel", txt))
        out["kernel_launches_per_month"] = len(re.findall(r"kCustomKernel|kKernel", body))
        out["command_buffers"] = len(re.findall(r"kCommandBuffer", txt))
    ptx = sorted(glob.glob(os.path.join(dump, "*.ptx")))
    out["ptx_files"] = len(ptx)
    kernels = sum(len(re.findall(r"^\.visible \.entry", open(p).read(), re.M)) for p in ptx)
    out["ptx_kernels"] = kernels
    ptxas = shutil.which("ptxas") or next(iter(glob.glob(os.path.join(os.path.dirname(np.__file__), "..", "nvidia",
                                                                    "cu*", "bin", "ptxas"))), None)
    if ptxas and ptx:
        regs, spills, stack = [], 0, []
        for p in ptx:
            r = subprocess.run([ptxas, "-arch=sm_86", "-v", p, "-o", os.devnull], capture_output=True, text=True)
            txt = r.stderr + r.stdout
            regs += [int(x) for x in re.findall(r"Used (\d+) registers", txt)]
            stack += [int(x) for x in re.findall(r"(\d+) bytes stack frame", txt)]
            spills += sum(int(x) for x in re.findall(r"(\d+) bytes spill stores", txt))
        out["ptxas"] = {"path": ptxas, "kernels": len(regs), "max_registers": max(regs) if regs else None,
                        "max_stack_bytes": max(stack) if stack else None, "spill_store_bytes_total": spills}
    else:
        out["ptxas"] = "ptxas or PTX not found"
    out["ok"] = True
except Exception as e:
    import traceback
    out.update({"ok": False, "error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc()[-1500:]})
print(json.dumps(out))
