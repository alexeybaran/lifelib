/* GPU-logic shim (hand-written, model independent): the identical generated kernel body, driven on the CPU the
 * way drv_gpu.cu drives it on the GPU: policies in blocks of PILOT_BLOCK "threads" that step through the months
 * together up to the block's longest horizon, a per-month reduction in the order of the GPU's warp shuffles
 * (tree within each warp of 32, then warps in order), one partial per block, month and quantity, and the
 * per-chunk reduction over blocks in block order. Exists to check the GPU driver's logic and layouts here. */
/*@INCLUDE drv_cpu_head.h@*/
/*@INCLUDE pyrt.h@*/
/*@GENERATED kernel_body.h@*/
#define PILOT_BLOCK 128
#define PILOT_WARPS (PILOT_BLOCK / 32)

PILOT_EXPORT int pilot_nq(void) { return PILOT_NQ; }

/* one launch of pilot_kernel over `count` policies starting at n0, then pilot_reduce into totals */
static int shim_chunk(const Book* B, i64 n0, int count, int T, double* totals, double* perpol, i64* errinfo) {
    int nblocks = (count + PILOT_BLOCK - 1) / PILOT_BLOCK;
    double* partials = (double*)calloc((size_t)nblocks * PILOT_NQ * T, sizeof(double));
    State* st = (State*)malloc(sizeof(State) * PILOT_BLOCK);
    i64 L[PILOT_BLOCK];
    double out[PILOT_BLOCK][PILOT_NQ];
    double v[32], sh[PILOT_NQ][PILOT_WARPS];
    if (!partials || !st) return -1;
    for (int b = 0; b < nblocks; ++b) {
        i64 Lmax = 0;
        for (int tid = 0; tid < PILOT_BLOCK; ++tid) {
            int i = b * PILOT_BLOCK + tid;
            L[tid] = 0; st[tid].err = 0;
            if (i < count) {
                L[tid] = pol_init(B, n0 + i, &st[tid]);
                if (L[tid] > T) { st[tid].err |= ERR_HORIZON; L[tid] = T; }
            }
            if (L[tid] > Lmax) Lmax = L[tid];
        }
        for (i64 t = 0; t < Lmax; ++t) {
            for (int tid = 0; tid < PILOT_BLOCK; ++tid) {
                int i = b * PILOT_BLOCK + tid;
                if (t < L[tid]) pol_month(B, n0 + i, &st[tid], t, out[tid]);
                else for (int q = 0; q < PILOT_NQ; ++q) out[tid][q] = 0.0;
                if (perpol && i < count)
                    for (int q = 0; q < PILOT_NQ; ++q) perpol[((size_t)i * PILOT_NQ + q) * T + t] = out[tid][q];
            }
            for (int q = 0; q < PILOT_NQ; ++q) {
                for (int w = 0; w < PILOT_WARPS; ++w) {
                    for (int l = 0; l < 32; ++l) v[l] = out[w * 32 + l][q];
                    for (int o = 16; o > 0; o >>= 1)
                        for (int l = 0; l < o; ++l) v[l] = v[l] + v[l + o];
                    sh[q][w] = v[0];
                }
                double acc = 0.0;
                for (int w = 0; w < PILOT_WARPS; ++w) acc += sh[q][w];
                partials[((size_t)b * PILOT_NQ + q) * T + t] = acc;
            }
        }
        for (int tid = 0; tid < PILOT_BLOCK; ++tid) {
            int i = b * PILOT_BLOCK + tid;
            if (i < count && st[tid].err) {
                errinfo[0] += 1; errinfo[1] |= st[tid].err;
                if (errinfo[2] < 0 || n0 + i < errinfo[2]) { errinfo[2] = n0 + i; errinfo[3] = st[tid].err_cell; }
            }
        }
    }
    for (int k = 0; k < PILOT_NQ * T; ++k) {
        double acc = 0.0;
        for (int b = 0; b < nblocks; ++b) acc += partials[(size_t)b * PILOT_NQ * T + k];
        totals[k] += acc;
    }
    free(partials); free(st);
    return 0;
}

PILOT_EXPORT int pilot_run_chunked(const Book* B, i64 n0, i64 n1, i64 T, i64 chunk, double* totals, double* perpol,
                                   i64* errinfo) {
    for (i64 a = n0; a < n1; a += chunk) {
        i64 cnt = (n1 - a) < chunk ? (n1 - a) : chunk;
        int r = shim_chunk(B, a, (int)cnt, (int)T, totals, perpol ? perpol + (size_t)(a - n0) * PILOT_NQ * T : 0,
                           errinfo);
        if (r) return r;
    }
    return 0;
}
