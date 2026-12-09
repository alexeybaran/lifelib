/* loop_gpu driver (hand-written, model independent), CUDA C compiled at run time by NVRTC.
 * One GPU thread per policy, double precision. Threads of a block step through the months together up to the
 * block's longest horizon (a thread past its own horizon contributes zeros). Each month the 16 results are
 * summed over the block (warp shuffles, then the warps in order) into one partial per block, month and quantity;
 * pilot_reduce then adds the partials of a chunk over blocks in block order into the totals on the device.
 * Device memory per chunk of C policies: C * (bytes of policy data) + (C/128) * NQ * T * 8 (partials)
 * + NQ * T * 8 (totals) + tables; nothing per policy and month is kept unless per-policy output is requested.
 * errinfo (4 x i64) must be set to {0, 0, INT64_MAX, 0} by the caller: [0] policies with an error, [1] OR of their
 * error bits, [2] lowest such policy index (atomicMin), [3] the first raising Cell of one of them. */
#define PILOT_DEV static __device__ __inline__
/*@INCLUDE pyrt.h@*/
/*@GENERATED kernel_body.h@*/
#ifndef PILOT_BLOCK
#define PILOT_BLOCK 128   /* threads per block; a multiple of 32, overridable at compile time */
#endif
#define PILOT_WARPS (PILOT_BLOCK / 32)

extern "C" __global__ void __launch_bounds__(PILOT_BLOCK)
pilot_kernel(const Book* __restrict__ B, long long n0, int count, int T, double* __restrict__ partials,
             double* __restrict__ perpol, long long* __restrict__ errinfo)
{
    __shared__ double sh[PILOT_NQ][PILOT_WARPS];
    __shared__ long long shL[PILOT_WARPS];
    const int tid = threadIdx.x, lane = tid & 31, warp = tid >> 5;
    const int i = blockIdx.x * PILOT_BLOCK + tid;
    const long long n = n0 + i;
    State s;
    long long L = 0;
    s.err = 0; s.err_cell = 0;
    if (i < count) {
        L = pol_init(B, n, &s);
        if (L > T) { s.err |= ERR_HORIZON; L = T; }
    }
    long long Lw = L;
    for (int o = 16; o > 0; o >>= 1) {
        long long x = __shfl_down_sync(0xffffffffu, Lw, o);
        Lw = x > Lw ? x : Lw;
    }
    if (lane == 0) shL[warp] = Lw;
    __syncthreads();
    long long Lmax = 0;
    for (int w = 0; w < PILOT_WARPS; ++w) Lmax = shL[w] > Lmax ? shL[w] : Lmax;
    double out[PILOT_NQ];
    for (long long t = 0; t < Lmax; ++t) {
        if (t < L) pol_month(B, n, &s, t, out);
        else {
#pragma unroll
            for (int q = 0; q < PILOT_NQ; ++q) out[q] = 0.0;
        }
        if (perpol != 0 && i < count) {
            for (int q = 0; q < PILOT_NQ; ++q) perpol[((size_t)i * PILOT_NQ + q) * T + t] = out[q];
        }
#pragma unroll
        for (int q = 0; q < PILOT_NQ; ++q) {
            double v = out[q];
            for (int o = 16; o > 0; o >>= 1) v += __shfl_down_sync(0xffffffffu, v, o);
            if (lane == 0) sh[q][warp] = v;
        }
        __syncthreads();
        if (tid < PILOT_NQ) {
            double acc = 0.0;
            for (int w = 0; w < PILOT_WARPS; ++w) acc += sh[tid][w];
            partials[((size_t)blockIdx.x * PILOT_NQ + tid) * T + t] = acc;
        }
        __syncthreads();
    }
    /* months past the block's longest horizon: zero partials (the buffer is reused from chunk to chunk) */
    for (long long t = Lmax + tid; t < T; t += PILOT_BLOCK) {
        for (int q = 0; q < PILOT_NQ; ++q) partials[((size_t)blockIdx.x * PILOT_NQ + q) * T + t] = 0.0;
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

/* self-test: double precision pow and a block sum */
extern "C" __global__ void pilot_selftest(const double* x, double* y, int n)
{
    int k = blockIdx.x * blockDim.x + threadIdx.x;
    if (k < n) y[k] = pow(1.0 + x[k], 1.0 / 12.0) - 1.0;
}
