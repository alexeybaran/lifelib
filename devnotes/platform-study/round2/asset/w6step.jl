# Round 2: the Milestone II asset step (experiment W6: simple policy, contract (b)) as direct Julia code.
# A hand port, statement for statement, of the project's plain-Python reference devnotes/alm/m2/w6ref.py
# (run(refs, tb, b)): a book that grows (new issues bought at decisions are appended), cash by currency,
# collateral by netting set, FX, a fixed-proportion decision with its fixed-point iteration, pro-rata funding of
# shortfalls and the sweep, all inside the month loop. Indices stay 0-based as in the reference; `+ 1` at reads.
# Inputs: the neutral files written by dump_w6.py.

struct W6Inputs
    T::Int; C::Int; NS::Int; REP::Int; G::Int; nopen::Int
    fxc::Float64; DPM::Float64; tol::Float64; min_cash::Float64; opc::Float64; sweep_on::Bool
    ratio::Float64; liab0::Float64; cash0::Float64
    fxf::Vector{Float64}; acc::Vector{Float64}; pay::Vector{Float64}
    isdec::Vector{Int}; dec::Vector{Int}; date::Vector{Int}; csa_ccy::Vector{Int}; csa_rate::Vector{Int}
    gcls::Vector{Int}; ghs::Vector{Float64}; glp::Vector{Int}; gcash::Vector{Int}; gdc::Vector{Int}; gnet::Vector{Int}
    gpk_lo::Vector{Int}; ge_ratio::Vector{Float64}; ge_ccy::Vector{Int}; ge_der::Vector{Int}
    roff::Vector{Int}; cand::Vector{Int}; cand_lo::Vector{Int}; dmon::Vector{Int}; wopen::Vector{Float64}
    # per-unit tables, [row or leg entry + 1, t + 2] (t = -1..T-1): one month is one contiguous column
    pv::Matrix{Float64}; pvc::Matrix{Float64}; pvd::Matrix{Float64}; lv::Matrix{Float64}; R::Matrix{Float64}
end

function scalar(meta::String, name)
    m = match(Regex("\"$name\": ([-\\w.+]+)"), meta)
    m === nothing && error("scalar $name not in meta.json")
    s = m.captures[1]
    return s == "true" ? 1.0 : s == "false" ? 0.0 : parse(Float64, s)
end

function load_w6(dir::String)
    meta = read(joinpath(dir, "meta.json"), String)
    sc(n) = scalar(meta, n); T = Int(sc("T"))
    f(n) = collect(reinterpret(Float64, read(joinpath(dir, "refs", n * ".bin"))))
    i(n) = Int.(collect(reinterpret(Int64, read(joinpath(dir, "refs", n * ".bin")))))
    function tab(n)          # [row, month]; a compact pack (rowmap.bin / legmap.bin) is expanded, rows it does not hold are NaN
        a = permutedims(reshape(reinterpret(Float64, read(joinpath(dir, "tab_" * n * ".bin"))), T + 1, :))
        mapfile = joinpath(dir, n in ("lv", "R") ? "legmap.bin" : "rowmap.bin")
        isfile(mapfile) || return a
        m = reinterpret(Int64, read(mapfile)); full = fill(NaN, length(m), T + 1)
        for g in eachindex(m); m[g] >= 0 && (full[g, :] .= view(a, m[g] + 1, :)); end
        return full
    end
    return W6Inputs(T, Int(sc("C")), Int(sc("NS")), Int(sc("REP")), Int(sc("G")), Int(sc("nopen")),
                    sc("fx_cost"), sc("DPM"), sc("tol"), sc("min_cash"), sc("operating_cash"), sc("sweep_on") != 0,
                    sc("ratio"), sc("liab0"), sc("cash0"),
                    f("fxf"), f("acc"), f("pay"), i("isdec"), i("dec"), i("date"), i("csa_ccy"), i("csa_rate"),
                    i("gcls"), f("ghs"), i("glp"), i("gcash"), i("gdc"), i("gnet"), i("gpk_lo"), f("ge_ratio"), i("ge_ccy"), i("ge_der"),
                    i("roff"), i("cand"), i("cand_lo"), i("dmon"), f("wopen"), tab("pv"), tab("pvc"), tab("pvd"), tab("lv"), tab("R"))
end

@inline ab(x) = x >= 0.0 ? x : -x

"The quantities recorded per month, in the order of meta.json's `quantities` (12 scalars, 5 by currency, 4 by netting set)."
nq(L::W6Inputs) = 12 + 5 * L.C + 4 * L.NS

"""
    run_w6!(out, L, b) -> (units, ig)

One run of the asset step for the opening amount `b` (0: ratio x liabilities). `out[q, t+1]` receives the
month's quantities when `out` is not `nothing`. Returns the units of every instrument after the last month.
"""
function run_w6!(out::Union{Nothing,Matrix{Float64}}, L::W6Inputs, b::Float64)
    C, NS, REP, G, nopen, T = L.C, L.NS, L.REP, L.G, L.nopen, L.T
    fxf, acc, pay, gnet, gpk_lo, ghs, glp, gcls = L.fxf, L.acc, L.pay, L.gnet, L.gpk_lo, L.ghs, L.glp, L.gcls
    csa_ccy, csa_rate, fxc, roff, cand, cand_lo = L.csa_ccy, L.csa_rate, L.fxc, L.roff, L.cand, L.cand_lo
    pv, pvc, pvd, lvt, Rt = L.pv, L.pvc, L.pvd, L.lv, L.R
    fx(t, k) = @inbounds fxf[(t + 1) * C + k + 1]
    target = b > 0 ? b : L.ratio * L.liab0
    ig = collect(0:nopen-1)                 # global row of instrument i (its book and row follow from it)
    wpv = 0.0
    for i in 0:nopen-1; wpv += L.wopen[i+1] * pv[i+1, 1]; end
    scale = (target - L.cash0) / wpv
    u = [L.wopen[i+1] * scale for i in 0:nopen-1]
    mtm0 = zeros(NS)
    for i in 0:nopen-1
        n = gnet[i+1]
        if n >= 0; mtm0[n+1] += u[i+1] * pvd[i+1, 1]; end
    end
    coll = [mtm0[n+1] / fxf[csa_ccy[n+1]+1] for n in 0:NS-1]
    cash = zeros(C)
    for k in 0:C-1
        s = 0.0
        for n in 0:NS-1; if csa_ccy[n+1] == k; s = s + coll[n+1]; end; end
        cash[k+1] = (k == REP ? L.cash0 : 0.0) + s
    end
    havew = false; w = zeros(G); tau = zeros(G)
    rec = zeros(C); mtm = zeros(NS); cash_pre = zeros(C); coll_pre = zeros(NS); vm_pre = zeros(NS); cash_call = zeros(C)
    tc = zeros(C); mtm_post = zeros(NS); vm = zeros(NS); ps = zeros(C); sw = zeros(C); xg = zeros(G)
    H = zeros(G); hsv = zeros(G); at = fill(false, G); hsbar = zeros(G); newc = fill(-1, G); dmin = zeros(G); buy = fill(false, G); f = ones(G)
    H0 = zeros(G); L0 = zeros(G)
    held = Int[]; trd = Int[]; vv = Float64[]; E = Tuple{Int,Float64}[]
    dq = zeros(nopen); hasdq = fill(false, nopen)
    for t in 0:T-1
        tc1 = t + 2                                   # column of month t in the tables
        dt = L.date[t+2]
        empty!(held)
        for i in eachindex(u); if u[i] != 0.0; push!(held, i - 1); end; end
        fill!(rec, 0.0); fill!(mtm, 0.0); V = 0.0
        @inbounds for i in held
            x = u[i+1]; g = ig[i+1]
            V += x * pv[g+1, tc1]
            for e in gpk_lo[g+1]:gpk_lo[g+2]-1
                rec[L.ge_ccy[e+1]+1] += (L.ge_ratio[e+1] * x) * Rt[e+1, tc1]
            end
            if gnet[g+1] >= 0; mtm[gnet[g+1]+1] += x * pvd[g+1, tc1]; end
        end
        for k in 0:C-1; cash_pre[k+1] = cash[k+1] * acc[t*C+k+1] + rec[k+1] - pay[t*C+k+1]; end
        for n in 0:NS-1; coll_pre[n+1] = coll[n+1] * acc[t*C+csa_rate[n+1]+1]; end
        for n in 0:NS-1; vm_pre[n+1] = mtm[n+1] / fx(t, csa_ccy[n+1]) - coll_pre[n+1]; end
        for k in 0:C-1
            s = 0.0
            for n in 0:NS-1; if csa_ccy[n+1] == k; s = s + vm_pre[n+1]; end; end
            cash_call[k+1] = cash_pre[k+1] + s
        end
        liq = cash_call[REP+1]
        for k in 0:C-1
            if k != REP
                x = cash_call[k+1] * fx(t, k)
                liq += x > 0 ? x * (1.0 - fxc) : x * (1.0 + fxc)
            end
        end
        crp = 0.0
        for k in 0:C-1; crp += cash_pre[k+1] * fx(t, k); end
        cfp = 0.0
        for n in 0:NS-1; cfp += coll_pre[n+1] * fx(t, csa_ccy[n+1]); end
        value_pre = (crp - cfp) + V
        x = L.opc * value_pre
        floor_ = x > L.min_cash ? x : L.min_cash
        need = floor_ - liq
        # trades
        length(dq) < length(u) && (resize!(dq, length(u)); resize!(hasdq, length(u)))
        fill!(hasdq, false)
        cost = 0.0; kind = 0; fs = 0.0; fill!(xg, 0.0); nbought = 0
        if L.isdec[t+1] != 0
            kind = 1
            j = L.dec[t+1]
            empty!(trd); empty!(vv)
            for i in held
                if u[i+1] > 0 && L.gcash[ig[i+1]+1] != 0 && glp[ig[i+1]+1] > dt
                    push!(trd, i); push!(vv, u[i+1] * pvc[ig[i+1]+1, tc1])
                end
            end
            if !havew                               # the run's first decision: weights, tenors
                fill!(H0, 0.0); fill!(L0, 0.0)
                for (q, i) in enumerate(trd)
                    g = gcls[ig[i+1]+1]
                    H0[g+1] += vv[q]
                    L0[g+1] += vv[q] * ((glp[ig[i+1]+1] - dt) / L.DPM)
                end
                S0 = 0.0
                for g in 1:G; S0 += H0[g]; end
                for g in 1:G; w[g] = H0[g] / S0; tau[g] = H0[g] > 0 ? L0[g] / H0[g] : 0.0; end
                havew = true
            end
            fill!(H, 0.0); fill!(hsv, 0.0); fill!(at, false)
            for (q, i) in enumerate(trd)
                r = ig[i+1]; g = gcls[r+1]; v = vv[q]
                H[g+1] += v
                hsv[g+1] += v * ghs[r+1]
                if ab((glp[r+1] - dt) / L.DPM - tau[g+1]) <= L.tol && v > 0; at[g+1] = true; end
            end
            for g in 1:G; hsbar[g] = H[g] > 0 ? hsv[g] / H[g] : 0.0; end
            fill!(newc, -1); fill!(dmin, 0.0)
            for kk in 0:cand_lo[j+2]-cand_lo[j+1]-1
                r = roff[j+2] + cand[cand_lo[j+1]+kk+1]
                g = gcls[r+1]
                d = ab((glp[r+1] - dt) / L.DPM - tau[g+1])
                if newc[g+1] < 0 || d < dmin[g+1]; newc[g+1] = kk; dmin[g+1] = d; end
            end
            S = 0.0
            for g in 1:G; S += H[g]; end
            X = liq - floor_
            for it in 1:4
                y = 0.0
                for g in 1:G
                    xi = w[g] * (S + X) - H[g]
                    bi = xi > 0 && !at[g] && newc[g] >= 0
                    hk = bi ? ghs[roff[j+2]+cand[cand_lo[j+1]+newc[g]+1]+1] : hsbar[g]
                    y += hk * ab(xi)
                end
                X = liq - floor_ - y - fxc * ab(X)
            end
            for g in 1:G
                xi = w[g] * (S + X) - H[g]
                if xi < -H[g]; xi = -H[g]; end
                xg[g] = xi
                buy[g] = xi > 0 && !at[g] && newc[g] >= 0
                f[g] = (H[g] > 0 && !buy[g]) ? 1.0 + xi / H[g] : 1.0
            end
            for (q, i) in enumerate(trd)
                g = gcls[ig[i+1]+1]
                dq[i+1] = u[i+1] * (f[g+1] - 1.0); hasdq[i+1] = true
                cost += ab(vv[q] * (f[g+1] - 1.0)) * ghs[ig[i+1]+1]
            end
            for g in 1:G
                if buy[g]
                    row = cand[cand_lo[j+1]+newc[g]+1]; r = roff[j+2] + row
                    push!(ig, r); push!(u, 0.0); push!(dq, xg[g] / pvc[r+1, tc1]); push!(hasdq, true)     # the book grows
                    cost += ab(xg[g]) * ghs[r+1]
                    nbought += 1
                end
            end
        elseif need > 0
            kind = 3
            net = 0.0
            empty!(E)
            for i in held
                if u[i+1] > 0 && glp[ig[i+1]+1] > dt
                    pc = pvc[ig[i+1]+1, tc1]
                    if pc > 0
                        push!(E, (i, pc))
                        net += (u[i+1] * pc) * (1.0 - ghs[ig[i+1]+1])
                    end
                end
            end
            fs = net > 0 ? need * (1.0 + fxc) / net : 0.0
            if fs > 0
                kind = 2
                ks = fs <= 1.0 ? fs : 1.0
                for (i, pc) in E
                    dq[i+1] = -ks * u[i+1]; hasdq[i+1] = true
                    cost += (ks * (u[i+1] * pc)) * ghs[ig[i+1]+1]
                end
            end
        end
        fill!(tc, 0.0)
        if kind == 1 || kind == 2
            @inbounds for i in 0:length(u)-1
                hasdq[i+1] || continue
                x = dq[i+1]
                x == 0.0 && continue
                r = ig[i+1]
                for e in gpk_lo[r+1]:gpk_lo[r+2]-1
                    lv = lvt[e+1, tc1]
                    if L.ge_der[e+1] != 0
                        lc = L.ge_ccy[e+1]
                        d = L.gdc[r+1] >= 0 ? L.gdc[r+1] : lc
                        tc[d+1] -= x * L.ge_ratio[e+1] * lv * fx(t, lc) / fx(t, d)
                    else
                        tc[L.ge_ccy[e+1]+1] -= (L.ge_ratio[e+1] * x) * lv
                    end
                end
            end
            tc[REP+1] -= cost
        end
        # units after month t
        @inbounds for i in 0:length(u)-1
            p0 = u[i+1]
            if hasdq[i+1]
                x = dq[i+1]
                v = p0 + x
                if p0 != 0.0 && ((x < 0 && p0 > 0) || (x > 0 && p0 < 0)) && ab(v) <= 1e-9 * (ab(p0) > 1.0 ? ab(p0) : 1.0)
                    v = 0.0
                end
            else
                v = p0
            end
            if v != 0.0 && glp[ig[i+1]+1] <= dt; v = 0.0; end
            u[i+1] = v
        end
        fill!(mtm_post, 0.0); mv = 0.0; nheld = 0
        @inbounds for i in 0:length(u)-1
            if u[i+1] != 0.0
                nheld += 1
                mv += u[i+1] * pv[ig[i+1]+1, tc1]
                if gnet[ig[i+1]+1] >= 0; mtm_post[gnet[ig[i+1]+1]+1] += u[i+1] * pvd[ig[i+1]+1, tc1]; end
            end
        end
        for n in 0:NS-1; coll[n+1] = mtm_post[n+1] / fx(t, csa_ccy[n+1]); end
        for n in 0:NS-1; vm[n+1] = coll[n+1] - coll_pre[n+1]; end
        for k in 0:C-1
            s = 0.0
            for n in 0:NS-1; if csa_ccy[n+1] == k; s = s + vm[n+1]; end; end
            ps[k+1] = cash_pre[k+1] + tc[k+1] + s
        end
        fill!(sw, 0.0)
        if L.sweep_on
            for k in 0:C-1
                if k == REP
                    s = 0.0
                    for jj in 0:C-1
                        if jj != REP && ps[jj+1] != 0.0
                            usd = ps[jj+1] * fx(t, jj)
                            s = s + (usd - ab(usd) * fxc)
                        end
                    end
                    sw[k+1] = s
                elseif ps[k+1] != 0.0
                    sw[k+1] = -ps[k+1]
                end
            end
        end
        for k in 0:C-1; cash[k+1] = ps[k+1] + sw[k+1]; end
        cash_rep = 0.0
        for k in 0:C-1; cash_rep += cash[k+1] * fx(t, k); end
        collf = 0.0
        for n in 0:NS-1; collf += coll[n+1] * fx(t, csa_ccy[n+1]); end
        value = cash_rep + mv - collf
        if out !== nothing
            o = view(out, :, t + 1)
            o[1] = kind; o[2] = V; o[3] = liq; o[4] = value_pre; o[5] = floor_; o[6] = need; o[7] = fs; o[8] = cost; o[9] = mv
            o[10] = cash_rep; o[11] = value; o[12] = nheld
            q = 12
            for a in (rec, cash_pre, tc, cash, sw); for k in 1:C; o[q+k] = a[k]; end; q += C; end
            for a in (mtm, coll_pre, mtm_post, coll); for n in 1:NS; o[q+n] = a[n]; end; q += NS; end
        end
    end
    return u, ig
end

"The last month's value for the opening amount b: what a funding solve iterates on."
final_value(L::W6Inputs, b::Float64) = (o = zeros(nq(L), L.T); run_w6!(o, L, b); o[11, L.T])

"Bisection on the opening amount so that the last month's value is `goal` (stands for the best-estimate solve over funding trials)."
function solve_w6(L::W6Inputs, goal::Float64; lo = 0.5, hi = 1.5, trials = 12)
    b0 = L.ratio * L.liab0; a, c = lo * b0, hi * b0
    for _ in 1:trials
        m = 0.5 * (a + c)
        final_value(L, m) < goal ? (a = m) : (c = m)
    end
    return 0.5 * (a + c)
end
