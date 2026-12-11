# GPU form of a nested model (BACKEND-SPEC section 10, DV01), the prescribed mapping:
#   1. policy kernel: one thread per policy runs the policy level and writes the imports of each close
#      (its quantities at month m + 1) to device memory;
#   2. item kernel: one thread per (valuation item, policy), item-major: thread g of a chunk of C policies runs
#      item g ÷ C for policy g mod C (C a multiple of 128, so a block holds one item). It writes the policy's
#      liability_pv, and reduces liability_pv over the block and, for the base items, net_cf per month: warp
#      tree, warps in order, float64 partials per block;
#   3. reduce kernels: per item and per (close, month), the blocks in order, into the book totals;
#   4. the report on the host (dv01, cs01 from the device totals; the host also sums the copied-back per-policy
#      liability_pv in index order for comparison).
# `emulate_nested` runs the same per-thread code on the CPU in the same order (the check without a GPU).
module GPUNested

using CUDA
using ..RT

const BLOCK = 128
const WARPS = 4

function pol_kernel(MT, ctx0, n0::Int, cnt::Int, imps, closes, impq, errs)
    i = (blockIdx().x - 1) * BLOCK + threadIdx().x - 1
    i < cnt || return nothing
    nc = length(closes); ni = length(impq)
    ctx = withtid(ctx0, i + 1, n0 + i + 1)
    k, L = MT.constants(ctx)
    for x in 1:nc*ni
        @inbounds imps[i * nc * ni + x] = 0.0
    end
    for t0 in 0:L+MT.DMAX-1
        qv, _ = MT.month(ctx, k, t0, L)
        for ci in 1:nc
            for j in 1:ni
                q = impq[j]
                tq = t0 - MT.QDELAY[q]
                (tq == closes[ci] + 1 && tq < L) && (@inbounds imps[(i * nc + ci - 1) * ni + j] = qv[q])
            end
        end
    end
    e = @inbounds ctx.ri[slot(ctx, 0)]
    if e != 0
        CUDA.atomic_add!(pointer(errs, 1), 1); CUDA.atomic_or!(pointer(errs, 2), e)
        CUDA.atomic_min!(pointer(errs, 3), (n0 + i) * 1024 + (@inbounds ctx.ri[slot(ctx, 1)]))
    end
    return nothing
end

"The reduction's type: Float32 in the f32 build (PILOT_F32_REDUCE=1, the default), else Float64."
reduce_type(prec) = (prec == "f32" && get(ENV, "PILOT_F32_REDUCE", "1") == "1") ? Float32 : Float64
rtype(::Val{R}) where {R} = R

@inline function warpsum(v::T) where {T}
    v += shfl_down_sync(0xffffffff, v, 16); v += shfl_down_sync(0xffffffff, v, 8)
    v += shfl_down_sync(0xffffffff, v, 4); v += shfl_down_sync(0xffffffff, v, 2)
    v += shfl_down_sync(0xffffffff, v, 1)
    return v
end

function item_kernel(MV, ctx0, n0::Int, cnt::Int, C::Int, imps, closes, curves, impj, pvm::Int, psh::Int, qcf::Int, qpv::Int,
                     lp, part_lp, part_cf, TV::Int, errs)
    RT = rtype(MV.red)                       # block sums of net_cf and liability_pv in RT; partials Float64
    sh = CuStaticSharedArray(RT, WARPS)
    shL = CuStaticSharedArray(Int64, (2, WARPS))
    tid = threadIdx().x - 1; lane = tid & 31; warp = tid >> 5
    b = blockIdx().x - 1
    g = b * BLOCK + tid
    nc = length(closes); nk = length(curves); ni = length(impj)
    item = g ÷ C; i = g % C
    ci = item ÷ nk + 1; kk = item % nk + 1
    n = n0 + i
    live0 = i < cnt
    ctx = withtid(ctx0, g + 1, live0 ? n + 1 : 1)
    for j in 1:ni
        MV.set_import_ix!(ctx, impj[j], live0 ? (@inbounds imps[(i * nc + ci - 1) * ni + j]) : 0.0)
    end
    MV.set_param_ix!(ctx, pvm, closes[ci])
    MV.set_param_ix!(ctx, psh, curves[kk])
    k = MV.k0(); L = 0; T0 = typemax(Int)
    if live0
        k, L = MV.constants(ctx); T0 = MV.start(k)
    end
    # the block's first month and last month (all its threads run one item)
    a1 = T0; a2 = L
    o = 16
    while o > 0
        x1 = shfl_down_sync(0xffffffff, a1, o); x2 = shfl_down_sync(0xffffffff, a2, o)
        a1 = x1 < a1 ? x1 : a1; a2 = x2 > a2 ? x2 : a2; o >>= 1
    end
    lane == 0 && (@inbounds shL[1, warp+1] = a1; @inbounds shL[2, warp+1] = a2)
    sync_threads()
    T0b = typemax(Int); Lb = 0
    for w in 1:WARPS
        @inbounds T0b = shL[1, w] < T0b ? shL[1, w] : T0b
        @inbounds Lb = shL[2, w] > Lb ? shL[2, w] : Lb
    end
    base = kk == 1
    pv = 0.0
    if T0b != typemax(Int)
        for t0 in T0b:Lb+MV.DMAX-1
            live = live0 && T0 <= t0 < L + MV.DMAX
            qv, _ = live ? MV.month(ctx, k, t0, L) : (MV.qzero, MV.dzero)
            (live && t0 - MV.QDELAY[qpv] == L - 1) && (pv = Float64(qv[qpv]))
            if base                                     # block-uniform
                tq = t0 - MV.QDELAY[qcf]
                v = (live && T0 <= tq < L) ? RT(qv[qcf]) : zero(RT)
                v = warpsum(v)
                lane == 0 && (@inbounds sh[warp+1] = v)
                sync_threads()
                if tid == 0 && 0 <= tq < TV
                    acc = zero(RT)
                    for w in 1:WARPS
                        @inbounds acc += sh[w]
                    end
                    @inbounds part_cf[b * TV + tq + 1] = Float64(acc)
                end
                sync_threads()
            end
        end
    end
    lpv = live0 ? (L - 1 >= T0 ? -pv : -0.0) : 0.0
    live0 && (@inbounds lp[((n * nc + ci - 1) * nk) + kk] = lpv)
    v = warpsum(RT(lpv))
    lane == 0 && (@inbounds sh[warp+1] = v)
    sync_threads()
    if tid == 0
        acc = zero(RT)
        for w in 1:WARPS
            @inbounds acc += sh[w]
        end
        @inbounds part_lp[b + 1] = Float64(acc)
    end
    if live0
        L > 0 && CUDA.atomic_max!(pointer(errs, 4), L)
        e = @inbounds ctx.ri[slot(ctx, 0)]
        if e != 0
            CUDA.atomic_add!(pointer(errs, 1), 1); CUDA.atomic_or!(pointer(errs, 2), e)
            CUDA.atomic_min!(pointer(errs, 3), n * 1024 + (@inbounds ctx.ri[slot(ctx, 1)]))
        end
    end
    return nothing
end

"Per item: lptot[item] += Σ over its blocks in order; per (close, month): cftot += Σ over the base item's blocks."
function reduce_kernel(part_lp, part_cf, nbpi::Int, nitems::Int, nk::Int, nc::Int, TV::Int, lptot, cftot)
    x = (blockIdx().x - 1) * blockDim().x + threadIdx().x
    if x <= nitems
        acc = 0.0
        for b in 0:nbpi-1
            @inbounds acc += part_lp[(x - 1) * nbpi + b + 1]
        end
        @inbounds lptot[x] += acc
    elseif x <= nitems + nc * TV
        y = x - nitems - 1; ci = y ÷ TV; t = y % TV
        item = ci * nk
        acc = 0.0
        for b in 0:nbpi-1
            @inbounds acc += part_cf[(item * nbpi + b) * TV + t + 1]
        end
        @inbounds cftot[ci * TV + t + 1] += acc
    end
    return nothing
end

gpu_models(MT, MV, GM, GV) = (merge(MT, (k0 = GM.k0,)),
                              merge(MV, (qzero = ntuple(_ -> zero(GV.QT), GV.Q), dzero = ntuple(_ -> 0, GV.NDISC),
                                         red = Val(reduce_type(GV.PREC)))))

# ------------------------------------------------------------------------------------------- host driver
mutable struct DevNested
    cT; cV; imps; lp; part_lp; part_cf; lptot; cftot; errs; C::Int; N::Int; bytes::Int
end

function upload(MT, MV, L0, dT, dV, N, C)
    nc, nk, ni = length(L0.closes), length(L0.curves), length(L0.impq)
    bytes = 0
    dev(a) = (bytes += sizeof(a); CuArray(isempty(a) ? zeros(eltype(a), 1) : a))
    tdf, tdd, tdi = dev.(dT); vdf, vdd, vdi = dev.(dV)
    z(T, n) = (bytes += sizeof(T) * n; CUDA.zeros(T, n))
    cT = Ctx(tdf, tdd, tdi, z(Float32, max(MT.NSLOT_F, 1) * C), z(Float64, max(MT.NSLOT_D, 1) * C),
             z(Int64, MT.NSLOT_I * C), N, C, 1, 1)
    CV = nc * nk * C
    cV = Ctx(vdf, vdd, vdi, z(Float32, max(MV.NSLOT_F, 1) * CV), z(Float64, max(MV.NSLOT_D, 1) * CV),
             z(Int64, MV.NSLOT_I * CV), N, CV, 1, 1)
    nb = cld(CV, BLOCK)
    d = DevNested(cT, cV, z(Float64, C * nc * ni), z(Float64, N * nc * nk), z(Float64, nb), z(Float64, nb * MV.T),
                  z(Float64, nc * nk), z(Float64, nc * MV.T), CuArray(Int64[0, 0, typemax(Int64), 0]), C, N, 0)
    d.bytes = bytes + 32
    return d
end

"Before a timed pass (not timed): zero the device totals and the error counters."
function reset!(d::DevNested)
    fill!(d.lptot, 0.0); fill!(d.cftot, 0.0); copyto!(d.errs, Int64[0, 0, typemax(Int64), 0])
    CUDA.synchronize()
    return nothing
end

"One pass over the book (R4's best_s): per chunk the policy, item and reduce launches; synchronised at the end."
function launch_all!(MT, MV, L0, d::DevNested; nmax = d.N)
    nc, nk = length(L0.closes), length(L0.curves)
    C = d.C; nbpi = C ÷ BLOCK; nitems = nc * nk
    launches = 0; n0 = 0
    while n0 < nmax
        cnt = min(C, nmax - n0)
        # laptop fix 3: the item kernel writes a block's net_cf partials only for the months of its own range (none
        # for a block with no live policy), and the reduce reads every month of every block, so the partials are
        # zeroed per chunk, as the CPU emulation does; before, a later chunk re-added the earlier chunk's partials
        fill!(d.part_cf, 0.0)
        @cuda threads = BLOCK blocks = cld(cnt, BLOCK) pol_kernel(MT, d.cT, n0, cnt, d.imps, L0.closes, L0.impq, d.errs)
        @cuda threads = BLOCK blocks = nitems * nbpi item_kernel(MV, d.cV, n0, cnt, C, d.imps, L0.closes, L0.curves,
                                                                  L0.impj, L0.pvm, L0.psh, L0.qcf, L0.qpv, d.lp, d.part_lp, d.part_cf, MV.T, d.errs)
        nr = nitems + nc * MV.T
        @cuda threads = 256 blocks = cld(nr, 256) reduce_kernel(d.part_lp, d.part_cf, nbpi, nitems, nk, nc, MV.T,
                                                                d.lptot, d.cftot)
        launches += 3; n0 += cnt
    end
    CUDA.synchronize()
    return launches
end

run_device!(MT, MV, L0, d::DevNested; nmax = d.N) = (reset!(d); launch_all!(MT, MV, L0, d; nmax = nmax))

"R4's compile_s: the three kernels compiled to a loaded module (@cuda launch=false), no launch."
function compile_kernels!(MT, MV, L0, d::DevNested)
    nc, nk = length(L0.closes), length(L0.curves)
    @cuda launch = false pol_kernel(MT, d.cT, 0, 1, d.imps, L0.closes, L0.impq, d.errs)
    @cuda launch = false item_kernel(MV, d.cV, 0, 1, d.C, d.imps, L0.closes, L0.curves, L0.impj, L0.pvm, L0.psh,
                                     L0.qcf, L0.qpv, d.lp, d.part_lp, d.part_cf, MV.T, d.errs)
    @cuda launch = false reduce_kernel(d.part_lp, d.part_cf, 1, nc * nk, nk, nc, MV.T, d.lptot, d.cftot)
    return nothing
end

"""R5 for DV01: time a first chunk of 1,024 policies and scale C so that one chunk takes about 0.25 s; a multiple
of 128 in [128, 65,536], at most the book rounded up to 128."""
function calibrate(MT, MV, L0, d::DevNested)
    n = min(1024, d.N)
    t = @elapsed run_device!(MT, MV, L0, d; nmax = n)
    c = round(Int, n * 0.25 / max(t, 1e-6))
    return min(clamp(cld(c, BLOCK) * BLOCK, 128, 65536), cld(d.N, BLOCK) * BLOCK)
end

# ------------------------------------------------------------------------------------------- CPU emulation
"""The two kernels' per-thread code on the CPU, in the kernels' order: chunks of C, item-major blocks of 128,
the warp tree (16, 8, 4, 2, 1), warps in order, blocks in order. Returns (lp, lptot, cftot [TV, nc], bpe, errs)."""
function emulate_nested(MT, MV, L0, dT, dV, N, C)
    nc, nk, ni = length(L0.closes), length(L0.curves), length(L0.impq)
    TV = MV.T; nitems = nc * nk; nbpi = C ÷ BLOCK
    cT = Ctx(dT..., zeros(Float32, max(MT.NSLOT_F, 1) * C), zeros(Float64, max(MT.NSLOT_D, 1) * C),
             zeros(Int64, MT.NSLOT_I * C), N, C, 1, 1)
    CV = nitems * C
    cV0 = Ctx(dV..., zeros(Float32, max(MV.NSLOT_F, 1) * CV), zeros(Float64, max(MV.NSLOT_D, 1) * CV),
              zeros(Int64, MV.NSLOT_I * CV), N, CV, 1, 1)
    imps = zeros(Float64, C * nc * ni)
    lp = zeros(Float64, N * nc * nk); lptot = zeros(nitems); cftot = zeros(nc * TV)
    errs = [0, 0, typemax(Int64), 0]
    tree(v) = (for o in (16, 8, 4, 2, 1); old = copy(v); for l in 0:31; v[l+1] = old[l+1] + (l + o < 32 ? old[l+o+1] : old[l+1]); end; end; v[1])
    note(ctx, n) = (e = ctx.ri[slot(ctx, 0)]; e != 0 && (errs[1] += 1; errs[2] |= e; errs[3] = min(errs[3], n * 1024 + ctx.ri[slot(ctx, 1)])))
    n0 = 0
    while n0 < N
        cnt = min(C, N - n0)
        for i in 0:cnt-1                                         # policy kernel
            ctx = withtid(cT, i + 1, n0 + i + 1)
            k, L = MT.constants(ctx)
            imps[i*nc*ni+1:(i+1)*nc*ni] .= 0.0
            for t0 in 0:L+MT.DMAX-1
                qv, _ = MT.month(ctx, k, t0, L)
                for ci in 1:nc, j in 1:ni
                    q = L0.impq[j]; tq = t0 - MT.QDELAY[q]
                    (tq == L0.closes[ci] + 1 && tq < L) && (imps[(i * nc + ci - 1) * ni + j] = qv[q])
                end
            end
            note(ctx, n0 + i)
        end
        part_lp = zeros(nitems * nbpi); part_cf = zeros(nitems * nbpi * TV)
        for b in 0:nitems*nbpi-1                                 # item kernel, block by block
            ctxs = Vector{typeof(cV0)}(undef, BLOCK); ks = Vector{typeof(MV.k0())}(undef, BLOCK)
            Ls = zeros(Int, BLOCK); T0s = fill(typemax(Int), BLOCK); pvs = zeros(BLOCK); lives = falses(BLOCK)
            item = (b * BLOCK) ÷ C; ci = item ÷ nk + 1; kk = item % nk + 1
            for tid in 0:BLOCK-1
                g = b * BLOCK + tid; i = g % C; n = n0 + i; live0 = i < cnt
                ctx = withtid(cV0, g + 1, live0 ? n + 1 : 1)
                for j in 1:ni
                    MV.set_import_ix!(ctx, L0.impj[j], live0 ? imps[(i * nc + ci - 1) * ni + j] : 0.0)
                end
                MV.set_param_ix!(ctx, L0.pvm, L0.closes[ci]); MV.set_param_ix!(ctx, L0.psh, L0.curves[kk])
                ctxs[tid+1] = ctx; lives[tid+1] = live0
                if live0
                    ks[tid+1], Ls[tid+1] = MV.constants(ctx); T0s[tid+1] = MV.start(ks[tid+1])
                else
                    ks[tid+1] = MV.k0()
                end
            end
            T0b = minimum(T0s); Lb = maximum(Ls)
            if T0b != typemax(Int)
                vals = zeros(rtype(MV.red), BLOCK)
                for t0 in T0b:Lb+MV.DMAX-1
                    tq = t0 - MV.QDELAY[L0.qcf]
                    for tid in 0:BLOCK-1
                        L = Ls[tid+1]; T0 = T0s[tid+1]
                        live = lives[tid+1] && T0 <= t0 < L + MV.DMAX
                        qv = live ? MV.month(ctxs[tid+1], ks[tid+1], t0, L)[1] : MV.qzero
                        (live && t0 - MV.QDELAY[L0.qpv] == L - 1) && (pvs[tid+1] = Float64(qv[L0.qpv]))
                        vals[tid+1] = (live && T0 <= tq < L) ? qv[L0.qcf] : 0.0   # converted to the reduction type
                    end
                    if kk == 1 && 0 <= tq < TV
                        acc = zero(rtype(MV.red))
                        for w in 0:WARPS-1
                            acc += tree(vals[w*32+1:w*32+32])
                        end
                        part_cf[b * TV + tq + 1] = Float64(acc)
                    end
                end
            end
            lpvs = zeros(BLOCK)
            for tid in 0:BLOCK-1
                g = b * BLOCK + tid; i = g % C; n = n0 + i
                lives[tid+1] || continue
                L = Ls[tid+1]; T0 = T0s[tid+1]
                lpvs[tid+1] = L - 1 >= T0 ? -pvs[tid+1] : -0.0
                lp[((n * nc + ci - 1) * nk) + kk] = lpvs[tid+1]
                errs[4] = max(errs[4], L)
                note(ctxs[tid+1], n)
            end
            acc = zero(rtype(MV.red))
            lpr = rtype(MV.red).(lpvs)
            for w in 0:WARPS-1
                acc += tree(lpr[w*32+1:w*32+32])
            end
            part_lp[b+1] = Float64(acc)
        end
        for x in 1:nitems                                        # reduce kernel
            acc = 0.0
            for b in 0:nbpi-1
                acc += part_lp[(x - 1) * nbpi + b + 1]
            end
            lptot[x] += acc
        end
        for ci in 0:nc-1, t in 0:TV-1
            acc = 0.0
            for b in 0:nbpi-1
                acc += part_cf[((ci * nk) * nbpi + b) * TV + t + 1]
            end
            cftot[ci * TV + t + 1] += acc
        end
        n0 += cnt
    end
    return lp, lptot, reshape(cftot, TV, nc), errs[4], errs
end

"The report from device totals: dv01 = base − total of each shocked curve; cs01 from the reduced cash flows."
function report_totals(MV, L0, lptot, cf, bpe, ctxV)
    closes, curves = L0.closes, L0.curves
    nc, nk = length(closes), length(curves)
    dv01 = zeros((nk - 1) * nc); cs01 = zeros((nk - 1) * nc); k0 = MV.k0()
    for ci in 1:nc
        m = closes[ci]; base = lptot[(ci - 1) * nk + 1]
        for kk in 2:nk
            dv01[(ci - 1) * (nk - 1) + kk - 1] = base - lptot[(ci - 1) * nk + kk]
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
