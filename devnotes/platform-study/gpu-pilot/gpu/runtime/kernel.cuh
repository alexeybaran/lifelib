// The GPU driver (hand-written, model independent), appended to the generated model text.
// One thread per policy; the month loop inside the kernel. The threads of a block step through the months together
// (up to the block's longest horizon plus the model's longest delay); each month each quantity is summed over the
// block (a warp-shuffle tree, then the warps in order) into one partial per block, quantity and month; pilot_reduce
// adds a chunk's partials over the blocks, in block order, into the totals on the device.
// P > 0: the book repeats the P shipped policies and policy n reads data row n % P (nothing per policy on the
// device); P == 0: the data holds one row per policy of the chunk's book.
// Device memory: per-policy data (only when P == 0) + ceil(C / K) * NQ * T * 8 (partials of a chunk of C)
// + NQ * T * 8 (totals) + tables + the driver's local memory for one State per resident thread.
#ifndef PILOT_BLOCK
#define PILOT_BLOCK 128
#endif
#define PILOT_WARPS (PILOT_BLOCK / 32)

extern "C" __global__ void __launch_bounds__(PILOT_BLOCK)
pilot_kernel(const Book* __restrict__ B, i64 n0, int count, int P, int T, double* __restrict__ partials,
             double* __restrict__ perpol, i64* __restrict__ errinfo)
{
    __shared__ real sh[PILOT_NQ][PILOT_WARPS];      // warp sums in the build's precision (BACKEND-TASK 3, rule 3)
    __shared__ i64 shL[PILOT_WARPS];
    const int tid = threadIdx.x, lane = tid & 31, warp = tid >> 5;
    const int i = blockIdx.x * PILOT_BLOCK + tid;
    const i64 n = n0 + i, nd = P > 0 ? n % P : n;
    State s;
    s.err = 0; s.err_cell = 0;
    i64 L = 0;
    if (i < count) {
        L = PolInit(B, nd, &s);
        if (L > T) { s.err |= Py::ERR_HORIZON; L = T; }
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
    real o[PILOT_NQ];
    for (i64 t0 = 0; t0 < Lmax + PILOT_DMAX; ++t0) {
        bool live = i < count && t0 < L + PILOT_DMAX;
        if (live) Month(B, nd, &s, t0, o);
        for (int q = 0; q < PILOT_NQ; ++q) {
            i64 tq = t0 - QDELAY[q];
            real v = (live && tq >= 0 && tq < L) ? o[q] : (real)0;
            if (perpol != 0 && i < count && tq >= 0 && tq < L) perpol[((size_t)i * PILOT_NQ + q) * T + tq] = (double)v;
            for (int w = 16; w > 0; w >>= 1) v += __shfl_down_sync(0xffffffffu, v, w);
            if (lane == 0) sh[q][warp] = v;
        }
        __syncthreads();
        if (tid < PILOT_NQ) {
            i64 tq = t0 - QDELAY[tid];
            if (tq >= 0 && tq < T) {
                real acc = sh[tid][0];
                for (int w = 1; w < PILOT_WARPS; ++w) acc += sh[tid][w];     // warp order, build precision
                part[(size_t)tid * T + tq] = (double)acc;                    // one conversion per block
            }
        }
        __syncthreads();
    }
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
