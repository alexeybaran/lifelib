"""Route b without a GPU: ILGPU's CUDA back end translates each model's kernels to PTX for sm_86 (no GPU, no CUDA
driver), and NVIDIA's nvJitLink (pip wheel nvidia-nvjitlink, if installed) assembles the PTX to sm_86 machine code,
as the driver does at load time. Reports PTX size, registers, stack and spills. Writes gpu/ilgpu_ptx_check.json.

    PILOT_DOTNET=.../dotnet python gpu/check_ilgpu_ptx.py [--models myga,ulsg,va] [--precs double,float] [--sm 86]
"""
import argparse, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]


def assemble(ptx_file, sm):
    try:
        from cuda.bindings import nvjitlink as J
    except ImportError:
        return {"assembled": None, "note": "nvjitlink not installed"}
    ptx = open(ptx_file, "rb").read()
    h = J.create(2, [f"-arch=sm_{sm}", "-verbose"])
    try:
        J.add_data(h, J.InputType.PTX, ptx, len(ptx), os.path.basename(ptx_file))
        J.complete(h)
        log = bytearray(J.get_info_log_size(h)); J.get_info_log(h, log)
        log = bytes(log).decode(errors="replace").replace("\0", "")
        m = re.findall(r"Function properties for (\w+)\n.*?(\d+) bytes stack frame, (\d+) bytes spill stores, (\d+) bytes spill loads"
                       r"(?:\n.*?Used (\d+) registers)?", log)
        ent = [x for x in m if x[0].startswith("Kernel_")]
        r = {"assembled": True, "cubin_bytes": J.get_linked_cubin_size(h)}
        if ent:
            r.update(stack_bytes=int(ent[0][1]), spill_stores=int(ent[0][2]), spill_loads=int(ent[0][3]),
                     registers=int(ent[0][4]) if ent[0][4] else None)
        return r
    except Exception as e:
        try:
            log = bytearray(J.get_error_log_size(h)); J.get_error_log(h, log)
            msg = bytes(log).decode(errors="replace").replace("\0", "")
        except Exception:
            msg = ""
        return {"assembled": False, "error": f"{e} {msg}"[:2000]}
    finally:
        J.destroy(h)


def main():
    from gpu_build import generate_ilgpu
    from pilot import cs
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="myga,ulsg,va")
    ap.add_argument("--precs", default="double,float")
    ap.add_argument("--sm", default="86")
    ap.add_argument("--build", default=os.path.join(HERE, "build", "ptxcheck"))
    a = ap.parse_args()
    out = {"note": "No GPU: ILGPU's PTX back end run directly (PTXBackend), PTX assembled by nvJitLink.", "cases": []}
    for m in a.models.split(","):
        for prec in a.precs.split(","):
            r = {"model": m, "precision": prec}
            try:
                d, g = generate_ilgpu(m, prec, a.build)
                cs.build_form(d, clean=False)
                dll = os.path.join(d, "bin", "Release", "net10.0", "PilotGpu.dll")
                pdir = os.path.join(d, "ptx")
                p = subprocess.run([cs.dotnet_exe(), dll, "--inputs", "-", "--ptx", pdir, "--sm", a.sm],
                                   capture_output=True, text=True, env=cs.env())
                rr = [json.loads(l[8:]) for l in p.stdout.splitlines() if l.startswith("RESULT: ")]
                if not rr:
                    raise RuntimeError("\n".join(l for l in (p.stdout + p.stderr).splitlines() if not l.startswith("   at "))[:2000])
                r.update(rr[0])
                for k in ("MainKernel", "ReduceKernel"):
                    r[k] = assemble(os.path.join(pdir, k + ".ptx"), a.sm)
            except Exception as e:
                r["error"] = f"{type(e).__name__}: {e}"
            print(json.dumps(r), flush=True)
            out["cases"].append(r)
    json.dump(out, open(os.path.join(HERE, "ilgpu_ptx_check.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
