// Codon back end, CPU check of the GPU code (hand-written, model independent): the generated model.cuh, py.cuh and
// codon_rt.cuh compiled as plain C++ (g++ -ffp-contract=off), driven as kernel.cuh drives them on the GPU: blocks of
// PILOT_BLOCK "threads" stepping through the months together, the same reduction order (a warp tree: lane l +=
// lane l + o for o = 16 .. 1, then the warps in order), one partial per block, quantity and month, and the reduce
// over blocks in block order. Adapted from the reference gpu/runtime/shim.cpp; same arguments as pilot_kernel and
// pilot_reduce, so the Codon host (gpu.codon) drives the device or this library with the same code.
#include <cmath>
#include <cstring>
#include <cstdlib>
#include <vector>
using std::floor; using std::fmod; using std::fabs; using std::pow; using std::copysign; using std::fma;
#include <math.h>
#define __device__
#define __forceinline__ inline
#define __constant__
#define PILOT_DEV static inline
static inline double __longlong_as_double(long long x) { double d; std::memcpy(&d, &x, 8); return d; }
#include "py.cuh"
#include "codon_rt.cuh"
#include "model.cuh"
#ifndef PILOT_BLOCK
#define PILOT_BLOCK 128
#endif
#define PILOT_WARPS (PILOT_BLOCK / 32)
#define SHIM_EXPORT extern "C" __attribute__((visibility("default")))

SHIM_EXPORT int shim_kernel(const Book* B, i64 n0, int count, int T, double* partials, double* perpol, i64* disc,
                            i64* errinfo, const i64* perm, i64* lens) {
    auto pol = [&](int i) -> i64 { return (perm != 0 && i < count) ? perm[n0 + i] : n0 + i; };
    int nblocks = (count + PILOT_BLOCK - 1) / PILOT_BLOCK;
    std::vector<State> st(PILOT_BLOCK);
    std::vector<i64> L(PILOT_BLOCK);
    std::vector<PILOT_OUT_T> out((size_t)PILOT_BLOCK * PILOT_NQ);
    PILOT_OUT_T v[32], sh[PILOT_NQ][PILOT_WARPS];
    for (int b = 0; b < nblocks; ++b) {
        i64 Lmax = 0;
        for (int tid = 0; tid < PILOT_BLOCK; ++tid) {
            int i = b * PILOT_BLOCK + tid;
            i64 n = pol(i);
            st[tid].err = 0; st[tid].err_cell = 0; L[tid] = 0;
            if (i < count) {
                L[tid] = PolInit(B, n, &st[tid]);
                if (L[tid] > T) { st[tid].err |= Py::ERR_HORIZON; L[tid] = T; }
                if (lens != 0) lens[n] = L[tid];
            }
            st[tid].L = L[tid];
            if (L[tid] > Lmax) Lmax = L[tid];
        }
        double* part = partials + (size_t)b * PILOT_NQ * T;
        for (int k = 0; k < PILOT_NQ * T; ++k) part[k] = 0.0;
        for (i64 t0 = 0; t0 < Lmax + PILOT_DMAX; ++t0) {
            for (int tid = 0; tid < PILOT_BLOCK; ++tid) {
                int i = b * PILOT_BLOCK + tid;
                i64 n = pol(i);
                i64* dsc = (disc != 0 && i < count) ? disc + (size_t)n * PILOT_NDISC * T : (i64*)0;
                if (i < count && t0 < L[tid] + PILOT_DMAX) Month(B, n, &st[tid], t0, &out[(size_t)tid * PILOT_NQ], dsc);
            }
            for (int q = 0; q < PILOT_NQ; ++q) {
                i64 tq = t0 - QDELAY[q];
                for (int w = 0; w < PILOT_WARPS; ++w) {
                    for (int l = 0; l < 32; ++l) {
                        int tid = w * 32 + l, i = b * PILOT_BLOCK + tid;
                        bool live = i < count && t0 < L[tid] + PILOT_DMAX;
                        v[l] = (live && tq >= 0 && tq < L[tid]) ? out[(size_t)tid * PILOT_NQ + q] : (PILOT_OUT_T)0;
                        if (perpol && i < count && tq >= 0 && tq < L[tid])
                            perpol[((size_t)pol(i) * PILOT_NQ + q) * T + tq] = v[l];
                    }
                    for (int o = 16; o > 0; o >>= 1)
                        for (int l = 0; l < o; ++l) v[l] = v[l] + v[l + o];
                    sh[q][w] = v[0];
                }
                if (tq >= 0 && tq < T) {
                    PILOT_OUT_T acc = (PILOT_OUT_T)0;
                    for (int w = 0; w < PILOT_WARPS; ++w) acc += sh[q][w];
                    part[(size_t)q * T + tq] = (double)acc;
                }
            }
        }
        for (int tid = 0; tid < PILOT_BLOCK; ++tid) {
            int i = b * PILOT_BLOCK + tid;
            if (i < count && st[tid].err) {
                errinfo[0] += 1; errinfo[1] |= st[tid].err;
                if (errinfo[2] < 0 || pol(i) < errinfo[2]) errinfo[2] = pol(i);
                if (st[tid].err_cell) errinfo[3] = st[tid].err_cell;
            }
        }
    }
    return 0;
}

SHIM_EXPORT int shim_reduce(const double* partials, int nblocks, int T, double* totals) {
    for (int k = 0; k < PILOT_NQ * T; ++k) {
        double acc = 0.0;
        for (int b = 0; b < nblocks; ++b) acc += partials[(size_t)b * PILOT_NQ * T + k];
        totals[k] += acc;
    }
    return 0;
}
SHIM_EXPORT int shim_nq() { return PILOT_NQ; }
