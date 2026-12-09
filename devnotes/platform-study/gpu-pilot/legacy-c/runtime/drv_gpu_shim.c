/* GPU-logic shim (hand-written, model independent): the identical generated kernel body, driven on the CPU the
 * way drv_gpu.cu drives it on the GPU. shim_kernel and shim_reduce have the signatures and semantics of
 * pilot_kernel and pilot_reduce: policies in blocks of PILOT_BLOCK "threads" that step through the months together
 * up to the block's longest horizon (a thread past its own horizon contributes zeros), a per-month reduction in
 * the order of the GPU's warp shuffles (a tree within each warp of 32, then the warps in order), one partial per
 * block, month and quantity, then the reduction over blocks in block order into the totals.
 * Used (1) to check the GPU driver's logic and layouts here, through pilot/gpu.py's "sim" device, which calls
 * these two functions where the GPU would launch the two kernels, and (2) as a C build of the same body. */
/*@INCLUDE drv_cpu_head.h@*/
/*@INCLUDE pyrt.h@*/
/*@GENERATED kernel_body.h@*/
#ifndef PILOT_BLOCK
#define PILOT_BLOCK 128   /* threads per block; a multiple of 32, overridable at compile time */
#endif
#define PILOT_WARPS (PILOT_BLOCK / 32)

PILOT_EXPORT int pilot_nq(void) { return PILOT_NQ; }
PILOT_EXPORT int shim_block(void) { return PILOT_BLOCK; }

/* = pilot_kernel<<<ceil(count / PILOT_BLOCK), PILOT_BLOCK>>>(B, n0, count, T, partials, perpol, errinfo) */
PILOT_EXPORT int shim_kernel(const Book* B, i64 n0, int count, int T, double* partials, double* perpol,
                             i64* errinfo) {
    int nblocks = (count + PILOT_BLOCK - 1) / PILOT_BLOCK;
    static State st[PILOT_BLOCK];       /* one thread at a time calls the shim */
    i64 L[PILOT_BLOCK];
    static double out[PILOT_BLOCK][PILOT_NQ];
    double v[32], sh[PILOT_NQ][PILOT_WARPS];
    int b, tid, q, w, l, o;
    for (b = 0; b < nblocks; ++b) {
        i64 Lmax = 0, t;
        for (tid = 0; tid < PILOT_BLOCK; ++tid) {
            int i = b * PILOT_BLOCK + tid;
            L[tid] = 0; st[tid].err = 0; st[tid].err_cell = 0;
            if (i < count) {
                L[tid] = pol_init(B, n0 + i, &st[tid]);
                if (L[tid] > T) { st[tid].err |= ERR_HORIZON; L[tid] = T; }
            }
            if (L[tid] > Lmax) Lmax = L[tid];
        }
        for (t = 0; t < Lmax; ++t) {
            for (tid = 0; tid < PILOT_BLOCK; ++tid) {
                int i = b * PILOT_BLOCK + tid;
                if (t < L[tid]) pol_month(B, n0 + i, &st[tid], t, out[tid]);
                else for (q = 0; q < PILOT_NQ; ++q) out[tid][q] = 0.0;
                if (perpol && i < count)
                    for (q = 0; q < PILOT_NQ; ++q) perpol[((size_t)i * PILOT_NQ + q) * T + t] = out[tid][q];
            }
            for (q = 0; q < PILOT_NQ; ++q) {
                double acc = 0.0;
                for (w = 0; w < PILOT_WARPS; ++w) {
                    for (l = 0; l < 32; ++l) v[l] = out[w * 32 + l][q];
                    for (o = 16; o > 0; o >>= 1)                 /* __shfl_down_sync tree: lane l += lane l+o */
                        for (l = 0; l < o; ++l) v[l] = v[l] + v[l + o];
                    sh[q][w] = v[0];
                }
                for (w = 0; w < PILOT_WARPS; ++w) acc += sh[q][w];
                partials[((size_t)b * PILOT_NQ + q) * T + t] = acc;
            }
        }
        for (t = Lmax; t < T; ++t)          /* months past the block's longest horizon: zero partials */
            for (q = 0; q < PILOT_NQ; ++q) partials[((size_t)b * PILOT_NQ + q) * T + t] = 0.0;
        for (tid = 0; tid < PILOT_BLOCK; ++tid) {
            int i = b * PILOT_BLOCK + tid;
            if (i < count && st[tid].err) {
                errinfo[0] += 1; errinfo[1] |= st[tid].err;
                if (errinfo[2] < 0 || n0 + i < errinfo[2]) errinfo[2] = n0 + i;
                if (st[tid].err_cell) errinfo[3] = st[tid].err_cell;
            }
        }
    }
    return 0;
}

/* = pilot_reduce: totals[k] += sum over blocks, in block order, of partials[b][k], k over NQ x T */
PILOT_EXPORT int shim_reduce(const double* partials, int nblocks, int T, double* totals) {
    int k, b;
    for (k = 0; k < PILOT_NQ * T; ++k) {
        double acc = 0.0;
        for (b = 0; b < nblocks; ++b) acc += partials[(size_t)b * PILOT_NQ * T + k];
        totals[k] += acc;
    }
    return 0;
}

/* the whole book in chunks, as pilot/gpu.py drives the GPU (for the plain C build of the shim) */
PILOT_EXPORT int pilot_run_chunked(const Book* B, i64 n0, i64 n1, i64 T, i64 chunk, double* totals, double* perpol,
                                   i64* errinfo) {
    i64 a;
    for (a = n0; a < n1; a += chunk) {
        i64 cnt = (n1 - a) < chunk ? (n1 - a) : chunk;
        int nb = (int)((cnt + PILOT_BLOCK - 1) / PILOT_BLOCK);
        double* partials = (double*)calloc((size_t)nb * PILOT_NQ * (size_t)T, sizeof(double));
        if (!partials) return -1;
        shim_kernel(B, a, (int)cnt, (int)T, partials, perpol ? perpol + (size_t)(a - n0) * PILOT_NQ * T : 0,
                    errinfo);
        shim_reduce(partials, nb, (int)T, totals);
        free(partials);
    }
    return 0;
}
