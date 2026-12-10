"""Devices and the GPU model for route a (CUDA C++ compiled at run time by NVRTC). Model independent: the Book
layout comes from the generated meta.json.

Devices: "cupy" (CuPy RawModule; NVRTC and the CUDA headers from NVIDIA's pip wheels), "driver" (NVIDIA cuda-bindings:
NVRTC + driver API, no CuPy; the fallback), "sim" (the CPU shim built from the same source: no GPU; used to check
everything here but the device itself)."""
import ctypes, json, math, os, time
import numpy as np

NVRTC_OPTIONS = ["--fmad=false", "-default-device", "--std=c++17"]


class CupyDev:
    name = "cupy"

    def __init__(self):
        import cupy
        self.cp, self.rt = cupy, cupy.cuda.runtime
        cupy.cuda.Device(0).use()
        self._keep = {}

    def info(self):
        p = self.rt.getDeviceProperties(0)
        free, total = self.rt.memGetInfo()
        name = p["name"].decode() if isinstance(p["name"], bytes) else p["name"]
        return {"route": "cupy", "cupy": self.cp.__version__, "gpu": name, "cc": f"{p['major']}.{p['minor']}",
                "sms": p["multiProcessorCount"], "memory_mb": total / 2 ** 20,
                "driver_cuda": self.rt.driverGetVersion(), "nvrtc": list(self.cp.cuda.nvrtc.getVersion())}

    def compile(self, src, defines=()):
        mod = self.cp.RawModule(code=src, options=tuple(NVRTC_OPTIONS + [f"-D{d}" for d in defines]), backend="nvrtc")
        mod.compile()
        return mod

    def function(self, mod, name):
        return mod.get_function(name)

    def alloc(self, nbytes):
        a = self.cp.empty(max(1, int(nbytes)), dtype=self.cp.uint8)
        self._keep[a.data.ptr] = a
        return a.data.ptr

    def free(self, ptr):
        self._keep.pop(ptr, None)

    def h2d(self, dptr, host):
        host = np.ascontiguousarray(host)
        self.rt.memcpy(dptr, host.ctypes.data, host.nbytes, self.rt.memcpyHostToDevice)

    def d2h(self, host, dptr):
        self.rt.memcpy(host.ctypes.data, dptr, host.nbytes, self.rt.memcpyDeviceToHost)

    def memset0(self, dptr, nbytes):
        self.rt.memset(dptr, 0, int(nbytes))

    def launch(self, fn, grid, block, args):
        conv = {"ptr": np.uint64, "i64": np.int64, "i32": np.int32}
        fn((int(grid),), (int(block),), tuple(conv[k](v) for k, v in args))

    def sync(self):
        self.rt.deviceSynchronize()

    def mem_used(self):
        free, total = self.rt.memGetInfo()
        return total - free

    def release(self):
        self._keep.clear()
        self.cp.get_default_memory_pool().free_all_blocks()


class DriverDev:
    name = "driver"

    def __init__(self):
        from cuda.bindings import driver as cu, nvrtc
        self.cu, self.nvrtc = cu, nvrtc
        self._ck(cu.cuInit(0))
        self.devh = self._ck(cu.cuDeviceGet(0))
        self.ctx = self._ck(cu.cuDevicePrimaryCtxRetain(self.devh))
        self._ck(cu.cuCtxSetCurrent(self.ctx))
        A = cu.CUdevice_attribute
        self.cc = (self._ck(cu.cuDeviceGetAttribute(A.CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MAJOR, self.devh)),
                   self._ck(cu.cuDeviceGetAttribute(A.CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MINOR, self.devh)))

    def _ck(self, r):
        err, *rest = r if isinstance(r, tuple) else (r,)
        if int(err) != 0:
            raise RuntimeError(f"CUDA driver error {err}")
        return rest[0] if len(rest) == 1 else (tuple(rest) if rest else None)

    def info(self):
        name = self._ck(self.cu.cuDeviceGetName(256, self.devh))
        name = name.split(b"\0")[0].decode() if isinstance(name, bytes) else str(name)
        free, total = self._ck(self.cu.cuMemGetInfo())
        return {"route": "driver", "gpu": name, "cc": f"{self.cc[0]}.{self.cc[1]}", "memory_mb": total / 2 ** 20,
                "driver_cuda": self._ck(self.cu.cuDriverGetVersion())}

    def compile(self, src, defines=()):
        nv = self.nvrtc
        err, prog = nv.nvrtcCreateProgram(src.encode(), b"kernel.cu", 0, [], [])
        opts = [o.encode() for o in NVRTC_OPTIONS + [f"--gpu-architecture=sm_{self.cc[0]}{self.cc[1]}"] +
                [f"-D{d}" for d in defines]]
        r = nv.nvrtcCompileProgram(prog, len(opts), opts)
        if int(r[0]) != 0:
            e, n = nv.nvrtcGetProgramLogSize(prog)
            log = b" " * n
            nv.nvrtcGetProgramLog(prog, log)
            raise RuntimeError("NVRTC: " + log.decode(errors="replace")[-3000:])
        e, n = nv.nvrtcGetCUBINSize(prog)
        cubin = b" " * n
        nv.nvrtcGetCUBIN(prog, cubin)
        return self._ck(self.cu.cuModuleLoadData(cubin))

    def function(self, mod, name):
        return self._ck(self.cu.cuModuleGetFunction(mod, name.encode()))

    def alloc(self, nbytes):
        return int(self._ck(self.cu.cuMemAlloc(max(1, int(nbytes)))))

    def free(self, ptr):
        self._ck(self.cu.cuMemFree(ptr))

    def h2d(self, dptr, host):
        host = np.ascontiguousarray(host)
        self._ck(self.cu.cuMemcpyHtoD(dptr, host.ctypes.data, host.nbytes))

    def d2h(self, host, dptr):
        self._ck(self.cu.cuMemcpyDtoH(host.ctypes.data, dptr, host.nbytes))

    def memset0(self, dptr, nbytes):
        self._ck(self.cu.cuMemsetD8(dptr, 0, int(nbytes)))

    def launch(self, fn, grid, block, args):
        vals = [{"ptr": ctypes.c_uint64, "i64": ctypes.c_int64, "i32": ctypes.c_int32}[k](int(v)) for k, v in args]
        ptrs = (ctypes.c_void_p * len(vals))(*[ctypes.addressof(v) for v in vals])
        self._ck(self.cu.cuLaunchKernel(fn, int(grid), 1, 1, int(block), 1, 1, 0, 0, ctypes.addressof(ptrs), 0))

    def sync(self):
        self._ck(self.cu.cuCtxSynchronize())

    def mem_used(self):
        free, total = self._ck(self.cu.cuMemGetInfo())
        return total - free

    def release(self):
        pass


class SimDev:
    """No GPU: device memory is host memory, the two kernels are the shim's functions of the same signatures."""
    name = "sim"

    def __init__(self, shim_lib):
        self.lib = ctypes.CDLL(shim_lib)
        self._keep = {}

    def info(self):
        return {"route": "sim", "gpu": "none: the CPU shim stands in for the device"}

    def compile(self, src, defines=()):
        return self.lib

    def function(self, mod, name):
        f = getattr(self.lib, {"pilot_kernel": "shim_kernel", "pilot_reduce": "shim_reduce"}[name])
        f.restype = ctypes.c_int
        return f

    def alloc(self, nbytes):
        a = np.zeros(max(1, int(nbytes)), dtype=np.uint8)
        self._keep[a.ctypes.data] = a
        return a.ctypes.data

    def free(self, ptr):
        self._keep.pop(ptr, None)

    def h2d(self, dptr, host):
        host = np.ascontiguousarray(host)
        ctypes.memmove(dptr, host.ctypes.data, host.nbytes)

    def d2h(self, host, dptr):
        ctypes.memmove(host.ctypes.data, dptr, host.nbytes)

    def memset0(self, dptr, nbytes):
        ctypes.memset(dptr, 0, int(nbytes))

    def launch(self, fn, grid, block, args):
        conv = {"ptr": ctypes.c_void_p, "i64": ctypes.c_int64, "i32": ctypes.c_int32}
        r = fn(*[conv[k](int(v) if v else None) if k == "ptr" else conv[k](int(v)) for k, v in args])
        if r:
            raise RuntimeError(f"shim returned {r}")

    def sync(self):
        pass

    def mem_used(self):
        return sum(a.nbytes for a in self._keep.values())

    def release(self):
        self._keep.clear()


def open_device(route, shim_lib=None):
    if route == "sim":
        return SimDev(shim_lib)
    return {"cupy": CupyDev, "driver": DriverDev}[route]()


# ------------------------------------------------------------------------------------------------ inputs and books
class Inputs:
    def __init__(self, idir):
        J = lambda f: json.load(open(os.path.join(idir, f)))
        self.dir, self.meta, self.res = idir, J("data.json"), J("results.json")
        self.Q, self.T, self.P = self.res["quantities"], self.res["T"], self.res["points"]
        self.arrays = {}
        for k, m in self.meta.items():
            if m["kind"] != "scalar":
                self.arrays[k] = np.fromfile(os.path.join(idir, "data", k + ".bin"),
                                             dtype="<f8" if m["dtype"] == "float64" else "<i8")
        self.ref_shipped = np.fromfile(os.path.join(idir, "results_shipped.bin"), "<f8").reshape(self.P, len(self.Q), self.T)
        self.ref_timing = np.fromfile(os.path.join(idir, "expected_timing.bin"), "<f8").reshape(len(self.Q), self.T)

    def expected_totals(self, N):
        """Totals of N policies repeating the shipped ones (policy n = shipped n mod P), summed exactly."""
        if N == self.res["timing_policies"]:
            return self.ref_timing
        cnt = np.bincount(np.arange(N) % self.P, minlength=self.P).astype(np.float64)
        out = np.zeros(self.ref_shipped.shape[1:])
        for q in range(out.shape[0]):
            for t in range(out.shape[1]):
                out[q, t] = math.fsum(cnt * self.ref_shipped[:, q, t])
        return out


def book_arrays(inp, layout, prec, rows):
    """Host arrays of a Book with one row per entry of `rows` (rows = shipped policy of each book policy)."""
    fdt = np.float32 if prec == "float" else np.float64
    out = {}
    for f in layout:
        if f["role"] == "policy":
            a = inp.arrays[f["data"]][rows]
        elif f["role"] == "table":
            a = inp.arrays[f["data"]]
            if f["per_policy_table"]:
                sh = inp.meta[f["data"]]["shape"]
                a = a.reshape(sh, order="F")[rows].reshape(-1, order="F")
        else:
            continue
        out[f["name"]] = np.ascontiguousarray(a.astype(fdt) if a.dtype == np.float64 else a)
    return out


class GpuModel:
    def __init__(self, dev, src, meta, block=128):
        self.dev, self.meta, self.block = dev, meta, block
        self.NQ = meta["nq"]
        t0 = time.perf_counter()
        from gpu_build import exact_round
        self.mod = dev.compile(src, defines=[f"PILOT_BLOCK={block}"] + (["PILOT_EXACT_ROUND"] if exact_round() else []))
        self.k_main = dev.function(self.mod, "pilot_kernel")
        self.k_red = dev.function(self.mod, "pilot_reduce")
        self.compile_s = time.perf_counter() - t0
        self.allocs = {}

    def _alloc(self, key, nbytes):
        p = self.dev.alloc(nbytes)
        self.allocs[key] = (p, int(nbytes))
        return p

    def free_all(self):
        for k, (p, n) in list(self.allocs.items()):
            self.dev.free(p)
        self.allocs = {}

    def upload(self, inp, N, materialise):
        """materialise: one data row per policy of the book on the device; else the P shipped rows (n % P)."""
        self.free_all()
        rows = np.arange(N, dtype=np.int64) % inp.P if materialise else np.arange(inp.P, dtype=np.int64)
        prec = self.meta["prec"]
        host = book_arrays(inp, self.meta["layout"], prec, rows)
        t0 = time.perf_counter()
        img = bytearray()
        for f in self.meta["layout"]:
            nm, role = f["name"], f["role"]
            if role in ("policy", "table"):
                a = host[nm]
                p = self._alloc("data:" + nm, a.nbytes)
                self.dev.h2d(p, a)
                img += np.uint64(p).tobytes()
            elif role == "scalar":
                v = inp.meta[f["data"]]["value"]
                if f["ctype"] == "double":
                    img += (np.float32(v).tobytes() + b"\0" * 4) if prec == "float" else np.float64(v).tobytes()
                else:
                    img += np.int64(v).tobytes()
            else:
                d = int(role[3:])
                dim = len(rows) if (d == 0 and f["per_policy_table"]) else inp.meta[f["data"]]["shape"][d]
                img += np.int64(dim).tobytes()
        img = np.frombuffer(bytes(img), dtype=np.uint8)
        self.d_book = self._alloc("book", img.nbytes)
        self.dev.h2d(self.d_book, img)
        self.dev.sync()
        self.N, self.P = N, (0 if materialise else inp.P)
        self.upload_s = time.perf_counter() - t0
        self.data_bytes = sum(a.nbytes for a in host.values())
        return self.upload_s

    def run(self, T, chunk, perpol=False):
        dev, NQ, K, N = self.dev, self.NQ, self.block, self.N
        chunk = max(K, (int(chunk) // K) * K)
        nb_max = (min(chunk, N) + K - 1) // K
        d_part = self._alloc("partials", nb_max * NQ * T * 8)
        d_tot = self._alloc("totals", NQ * T * 8)
        d_err = self._alloc("errinfo", 32)
        d_pp = self._alloc("perpol", N * NQ * T * 8) if perpol else 0
        dev.memset0(d_tot, NQ * T * 8)
        dev.h2d(d_err, np.array([0, 0, np.iinfo(np.int64).max, 0], dtype=np.int64))
        if d_pp:
            dev.memset0(d_pp, N * NQ * T * 8)
        dev.sync()
        t0 = time.perf_counter()
        launches = []
        for n0 in range(0, N, chunk):
            cnt = min(chunk, N - n0)
            nb = (cnt + K - 1) // K
            tl = time.perf_counter()
            dev.launch(self.k_main, nb, K, [("ptr", self.d_book), ("i64", n0), ("i32", cnt), ("i32", self.P),
                                            ("i32", T), ("ptr", d_part),
                                            ("ptr", (d_pp + n0 * NQ * T * 8) if d_pp else 0), ("ptr", d_err)])
            dev.launch(self.k_red, (NQ * T + 255) // 256, 256, [("ptr", d_part), ("i32", nb), ("i32", T),
                                                                 ("ptr", d_tot)])
            dev.sync()
            launches.append(time.perf_counter() - tl)
        kernel_s = time.perf_counter() - t0
        t1 = time.perf_counter()
        tot = np.empty(NQ * T)
        err = np.empty(4, dtype=np.int64)
        dev.d2h(tot, d_tot)
        dev.d2h(err, d_err)
        pp = None
        if d_pp:
            pp = np.empty((N, NQ, T))
            dev.d2h(pp, d_pp)
        d2h_s = time.perf_counter() - t1
        if err[2] == np.iinfo(np.int64).max:
            err[2] = -1
        self.peak_alloc = sum(n for p, n in self.allocs.values())
        for k in ("partials", "totals", "errinfo", "perpol"):
            if k in self.allocs:
                self.dev.free(self.allocs.pop(k)[0])
        return tot.reshape(NQ, T), err, pp, {"kernel_s": kernel_s, "d2h_s": d2h_s, "launches": len(launches),
                                             "max_launch_s": max(launches), "chunk": chunk}


def calibrate_chunk(gm, T, target_s=0.25, start=8192, lo=1024, hi=262144):
    """A chunk whose kernel takes about target_s (well under the Windows display watchdog, about 2 s)."""
    N = gm.N
    gm.N = min(start, N)
    _t, _e, _p, x = gm.run(T, gm.N)
    gm.N = N
    dt = max(x["max_launch_s"], 1e-4)
    c = int(min(start, N) * target_s / dt)
    return max(lo, min(hi, (c // gm.block) * gm.block)), dt
