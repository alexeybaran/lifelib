"""Python/Cython back end (BACKEND-TASK): the commands of run.sh. Prints one JSON object on the last stdout line.

    loop-build MODEL PREC | loop-run MODEL BOOK WORKERS PREC OUT | gpu-build MODEL PREC
    gpu-run MODEL BOOK PREC OUT | gpu-check-cpu MODEL PREC | gpu-routes

Loop form: gen.py writes model.h (C) from the schedule; loop.pyx (Cython) drives it nogil, OpenMP workers.
GPU form ("cuda-cpp-hosted"): the same model.h compiled as CUDA C++ (PILOT_GPU) with kernel_driver.cuh, by NVRTC
at run time through CuPy; checked without a GPU by NVRTC -> PTX (sm_86), nvJitLink -> cubin, and shim.pyx (the
kernel's per-thread code on the CPU, in the GPU's block and reduction order).
"""
import ctypes
import glob
import json
import os
import platform as _platform
import shutil
import subprocess
import sys
import time
import traceback

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen  # noqa: E402
import nested  # noqa: E402

PLATFORM = 'python'
BUILD = os.environ.get('PILOT_BUILD_DIR', os.path.join(HERE, 'build'))
REPS = int(os.environ.get('PILOT_REPS', '3'))
CFLAGS = ['-O3', '-march=native', '-ffp-contract=off', '-fopenmp']
ROUTE = 'cuda-cpp-hosted'
NVRTC_OPTS = ['--gpu-architecture=compute_86', '--fmad=false', '-std=c++17', '-DPILOT_GPU']


def toolchain():
    import Cython
    cc = subprocess.run(['cc', '--version'], capture_output=True, text=True).stdout.splitlines()
    tc = {'python': _platform.python_version(), 'cython': Cython.__version__, 'numpy': np.__version__,
          'cc': cc[0] if cc else None, 'cflags': ' '.join(CFLAGS)}
    try:
        from importlib.metadata import version
        for p in ('cupy-cuda13x', 'nvidia-cuda-nvrtc', 'nvidia-nvjitlink'):
            try:
                tc[p] = version(p)
            except Exception:
                pass
    except Exception:
        pass
    return tc


# ---- books -----------------------------------------------------------------------------------------------
def book_size(S, book):
    if book == 'shipped':
        return S['inputs']['points']
    if book == 'timing':
        return S['inputs']['timing_policies']
    return int(book)


def field_arrays(S, g, N=None):
    """The data fields in schedule order: float fields in the build's precision for that field, int64 as is.
    N None: the shipped rows (nrows = P); N: the book materialised, row n = shipped row n mod P (nrows = N)."""
    d = S['_dir']
    meta = json.load(open(os.path.join(d, 'data.json')))
    P = S['inputs']['points']
    arrs = []
    for f in g.book_fields():
        dt = np.int64 if f['dtype'] == 'i64' else np.float64
        m = meta[f['name']]
        if m.get('kind') == 'scalar':
            a = np.array([m['value']], dtype=dt)
        else:
            a = np.fromfile(os.path.join(d, 'data', f'{f["name"]}.bin'), dtype=dt)
            if N is not None and (f['role'] == 'policy' or f.get('per_policy')):
                shape = f['shape']
                a = a.reshape(shape, order='F')[np.arange(N) % P]
                a = np.asfortranarray(a).ravel(order='F')
        if f['dtype'] != 'i64' and g.var_fp(f['name']) == 'r':
            a = a.astype(np.float32)
        arrs.append(np.ascontiguousarray(a))
    return arrs, (P if N is None else N)


def book_struct(arrs, nrows, ptr=lambda a: a.ctypes.data):
    return np.array([ptr(a) for a in arrs] + [nrows], dtype=np.uint64)


def write_outputs(S, out, book, N, totals=None, res=None, disc=None):
    os.makedirs(out, exist_ok=True)
    chk = S['check']
    if book == 'shipped':
        res.astype('<f8').tofile(os.path.join(out, chk['shipped_out']))
        disc.astype('<i8').tofile(os.path.join(out, 'discrete_shipped.bin'))
    elif book == 'timing':
        totals.astype('<f8').tofile(os.path.join(out, chk['timing_out']))
    else:
        totals.astype('<f8').tofile(os.path.join(out, f'totals_{N}.bin'))


def errors_of(errs):
    errs = np.atleast_2d(errs)
    firsts = [(int(r[2]), int(r[3])) for r in errs if r[2] >= 0]
    first = min(firsts) if firsts else (None, None)
    flags = 0
    for r in errs:
        flags |= int(r[1])
    return {'policies': int(errs[:, 0].sum()), 'flags': flags, 'first_policy': first[0], 'first_cell_id': first[1]}


# ---- builds ----------------------------------------------------------------------------------------------
SETUP = """
import sys
from setuptools import Extension, setup
from Cython.Build import cythonize
name, flags = sys.argv[1], sys.argv[2].split()
ext = Extension(name, [name + '.pyx'], include_dirs=['.'], extra_compile_args=flags, extra_link_args=['-fopenmp'])
setup(name=name, ext_modules=cythonize([ext], quiet=True, language_level=3), script_args=['build_ext', '--inplace'])
"""


def build_module(kind, model, prec):
    """Generate model.h and compile the Cython driver `kind` (loop | shim) for it; return (dir, module, gen_s, build_s)."""
    d = os.path.join(BUILD, model, prec, kind)
    if os.path.isdir(d):
        shutil.rmtree(d)
    os.makedirs(d)
    t0 = time.perf_counter()
    gen.generate(model, prec, os.path.join(d, 'model.h'))
    shutil.copyfile(os.path.join(HERE, 'pyrt.h'), os.path.join(d, 'pyrt.h'))
    name = f'{kind}_{model}_{prec}'
    shutil.copyfile(os.path.join(HERE, f'{kind}.pyx'), os.path.join(d, f'{name}.pyx'))
    t1 = time.perf_counter()
    r = subprocess.run([sys.executable, '-c', SETUP, name, ' '.join(CFLAGS)], cwd=d, capture_output=True, text=True)
    t2 = time.perf_counter()
    with open(os.path.join(d, 'build.log'), 'w') as f:
        f.write(r.stdout + r.stderr)
    if r.returncode:
        raise RuntimeError(f'build failed: {(r.stdout + r.stderr)[-2000:]}')
    return d, name, t1 - t0, t2 - t1


def load_module(kind, model, prec):
    d = os.path.join(BUILD, model, prec, kind)
    name = f'{kind}_{model}_{prec}'
    if not glob.glob(os.path.join(d, f'{name}*.so')):
        build_module(kind, model, prec)
    sys.path.insert(0, d)
    import importlib
    return importlib.import_module(name)


# ---- loop form -------------------------------------------------------------------------------------------
def loop_run(model, book, workers, prec, out):
    S = gen.load(model)
    g = gen.Gen(S, prec)
    mod = load_module('loop', model, prec)
    arrs, nrows = field_arrays(S, g)
    B = book_struct(arrs, nrows)
    P, T, Q = S['inputs']['points'], S['inputs']['T'], len(S['quantities'])
    N = book_size(S, book)
    W = int(workers)
    K = mod.NK
    res = np.zeros((N, Q, T)) if book == 'shipped' else None
    disc = np.zeros((N, K, T), dtype=np.int64) if book == 'shipped' else None

    def once():
        tot = np.zeros((W, Q, T))
        errs = np.zeros((W, 4), dtype=np.int64)
        errs[:, 2] = -1
        t0 = time.perf_counter()
        mod.run_book(B.ctypes.data, P, N, T, W, tot, res.ctypes.data if res is not None else 0,
                     disc.ctypes.data if disc is not None else 0, errs)
        acc = tot[0].copy()
        for w in range(1, W):
            acc += tot[w]                       # worker totals added in worker order
        return time.perf_counter() - t0, acc, errs
    warm, _, _ = once()
    runs = []
    for _ in range(REPS):
        s, totals, errs = once()
        runs.append(s)
    write_outputs(S, out, book, N, totals, res, disc)
    best = min(runs)
    return {'book': book, 'policies': N, 'workers': W, 'workers_kind': 'OpenMP threads (Cython prange, dynamic)',
            'precision': prec, 'warmup_s': warm, 'runs_s': runs, 'best_s': best, 'policies_per_s': N / best,
            'errors': errors_of(errs), 'out': os.path.abspath(out), 'toolchain': toolchain()}


# ---- GPU form: source, NVRTC, nvJitLink ------------------------------------------------------------------
def kernel_source(model, prec):
    d = os.path.join(BUILD, model, prec, 'gpu')
    os.makedirs(d, exist_ok=True)
    gen.generate(model, prec, os.path.join(d, 'model.h'))
    src = (open(os.path.join(HERE, 'pyrt.h')).read() + '\n'
           + open(os.path.join(d, 'model.h')).read().replace('#include "pyrt.h"', '') + '\n'
           + open(os.path.join(HERE, 'kernel_dv01.cuh' if 'levels' in gen.load(model) else 'kernel_driver.cuh')).read())
    src = '#define PILOT_GPU 1\n' + src
    with open(os.path.join(d, 'kernel.cu'), 'w') as f:
        f.write(src)
    return d, src


def _cu13_lib(name):
    for root in [os.path.join(sys.prefix, 'lib')] + sys.path:
        hits = glob.glob(os.path.join(root, 'nvidia', 'cu13', 'lib', name)) + \
            glob.glob(os.path.join(root, 'nvidia', '*', 'lib', name))
        if hits:
            return hits[0]
    return None


def nvrtc_ptx(src, opts):
    """Compile CUDA C++ to PTX with NVRTC (no device needed). Returns (ptx bytes, log, seconds)."""
    lib = _cu13_lib('libnvrtc.so.13')
    if lib is None:
        raise RuntimeError('libnvrtc.so.13 not found (pip nvidia-cuda-nvrtc)')
    for b in sorted(glob.glob(os.path.join(os.path.dirname(lib), 'libnvrtc-builtins.so*'))):
        ctypes.CDLL(b, mode=ctypes.RTLD_GLOBAL)            # NVRTC opens its builtins library by name
    nv = ctypes.CDLL(lib, mode=ctypes.RTLD_GLOBAL)
    prog = ctypes.c_void_p()
    t0 = time.perf_counter()
    rc = nv.nvrtcCreateProgram(ctypes.byref(prog), src.encode(), b'kernel.cu', 0, None, None)
    if rc:
        raise RuntimeError(f'nvrtcCreateProgram {rc}')
    arr = (ctypes.c_char_p * len(opts))(*[o.encode() for o in opts])
    rc = nv.nvrtcCompileProgram(prog, len(opts), arr)
    n = ctypes.c_size_t()
    nv.nvrtcGetProgramLogSize(prog, ctypes.byref(n))
    log = ctypes.create_string_buffer(n.value)
    nv.nvrtcGetProgramLog(prog, log)
    if rc:
        raise RuntimeError(f'NVRTC compile failed ({rc}): {log.value.decode()[-3000:]}')
    nv.nvrtcGetPTXSize(prog, ctypes.byref(n))
    ptx = ctypes.create_string_buffer(n.value)
    nv.nvrtcGetPTX(prog, ptx)
    nv.nvrtcDestroyProgram(ctypes.byref(prog))
    return ptx.raw.rstrip(b'\0'), log.value.decode(), time.perf_counter() - t0


def nvjitlink_cubin(ptx):
    """Assemble PTX to an sm_86 cubin with nvJitLink (no device needed); returns (cubin size, info log)."""
    lib = _cu13_lib('libnvJitLink.so.13')
    if lib is None:
        raise RuntimeError('libnvJitLink.so.13 not found (pip nvidia-nvjitlink)')
    nj = ctypes.CDLL(lib)
    h = ctypes.c_void_p()
    opts = [b'-arch=sm_86', b'-verbose']
    arr = (ctypes.c_char_p * len(opts))(*opts)
    rc = nj.nvJitLinkCreate(ctypes.byref(h), len(opts), arr)
    if rc:
        raise RuntimeError(f'nvJitLinkCreate {rc}')
    rc = nj.nvJitLinkAddData(h, 2, ptx, ctypes.c_size_t(len(ptx)), b'kernel.ptx')   # 2 = NVJITLINK_INPUT_PTX
    rc2 = nj.nvJitLinkComplete(h) if rc == 0 else rc
    n = ctypes.c_size_t()
    nj.nvJitLinkGetInfoLogSize(h, ctypes.byref(n))
    info = ctypes.create_string_buffer(n.value + 1)
    nj.nvJitLinkGetInfoLog(h, info)
    nj.nvJitLinkGetErrorLogSize(h, ctypes.byref(n))
    errl = ctypes.create_string_buffer(n.value + 1)
    nj.nvJitLinkGetErrorLog(h, errl)
    size = None
    if rc2 == 0:
        nj.nvJitLinkGetLinkedCubinSize(h, ctypes.byref(n))
        size = n.value
    nj.nvJitLinkDestroy(ctypes.byref(h))
    if rc2:
        raise RuntimeError(f'nvJitLink failed ({rc2}): {errl.value.decode()[-2000:]}')
    return size, info.value.decode()


def gpu_build(model, prec):
    t0 = time.perf_counter()
    d, src = kernel_source(model, prec)
    t1 = time.perf_counter()
    ptx, log, sec = nvrtc_ptx(src, NVRTC_OPTS)
    with open(os.path.join(d, 'kernel.ptx'), 'wb') as f:
        f.write(ptx)
    return {'route': ROUTE, 'precision': prec, 'generate_s': t1 - t0, 'build_s': sec,
            'build_note': 'NVRTC to PTX for compute_86 (what can be done before the device is touched); the run '
                          'compiles the same source with NVRTC through CuPy (compile_s)',
            'ptx_bytes': len(ptx), 'toolchain': toolchain()}


# ---- GPU form: the CPU check ------------------------------------------------------------------------------
def shim_book(S, g, N, mod, out, book):
    arrs, nrows = field_arrays(S, g, N)
    B = book_struct(arrs, nrows)
    T, Q, K = S['inputs']['T'], len(S['quantities']), mod.NK if hasattr(mod, 'NK') else None
    totals = np.zeros(Q * T)
    errinfo = np.array([0, 0, -1, 0], dtype=np.int64)
    perpol = np.zeros((N, Q, T)) if book == 'shipped' else None
    disc = np.zeros((N, gen_nk(S), T), dtype=np.int64) if book == 'shipped' else None
    t0 = time.perf_counter()
    nb = mod.run_chunk(B.ctypes.data, 0, N, T, totals, perpol.ctypes.data if perpol is not None else 0,
                       disc.ctypes.data if disc is not None else 0, errinfo)
    sec = time.perf_counter() - t0
    write_outputs(S, out, book, N, totals.reshape(Q, T), perpol, disc)
    return sec, nb, errors_of(errinfo)


def max_rel_diff(S, out, book):
    """Largest |out - reference| relative to each quantity's largest |reference| value."""
    Q, T, P = len(S['quantities']), S['inputs']['T'], S['inputs']['points']
    chk = S['check']
    if book == 'shipped':
        ref = np.fromfile(os.path.join(S['_dir'], 'results_shipped.bin')).reshape(P, Q, T)
        got = np.fromfile(os.path.join(out, chk['shipped_out'])).reshape(P, Q, T)
        ref, got = ref.transpose(1, 0, 2).reshape(Q, -1), got.transpose(1, 0, 2).reshape(Q, -1)
    else:
        ref = np.fromfile(os.path.join(S['_dir'], 'expected_timing.bin')).reshape(Q, T)
        got = np.fromfile(os.path.join(out, chk['timing_out'])).reshape(Q, T)
    scale = np.maximum(np.abs(ref).max(axis=1, keepdims=True), 1e-300)
    return float((np.abs(got - ref) / scale).max())


def gen_nk(S):
    return sum(1 for c in S['month']['cells'] if c['type'] in ('i64', 'bool'))


def run_check(S, kind, out):
    chk = S['check']
    script = os.path.join(S['_dir'], chk['script'])
    r = subprocess.run([sys.executable, script, kind, out, S['_dir']], capture_output=True, text=True)
    lines = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode == 0 and lines and lines[-1].rstrip().endswith('PASS'), lines


def gpu_check_cpu(model, prec):
    S = gen.load(model)
    g = gen.Gen(S, prec)
    checks = []
    # 1-2: the kernel source compiled for the device, without a device
    try:
        d, src = kernel_source(model, prec)
        ptx, log, sec = nvrtc_ptx(src, NVRTC_OPTS)
        with open(os.path.join(d, 'kernel.ptx'), 'wb') as f:
            f.write(ptx)
        checks.append({'what': 'NVRTC: kernel source -> PTX, compute_86, --fmad=false', 'ok': True,
                       'detail': f'{len(ptx)} bytes of PTX in {sec:.2f} s'})
        try:
            size, info = nvjitlink_cubin(ptx)
            regs = [l.strip() for l in info.splitlines() if 'registers' in l or 'stack' in l or 'spill' in l]
            checks.append({'what': 'nvJitLink: PTX -> sm_86 cubin', 'ok': True,
                           'detail': f'cubin {size} bytes; ' + ' | '.join(regs[:6])})
        except Exception as e:
            checks.append({'what': 'nvJitLink: PTX -> sm_86 cubin', 'ok': False, 'detail': str(e)[:500]})
    except Exception as e:
        checks.append({'what': 'NVRTC: kernel source -> PTX', 'ok': False, 'detail': str(e)[:800]})
    # 3-4: the kernel's per-thread code on the CPU, GPU order: shipped (per policy) and timing (totals)
    mod = load_module('shim', model, prec)
    base = os.path.join(BUILD, model, prec, 'gpucheck')
    for book, kind in (('shipped', 'shipped'), ('timing', 'timing')):
        N = book_size(S, book)
        sec, nb, err = shim_book(S, g, N, mod, base, book)
        ok, lines = run_check(S, kind, base)
        rel = max_rel_diff(S, base, book)
        checks.append({'what': f'CPU run of the kernel code in GPU order, {book} book ({N} policies, {nb} blocks of 128)'
                               f' vs the reference ({kind} checker)',
                       # binary32 is judged by the precision test, not by the checker's float64 tolerance
                       'ok': bool(ok) if prec == 'f64' else None,
                       'detail': f'{sec:.2f} s; errors {err}; largest relative difference {rel:.3e} '
                                 f'(of each quantity\'s largest value); ' + ' / '.join(lines[-3:])})
    # 5: precision test against this back end's own f64 GPU-order outputs
    if prec != 'f64':
        ref = os.path.join(BUILD, model, 'f64', 'gpucheck')
        if os.path.isdir(ref):
            r = subprocess.run([sys.executable, os.path.join(HERE, '..', 'precision', 'precision_check.py'), model,
                                ref, base], capture_output=True, text=True)
            lines = (r.stdout + r.stderr).strip().splitlines()
            checks.append({'what': f'precision test {prec} vs this back end\'s f64 (GPU order, CPU run)',
                           'ok': r.returncode == 0, 'detail': ' / '.join(lines)})
        else:
            checks.append({'what': 'precision test', 'ok': None, 'detail': 'run gpu-check-cpu MODEL f64 first'})
    return {'precision': prec, 'checks': checks, 'out': base, 'route': ROUTE,
            'note': 'No GPU execution was done in the cloud', 'toolchain': toolchain()}


# ---- GPU form: the run (CuPy, NVRTC at run time) ----------------------------------------------------------
def gpu_run(model, book, prec, out):
    import cupy as cp
    if cp.cuda.runtime.getDeviceCount() < 1:
        raise RuntimeError('no CUDA device')
    S = gen.load(model)
    g = gen.Gen(S, prec)
    N = book_size(S, book)
    T, Q, K = S['inputs']['T'], len(S['quantities']), gen_nk(S)
    d, src = kernel_source(model, prec)
    dev = cp.cuda.Device(0)
    props = cp.cuda.runtime.getDeviceProperties(0)
    mem0 = cp.get_default_memory_pool().used_bytes()
    t0 = time.perf_counter()
    opts = tuple(o for o in NVRTC_OPTS if not o.startswith(('--gpu-architecture', '-DPILOT_GPU')))
    m = cp.RawModule(code=src, options=opts + (f'--gpu-architecture=sm_{dev.compute_capability}',), backend='nvrtc')
    kern, red = m.get_function('pilot_kernel'), m.get_function('pilot_reduce')
    compile_s = time.perf_counter() - t0
    t0 = time.perf_counter()
    arrs, nrows = field_arrays(S, g, N)
    darrs = [cp.asarray(a) for a in arrs]
    dB = cp.asarray(book_struct(darrs, nrows, ptr=lambda a: a.data.ptr))
    cp.cuda.runtime.deviceSynchronize()
    h2d_s = time.perf_counter() - t0
    shipped = book == 'shipped'
    dper = cp.zeros((N, Q, T)) if shipped else None
    ddisc = cp.zeros((N, K, T), dtype=cp.int64) if shipped else None
    BLOCK = 128

    def launch(n0, count, partials, totals, errinfo):
        nb = (count + BLOCK - 1) // BLOCK
        kern((nb,), (BLOCK,), (dB, np.int64(n0), np.int32(count), np.int32(T), partials,
                               dper[n0:] if shipped else np.uint64(0), ddisc[n0:] if shipped else np.uint64(0),
                               errinfo))
        red(((Q * T + 255) // 256,), (256,), (partials, np.int32(nb), np.int32(T), totals))

    # chunk size: time a first chunk of 8192, scale to about 0.25 s, clamp, a multiple of 128
    first = min(N, 8192)
    part = cp.zeros(((first + BLOCK - 1) // BLOCK, Q, T))
    tot = cp.zeros(Q * T)
    err = cp.asarray(np.array([0, 0, 2 ** 62, 0], dtype=np.int64))
    cp.cuda.runtime.deviceSynchronize()
    t0 = time.perf_counter()
    launch(0, first, part, tot, err)
    cp.cuda.runtime.deviceSynchronize()
    tf = max(time.perf_counter() - t0, 1e-6)
    C = int(min(max(first * 0.25 / tf, 1024), 262144)) // BLOCK * BLOCK
    part = cp.zeros(((C + BLOCK - 1) // BLOCK, Q, T))

    def whole():
        tot = cp.zeros(Q * T)
        err = cp.asarray(np.array([0, 0, 2 ** 62, 0], dtype=np.int64))
        cp.cuda.runtime.deviceSynchronize()
        t0 = time.perf_counter()
        launches = 0
        for n0 in range(0, N, C):
            launch(n0, min(C, N - n0), part, tot, err)
            launches += 1
        cp.cuda.runtime.deviceSynchronize()
        return time.perf_counter() - t0, tot, err, launches
    warm, _, _, _ = whole()
    runs = []
    for _ in range(REPS):
        s, tot, err, launches = whole()
        runs.append(s)
    t0 = time.perf_counter()
    totals = cp.asnumpy(tot).reshape(Q, T)
    res = cp.asnumpy(dper) if shipped else None
    disc = cp.asnumpy(ddisc) if shipped else None
    errinfo = cp.asnumpy(err)
    d2h_s = time.perf_counter() - t0
    if errinfo[2] == 2 ** 62:
        errinfo[2] = -1
    write_outputs(S, out, book, N, totals, res, disc)
    best = min(runs)
    return {'route': ROUTE, 'book': book, 'policies': N, 'precision': prec,
            'device': props['name'].decode() if isinstance(props['name'], bytes) else str(props['name']),
            'compile_s': compile_s, 'h2d_s': h2d_s, 'warmup_s': warm, 'runs_s': runs, 'best_s': best, 'd2h_s': d2h_s,
            'peak_device_mb': (cp.get_default_memory_pool().total_bytes() - mem0) / 2 ** 20, 'chunk': C,
            'launches': launches, 'policies_per_s': N / best, 'errors': errors_of(errinfo),
            'out': os.path.abspath(out), 'toolchain': toolchain()}


# ---- commands --------------------------------------------------------------------------------------------
def main(argv):
    cmd = argv[0] if argv else None
    obj = {'platform': PLATFORM, 'command': cmd, 'model': argv[1] if len(argv) > 1 and cmd != 'gpu-routes' else None,
           'ok': True, 'error': None}
    try:
        if cmd == 'loop-build':
            model, prec = argv[1:3]
            kind = 'dv01_loop' if 'levels' in gen.load(model) else 'loop'
            _, _, gs, bs = build_module(kind, model, prec)
            obj.update({'precision': prec, 'generate_s': gs, 'build_s': bs, 'toolchain': toolchain()})
        elif cmd == 'loop-run':
            if 'levels' in gen.load(argv[1]):
                obj.update(nested.loop_run(sys.modules[__name__], *argv[1:6]))
            else:
                obj.update(loop_run(*argv[1:6]))
        elif cmd == 'gpu-build':
            obj.update(gpu_build(*argv[1:3]))
        elif cmd == 'gpu-run':
            if 'levels' in gen.load(argv[1]):
                obj.update(nested.gpu_run(sys.modules[__name__], *argv[1:5]))
            else:
                obj.update(gpu_run(*argv[1:5]))
        elif cmd == 'gpu-check-cpu':
            if 'levels' in gen.load(argv[1]):
                obj.update(nested.gpu_check_cpu(sys.modules[__name__], *argv[1:3]))
            else:
                obj.update(gpu_check_cpu(*argv[1:3]))
        elif cmd == 'gpu-routes':
            obj.update({'routes': [{'route': ROUTE, 'library': 'CuPy 14.0.1 (RawModule) + NVRTC 13.0',
                                    'default': True}]})
        else:
            raise ValueError(f'unknown command {cmd}')
    except Exception as e:
        obj['ok'] = False
        obj['error'] = f'{type(e).__name__}: {e}'
        traceback.print_exc(file=sys.stderr)
    print(json.dumps(obj))
    return 0 if obj['ok'] else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
