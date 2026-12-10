// Codon back end, GPU driver for a model with one nested item level (BACKEND-SPEC section 10; DV01), hand-written and
// model independent within section 10. Appended to the generated model text (namespaces top and val).
//   dv01_policy : one thread per policy: the policy level's months; captures each close's imports
//                 (the policy level's quantities at month close + 1; zero past the policy's months)
//   dv01_items  : one thread per (valuation item, policy), item-major: block b of item it covers policies
//                 b*128 .. b*128+127 of the chunk, so a warp runs one item for 32 consecutive policies. Writes the
//                 policy's liability_pv; reduces liability_pv per block, and the base items' net_cf per block and
//                 month (warp tree, then the 4 warps in order), in float64
//   dv01_reduce : the block partials added in block order to the book totals (per item; per close and month)
//   dv01_price  : mkt_price(close + 1, curve, close + j + 2) for the report's cs01, in the level's precision
// Every kernel takes its arguments as cuLaunchKernel passes them, so the CPU shim (shim_dv01.cpp) has the same
// entry points.
// Reduction type PILOT_OUT_T (model.cuh): binary32 in the f32 build (PILOT_F32_REDUCE, default 1): the per-thread
// liability_pv and net_cf, the warp trees and the warp-order adds; each block's sum goes to binary64 once.
// dv01_price prices every curve, the base included: cs01 is formed on the host by one route (spec section 10).
#ifndef PILOT_MARK
#define PILOT_MARK(s) asm volatile("// " s)
#endif
#define DV_BLOCK 128
#define DV_WARPS (DV_BLOCK / 32)

PILOT_DEV void dv_err(i64* errinfo, i64 n, int err, int cell) {
    atomicAdd((unsigned long long*)&errinfo[0], 1ULL);
    atomicOr((unsigned long long*)&errinfo[1], (unsigned long long)err);
    atomicMin(&errinfo[2], n);
    if (cell) errinfo[3] = cell;
}

extern "C" __global__ void __launch_bounds__(DV_BLOCK)
dv01_policy(const top::Book* __restrict__ B, i64 n0, int count, PILOT_OUT_T* __restrict__ imps, i64* __restrict__ errinfo,
            const i64* __restrict__ perm, i64* __restrict__ lens)
{
    const int i = blockIdx.x * DV_BLOCK + threadIdx.x;
    if (i >= count) return;
    const i64 n = perm != 0 ? perm[n0 + i] : n0 + i;      // the book in horizon order (optional); n = own index
    top::State s;
    s.err = 0; s.err_cell = 0;
    i64 L = top::PolInit(B, n, &s);
    if (L > TOP_T) { s.err |= Py::ERR_HORIZON; L = TOP_T; }
    if (lens != 0) lens[n] = L;
    s.L = L;
    PILOT_OUT_T o[TOP_NQ];
    PILOT_OUT_T* im = imps + (size_t)i * VAL_NC * VAL_NIMP;
    for (int k = 0; k < VAL_NC * VAL_NIMP; ++k) im[k] = (PILOT_OUT_T)0;
    PILOT_MARK("PILOT_MONTH_LOOP_BEGIN");
    for (i64 t0 = s.T0; t0 < L + TOP_DMAX; ++t0) {
        top::Month(B, n, &s, t0, o, (i64*)0);
        for (int c = 0; c < VAL_NC; ++c)
            if (t0 == val::CLOSES[c] + 1 && t0 < L)
                for (int j = 0; j < VAL_NIMP; ++j) im[c * VAL_NIMP + j] = o[val::IMP_FROM[j]];
    }
    PILOT_MARK("PILOT_MONTH_LOOP_END");
    if (s.err) dv_err(errinfo, n, s.err, s.err_cell);
}

extern "C" __global__ void __launch_bounds__(DV_BLOCK)
dv01_items(const val::Book* __restrict__ B, i64 n0, int count, int nblk, const PILOT_OUT_T* __restrict__ imps,
           double* __restrict__ lp, double* __restrict__ lppart, double* __restrict__ cfpart,
           i64* __restrict__ errinfo, i64* __restrict__ bpe, const i64* __restrict__ perm)
{
    __shared__ PILOT_OUT_T sh[DV_WARPS];
    __shared__ i64 shL[DV_WARPS], shS[DV_WARPS];
    const int tid = threadIdx.x, lane = tid & 31, warp = tid >> 5;
    const int item = blockIdx.x / nblk, b = blockIdx.x % nblk;
    const int ci = item / VAL_NK, kk = item % VAL_NK;
    const int i = b * DV_BLOCK + tid;
    const bool in = i < count;
    const i64 n = (perm != 0 && in) ? perm[n0 + i] : n0 + i;
    val::State s;
    s.err = 0; s.err_cell = 0; s.T0 = 0;
    i64 L = 0;
    if (in) {
        val::SetItem(&s, imps + ((size_t)i * VAL_NC + ci) * VAL_NIMP, val::ITEM_P0[item], val::ITEM_P1[item]);
        L = val::PolInit(B, n, &s);
        if (L > VAL_T) { s.err |= Py::ERR_HORIZON; L = VAL_T; }
    }
    s.L = L;
    const i64 T0 = s.T0;
    // the block's month range: from the smallest start to the largest horizon (+ the largest delay)
    i64 Lw = L, Sw = in ? T0 : (i64)1 << 62;
    for (int o = 16; o > 0; o >>= 1) {
        i64 x = __shfl_down_sync(0xffffffffu, Lw, o); Lw = x > Lw ? x : Lw;
        i64 y = __shfl_down_sync(0xffffffffu, Sw, o); Sw = y < Sw ? y : Sw;
    }
    if (lane == 0) { shL[warp] = Lw; shS[warp] = Sw; }
    const bool base = kk == 0;
    double* cfp = cfpart + ((size_t)ci * nblk + b) * VAL_T;
    if (base) for (int k = tid; k < VAL_T; k += DV_BLOCK) cfp[k] = 0.0;
    __syncthreads();
    i64 Lmax = 0, Smin = (i64)1 << 62;
    for (int w = 0; w < DV_WARPS; ++w) { Lmax = shL[w] > Lmax ? shL[w] : Lmax; Smin = shS[w] < Smin ? shS[w] : Smin; }
    PILOT_OUT_T pv = (PILOT_OUT_T)0;
    PILOT_OUT_T o[VAL_NQ];
    PILOT_MARK("PILOT_MONTH_LOOP_BEGIN");
    for (i64 t0 = Smin; t0 < Lmax + VAL_DMAX; ++t0) {
        const bool live = in && t0 >= T0 && t0 < L + VAL_DMAX;
        if (live) val::Month(B, n, &s, t0, o, (i64*)0);
        if (live && t0 == L - 1) pv = o[VAL_Q_PV];
        if (base) {                                  // block-uniform: one item per block
            PILOT_OUT_T v = (live && t0 < L) ? o[VAL_Q_CF] : (PILOT_OUT_T)0;
            for (int w = 16; w > 0; w >>= 1) v += __shfl_down_sync(0xffffffffu, v, w);
            if (lane == 0) sh[warp] = v;
            __syncthreads();
            if (tid == 0 && t0 >= 0 && t0 < VAL_T) {
                PILOT_OUT_T acc = (PILOT_OUT_T)0;
                for (int w = 0; w < DV_WARPS; ++w) acc += sh[w];
                cfp[t0] = (double)acc;
            }
            __syncthreads();
        }
    }
    PILOT_MARK("PILOT_MONTH_LOOP_END");
    const PILOT_OUT_T lpv = -((L - 1 >= T0) ? pv : (PILOT_OUT_T)0);
    if (in) lp[(size_t)n * VAL_NITEMS + item] = (double)lpv;
    PILOT_OUT_T v = in ? lpv : (PILOT_OUT_T)0;
    for (int w = 16; w > 0; w >>= 1) v += __shfl_down_sync(0xffffffffu, v, w);
    if (lane == 0) sh[warp] = v;
    __syncthreads();
    if (tid == 0) {
        PILOT_OUT_T acc = (PILOT_OUT_T)0;
        for (int w = 0; w < DV_WARPS; ++w) acc += sh[w];
        lppart[(size_t)item * nblk + b] = (double)acc;
    }
    if (in && item == VAL_NITEMS - 1) atomicMax((long long*)bpe, (long long)L);
    if (in && s.err) dv_err(errinfo, n, s.err, s.err_cell);
}

extern "C" __global__ void dv01_reduce(const double* __restrict__ lppart, const double* __restrict__ cfpart, int nblk,
                                       double* __restrict__ lptot, double* __restrict__ cftot)
{
    const int k = blockIdx.x * blockDim.x + threadIdx.x;
    if (k < VAL_NITEMS) {
        double acc = 0.0;
        for (int b = 0; b < nblk; ++b) acc += lppart[(size_t)k * nblk + b];
        lptot[k] += acc;
    } else if (k < VAL_NITEMS + VAL_NC * VAL_T) {
        const int q = k - VAL_NITEMS, ci = q / VAL_T, t = q % VAL_T;
        double acc = 0.0;
        for (int b = 0; b < nblk; ++b) acc += cfpart[((size_t)ci * nblk + b) * VAL_T + t];
        cftot[q] += acc;
    }
}

extern "C" __global__ void dv01_price(const val::Book* __restrict__ B, const i64* __restrict__ bpe_p, double* __restrict__ price)
{
    const int k = blockIdx.x * blockDim.x + threadIdx.x;
    if (k >= VAL_NC * VAL_NK * VAL_T) return;      // every curve, the base (kk = 0) included: [close][curve][j]
    const int ci = k / (VAL_NK * VAL_T), kk = (k / VAL_T) % VAL_NK, j = k % VAL_T;
    const i64 m = val::CLOSES[ci];
    const i64 bpe = *bpe_p;                        // the book projection end, left on the device by dv01_items
    double r = 0.0;
    if (j < bpe - m - 1) {
        val::State s;
        s.row = 0; s.err = 0; s.err_cell = 0; s.T0 = 0; s.L = 0;
        r = val::ReportPrice(B, &s, m + 1, val::CURVES[kk], m + j + 2);
    }
    price[k] = r;
}
