# GPU form, native route: CUDA.jl kernels in Julia (BACKEND-TASK section 3). One thread per policy with the
# whole month loop inside the kernel; blocks of 128 step through the months together; per month and quantity
# a float64 warp-shuffle tree (16, 8, 4, 2, 1), the 4 warp sums in warp order into partials[block][q][tq]; a
# second kernel adds a chunk's partials into the totals in block order. Book materialised on the device (one
# data row per policy). The per-thread code is the generated model's `constants` and `month`, the same
# functions as the CPU loop form. `emulate_book` runs that per-thread code on the CPU with the same blocks,
# lanes and addition order (the check without a GPU).
module GPU

using CUDA
using ..RT

# binary32 pow on the device: libdevice's __nv_powf (CUDA.jl's own method for Float32 ^ Float32), instead of
# the host's ccall to powf, which a kernel cannot make
const CC_ = isdefined(CUDA, :CUDACore) ? CUDA.CUDACore : CUDA
CC_.@device_override RT.powcore(x::Float32, y::Float32) = x^y
CC_.@device_override RT.powcore(x::Float64, y::Float64) = x^y           # libdevice __nv_pow (the CPU calls the C library)
CC_.@device_override RT.log1pcore(x::Float64) = log1p(x)                 # libdevice __nv_log1p
CC_.@device_override RT.log1pcore(x::Float32) = log1p(x)                 # libdevice __nv_log1pf

const BLOCK = 128
const WARPS = 4

# a Ctx holding CuArrays becomes a Ctx of CuDeviceArrays when passed to a kernel
const Adapt = Base.loaded_modules[Base.PkgId(Base.UUID("79e6a3ab-5dfb-504d-930d-738a2a938a0e"), "Adapt")]
Adapt.adapt_structure(to, c::Ctx) = Ctx(Adapt.adapt(to, c.df), Adapt.adapt(to, c.dd), Adapt.adapt(to, c.di),
                                        Adapt.adapt(to, c.rf), Adapt.adapt(to, c.rd), Adapt.adapt(to, c.ri),
                                        c.nrows, c.nthr, c.tid, c.row)

"The reduction's type: Float32 in the f32 build (PILOT_F32_REDUCE=1, the default), else Float64."
reduce_type(prec) = (prec == "f32" && get(ENV, "PILOT_F32_REDUCE", "1") == "1") ? Float32 : Float64
rtype(::Val{R}) where {R} = R

function policy_kernel(M, ctx0, n0::Int, count::Int, T::Int, partials, perpol, disc, errs,
                       ::Val{Q}, ::Val{SHIP}) where {Q,SHIP}
    RT = rtype(M.red)                                   # per-thread value, warp tree, warp adds; partials Float64
    sh = CuStaticSharedArray(RT, (Q, WARPS))
    shL = CuStaticSharedArray(Int64, WARPS)
    tid = threadIdx().x - 1
    lane = tid & 31; warp = tid >> 5
    i = (blockIdx().x - 1) * BLOCK + tid               # 0-based within the chunk
    n = n0 + i                                          # policy index = data row (materialised book)
    live0 = i < count
    ctx = withtid(ctx0, i + 1, live0 ? n + 1 : 1)
    k = M.k0()
    L = 0
    if live0
        k, L = M.constants(ctx)
    end
    Lw = L
    o = 16
    while o > 0
        x = shfl_down_sync(0xffffffff, Lw, o); Lw = x > Lw ? x : Lw; o >>= 1
    end
    lane == 0 && (@inbounds shL[warp+1] = Lw)
    base = (blockIdx().x - 1) * Q * T
    kk = tid
    while kk < Q * T
        @inbounds partials[base + kk + 1] = 0.0
        kk += BLOCK
    end
    sync_threads()
    Lmax = 0
    for w in 1:WARPS
        @inbounds Lmax = shL[w] > Lmax ? shL[w] : Lmax
    end
    for t0 in 0:Lmax+M.DMAX-1
        live = live0 && t0 < L + M.DMAX
        qv, dv = live ? M.month(ctx, k, t0, L) : (M.qzero, M.dzero)
        if SHIP && live
            for j in 1:M.NDISC
                tj = t0 - M.DDELAY[j]
                0 <= tj < L && (@inbounds disc[((n * M.NDISC + j - 1) * T) + tj + 1] = dv[j])
            end
        end
        for q in 1:Q
            tq = t0 - M.QDELAY[q]
            v = (live && 0 <= tq < L) ? RT(qv[q]) : zero(RT)
            SHIP && live0 && 0 <= tq < L && (@inbounds perpol[((n * Q + q - 1) * T) + tq + 1] = live ? Float64(qv[q]) : 0.0)
            v += shfl_down_sync(0xffffffff, v, 16)
            v += shfl_down_sync(0xffffffff, v, 8)
            v += shfl_down_sync(0xffffffff, v, 4)
            v += shfl_down_sync(0xffffffff, v, 2)
            v += shfl_down_sync(0xffffffff, v, 1)
            lane == 0 && (@inbounds sh[q, warp+1] = v)
        end
        sync_threads()
        if tid < Q
            tq = t0 - M.QDELAY[tid+1]
            if 0 <= tq < T
                acc = zero(RT)
                for w in 1:WARPS
                    @inbounds acc += sh[tid+1, w]
                end
                @inbounds partials[base + tid * T + tq + 1] = Float64(acc)   # once per block, quantity, month
            end
        end
        sync_threads()
    end
    if live0
        e = @inbounds ctx.ri[slot(ctx, 0)]
        if e != 0
            CUDA.atomic_add!(pointer(errs, 1), 1)
            CUDA.atomic_or!(pointer(errs, 2), e)
            CUDA.atomic_min!(pointer(errs, 3), n * 1024 + (@inbounds ctx.ri[slot(ctx, 1)]))
        end
    end
    return nothing
end

function reduce_kernel(partials, nblocks::Int, QT::Int, totals)
    kx = (blockIdx().x - 1) * blockDim().x + threadIdx().x
    kx > QT && return nothing
    acc = 0.0
    for b in 0:nblocks-1
        @inbounds acc += partials[b * QT + kx]
    end
    @inbounds totals[kx] += acc
    return nothing
end

"The model tuple with the zero values the kernel uses for idle threads."
gpu_model(M, GM) = merge(M, (k0 = GM.k0, qzero = ntuple(_ -> zero(GM.QT), GM.Q), dzero = ntuple(_ -> 0, GM.NDISC),
                              red = Val(reduce_type(GM.PREC))))

mutable struct DevBook
    ctx::Any
    N::Int
    C::Int
    partials::Any
    totals::Any
    perpol::Any
    disc::Any
    errs::Any
    bytes::Int
end

"Upload the materialised book (N data rows) and allocate the chunk's scratch and partials."
function upload(GM, df, dd, di, N, C; shipped = false)
    Q, T = GM.Q, GM.T
    bytes = 0
    dev(a) = (bytes += sizeof(a); CuArray(a))
    ddf = dev(isempty(df) ? zeros(Float32, 1) : df)
    ddd = dev(isempty(dd) ? zeros(Float64, 1) : dd)
    ddi = dev(isempty(di) ? zeros(Int64, 1) : di)
    rf = CUDA.zeros(Float32, max(GM.NSLOT_F, 1) * C); rd = CUDA.zeros(Float64, max(GM.NSLOT_D, 1) * C)
    ri = CUDA.zeros(Int64, GM.NSLOT_I * C)
    bytes += sizeof(rf) + sizeof(rd) + sizeof(ri)
    ctx = Ctx(ddf, ddd, ddi, rf, rd, ri, N, C, 1, 1)
    partials = CUDA.zeros(Float64, cld(C, BLOCK) * Q * T)
    totals = CUDA.zeros(Float64, Q * T)
    perpol = shipped ? CUDA.zeros(Float64, N * Q * T) : CUDA.zeros(Float64, 1)
    disc = shipped ? CUDA.zeros(Int64, max(N * GM.NDISC * T, 1)) : CUDA.zeros(Int64, 1)
    errs = CuArray(Int64[0, 0, typemax(Int64)])
    bytes += sizeof(partials) + sizeof(totals) + sizeof(perpol) + sizeof(disc) + sizeof(errs)
    return DevBook(ctx, N, C, partials, totals, perpol, disc, errs, bytes)
end

"Before a timed pass (not timed): zero the totals and the error counters."
function reset!(db::DevBook)
    fill!(db.totals, 0.0)
    copyto!(db.errs, Int64[0, 0, typemax(Int64)])
    CUDA.synchronize()
    return nothing
end

"""One pass over the book (R4's best_s): every chunk's main and reduce launches, synchronised at the end. No
allocation, transfer or compilation inside (the kernels are compiled by compile_kernels! first)."""
function launch_all!(M, db::DevBook, T; shipped = false, nmax = db.N)
    Q = M.Q
    launches = 0
    n0 = 0
    while n0 < nmax
        cnt = min(db.C, nmax - n0)
        nb = cld(cnt, BLOCK)
        @cuda threads = BLOCK blocks = nb policy_kernel(M, db.ctx, n0, cnt, T, db.partials, db.perpol, db.disc,
                                                         db.errs, Val(Q), Val(shipped))
        @cuda threads = 256 blocks = cld(Q * T, 256) reduce_kernel(db.partials, nb, Q * T, db.totals)
        launches += 2
        n0 += cnt
    end
    CUDA.synchronize()
    return launches
end

run_device!(M, db::DevBook, T; shipped = false, nmax = db.N) =
    (reset!(db); launch_all!(M, db, T; shipped = shipped, nmax = nmax))

"R4's compile_s: both kernels compiled from the generated code to a loaded module (@cuda launch=false), no launch."
function compile_kernels!(M, db::DevBook, T; shipped = false)
    @cuda launch = false policy_kernel(M, db.ctx, 0, 1, T, db.partials, db.perpol, db.disc, db.errs, Val(M.Q), Val(shipped))
    @cuda launch = false reduce_kernel(db.partials, 1, M.Q * T, db.totals)
    return nothing
end

"Free device memory now (driver), or -1 if this CUDA.jl version cannot tell."
free_mem() = try
    Int((isdefined(CUDA, :free_memory) ? CUDA.free_memory : CC_.free_memory)())
catch
    -1
end

"Chunk size: time a first chunk of 8192 and scale to about 0.25 s, clamped to [1024, 262144], a multiple of 128."
function calibrate(M, db::DevBook, T)
    n = min(8192, db.N)
    t = @elapsed run_device!(M, db, T; nmax = n)
    c = round(Int, n * 0.25 / max(t, 1e-6))
    return clamp(cld(c, BLOCK) * BLOCK, 1024, 262144)
end

# ------------------------------------------------------------------------- the kernel's CPU emulation
"""Run the kernel's per-thread code on the CPU: chunks, blocks of 128, lanes, the same warp-shuffle tree,
warps in order, blocks in order, all float64 as on the device. Data materialised as on the device."""
function emulate_book(M, GM, df, dd, di, N, C; shipped = false)
    Q, T, D = GM.Q, GM.T, GM.NDISC
    ctx0 = Ctx(df, dd, di, zeros(Float32, max(GM.NSLOT_F, 1) * C), zeros(Float64, max(GM.NSLOT_D, 1) * C),
               zeros(Int64, GM.NSLOT_I * C), N, C, 1, 1)
    totals = zeros(Float64, Q * T)
    perpol = shipped ? zeros(Float64, N * Q * T) : Float64[]
    disc = shipped ? zeros(Int64, N * D * T) : Int64[]
    errs = [0, 0, typemax(Int64)]
    ks = Vector{typeof(M.k0())}(undef, BLOCK); Ls = zeros(Int, BLOCK); ctxs = Vector{typeof(ctx0)}(undef, BLOCK)
    RT = rtype(M.red)
    old = zeros(RT, 32)
    vals = zeros(RT, 32)
    sh = zeros(RT, Q, WARPS)
    n0 = 0
    while n0 < N
        cnt = min(C, N - n0)
        nb = cld(cnt, BLOCK)
        partials = zeros(Float64, nb * Q * T)
        for b in 0:nb-1
            for tid in 0:BLOCK-1
                i = b * BLOCK + tid; n = n0 + i
                ctx = withtid(ctx0, i + 1, i < cnt ? n + 1 : 1)
                ctxs[tid+1] = ctx
                if i < cnt
                    ks[tid+1], Ls[tid+1] = M.constants(ctx)
                else
                    ks[tid+1] = M.k0(); Ls[tid+1] = 0
                end
            end
            Lmax = maximum(Ls)
            base = b * Q * T
            qvs = Vector{Tuple{Bool,typeof(M.qzero)}}(undef, BLOCK)
            for t0 in 0:Lmax+M.DMAX-1
                for tid in 0:BLOCK-1
                    i = b * BLOCK + tid; n = n0 + i; L = Ls[tid+1]
                    live = i < cnt && t0 < L + M.DMAX
                    qv, dv = live ? M.month(ctxs[tid+1], ks[tid+1], t0, L) : (M.qzero, M.dzero)
                    qvs[tid+1] = (live, qv)
                    if shipped && live
                        for j in 1:D
                            tj = t0 - M.DDELAY[j]
                            0 <= tj < L && (disc[((n * D + j - 1) * T) + tj + 1] = dv[j])
                        end
                    end
                end
                for q in 1:Q
                    tq = t0 - M.QDELAY[q]
                    for w in 0:WARPS-1
                        for l in 0:31
                            tid = w * 32 + l; i = b * BLOCK + tid; n = n0 + i; L = Ls[tid+1]
                            live, qv = qvs[tid+1]
                            v = (live && 0 <= tq < L) ? RT(qv[q]) : zero(RT)
                            shipped && i < cnt && 0 <= tq < L && (perpol[((n * Q + q - 1) * T) + tq + 1] = live ? Float64(qv[q]) : 0.0)
                            vals[l+1] = v
                        end
                        for o in (16, 8, 4, 2, 1)          # shfl_down: lane l gets lane l+o (own value past 31)
                            copyto!(old, vals)
                            for l in 0:31
                                vals[l+1] = old[l+1] + (l + o < 32 ? old[l+o+1] : old[l+1])
                            end
                        end
                        sh[q, w+1] = vals[1]
                    end
                end
                for q in 1:Q
                    tq = t0 - M.QDELAY[q]
                    if 0 <= tq < T
                        acc = zero(RT)
                        for w in 1:WARPS
                            acc += sh[q, w]
                        end
                        partials[base + (q - 1) * T + tq + 1] = Float64(acc)
                    end
                end
            end
            for tid in 0:BLOCK-1
                i = b * BLOCK + tid
                i < cnt || continue
                ctx = ctxs[tid+1]
                e = ctx.ri[slot(ctx, 0)]
                if e != 0
                    errs[1] += 1; errs[2] |= e; errs[3] = min(errs[3], (n0 + i) * 1024 + ctx.ri[slot(ctx, 1)])
                end
            end
        end
        for kx in 1:Q*T                                    # the reduce kernel: blocks in order
            acc = 0.0
            for b in 0:nb-1
                acc += partials[b * Q * T + kx]
            end
            totals[kx] += acc
        end
        n0 += cnt
    end
    return totals, perpol, disc, errs
end

end
