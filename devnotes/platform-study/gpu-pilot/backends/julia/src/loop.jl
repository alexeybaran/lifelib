# CPU loop form driver (BACKEND-TASK section 2): per worker one state (thread-strided scratch with one column,
# allocated once and reused: no allocation inside the policy or month loop), per policy the constants once,
# then the month step; totals [T, Q] per worker in float64, in policy order within a task; workers are Julia
# threads taking tasks of consecutive policies from an atomic counter; worker totals added in worker order.
module Loop

using ..RT

const TUPLE_REDUCTION = get(ENV, "PILOT_LOOP_TUNED", "0") == "1"

mutable struct WorkerOut
    tot::Matrix{Float64}
    cnt::Int
    flags::Int
    firstp::Int
    cell::Int
end

"One month's results into the worker totals (and, for the shipped book, the per-policy outputs), range-checked."
@inline function store!(M, tot, pp, disc, n, t0, L, qv, dv)
    Q = M.Q; T = M.T; D = M.NDISC
    for q in 1:Q
        tq = t0 - M.QDELAY[q]
        if 0 <= tq < L
            @inbounds tot[q, tq+1] += qv[q]          # [Q, T] while running: one month's adds are adjacent
            isempty(pp) || (@inbounds pp[((n * Q + q - 1) * T) + tq + 1] = qv[q])
        end
    end
    if !isempty(disc)
        for j in 1:D
            tj = t0 - M.DDELAY[j]
            0 <= tj < L && (@inbounds disc[((n * D + j - 1) * T) + tj + 1] = dv[j])
        end
    end
end

"""Policies lo..hi (0-based) on one worker; `pp`/`disc` non-empty only for the shipped book. Months DMAX <= t0 < L
(every cell and quantity in range, as T0 = 0 here) use the guard-free `month_ng`; for the timing books (`tonly`) its
totals are added without the range test (tq = t0 - delay is in [0, L) there). Other months: `month`, checked."""
function policies!(M, ctx0, w::WorkerOut, lo, hi, pp, disc, ord = nothing)
    tot = w.tot
    DM = M.DMAX
    tonly = isempty(pp) && isempty(disc)
    for i in lo:hi
        n = ord === nothing ? i : @inbounds ord[i+1]
        ctx = withtid(ctx0, 1, n % ctx0.nrows + 1)
        k, L = M.constants(ctx)
        for t0 in 0:min(DM, L + DM) - 1
            qv, dv = M.month(ctx, k, t0, L)
            store!(M, tot, pp, disc, n, t0, L, qv, dv)
        end
        if tonly
            for t0 in DM:L-1
                qv, _ = M.month_ng(ctx, k, t0, L)
                for q in (TUPLE_REDUCTION ? eachindex(qv) : 1:M.Q)
                    @inbounds tot[q, t0 - M.QDELAY[q] + 1] += qv[q]
                end
            end
        else
            for t0 in DM:L-1
                qv, dv = M.month_ng(ctx, k, t0, L)
                store!(M, tot, pp, disc, n, t0, L, qv, dv)
            end
        end
        for t0 in max(DM, L):L+DM-1
            qv, dv = M.month(ctx, k, t0, L)
            store!(M, tot, pp, disc, n, t0, L, qv, dv)
        end
        e = @inbounds ctx.ri[slot(ctx, 0)]
        if e != 0
            w.cnt += 1; w.flags |= e
            if w.firstp < 0 || n < w.firstp
                w.firstp = n; w.cell = @inbounds ctx.ri[slot(ctx, 1)]
            end
        end
    end
end

function newctx(M, df, dd, di, nrows)
    Ctx(df, dd, di, zeros(Float32, max(M.NSLOT_F, 1)), zeros(Float64, max(M.NSLOT_D, 1)),
        zeros(Int64, M.NSLOT_I), nrows, 1, 1, 1)
end

"""Run a book of N policies on W workers. Returns (totals [T, Q], per-policy results, discrete, errors).
Data rows: shipped row n mod P (the CPU form indexes the shipped rows, spec section 1)."""
function run_book(M, df, dd, di, N, W; shipped = false, ord = nothing)
    Q, T = M.Q, M.T
    pp = shipped ? zeros(Float64, N * Q * T) : Float64[]
    disc = shipped ? zeros(Int64, N * M.NDISC * T) : Int64[]
    nrows = M.P
    if W == 1
        w = WorkerOut(zeros(Q, T), 0, 0, -1, 0)
        policies!(M, newctx(M, df, dd, di, nrows), w, 0, N - 1, pp, disc, ord)
        w.tot = permutedims(w.tot)
        return w.tot, pp, disc, w
    end
    task = clamp(cld(N, 8 * W), 64, 4096)
    next = Threads.Atomic{Int}(0)
    outs = [WorkerOut(zeros(Q, T), 0, 0, -1, 0) for _ in 1:W]
    @sync for wi in 1:W
        Threads.@spawn begin
            # `local`: without it `w` would be the function's own `w` below, shared by every task
            local ctx = newctx(M, df, dd, di, nrows)
            local w = outs[wi]
            while true
                local lo = Threads.atomic_add!(next, task)
                lo >= N && break
                policies!(M, ctx, w, lo, min(lo + task, N) - 1, pp, disc, ord)
            end
        end
    end
    tot = zeros(T, Q)
    w = WorkerOut(tot, 0, 0, -1, 0)
    for o in outs                                     # worker order
        tot .+= permutedims(o.tot)
        w.cnt += o.cnt; w.flags |= o.flags
        if o.firstp >= 0 && (w.firstp < 0 || o.firstp < w.firstp)
            w.firstp = o.firstp; w.cell = o.cell
        end
    end
    return tot, pp, disc, w
end

end
