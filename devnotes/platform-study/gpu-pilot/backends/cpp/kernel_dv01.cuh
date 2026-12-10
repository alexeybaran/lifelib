// GPU driver of a nested model (BACKEND-SPEC 10; DV01), hand-written; appended to the generated model.h
// (PILOT_GPU), which holds both levels (the valuation level's names prefixed v_).
//
// The book is the shipped rows with data row = policy n mod rowmod (as in the loop form); a chunk is policies
// n0 .. n0+count-1.
// 1. dv01_policy: one thread per policy runs the policy level (months 0 .. L-1) and writes its quantities at each
//    close's import month m + 1 to cap[i][close][q] (float64).
// 2. dv01_item: one thread per (item, policy), item-major: a block of 128 threads is one item for 128 consecutive
//    policies (blocks_per_item = ceil(count / 128) blocks per item, items in the schedule's order). Each thread
//    runs its item from the captured imports and writes its liability_pv to lp[i][item] (float64). A block steps
//    through the months together (its items share one start month); for the base items, net_cf of each month goes
//    through the warp tree (shfl_down 16, 8, 4, 2, 1) and the 4 warps in order into cfpart[close][block][t]; at the end
//    the liability_pv goes the same way into lppart[block].
// 3. dv01_reduce: per item, its blocks in block order into lptot[item] (+=, chunks in order); per base item and
//    month, its blocks in order into cftot[close][t] (+=).
#define DV_BLOCK 128
#define DV_WARPS 4

__device__ __forceinline__ pilot_red_t dv_warp_sum(pilot_red_t v) {     // 5a: binary32 in the f32 build
    for (int o = 16; o > 0; o >>= 1) v += __shfl_down_sync(0xffffffffu, v, o);
    return v;
}

__device__ __forceinline__ void dv_err(i64* errinfo, i64 n, i64 e, i64 cell, i64 item) {
    atomicAdd((unsigned long long*)&errinfo[0], 1ULL);
    atomicOr((unsigned long long*)&errinfo[1], (unsigned long long)e);
    atomicMin(&errinfo[2], n);
    if (cell) errinfo[3] = cell;
    errinfo[4] = item;
}

extern "C" __global__ void __launch_bounds__(DV_BLOCK)
dv01_policy(const Book* __restrict__ B, i64 rowmod, i64 n0, int count, const i64* __restrict__ closes, int C,
            double* __restrict__ cap, i64* __restrict__ errinfo)
{
    const int i = blockIdx.x * DV_BLOCK + threadIdx.x;
    if (i >= count) return;
    const i64 n = n0 + i, nd = n % rowmod;
    State s;
    pilot_out_t o[PILOT_NQ];
    double* c = cap + (size_t)i * C * PILOT_NQ;
    for (int k = 0; k < C * PILOT_NQ; ++k) c[k] = 0.0;
    const i64 L = PolInit(B, nd, &s, PILOT_T);
#ifndef PILOT_PTX_NO_MONTH
    for (i64 t0 = 0; t0 < L + PILOT_DMAX; ++t0) {
        Month(B, nd, &s, t0, o);
        int hit = -1;                                    // the close whose import month this is (at most one)
        for (int ci = 0; ci < C; ++ci) if (closes[ci] + 1 == t0) hit = ci;
        if (hit >= 0)
            for (int q = 0; q < PILOT_NQ; ++q) c[hit * PILOT_NQ + q] = (double)o[q];   // to binary64 once
    }
#endif
#ifdef PILOT_PTX_NO_MONTH
    for (size_t k = 0; k < sizeof(State); ++k) ((char*)c)[k % (C * PILOT_NQ * 8)] ^= ((const char*)&s)[k];
#endif
    if (s.err) dv_err(errinfo, n, s.err, s.err_cell, -1);
}

extern "C" __global__ void __launch_bounds__(DV_BLOCK)
dv01_item(const v_Book* __restrict__ VB, i64 rowmod, i64 n0, int count, const i64* __restrict__ closes,
          const i64* __restrict__ curves, int C, int K, const double* __restrict__ cap, double* __restrict__ lp,
          double* __restrict__ lppart, double* __restrict__ cfpart, i64* __restrict__ maxL, i64* __restrict__ errinfo)
{
    __shared__ pilot_red_t sh[DV_WARPS];
    __shared__ i64 shL[DV_WARPS];
    const int tid = threadIdx.x, lane = tid & 31, warp = tid >> 5;
    const int bpi = (count + DV_BLOCK - 1) / DV_BLOCK;
    const int item = blockIdx.x / bpi;
    const int i = (blockIdx.x % bpi) * DV_BLOCK + tid;
    const int ci = item / K, kk = item % K;
    const bool on = i < count;
    const i64 n = n0 + i, nd = on ? n % rowmod : 0;
    v_State v;
    v.err = 0; v.err_cell = 0; v.L = 0; v.T0 = 0;
    i64 L = 0, T0 = 0;
    pilot_out_t o[V_PILOT_NQ];
    if (on) {
        v_SetItem(&v, closes[ci], curves[kk], cap + ((size_t)i * C + ci) * PILOT_NQ);
        L = v_PolInit(VB, nd, &v, V_PILOT_T);
        T0 = v.T0;
    }
    // the block's months: its common start (the close's m + 1) to its longest horizon
    i64 Lw = L;
    for (int o2 = 16; o2 > 0; o2 >>= 1) { i64 x = __shfl_down_sync(0xffffffffu, Lw, o2); Lw = x > Lw ? x : Lw; }
    if (lane == 0) shL[warp] = Lw;
    __syncthreads();
    i64 Lmax = 0;
    for (int w = 0; w < DV_WARPS; ++w) Lmax = shL[w] > Lmax ? shL[w] : Lmax;
    const i64 Tb = closes[ci] + 1;
    double* cfp = cfpart + ((size_t)ci * bpi + blockIdx.x % bpi) * V_PILOT_T;   // base items only
    if (kk == 0)
        for (int t = tid; t < V_PILOT_T; t += DV_BLOCK) cfp[t] = 0.0;
    __syncthreads();
    pilot_out_t pv = 0;
#ifndef PILOT_PTX_NO_MONTH            // (analysis only: the kernel without its month loop, for PTX counts)
    for (i64 t0 = Tb; t0 < Lmax + V_PILOT_DMAX; ++t0) {
        const bool live = on && t0 >= T0 && t0 < L + V_PILOT_DMAX;
        if (live) {
            v_Month(VB, nd, &v, t0, o);
            if (t0 == L - 1) pv = o[V_Q_PV_ACC];
        }
        if (kk == 0) {                                   // block-uniform branch: the base items' cash flows
            pilot_red_t x = (live && t0 < L) ? (pilot_red_t)o[V_Q_NET_CF] : (pilot_red_t)0;
            x = dv_warp_sum(x);
            if (lane == 0) sh[warp] = x;
            __syncthreads();
            if (tid == 0 && t0 < V_PILOT_T) {
                pilot_red_t acc = 0;
                for (int w = 0; w < DV_WARPS; ++w) acc += sh[w];
                cfp[t0] = (double)acc;                               // to binary64 once per block and month
            }
            __syncthreads();
        }
    }
#endif
#ifdef PILOT_PTX_NO_MONTH
    if (on) for (size_t k = 0; k < sizeof(v_State); ++k) ((char*)lppart)[((size_t)i * sizeof(v_State) + k) % 8] ^= ((const char*)&v)[k];
#endif
    const pilot_out_t lpv = -pv;
    if (on) lp[(size_t)i * C * K + item] = (double)lpv;
    pilot_red_t x = dv_warp_sum(on ? (pilot_red_t)lpv : (pilot_red_t)0);
    if (lane == 0) sh[warp] = x;
    __syncthreads();
    if (tid == 0) {
        pilot_red_t acc = 0;
        for (int w = 0; w < DV_WARPS; ++w) acc += sh[w];
        lppart[blockIdx.x] = (double)acc;
        atomicMax((unsigned long long*)maxL, (unsigned long long)Lmax);
    }
    if (on && v.err) dv_err(errinfo, n, v.err, v.err_cell, item);
}

// one thread per item (lptot) and per (close, month) (cftot); blocks of an item in block order
extern "C" __global__ void dv01_reduce(const double* __restrict__ lppart, const double* __restrict__ cfpart, int bpi,
                                       int C, int K, double* __restrict__ lptot, double* __restrict__ cftot)
{
    const int k = blockIdx.x * blockDim.x + threadIdx.x;
    const int nitems = C * K;
    if (k < nitems) {
        double acc = 0.0;
        for (int b = 0; b < bpi; ++b) acc += lppart[(size_t)k * bpi + b];
        lptot[k] += acc;
    } else if (k < nitems + C * V_PILOT_T) {
        const int ci = (k - nitems) / V_PILOT_T, t = (k - nitems) % V_PILOT_T;
        double acc = 0.0;                                  // the close's base item's blocks
        for (int b = 0; b < bpi; ++b) acc += cfpart[((size_t)ci * bpi + b) * V_PILOT_T + t];
        cftot[ci * V_PILOT_T + t] += acc;
    }
}
