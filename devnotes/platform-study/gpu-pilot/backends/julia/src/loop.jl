# CPU loop form driver (BACKEND-TASK section 2): per worker one state (thread-strided scratch with one column,
# allocated once and reused: no allocation inside the policy or month loop), per policy the constants once,
# then the month step; totals [T, Q] per worker in float64, in policy order within a task; workers are Julia
# threads taking tasks of consecutive policies from an atomic counter; worker totals added in worker order.
module Loop

using ..RT

mutable struct WorkerOut
    tot::Matrix{Float64}
    cnt::Int
    flags::Int
    firstp::Int
    cell::Int
end

"Policies lo..hi (0-based) on one worker; `pp`/`disc` non-empty only for the shipped book."
function policies!(M, ctx0, w::WorkerOut, lo, hi, pp, disc)
    tot = w.tot
    Q = M.Q; T = M.T; P = M.P; D = M.NDISC
    for n in lo:hi
        ctx = withtid(ctx0, 1, n % ctx0.nrows + 1)
        k, L = M.constants(ctx)
        for t0 in 0:L+M.DMAX-1
            qv, dv = M.month(ctx, k, t0, L)
            for q in 1:Q
                tq = t0 - M.QDELAY[q]
                if 0 <= tq < L
                    @inbounds tot[tq+1, q] += qv[q]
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
function run_book(M, df, dd, di, N, W; shipped = false)
    Q, T = M.Q, M.T
    pp = shipped ? zeros(Float64, N * Q * T) : Float64[]
    disc = shipped ? zeros(Int64, N * M.NDISC * T) : Int64[]
    nrows = M.P
    if W == 1
        w = WorkerOut(zeros(T, Q), 0, 0, -1, 0)
        policies!(M, newctx(M, df, dd, di, nrows), w, 0, N - 1, pp, disc)
        return w.tot, pp, disc, w
    end
    task = clamp(cld(N, 8 * W), 64, 4096)
    next = Threads.Atomic{Int}(0)
    outs = [WorkerOut(zeros(T, Q), 0, 0, -1, 0) for _ in 1:W]
    @sync for wi in 1:W
        Threads.@spawn begin
            # `local`: without it `w` would be the function's own `w` below, shared by every task
            local ctx = newctx(M, df, dd, di, nrows)
            local w = outs[wi]
            while true
                local lo = Threads.atomic_add!(next, task)
                lo >= N && break
                policies!(M, ctx, w, lo, min(lo + task, N) - 1, pp, disc)
            end
        end
    end
    tot = zeros(T, Q)
    w = WorkerOut(tot, 0, 0, -1, 0)
    for o in outs                                     # worker order
        tot .+= o.tot
        w.cnt += o.cnt; w.flags |= o.flags
        if o.firstp >= 0 && (w.firstp < 0 || o.firstp < w.firstp)
            w.firstp = o.firstp; w.cell = o.cell
        end
    end
    return tot, pp, disc, w
end

end
