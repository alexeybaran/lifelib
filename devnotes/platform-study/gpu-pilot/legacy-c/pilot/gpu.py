"""loop_gpu: the generated kernel body as CUDA C, compiled at run time by NVRTC, one GPU thread per policy, double
precision, totals reduced on the device. Model independent (the Book layout comes from schedule.json).

Two routes to the same .cu source, chosen at run time:
  "cupy"   : CuPy (cupy-cuda13x) RawModule; NVRTC and the CUDA run-time libraries from NVIDIA's pip wheels.
  "driver" : NVIDIA's cuda-bindings (cuda.bindings.nvrtc + cuda.bindings.driver) with the nvidia-cuda-nvrtc wheel;
             no CuPy. Used when the CuPy route cannot be set up.
Neither needs a CUDA Toolkit install: the NVIDIA display driver supplies the CUDA driver (nvcuda.dll).

Device memory (bytes) for a book of N policies run in chunks of C policies, block size K, NQ quantities, T months:
    N * P                       per-policy input data (P = 8 bytes x per-policy fields; 320 for MYGA: 40 fields)
  + tables                      (a few kB)
  + ceil(C / K) * NQ * T * 8    per-block partial sums of one chunk (one value per block, quantity and month)
  + NQ * T * 8                  totals (63 kB for MYGA)
  + driver-reserved local memory for the per-thread State (stack frame x resident threads; tens of MB)
Nothing per policy and month is kept (per-policy output is requested only for the 14-policy correctness check)."""
import ctypes, os, time
import numpy as np

NVRTC_OPTIONS = ["--fmad=false", "-default-device"]     # no fused multiply-add: IEEE results as on the CPU

SELFTEST_SRC = r'''
extern "C" __global__ void selftest(const double* x, double* y, double* s, int n) {
    int k = blockIdx.x * blockDim.x + threadIdx.x;
    if (k < n) {
        double v = pow(1.0 + x[k], 1.0 / 12.0) - 1.0;
        y[k] = v;
        atomicAdd(s, v);   /* double atomicAdd: sm_60 and later */
    }
}
'''


# ------------------------------------------------------------------------------------------------ device routes
class CupyDev:
    name = "cupy"

    def __init__(self):
        import cupy
        self.cp = cupy
        self.rt = cupy.cuda.runtime
        self.dev = cupy.cuda.Device(0)
        self.dev.use()
        self._keep = {}

    def info(self):
        cp, rt = self.cp, self.rt
        p = rt.getDeviceProperties(0)
        name = p["name"].decode() if isinstance(p["name"], bytes) else p["name"]
        free, total = rt.memGetInfo()
        return {"route": "cupy", "cupy": cp.__version__, "gpu": name, "compute_capability": f"{p['major']}.{p['minor']}",
                "multiprocessors": p["multiProcessorCount"], "device_memory_mb": total / 2 ** 20,
                "driver_cuda_version": rt.driverGetVersion(), "runtime_cuda_version": rt.runtimeGetVersion(),
                "nvrtc_version": list(cp.cuda.nvrtc.getVersion())}

    def compile(self, src, defines=()):
        opts = tuple(NVRTC_OPTIONS + [f"-D{d}" for d in defines])
        mod = self.cp.RawModule(code=src, options=opts, backend="nvrtc")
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
        fn((int(grid),), (int(block),), tuple(_np_arg(k, v) for k, v in args))

    def sync(self):
        self.rt.deviceSynchronize()

    def mem_used(self):
        free, total = self.rt.memGetInfo()
        return total - free

    def release(self):
        self._keep.clear()
        self.cp.get_default_memory_pool().free_all_blocks()


def _np_arg(kind, v):
    return {"ptr": np.uint64, "i64": np.int64, "i32": np.int32}[kind](v)


class DriverDev:
    """cuda.bindings only: NVRTC to a cubin for this device, the driver API for memory and launches."""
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
        self.nsm = self._ck(cu.cuDeviceGetAttribute(A.CU_DEVICE_ATTRIBUTE_MULTIPROCESSOR_COUNT, self.devh))
        self._mods = []

    def _ck(self, r):
        err, *rest = r if isinstance(r, tuple) else (r,)
        code = int(err)
        if code != 0:
            raise RuntimeError(f"CUDA driver error {err}")
        return rest[0] if len(rest) == 1 else (tuple(rest) if rest else None)

    def info(self):
        cu = self.cu
        name = self._ck(cu.cuDeviceGetName(256, self.devh))
        name = name.split(b"\0")[0].decode() if isinstance(name, bytes) else str(name)
        free, total = self._ck(cu.cuMemGetInfo())
        import cuda.bindings
        return {"route": "driver", "cuda_bindings": getattr(cuda.bindings, "__version__", "?"), "gpu": name,
                "compute_capability": f"{self.cc[0]}.{self.cc[1]}", "multiprocessors": self.nsm,
                "device_memory_mb": total / 2 ** 20, "driver_cuda_version": self._ck(cu.cuDriverGetVersion()),
                "nvrtc_version": list(self._nv(self.nvrtc.nvrtcVersion()))}

    def _nv(self, r):
        err, *rest = r if isinstance(r, tuple) else (r,)
        if int(err) != 0:
            raise RuntimeError(f"NVRTC error {err}")
        return rest[0] if len(rest) == 1 else tuple(rest)

    def compile(self, src, defines=()):
        nv = self.nvrtc
        prog = self._nv(nv.nvrtcCreateProgram(src.encode(), b"pilot.cu", 0, [], []))
        opts = [o.encode() for o in NVRTC_OPTIONS + [f"--gpu-architecture=sm_{self.cc[0]}{self.cc[1]}"] +
                [f"-D{d}" for d in defines]]
        r = nv.nvrtcCompileProgram(prog, len(opts), opts)
        n = self._nv(nv.nvrtcGetProgramLogSize(prog))
        log = b" " * n
        nv.nvrtcGetProgramLog(prog, log)
        if int(r[0]) != 0:
            raise RuntimeError("NVRTC compile failed:\n" + log.decode(errors="replace"))
        n = self._nv(nv.nvrtcGetCUBINSize(prog))
        cubin = b" " * n
        self._nv(nv.nvrtcGetCUBIN(prog, cubin))
        mod = self._ck(self.cu.cuModuleLoadData(cubin))
        self._mods.append(mod)
        return mod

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
    """A CPU stand-in for the device, for checking this module's host logic where there is no GPU: device memory
    is host memory, and the two kernels are the C shim's functions of the same signatures (runtime/drv_gpu_shim.c,
    the identical generated kernel body driven as the GPU kernel drives it)."""
    name = "sim"

    def __init__(self, shim_lib_path):
        self.lib = ctypes.CDLL(shim_lib_path)
        self._keep = {}

    def info(self):
        return {"route": "sim", "gpu": "none (CPU shim standing in for the device)"}

    def compile(self, src, defines=()):
        blk = [int(d.split("=")[1]) for d in defines if d.startswith("PILOT_BLOCK=")]
        if blk and blk[0] != self.lib.shim_block():
            raise RuntimeError(f"shim built for block {self.lib.shim_block()}, asked for {blk[0]}")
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


def open_device(route, **kw):
    return {"cupy": CupyDev, "driver": DriverDev, "sim": SimDev}[route](**kw)


# ------------------------------------------------------------------------------------------------ self-test
def selftest(dev):
    """GPU visible, double precision pow and double atomicAdd: a tiny kernel compiled and run."""
    t0 = time.perf_counter()
    mod = dev.compile(SELFTEST_SRC)
    fn = dev.function(mod, "selftest")
    tc = time.perf_counter() - t0
    n = 4096
    x = np.linspace(-0.05, 0.2, n)
    dx, dy, ds = dev.alloc(x.nbytes), dev.alloc(x.nbytes), dev.alloc(8)
    dev.h2d(dx, x)
    dev.memset0(ds, 8)
    dev.launch(fn, (n + 255) // 256, 256, [("ptr", dx), ("ptr", dy), ("ptr", ds), ("i32", n)])
    dev.sync()
    y, s = np.empty(n), np.empty(1)
    dev.d2h(y, dy)
    dev.d2h(s, ds)
    ref = (1.0 + x) ** (1.0 / 12.0) - 1.0
    ulp = np.abs(y - ref) / np.spacing(np.maximum(np.abs(ref), 1e-300))
    for p in (dx, dy, ds):
        dev.free(p)
    return {"ok": bool(np.max(np.abs(y - ref)) < 1e-15 and abs(s[0] - ref.sum()) < 1e-12),
            "compile_s": tc, "max_abs_diff_vs_numpy": float(np.max(np.abs(y - ref))),
            "bit_equal_vs_numpy": int((y == ref).sum()), "of": n, "max_ulp_vs_numpy": float(np.max(ulp))}


# ------------------------------------------------------------------------------------------------ the model
class GpuModel:
    """The generated kernel on the device. `book` is a pilot.core.Book (host arrays + layout)."""

    def __init__(self, dev, cu_src, NQ, block=128):
        self.dev, self.NQ, self.block = dev, NQ, block
        t0 = time.perf_counter()
        self.mod = dev.compile(cu_src, defines=[f"PILOT_BLOCK={block}"])
        self.k_main = dev.function(self.mod, "pilot_kernel")
        self.k_red = dev.function(self.mod, "pilot_reduce")
        self.compile_s = time.perf_counter() - t0
        self.allocs = {}

    def _alloc(self, key, nbytes):
        p = self.dev.alloc(nbytes)
        self.allocs[key] = (p, int(nbytes))
        return p

    def upload(self, book):
        """Per-policy arrays and tables to the device, and the Book struct image with device pointers."""
        t0 = time.perf_counter()
        self.free_all()
        img = np.zeros(len(book.layout), dtype=np.uint64)
        for j, f in enumerate(book.layout):
            nm, role = f["name"], f["role"]
            v = getattr(book.struct, nm)
            if role in ("policy", "table"):
                a = book.host[nm]
                p = self._alloc("data:" + nm, a.nbytes)
                self.dev.h2d(p, a)
                img[j] = p
            elif f["ctype"] == "double":
                img[j] = np.float64(v).view(np.uint64)
            else:
                img[j] = np.int64(v).view(np.uint64)
        self.d_book = self._alloc("book", img.nbytes)
        self.dev.h2d(self.d_book, img)
        self.N = book.N
        self.upload_s = time.perf_counter() - t0
        return self.upload_s

    def free_all(self):
        for k, (p, n) in list(self.allocs.items()):
            self.dev.free(p)
        self.allocs = {}

    def device_bytes(self):
        return sum(n for p, n in self.allocs.values())

    def run(self, T, chunk, perpol=False, limit=None):
        """Totals [NQ, T] over the uploaded book (or its first `limit` policies), in chunks of `chunk` policies
        (block-order sums on the device)."""
        dev, NQ, K = self.dev, self.NQ, self.block
        N = min(self.N, limit) if limit else self.N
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
        launches = []
        for n0 in range(0, N, chunk):
            cnt = min(chunk, N - n0)
            nb = (cnt + K - 1) // K
            t0 = time.perf_counter()
            dev.launch(self.k_main, nb, K, [("ptr", self.d_book), ("i64", n0), ("i32", cnt), ("i32", T),
                                            ("ptr", d_part), ("ptr", (d_pp + n0 * NQ * T * 8) if d_pp else 0),
                                            ("ptr", d_err)])
            dev.launch(self.k_red, (NQ * T + 255) // 256, 256, [("ptr", d_part), ("i32", nb), ("i32", T),
                                                                 ("ptr", d_tot)])
            dev.sync()
            launches.append(time.perf_counter() - t0)
        tot = np.empty(NQ * T)
        err = np.empty(4, dtype=np.int64)
        dev.d2h(tot, d_tot)
        dev.d2h(err, d_err)
        if err[2] == np.iinfo(np.int64).max:
            err[2] = -1
        pp = None
        if d_pp:
            pp = np.empty((N, NQ, T))
            dev.d2h(pp, d_pp)
        self.peak_alloc_bytes = self.device_bytes()
        for k in ("partials", "totals", "errinfo", "perpol"):
            if k in self.allocs:
                self.dev.free(self.allocs.pop(k)[0])
        return tot.reshape(NQ, T), err, pp, launches


def calibrate_chunk(gm, T, target_s=0.25, start=16384, lo=4096, hi=262144):
    """Chunk size so that one kernel launch takes about `target_s` (well below the Windows display-driver
    watchdog of about 2 s on a GPU that also drives a display)."""
    n = min(start, gm.N)
    t0 = time.perf_counter()
    _tot, _err, _pp, launches = gm.run(T, n, limit=n)
    dt = max(launches[0], 1e-4)
    c = int(n * target_s / dt)
    return max(lo, min(hi, (c // gm.block) * gm.block)), dt
