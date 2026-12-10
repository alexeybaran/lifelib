// Codon back end, GPU driver (hand-written, model independent), appended to the generated model text.
// Adapted from the reference driver gpu/runtime/kernel.cuh (same block of 128, warp-shuffle tree, warps in order,
// partials per block, reduce in block order, float64): Month() writes each quantity as float64 (so a declared double
// cell of the mixed build reaches the reduction unrounded), the book is materialised (row n = policy n of the
// chunk's book, B->rows rows), and the discrete month cells of the shipped book are written per policy.
// Reduction type PILOT_OUT_T (model.cuh): in the f32 build (PILOT_F32_REDUCE, default 1) the per-thread value, the
// warp tree and the warp-order adds are binary32 and the block's sum is converted to binary64 once per block,
// quantity and month by the thread that writes the partial; partials, the reduce kernel and the totals are binary64.
// The f64 build is unchanged. PILOT_MARK places PTX comments around the month loop (for the float64 counts).
#ifndef PILOT_MARK
#define PILOT_MARK(s) asm volatile("// " s)
#endif
#ifndef PILOT_BLOCK
#define PILOT_BLOCK 128
#endif
#define PILOT_WARPS (PILOT_BLOCK / 32)

extern "C" __global__ void __launch_bounds__(PILOT_BLOCK)
pilot_kernel(const Book* __restrict__ B, i64 n0, int count, int T, double* __restrict__ partials,
             double* __restrict__ perpol, i64* __restrict__ disc, i64* __restrict__ errinfo,
             const i64* __restrict__ perm, i64* __restrict__ lens)
{
    __shared__ PILOT_OUT_T sh[PILOT_NQ][PILOT_WARPS];
    __shared__ i64 shL[PILOT_WARPS];
    const int tid = threadIdx.x, lane = tid & 31, warp = tid >> 5;
    const int i = blockIdx.x * PILOT_BLOCK + tid;
    // perm (optional): the book in horizon order; n is the policy's own index, used for its rows and its outputs
    const i64 n = (perm != 0 && i < count) ? perm[n0 + i] : n0 + i;
    State s;
    s.err = 0; s.err_cell = 0;
    i64 L = 0;
    if (i < count) {
        L = PolInit(B, n, &s);
        if (L > T) { s.err |= Py::ERR_HORIZON; L = T; }
        if (lens != 0) lens[n] = L;
    }
    s.L = L;
    i64 Lw = L;
    for (int o = 16; o > 0; o >>= 1) { i64 x = __shfl_down_sync(0xffffffffu, Lw, o); Lw = x > Lw ? x : Lw; }
    if (lane == 0) shL[warp] = Lw;
    double* part = partials + (size_t)blockIdx.x * PILOT_NQ * T;
    for (int k = tid; k < PILOT_NQ * T; k += PILOT_BLOCK) part[k] = 0.0;
    __syncthreads();
    i64 Lmax = 0;
    for (int w = 0; w < PILOT_WARPS; ++w) Lmax = shL[w] > Lmax ? shL[w] : Lmax;
    PILOT_OUT_T o[PILOT_NQ];
    i64* dsc = (disc != 0 && i < count) ? disc + (size_t)n * PILOT_NDISC * T : (i64*)0;
    PILOT_MARK("PILOT_MONTH_LOOP_BEGIN");
    for (i64 t0 = 0; t0 < Lmax + PILOT_DMAX; ++t0) {
        bool live = i < count && t0 < L + PILOT_DMAX;
        if (live) Month(B, n, &s, t0, o, dsc);
        for (int q = 0; q < PILOT_NQ; ++q) {
            i64 tq = t0 - QDELAY[q];
            PILOT_OUT_T v = (live && tq >= 0 && tq < L) ? o[q] : (PILOT_OUT_T)0;
            if (perpol != 0 && i < count && tq >= 0 && tq < L) perpol[((size_t)n * PILOT_NQ + q) * T + tq] = (double)v;
            for (int w = 16; w > 0; w >>= 1) v += __shfl_down_sync(0xffffffffu, v, w);
            if (lane == 0) sh[q][warp] = v;
        }
        __syncthreads();
        for (int q = tid; q < PILOT_NQ; q += PILOT_BLOCK) {
            i64 tq = t0 - QDELAY[q];
            if (tq >= 0 && tq < T) {
                PILOT_OUT_T acc = (PILOT_OUT_T)0;
                for (int w = 0; w < PILOT_WARPS; ++w) acc += sh[q][w];
                part[(size_t)q * T + tq] = (double)acc;
            }
        }
        __syncthreads();
    }
    PILOT_MARK("PILOT_MONTH_LOOP_END");
    if (i < count && s.err) {
        atomicAdd((unsigned long long*)&errinfo[0], 1ULL);
        atomicOr((unsigned long long*)&errinfo[1], (unsigned long long)s.err);
        atomicMin(&errinfo[2], n);
        if (s.err_cell) errinfo[3] = s.err_cell;
    }
}

extern "C" __global__ void pilot_reduce(const double* __restrict__ partials, int nblocks, int T,
                                        double* __restrict__ totals)
{
    int k = blockIdx.x * blockDim.x + threadIdx.x;
    if (k >= PILOT_NQ * T) return;
    double acc = 0.0;
    for (int b = 0; b < nblocks; ++b) acc += partials[(size_t)b * PILOT_NQ * T + k];
    totals[k] += acc;
}
