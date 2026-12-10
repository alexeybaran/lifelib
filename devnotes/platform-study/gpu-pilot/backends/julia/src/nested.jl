# CPU loop form of a nested model (BACKEND-SPEC section 10; DV01): per policy, the policy level's months, the
# imports captured at month m + 1 of each close m, then the policy's valuation items in order (close by close,
# base curve first), each with its own constants and month loop from its start month. Per worker: each policy's
# liability_pv per (close, curve), the base items' net_cf sums per (close, month), the largest horizon. The
# report (dv01, cs01) is computed on the host from the per-policy liability_pv in policy index order.
module Nested

using ..RT

mutable struct WOut
    cf::Matrix{Float64}          # [month, close]: base items' net_cf summed over the worker's policies
    bpe::Int
    cnt::Int
    flags::Int
    firstp::Int
    cell::Int
end
WOut(TV, nc) = WOut(zeros(TV, nc), 0, 0, 0, -1, 0)

function note_err!(w::WOut, ctx, n)
    e = @inbounds ctx.ri[slot(ctx, 0)]
    e == 0 && return
    w.cnt += 1; w.flags |= e
    if w.firstp < 0 || n < w.firstp
        w.firstp = n; w.cell = @inbounds ctx.ri[slot(ctx, 1)]
    end
end

"Policies lo..hi (0-based); `rowof(n)` = data row (0-based); `lp` [N][closes][curves] row-major."
function policies!(MT, MV, L0, ctxT0, ctxV0, w::WOut, lo, hi, rowof::F, lp, qbuf) where {F}
    closes, curves, impq, ipcf, ippv = L0.closes, L0.curves, L0.impq, L0.qcf, L0.qpv
    nc, nk = length(closes), length(curves)
    for n in lo:hi
        r = rowof(n)
        ctx = withtid(ctxT0, 1, r + 1)
        k, L = MT.constants(ctx)
        fill!(qbuf, 0.0)
        DM = MT.DMAX
        for t0 in 0:L+DM-1                        # guard-free month_ng where DMAX <= t0 < L (see Loop)
            qv, _ = DM <= t0 < L ? MT.month_ng(ctx, k, t0, L) : MT.month(ctx, k, t0, L)
            for q in 1:MT.Q
                tq = t0 - MT.QDELAY[q]
                0 <= tq < L && (@inbounds qbuf[tq+1, q] = qv[q])
            end
        end
        note_err!(w, ctx, n)
        cv = withtid(ctxV0, 1, r + 1)
        for ci in 1:nc
            m = closes[ci]
            for j in eachindex(impq)                       # imports: the policy's quantities at month m + 1
                MV.set_import_ix!(cv, L0.impj[j], @inbounds qbuf[m+2, impq[j]])
            end
            MV.set_param_ix!(cv, L0.pvm, m)
            for kk in 1:nk
                MV.set_param_ix!(cv, L0.psh, curves[kk])
                kv, LV = MV.constants(cv)
                T0 = MV.start(kv)
                pv = 0.0
                for t0 in T0:LV+MV.DMAX-1               # guard-free where T0 + DMAX <= t0 < LV
                    qv, _ = T0 + MV.DMAX <= t0 < LV ? MV.month_ng(cv, kv, t0, LV) : MV.month(cv, kv, t0, LV)
                    tq = t0 - MV.QDELAY[ipcf]
                    kk == 1 && T0 <= tq < LV && (@inbounds w.cf[tq+1, ci] += Float64(qv[ipcf]))
                    t0 - MV.QDELAY[ippv] == LV - 1 && (pv = Float64(qv[ippv]))
                end
                @inbounds lp[((n * nc + ci - 1) * nk) + kk] = LV - 1 >= T0 ? -pv : -0.0
                LV > w.bpe && (w.bpe = LV)
                note_err!(w, cv, n)
            end
        end
    end
end

newctx(M, df, dd, di, nrows) = Ctx(df, dd, di, zeros(Float32, max(M.NSLOT_F, 1)), zeros(Float64, max(M.NSLOT_D, 1)),
                                   zeros(Int64, M.NSLOT_I), nrows, 1, 1, 1)

"Run a book of N policies on W workers: (lp, cf [TV, closes], bpe, errors)."
function run_book(MT, MV, L0, dT, dV, N, W, rowof)
    nc, nk = length(L0.closes), length(L0.curves)
    lp = zeros(Float64, N * nc * nk)
    mk(w) = (newctx(MT, dT..., MT.P), newctx(MV, dV..., MV.P), zeros(MT.T, MT.Q))
    if W == 1
        w = WOut(MV.T, nc)
        cT, cV, qb = mk(1)
        policies!(MT, MV, L0, cT, cV, w, 0, N - 1, rowof, lp, qb)
        return lp, w.cf, w.bpe, w
    end
    task = clamp(cld(N, 64 * W), 1, 4096)          # finer tasks (bulletin 3 item 3)
    next = Threads.Atomic{Int}(0)
    outs = [WOut(MV.T, nc) for _ in 1:W]
    @sync for wi in 1:W
        Threads.@spawn begin
            local cT, cV, qb = mk(wi)
            local wo = outs[wi]
            while true
                local lo = Threads.atomic_add!(next, task)
                lo >= N && break
                policies!(MT, MV, L0, cT, cV, wo, lo, min(lo + task, N) - 1, rowof, lp, qb)
            end
        end
    end
    tot = WOut(MV.T, nc)
    for o in outs                                       # worker order
        tot.cf .+= o.cf; tot.bpe = max(tot.bpe, o.bpe)
        tot.cnt += o.cnt; tot.flags |= o.flags
        if o.firstp >= 0 && (tot.firstp < 0 || o.firstp < tot.firstp)
            tot.firstp = o.firstp; tot.cell = o.cell
        end
    end
    return lp, tot.cf, tot.bpe, tot
end

"""The report (spec section 10): base, dv01 from the per-policy liability_pv in index order; cs01 from the cash
flows and the valuation level's mkt_price (in the build's precision, widened to float64). Row-major outputs."""
function report(MV, L0, lp, cf, bpe, N, ctxV)
    closes, curves = L0.closes, L0.curves
    nc, nk = length(closes), length(curves)
    dv01 = zeros(Float64, (nk - 1) * nc); cs01 = zeros(Float64, (nk - 1) * nc)
    k0 = MV.k0()
    for ci in 1:nc
        m = closes[ci]
        base = 0.0
        for n in 0:N-1
            base += lp[((n * nc + ci - 1) * nk) + 1]
        end
        for kk in 2:nk
            s = 0.0
            for n in 0:N-1
                s += lp[((n * nc + ci - 1) * nk) + kk]
            end
            dv01[(ci - 1) * (nk - 1) + kk - 1] = base - s
            c = 0.0
            for j in 0:max(0, bpe - m - 1)-1
                # one route (spec section 10): cf · (P_k − P_base), prices in the build's precision, the
                # difference and the sum in binary64
                c += cf[m+1+j+1, ci] * (Float64(MV.price(ctxV, k0, 0, m + 1, curves[kk], m + j + 2)) -
                                         Float64(MV.price(ctxV, k0, 0, m + 1, curves[1], m + j + 2)))
            end
            cs01[(ci - 1) * (nk - 1) + kk - 1] = c
        end
    end
    return dv01, cs01
end

end
