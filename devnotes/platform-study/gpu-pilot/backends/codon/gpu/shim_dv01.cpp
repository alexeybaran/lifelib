// Codon back end, CPU check of the DV01 GPU code (hand-written, model independent within BACKEND-SPEC section 10):
// the generated model.cuh (namespaces top and val) compiled as plain C++ (g++ -ffp-contract=off), driven as
// kernel_dv01.cuh drives it on the GPU: item-major blocks of 128 "threads" stepping through the months together,
// the same reductions (warp tree: lane l += lane l + o for o = 16 .. 1; then the warps in order; blocks in order).
// Entry points shim_<kernel>(args, grid, block) take the kernel's arguments as cuLaunchKernel's parameter array, so
// the Codon host (gpu_dv01.codon) drives the device or this library with the same code, and the mock libcuda.so.1
// dispatches launches here by name.
#include <cmath>
#include <cstring>
#include <cstdlib>
#include <vector>
#include <math.h>
using std::floor; using std::fmod; using std::fabs; using std::pow; using std::copysign; using std::fma;
#define __device__
#define __forceinline__ inline
#define __constant__
#define PILOT_DEV static inline
static inline double __longlong_as_double(long long x) { double d; std::memcpy(&d, &x, 8); return d; }
#include "py.cuh"
#include "codon_rt.cuh"
#include "model.cuh"
#define DV_BLOCK 128
#define DV_WARPS (DV_BLOCK / 32)
#define SHIM_EXPORT extern "C" __attribute__((visibility("default")))
template <class T> static T arg(void** a, int k) { return *(T*)a[k]; }

static void err_note(i64* errinfo, i64 n, int err, int cell) {
    errinfo[0] += 1; errinfo[1] |= err;
    if (n < errinfo[2]) { errinfo[2] = n; errinfo[3] = cell; }
}

static PILOT_OUT_T warp_sum(PILOT_OUT_T* v) {          // the shuffle-down tree's lane 0
    for (int o = 16; o > 0; o >>= 1)
        for (int l = 0; l < o; ++l) v[l] = v[l] + v[l + o];
    return v[0];
}

SHIM_EXPORT int shim_dv01_policy(void** a, unsigned gx, unsigned bx) {
    const top::Book* B = arg<const top::Book*>(a, 0);
    i64 n0 = arg<i64>(a, 1); int count = arg<int>(a, 2);
    PILOT_OUT_T* imps = arg<PILOT_OUT_T*>(a, 3); i64* errinfo = arg<i64*>(a, 4);
    const i64* perm = arg<const i64*>(a, 5); i64* lens = arg<i64*>(a, 6);
    (void)gx; (void)bx;
    top::State s;
    for (int i = 0; i < count; ++i) {
        i64 n = perm != 0 ? perm[n0 + i] : n0 + i;
        s.err = 0; s.err_cell = 0;
        i64 L = top::PolInit(B, n, &s);
        if (L > TOP_T) { s.err |= Py::ERR_HORIZON; L = TOP_T; }
        if (lens != 0) lens[n] = L;
        s.L = L;
        PILOT_OUT_T o[TOP_NQ];
        PILOT_OUT_T* im = imps + (size_t)i * VAL_NC * VAL_NIMP;
        for (int k = 0; k < VAL_NC * VAL_NIMP; ++k) im[k] = (PILOT_OUT_T)0;
        for (i64 t0 = s.T0; t0 < L + TOP_DMAX; ++t0) {
            top::Month(B, n, &s, t0, o, (i64*)0);
            for (int c = 0; c < VAL_NC; ++c)
                if (t0 == val::CLOSES[c] + 1 && t0 < L)
                    for (int j = 0; j < VAL_NIMP; ++j) im[c * VAL_NIMP + j] = o[val::IMP_FROM[j]];
        }
        if (s.err) err_note(errinfo, n, s.err, s.err_cell);
    }
    return 0;
}

SHIM_EXPORT int shim_dv01_items(void** a, unsigned gx, unsigned bx) {
    const val::Book* B = arg<const val::Book*>(a, 0);
    i64 n0 = arg<i64>(a, 1); int count = arg<int>(a, 2); int nblk = arg<int>(a, 3);
    const PILOT_OUT_T* imps = arg<const PILOT_OUT_T*>(a, 4);
    double* lp = arg<double*>(a, 5); double* lppart = arg<double*>(a, 6); double* cfpart = arg<double*>(a, 7);
    i64* errinfo = arg<i64*>(a, 8); i64* bpe = arg<i64*>(a, 9);
    const i64* perm = arg<const i64*>(a, 10);
    auto pol = [&](int i) -> i64 { return (perm != 0 && i < count) ? perm[n0 + i] : n0 + i; };
    (void)bx;
    std::vector<val::State> st(DV_BLOCK);
    std::vector<i64> L(DV_BLOCK);
    std::vector<PILOT_OUT_T> pv(DV_BLOCK), out((size_t)DV_BLOCK * VAL_NQ);
    PILOT_OUT_T v[32], sh[DV_WARPS];
    for (unsigned blk = 0; blk < gx; ++blk) {
        const int item = blk / nblk, b = blk % nblk, ci = item / VAL_NK, kk = item % VAL_NK;
        const bool base = kk == 0;
        i64 Lmax = 0, Smin = (i64)1 << 62;
        for (int tid = 0; tid < DV_BLOCK; ++tid) {
            int i = b * DV_BLOCK + tid;
            val::State& s = st[tid];
            s.err = 0; s.err_cell = 0; s.T0 = 0; L[tid] = 0; pv[tid] = (PILOT_OUT_T)0;
            if (i < count) {
                val::SetItem(&s, imps + ((size_t)i * VAL_NC + ci) * VAL_NIMP, val::ITEM_P0[item], val::ITEM_P1[item]);
                L[tid] = val::PolInit(B, pol(i), &s);
                if (L[tid] > VAL_T) { s.err |= Py::ERR_HORIZON; L[tid] = VAL_T; }
                if (s.T0 < Smin) Smin = s.T0;
            }
            s.L = L[tid];
            if (L[tid] > Lmax) Lmax = L[tid];
        }
        double* cfp = cfpart + ((size_t)ci * nblk + b) * VAL_T;
        if (base) for (int k = 0; k < VAL_T; ++k) cfp[k] = 0.0;
        for (i64 t0 = Smin; t0 < Lmax + VAL_DMAX; ++t0) {
            for (int tid = 0; tid < DV_BLOCK; ++tid) {
                int i = b * DV_BLOCK + tid;
                val::State& s = st[tid];
                bool live = i < count && t0 >= s.T0 && t0 < L[tid] + VAL_DMAX;
                if (live) {
                    val::Month(B, pol(i), &s, t0, &out[(size_t)tid * VAL_NQ], (i64*)0);
                    if (t0 == L[tid] - 1) pv[tid] = out[(size_t)tid * VAL_NQ + VAL_Q_PV];
                }
            }
            if (base) {
                for (int w = 0; w < DV_WARPS; ++w) {
                    for (int l = 0; l < 32; ++l) {
                        int tid = w * 32 + l, i = b * DV_BLOCK + tid;
                        bool live = i < count && t0 >= st[tid].T0 && t0 < L[tid] + VAL_DMAX;
                        v[l] = (live && t0 < L[tid]) ? out[(size_t)tid * VAL_NQ + VAL_Q_CF] : (PILOT_OUT_T)0;
                    }
                    sh[w] = warp_sum(v);
                }
                if (t0 >= 0 && t0 < VAL_T) {
                    PILOT_OUT_T acc = (PILOT_OUT_T)0;
                    for (int w = 0; w < DV_WARPS; ++w) acc += sh[w];
                    cfp[t0] = (double)acc;
                }
            }
        }
        for (int w = 0; w < DV_WARPS; ++w) {
            for (int l = 0; l < 32; ++l) {
                int tid = w * 32 + l, i = b * DV_BLOCK + tid;
                PILOT_OUT_T lpv = -((L[tid] - 1 >= st[tid].T0) ? pv[tid] : (PILOT_OUT_T)0);
                if (i < count) lp[(size_t)pol(i) * VAL_NITEMS + item] = (double)lpv;
                v[l] = i < count ? lpv : (PILOT_OUT_T)0;
            }
            sh[w] = warp_sum(v);
        }
        PILOT_OUT_T acc = (PILOT_OUT_T)0;
        for (int w = 0; w < DV_WARPS; ++w) acc += sh[w];
        lppart[(size_t)item * nblk + b] = (double)acc;
        for (int tid = 0; tid < DV_BLOCK; ++tid) {
            int i = b * DV_BLOCK + tid;
            if (i >= count) continue;
            if (item == VAL_NITEMS - 1 && L[tid] > *bpe) *bpe = L[tid];
            if (st[tid].err) err_note(errinfo, pol(i), st[tid].err, st[tid].err_cell);
        }
    }
    return 0;
}

SHIM_EXPORT int shim_dv01_reduce(void** a, unsigned gx, unsigned bx) {
    const double* lppart = arg<const double*>(a, 0); const double* cfpart = arg<const double*>(a, 1);
    int nblk = arg<int>(a, 2); double* lptot = arg<double*>(a, 3); double* cftot = arg<double*>(a, 4);
    for (int k = 0; k < (int)(gx * bx); ++k) {
        if (k < VAL_NITEMS) {
            double acc = 0.0;
            for (int b = 0; b < nblk; ++b) acc += lppart[(size_t)k * nblk + b];
            lptot[k] += acc;
        } else if (k < VAL_NITEMS + VAL_NC * VAL_T) {
            int q = k - VAL_NITEMS, ci = q / VAL_T, t = q % VAL_T;
            double acc = 0.0;
            for (int b = 0; b < nblk; ++b) acc += cfpart[((size_t)ci * nblk + b) * VAL_T + t];
            cftot[q] += acc;
        }
    }
    return 0;
}

SHIM_EXPORT int shim_dv01_price(void** a, unsigned gx, unsigned bx) {
    const val::Book* B = arg<const val::Book*>(a, 0); i64 bpe = *arg<const i64*>(a, 1); double* price = arg<double*>(a, 2);
    val::State s;
    for (int k = 0; k < (int)(gx * bx) && k < VAL_NC * VAL_NK * VAL_T; ++k) {   // every curve, base included
        int ci = k / (VAL_NK * VAL_T), kk = (k / VAL_T) % VAL_NK, j = k % VAL_T;
        i64 m = val::CLOSES[ci];
        double r = 0.0;
        if (j < bpe - m - 1) {
            s.row = 0; s.err = 0; s.err_cell = 0; s.T0 = 0; s.L = 0;
            r = val::ReportPrice(B, &s, m + 1, val::CURVES[kk], m + j + 2);
        }
        price[k] = r;
    }
    return 0;
}
