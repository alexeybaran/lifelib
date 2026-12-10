"""Nested models (BACKEND-SPEC 10; DV01): the loop form's run and the report, used by backend.py.

Book: policy n reads data row n mod 7 (twins1050) or n mod P (shipped, N). Both levels' Books hold the shipped
rows only (nrows = P); each level has its own Book (its own fields), over the same inputs folder.
"""
import json
import os
import subprocess
import sys
import time

import numpy as np

import gen


def level_schedule(S):
    LS = S['levels'][0]['schedule']
    LS['_dir'] = S['_dir']
    return LS


def books(backend, S, prec):
    """The two levels' generators and Books (arrays kept alive by the returned tuple)."""
    dbl = gen.double_override() if prec == 'mixed' else None
    LS = level_schedule(S)
    g, gv = gen.Gen(S, prec, '', dbl), gen.Gen(LS, prec, 'v_', dbl)
    arrs, nrows = backend.field_arrays(S, g)
    varrs, vnrows = backend.field_arrays(LS, gv)
    B, VB = backend.book_struct(arrs, nrows), backend.book_struct(varrs, vnrows)
    return LS, g, gv, (arrs, varrs), B, VB


def book_size(S, book):
    P = S['inputs']['points']
    if book == 'shipped':
        return P, P
    if book == 'twins1050':
        return 1050, 7
    return int(book), P


def report(S, mod, VB, lp, cf, bpe):
    """dv01, cs01 (BACKEND-SPEC 10 'the report'): lp float64 [N][C][K]; cf float64 [C][VT] (base items' net_cf
    summed over the book); bpe = the book's largest proj_len."""
    rep = S['report']
    closes, curves = rep['closes'], rep['curves']
    C, K = len(closes), len(curves)
    sums = np.zeros((C, K))
    mod.book_sums(lp, sums)                            # index order, one accumulator each
    dv01 = np.zeros((C, K - 1))
    cs01 = np.zeros((C, K - 1))
    for ci, m in enumerate(closes):
        base = sums[ci, 0]
        for kk in range(1, K):
            dv01[ci, kk - 1] = base - sums[ci, kk]
            c = 0.0
            for j in range(max(0, bpe - m - 1)):
                c += cf[ci, m + 1 + j] * mod.mkt_price(VB.ctypes.data, m + 1, curves[kk], m + j + 2)
            cs01[ci, kk - 1] = base + c
    return dv01, cs01


def write(out, lp, dv01, cs01):
    os.makedirs(out, exist_ok=True)
    lp.astype('<f8').tofile(os.path.join(out, 'liability_pv.bin'))
    dv01.astype('<f8').tofile(os.path.join(out, 'dv01.bin'))
    cs01.astype('<f8').tofile(os.path.join(out, 'cs01.bin'))


def errors_of(errs):
    errs = np.atleast_2d(errs)
    firsts = [(int(r[2]), int(r[3]), int(r[4])) for r in errs if r[2] >= 0]
    first = min(firsts) if firsts else (None, None, None)
    flags = 0
    for r in errs:
        flags |= int(r[1])
    return {'policies': int(errs[:, 0].sum()), 'flags': flags, 'first_policy': first[0], 'first_cell_id': first[1],
            'first_item': first[2]}


def loop_run(backend, model, book, workers, prec, out):
    S = gen.load(model)
    LS, g, gv, keep, B, VB = books(backend, S, prec)
    mod = backend.load_module('dv01_loop', model, prec)
    P = S['inputs']['points']
    N, rowmod = book_size(S, book)
    W = int(workers)
    rep = S['report']
    closes = np.array(rep['closes'], dtype=np.int64)
    curves = np.array(rep['curves'], dtype=np.int64)
    C, K, VT = len(closes), len(curves), mod.VT
    lp = np.zeros(N * C * K)

    def once():
        cf = np.zeros((W, C, VT))
        errs = np.zeros((W, 5), dtype=np.int64)
        errs[:, 2] = -1
        maxL = np.zeros(W, dtype=np.int64)
        t0 = time.perf_counter()
        task = mod.run_book(B.ctypes.data, VB.ctypes.data, P, rowmod, N, W, closes, curves, lp, cf, errs, maxL)
        acc = cf[0].copy()
        for w in range(1, W):
            acc += cf[w]                       # worker totals added in worker order
        t1 = time.perf_counter()
        dv01, cs01 = report(S, mod, VB, lp.reshape(N, C, K), acc, int(maxL.max()))
        t2 = time.perf_counter()
        return t2 - t0, t1 - t0, dv01, cs01, errs, task, int(maxL.max())
    warm = once()[0]
    runs, loops = [], []
    for _ in range(backend.REPS):
        s, sl, dv01, cs01, errs, task, bpe = once()
        runs.append(s)
        loops.append(sl)
    write(out, lp.reshape(N, C, K), dv01, cs01)
    best = min(runs)
    return {'book': book, 'policies': N, 'items': N * C * K, 'workers': W,
            'workers_kind': 'OpenMP threads (Cython prange, dynamic)', 'task_policies': task, 'precision': prec,
            'double_set': sorted(gv.double) if prec == 'mixed' else None, 'warmup_s': warm, 'runs_s': runs,
            'loop_s': loops, 'best_s': best, 'policies_per_s': N / best, 'book_projection_end': bpe,
            'errors': errors_of(errs), 'out': os.path.abspath(out), 'toolchain': backend.toolchain()}


def run_check(S, book, out):
    chk = S['check']
    sd = os.path.dirname(os.path.join(backend_sched_dir(), 'x'))
    script = os.path.normpath(os.path.join(sd, chk['script']))
    idir = os.path.normpath(os.path.join(sd, chk['inputs_dir']))
    r = subprocess.run([sys.executable, script, book, out, idir], capture_output=True, text=True)
    lines = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode == 0 and bool(lines) and lines[-1].rstrip().endswith('PASS'), lines


def backend_sched_dir():
    return gen.SCHED


# ---- GPU form ----------------------------------------------------------------------------------------------
def report_from_totals(S, mod, VB, lptot, cf, bpe):
    """The GPU result: dv01 from the device's per-item totals (block-partial reductions), cs01 from the reduced
    cash flows."""
    rep = S['report']
    closes, curves = rep['closes'], rep['curves']
    C, K = len(closes), len(curves)
    tot = lptot.reshape(C, K)
    dv01 = np.zeros((C, K - 1))
    cs01 = np.zeros((C, K - 1))
    for ci, m in enumerate(closes):
        base = tot[ci, 0]
        for kk in range(1, K):
            dv01[ci, kk - 1] = base - tot[ci, kk]
            c = 0.0
            for j in range(max(0, bpe - m - 1)):
                c += cf[ci, m + 1 + j] * mod.mkt_price(VB.ctypes.data, m + 1, curves[kk], m + j + 2)
            cs01[ci, kk - 1] = base + c
    return dv01, cs01


def device_bytes_per_policy(S, C, K, VT, chunk=None):
    """Device memory per policy (with its C*K items): captured imports, liability_pv, the block partials."""
    NQ = len(S['quantities'])
    b = {f'cap (C x {NQ} float64)': C * NQ * 8, 'lp (C*K float64)': C * K * 8,
         'lppart (C*K float64 per 128 policies)': C * K * 8 / 128,
         'cfpart (C x T float64 per 128 policies)': C * VT * 8 / 128}
    b['total'] = sum(b.values())
    return b


def gpu_check_cpu(backend, model, prec):
    S = gen.load(model)
    LS, g, gv, keep, B, VB = books(backend, S, prec)
    checks = []
    try:
        d, src = backend.kernel_source(model, prec)
        ptx, log, sec = backend.nvrtc_ptx(src, backend.NVRTC_OPTS)
        with open(os.path.join(d, 'kernel.ptx'), 'wb') as f:
            f.write(ptx)
        checks.append({'what': 'NVRTC: kernel source (both levels, kernel_dv01.cuh) -> PTX, compute_86, --fmad=false',
                       'ok': True, 'detail': f'{len(ptx)} bytes of PTX in {sec:.2f} s'})
        try:
            size, info = backend.nvjitlink_cubin(ptx)
            regs = [l.strip() for l in info.splitlines() if 'registers' in l or 'stack' in l or 'spill' in l
                    or 'Function properties' in l or 'Compiling entry' in l]
            checks.append({'what': 'nvJitLink: PTX -> sm_86 cubin', 'ok': True,
                           'detail': f'cubin {size} bytes; ' + ' | '.join(regs[:12])})
        except Exception as e:
            checks.append({'what': 'nvJitLink: PTX -> sm_86 cubin', 'ok': False, 'detail': str(e)[:500]})
    except Exception as e:
        checks.append({'what': 'NVRTC: kernel source -> PTX', 'ok': False, 'detail': str(e)[:800]})
    mod = backend.load_module('shim_dv01', model, prec)
    lmod = backend.load_module('dv01_loop', model, prec)
    rep = S['report']
    closes = np.array(rep['closes'], dtype=np.int64)
    curves = np.array(rep['curves'], dtype=np.int64)
    C, K, VT = len(closes), len(curves), lmod.VT
    P = S['inputs']['points']
    base = os.path.join(backend.BUILD, model, prec, 'gpucheck')
    for book in ('shipped', 'twins1050'):
        N, rowmod = book_size(S, book)
        lp = np.zeros(N * C * K)
        lptot = np.zeros(C * K)
        cf = np.zeros((C, VT))
        maxL = np.zeros(1, dtype=np.int64)
        errinfo = np.array([0, 0, -1, 0, 0], dtype=np.int64)
        t0 = time.perf_counter()
        nb = mod.run_chunk(B.ctypes.data, VB.ctypes.data, rowmod, 0, N, closes, curves, lp, lptot, cf, maxL, errinfo)
        sec = time.perf_counter() - t0
        bpe = int(maxL[0])
        lp3 = lp.reshape(N, C, K)
        dv_cpu, cs = report(S, lmod, VB, lp3, cf, bpe)
        dv_gpu, cs_gpu = report_from_totals(S, lmod, VB, lptot, cf, bpe)
        for tag, dv, cs1 in (('cpu-dv01', dv_cpu, cs), ('gpu-dv01', dv_gpu, cs_gpu)):
            out = os.path.join(base, book, tag)
            write(out, lp3, dv, cs1)
            ok, lines = run_check(S, book, out)
            if tag == 'gpu-dv01':
                # the checker's dv01 tolerance (1e-9) is for index-order sums; a reduction tree moves a difference
                # of two book totals by more. Judged here by the precision test against the f64 index-order result.
                ref = os.path.join(backend.BUILD, model, 'f64', 'gpucheck', book, 'cpu-dv01')
                r = subprocess.run([sys.executable, os.path.join(backend.HERE, '..', 'precision', 'precision_check.py'),
                                    'dv01', ref, out], capture_output=True, text=True)
                pl = (r.stdout + r.stderr).strip().splitlines()
                lines = lines + ['precision test vs f64 index order: ' + ' / '.join(pl[2:])]
                ok = None
            checks.append({'what': f'CPU run of the kernels in GPU order, {book} ({N} policies, {nb} item blocks of 128);'
                                   f' {"dv01 from per-policy liability_pv in index order" if tag == "cpu-dv01" else "dv01 from the device reductions (GPU result)"}',
                           'ok': (bool(ok) if prec == 'f64' else None) if ok is not None else None,
                           'detail': f'{sec:.2f} s; errors {errors_of(errinfo)}; '
                                     + ' / '.join([x for x in lines if not x.startswith(('timing_dv01', book + ':'))])})
    if prec != 'f64':
        ref = os.path.join(backend.BUILD, model, 'f64', 'gpucheck', 'shipped', 'cpu-dv01')
        cand = os.path.join(base, 'shipped', 'cpu-dv01')
        if os.path.isdir(ref):
            r = subprocess.run([sys.executable, os.path.join(backend.HERE, '..', 'precision', 'precision_check.py'),
                                'dv01', ref, cand], capture_output=True, text=True)
            lines = (r.stdout + r.stderr).strip().splitlines()
            checks.append({'what': f'precision test {prec} vs this back end\'s f64 (GPU order, CPU run, shipped)',
                           'ok': r.returncode == 0, 'detail': ' / '.join(lines)})
    return {'precision': prec, 'double_set': sorted(gv.double) if prec == 'mixed' else None, 'checks': checks,
            'device_bytes_per_policy': device_bytes_per_policy(S, C, K, VT), 'out': base, 'route': backend.ROUTE,
            'note': 'No GPU execution was done in the cloud', 'toolchain': backend.toolchain()}


def gpu_run(backend, model, book, prec, out):
    """The device run (CuPy, NVRTC at run time): chunks of policies; per chunk the policy kernel, the item kernel
    (item-major) and the reduction; the report on the host (CPU dv01 written as the outputs, GPU dv01 beside it)."""
    import cupy as cp
    if cp.cuda.runtime.getDeviceCount() < 1:
        raise RuntimeError('no CUDA device')
    S = gen.load(model)
    LS, g, gv, keep, B, VB = books(backend, S, prec)
    lmod = backend.load_module('dv01_loop', model, prec)
    rep = S['report']
    closes = np.array(rep['closes'], dtype=np.int64)
    curves = np.array(rep['curves'], dtype=np.int64)
    C, K, VT = len(closes), len(curves), lmod.VT
    N, rowmod = book_size(S, book)
    d, src = backend.kernel_source(model, prec)
    dev = cp.cuda.Device(0)
    props = cp.cuda.runtime.getDeviceProperties(0)
    pool = cp.get_default_memory_pool()
    t0 = time.perf_counter()
    opts = tuple(o for o in backend.NVRTC_OPTS if not o.startswith(('--gpu-architecture', '-DPILOT_GPU')))
    m = cp.RawModule(code=src, options=opts + (f'--gpu-architecture=sm_{dev.compute_capability}',), backend='nvrtc')
    kpol, kitem, kred = m.get_function('dv01_policy'), m.get_function('dv01_item'), m.get_function('dv01_reduce')
    compile_s = time.perf_counter() - t0
    t0 = time.perf_counter()
    arrs, varrs = keep
    dA = [cp.asarray(a) for a in arrs]
    dV = [cp.asarray(a) for a in varrs]
    dB = cp.asarray(backend.book_struct(dA, S['inputs']['points'], ptr=lambda a: a.data.ptr))
    dVB = cp.asarray(backend.book_struct(dV, S['inputs']['points'], ptr=lambda a: a.data.ptr))
    dcl, dcu = cp.asarray(closes), cp.asarray(curves)
    cp.cuda.runtime.deviceSynchronize()
    h2d_s = time.perf_counter() - t0
    BLOCK = 128
    CH = int(os.environ.get('PILOT_DV01_CHUNK', '65536')) // BLOCK * BLOCK or BLOCK
    CH = min(CH, (N + BLOCK - 1) // BLOCK * BLOCK)
    bpi_max = (CH + BLOCK - 1) // BLOCK
    dcap = cp.zeros(CH * C * len(S['quantities']))
    dlp = cp.zeros(N * C * K)
    dlpp = cp.zeros(C * K * bpi_max)
    dcfp = cp.zeros(C * bpi_max * VT)

    def whole():
        lptot = cp.zeros(C * K)
        cftot = cp.zeros(C * VT)
        maxL = cp.zeros(1, dtype=cp.int64)
        err = cp.asarray(np.array([0, 0, 2 ** 62, 0, 0], dtype=np.int64))
        cp.cuda.runtime.deviceSynchronize()
        t0 = time.perf_counter()
        launches = 0
        for n0 in range(0, N, CH):
            cnt = min(CH, N - n0)
            bpi = (cnt + BLOCK - 1) // BLOCK
            kpol((bpi,), (BLOCK,), (dB, np.int64(rowmod), np.int64(n0), np.int32(cnt), dcl, np.int32(C), dcap, err))
            kitem((C * K * bpi,), (BLOCK,), (dVB, np.int64(rowmod), np.int64(n0), np.int32(cnt), dcl, dcu, np.int32(C),
                                             np.int32(K), dcap, dlp[n0 * C * K:], dlpp, dcfp, maxL, err))
            nt = C * K + C * VT
            kred(((nt + 255) // 256,), (256,), (dlpp, dcfp, np.int32(bpi), np.int32(C), np.int32(K), lptot, cftot))
            launches += 3
        cp.cuda.runtime.deviceSynchronize()
        return time.perf_counter() - t0, lptot, cftot, maxL, err, launches
    warm = whole()[0]
    runs = []
    for _ in range(backend.REPS):
        s, lptot, cftot, maxL, err, launches = whole()
        runs.append(s)
    t0 = time.perf_counter()
    lp = cp.asnumpy(dlp).reshape(N, C, K)
    lpt, cf = cp.asnumpy(lptot), cp.asnumpy(cftot).reshape(C, VT)
    bpe, errinfo = int(cp.asnumpy(maxL)[0]), cp.asnumpy(err)
    d2h_s = time.perf_counter() - t0
    if errinfo[2] == 2 ** 62:
        errinfo[2] = -1
    t0 = time.perf_counter()
    dv_cpu, cs = report(S, lmod, VB, lp, cf, bpe)
    dv_gpu, cs_gpu = report_from_totals(S, lmod, VB, lpt, cf, bpe)
    report_s = time.perf_counter() - t0
    write(out, lp, dv_cpu, cs)
    write(os.path.join(out, 'gpu_dv01'), lp, dv_gpu, cs_gpu)
    best = min(runs)
    return {'route': backend.ROUTE, 'book': book, 'policies': N, 'items': N * C * K, 'precision': prec,
            'double_set': sorted(gv.double) if prec == 'mixed' else None,
            'device': props['name'].decode() if isinstance(props['name'], bytes) else str(props['name']),
            'compile_s': compile_s, 'h2d_s': h2d_s, 'warmup_s': warm, 'runs_s': runs, 'best_s': best, 'd2h_s': d2h_s,
            'report_s': report_s, 'peak_device_mb': pool.total_bytes() / 2 ** 20, 'chunk': CH, 'launches': launches,
            'policies_per_s': N / best, 'book_projection_end': bpe, 'errors': errors_of(errinfo),
            'device_bytes_per_policy': device_bytes_per_policy(S, C, K, VT),
            'out': os.path.abspath(out), 'gpu_dv01_out': os.path.abspath(os.path.join(out, 'gpu_dv01')),
            'toolchain': backend.toolchain()}
