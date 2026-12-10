// GPU driver (BACKEND-TASK 3), hand-written, model independent; appended to the generated model.h (PILOT_GPU).
// One thread per policy of a chunk, the month loop inside the kernel; a block of 128 threads steps through the
// months together, to its longest horizon + DMAX; each month each quantity goes through the warp tree
// (shfl_down 16, 8, 4, 2, 1) and the 4 warps in order ((w0 + w1) + w2) + w3 into partials[block][q][tq] (float64;
// in the f32 build the value, the tree and the warp adds are binary32 and the block's sum is converted once: 5a);
// pilot_reduce adds the blocks in block order into totals (float64). The book is materialised: data row = policy.
#define PILOT_BLOCK 128
#define PILOT_WARPS 4

extern "C" __global__ void __launch_bounds__(PILOT_BLOCK)
pilot_kernel(const Book* __restrict__ B, i64 n0, int count, int T, double* __restrict__ partials,
             double* __restrict__ perpol, i64* __restrict__ disc, i64* __restrict__ errinfo)
{
    __shared__ pilot_red_t sh[PILOT_NQ][PILOT_WARPS];      // 5a: binary32 in the f32 build
    __shared__ i64 shL[PILOT_WARPS];
    const int tid = threadIdx.x, lane = tid & 31, warp = tid >> 5;
    const int i = blockIdx.x * PILOT_BLOCK + tid;
    const i64 n = n0 + i;
    State s;
    s.err = 0; s.err_cell = 0; s.L = 0;
    i64 L = 0;
    if (i < count) L = PolInit(B, n, &s, T);
    i64 Lw = L;
    for (int o = 16; o > 0; o >>= 1) { i64 x = __shfl_down_sync(0xffffffffu, Lw, o); Lw = x > Lw ? x : Lw; }
    if (lane == 0) shL[warp] = Lw;
    double* part = partials + (size_t)blockIdx.x * PILOT_NQ * T;
    for (int k = tid; k < PILOT_NQ * T; k += PILOT_BLOCK) part[k] = 0.0;
    __syncthreads();
    i64 Lmax = 0;
    for (int w = 0; w < PILOT_WARPS; ++w) Lmax = shL[w] > Lmax ? shL[w] : Lmax;
    pilot_out_t o[PILOT_NQ];
#ifndef PILOT_PTX_NO_MONTH            // (analysis only: the kernel without its month loop, for PTX counts)
    for (i64 t0 = 0; t0 < Lmax + PILOT_DMAX; ++t0) {
        const bool live = i < count && t0 < L + PILOT_DMAX;
        if (live) {
            Month(B, n, &s, t0, o);
            if (disc != 0) Disc(&s, t0, disc + (size_t)i * PILOT_NK * T, T);
        }
        for (int q = 0; q < PILOT_NQ; ++q) {
            const i64 tq = t0 - QDELAY[q];
            pilot_red_t v = (live && tq >= 0 && tq < L) ? (pilot_red_t)o[q] : (pilot_red_t)0;
            if (perpol != 0 && live && tq >= 0 && tq < L) perpol[((size_t)i * PILOT_NQ + q) * T + tq] = (double)v;
            for (int w = 16; w > 0; w >>= 1) v += __shfl_down_sync(0xffffffffu, v, w);
            if (lane == 0) sh[q][warp] = v;
        }
        __syncthreads();
        if (tid < PILOT_NQ) {
            const i64 tq = t0 - QDELAY[tid];
            if (tq >= 0 && tq < T) {
                pilot_red_t acc = 0;
                for (int w = 0; w < PILOT_WARPS; ++w) acc += sh[tid][w];
                part[(size_t)tid * T + tq] = (double)acc;              // to binary64 once per block, quantity, month
            }
        }
        __syncthreads();
    }
#endif
#ifdef PILOT_PTX_NO_MONTH                 // keep PolInit's work alive without adding f64 instructions
    if (i < count && perpol != 0) for (size_t k = 0; k < sizeof(State); ++k) ((char*)perpol)[(size_t)i * sizeof(State) + k] = ((const char*)&s)[k];
#endif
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
    const int k = blockIdx.x * blockDim.x + threadIdx.x;
    if (k >= PILOT_NQ * T) return;
    double acc = 0.0;
    for (int b = 0; b < nblocks; ++b) acc += partials[(size_t)b * PILOT_NQ * T + k];
    totals[k] += acc;
}
