// The ILGPU kernels (hand-written, model independent): the design of gpu/runtime/kernel.cuh in C#.
// One thread per policy, the month loop inside; per month, a block sum per quantity (warp shuffles, then the warps
// in order) into one partial per block, quantity and month; ReduceKernel adds a chunk's partials over the blocks.
using ILGPU;
using ILGPU.Runtime;
using Pilot.Generated;

namespace Pilot.Gpu;

public static class Kernels
{
    public const int BLOCK = 128, WARPS = BLOCK / 32;

    public static void MainKernel(GenG.Book B, long n0, int count, int P, int T, ArrayView<double> partials,
                                  ArrayView<double> perpol, int perpolOn, ArrayView<long> errinfo)
    {
        int tid = Group.IdxX, lane = Warp.LaneIdx, warp = Warp.WarpIdx;
        int i = Grid.IdxX * BLOCK + tid;
        long n = n0 + i, nd = P > 0 ? n % P : n;
        var sh = SharedMemory.Allocate1D<real>(GenG.NQ * WARPS);       // warp sums in the build's precision
        var shL = SharedMemory.Allocate1D<long>(WARPS);
        var o = LocalMemory.Allocate1D<real>(GenG.NQ);
        GenG.State s = default;
        GenG.AllocRings(ref s);
        s.err = 0; s.err_cell = 0;
        long L = 0;
        if (i < count)
        {
            L = GenG.PolInit(B, nd, ref s);
            if (L > T) { s.err |= Py.ERR_HORIZON; L = T; }
        }
        s.L = L;
        long Lw = L;
        for (int d = 16; d > 0; d >>= 1) { long x = Warp.ShuffleDown(Lw, d); Lw = x > Lw ? x : Lw; }
        if (lane == 0) shL[warp] = Lw;
        long pbase = (long)Grid.IdxX * GenG.NQ * T;
        for (int k = tid; k < GenG.NQ * T; k += BLOCK) partials[pbase + k] = 0.0;
        Group.Barrier();
        long Lmax = 0;
        for (int w = 0; w < WARPS; ++w) Lmax = shL[w] > Lmax ? shL[w] : Lmax;
        for (long t0 = 0; t0 < Lmax + GenG.DMAX; ++t0)
        {
            bool live = i < count && t0 < L + GenG.DMAX;
            if (live) GenG.Month(B, nd, ref s, t0, o);
            for (int q = 0; q < GenG.NQ; ++q)
            {
                long tq = t0 - GenG.QDelay(q);
                real v = (live && tq >= 0 && tq < L) ? o[q] : (real)0;
                if (perpolOn != 0 && i < count && tq >= 0 && tq < L) perpol[((long)i * GenG.NQ + q) * T + tq] = (double)v;
                for (int d = 16; d > 0; d >>= 1) v += Warp.ShuffleDown(v, d);
                if (lane == 0) sh[q * WARPS + warp] = v;
            }
            Group.Barrier();
            if (tid < GenG.NQ)
            {
                long tq = t0 - GenG.QDelay(tid);
                if (tq >= 0 && tq < T)
                {
                    real acc = sh[tid * WARPS];
                    for (int w = 1; w < WARPS; ++w) acc += sh[tid * WARPS + w];      // warp order, build precision
                    partials[pbase + (long)tid * T + tq] = (double)acc;              // one conversion per block
                }
            }
            Group.Barrier();
        }
        if (i < count && s.err != 0)
        {
            Atomic.Add(ref errinfo[0], 1L);
            Atomic.Or(ref errinfo[1], (long)s.err);
            Atomic.Min(ref errinfo[2], n);
            if (s.err_cell != 0) errinfo[3] = s.err_cell;
        }
    }

    public static void ReduceKernel(Index1D k, ArrayView<double> partials, int nblocks, int T, ArrayView<double> totals)
    {
        if (k >= GenG.NQ * T) return;
        double acc = 0.0;
        for (int b = 0; b < nblocks; ++b) acc += partials[(long)b * GenG.NQ * T + k];
        totals[k] += acc;
    }
}
