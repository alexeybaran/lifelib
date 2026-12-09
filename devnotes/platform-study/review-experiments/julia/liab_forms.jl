# The study's 19-variable liability toy (experiments/relproj/liab_model.py) in Julia, four ways.
#   seq      one hand-written loop per policy (as liab_direct.rs `seq`)
#   blocked  hand-written, time outer, policies inner (as review-experiments/handwritten)
#   cells    relationship style, scalar per policy: every variable its own function of t,
#            memoised in a dense cache by a 12-line macro; order of calculation by demand
#   vcells   relationship style, vector per month: every variable its own function of t returning
#            a vector over policies (broadcasting), memoised; `window` frees months older than t-1
# The fifth form (relationships scheduled statically by a macro) is in relmodel.jl.

# ------------------------------------------------------------------ seq
function policy_seq!(cf, av, b::Book, i, rate, infl, T)
    @inbounds begin
        mort = b.qx[i]; scm = b.sc0[i]; pols = 1.0; avpp = b.av0[i]; guar = b.guar[i]; lapse0 = b.lapse0[i]
        for t in 1:T
            r = rate[t+1]
            mort *= 1.001
            scm = fmax(scm - 1.0, 0.0)
            sc_rate = 0.07 * scm / 84.0
            cred = fmax(guar, r - 0.015)
            shortfall = fmax(r - cred - sc_rate, 0.0)
            lapse_rate = fmin(lapse0 * (1.0 + 20.0 * shortfall), 1.0) / 12.0
            deaths = pols * mort
            lapses = (pols - deaths) * lapse_rate
            expense = pols * 5.0 * infl[t+1]
            pols = pols - deaths - lapses
            avpp = avpp + avpp * cred / 12.0
            cf[t+1] += deaths * avpp + lapses * avpp * (1.0 - sc_rate) + expense
            av[t+1] += pols * avpp
        end
    end
end
function inflation_series(T)
    infl = ones(T + 1)
    for t in 1:T
        infl[t+1] = infl[t] * 1.0016515813019202
    end
    return infl
end
function finish(cf, rate, T)
    disc = 1.0; pv = 0.0; pvs = zeros(T)
    for t in 1:T
        disc = disc / (1.0 + rate[t+1] / 12.0)
        pv = pv + cf[t+1] * disc
        pvs[t] = pv
    end
    return cf[2:end], pvs
end
function scenario_seq(b::Book, rate, T)
    infl = inflation_series(T); cf = zeros(T + 1); av = zeros(T + 1)
    for i in eachindex(b.av0)
        policy_seq!(cf, av, b, i, rate, infl, T)
    end
    return finish(cf, rate, T)
end

# ------------------------------------------------------------------ blocked
function scenario_blocked(b::Book, rate, T; block=256)
    N = length(b.av0)
    infl = inflation_series(T); cf = zeros(T + 1); av = zeros(T + 1)
    mort = zeros(block); scm = zeros(block); pols = zeros(block); avpp = zeros(block); ncf = zeros(block); avv = zeros(block)
    lo = 1
    @inbounds while lo <= N
        nb = min(block, N - lo + 1)
        for i in 1:nb
            mort[i] = b.qx[lo+i-1]; scm[i] = b.sc0[lo+i-1]; avpp[i] = b.av0[lo+i-1]; pols[i] = 1.0
        end
        for t in 1:T
            r = rate[t+1]; inf = infl[t+1]
            for i in 1:nb
                m = mort[i] * 1.001
                s = fmax(scm[i] - 1.0, 0.0)
                sc_rate = 0.07 * s / 84.0
                cred = fmax(b.guar[lo+i-1], r - 0.015)
                shortfall = fmax(r - cred - sc_rate, 0.0)
                lapse_rate = fmin(b.lapse0[lo+i-1] * (1.0 + 20.0 * shortfall), 1.0) / 12.0
                p0 = pols[i]
                deaths = p0 * m
                lapses = (p0 - deaths) * lapse_rate
                expense = p0 * 5.0 * inf
                p1 = p0 - deaths - lapses
                a1 = avpp[i] + avpp[i] * cred / 12.0
                ncf[i] = deaths * a1 + lapses * a1 * (1.0 - sc_rate) + expense
                avv[i] = p1 * a1
                mort[i] = m; scm[i] = s; pols[i] = p1; avpp[i] = a1
            end
            c = cf[t+1]; a = av[t+1]
            for i in 1:nb
                c += ncf[i]; a += avv[i]
            end
            cf[t+1] = c; av[t+1] = a
        end
        lo += nb
    end
    return finish(cf, rate, T)
end

# ------------------------------------------------------------------ cells: scalar per policy
# The whole "framework" of this form is the struct and the macro below.
mutable struct Cells
    av0::Float64; guar::Float64; sc0::Float64; qx::Float64; lapse0::Float64   # the policy
    const rate::Vector{Float64}
    const infl::Vector{Float64}
    const val::Matrix{Float64}      # (month, variable)
    const has::Matrix{Bool}
end
const CELL_IDS = Dict{Symbol,Int}()
"`@cell name(m, t) = body` defines a memoised variable. Its cache column is assigned here."
macro cell(def)
    sig, body = def.args
    name, m, t = sig.args
    id = get!(CELL_IDS, name, length(CELL_IDS) + 1)
    quote
        function $(esc(name))($(esc(m))::Cells, $(esc(t))::Int)
            @inbounds $(esc(m)).has[$(esc(t))+1, $id] && return @inbounds $(esc(m)).val[$(esc(t))+1, $id]
            v::Float64 = $(esc(body))
            @inbounds $(esc(m)).val[$(esc(t))+1, $id] = v
            @inbounds $(esc(m)).has[$(esc(t))+1, $id] = true
            return v
        end
    end
end

@cell mort_rate(m, t) = t == 0 ? m.qx : mort_rate(m, t - 1) * 1.001
@cell sc_months(m, t) = t == 0 ? m.sc0 : fmax(sc_months(m, t - 1) - 1.0, 0.0)
@cell sc_rate(m, t) = 0.07 * sc_months(m, t) / 84.0
@cell cred_rate(m, t) = fmax(m.guar, m.rate[t+1] - 0.015)
@cell function lapse_rate(m, t)
    shortfall = fmax(m.rate[t+1] - cred_rate(m, t) - sc_rate(m, t), 0.0)
    fmin(m.lapse0 * (1.0 + 20.0 * shortfall), 1.0) / 12.0
end
@cell deaths(m, t) = pols_if(m, t - 1) * mort_rate(m, t)
@cell lapses(m, t) = (pols_if(m, t - 1) - deaths(m, t)) * lapse_rate(m, t)
@cell pols_if(m, t) = t == 0 ? 1.0 : pols_if(m, t - 1) - deaths(m, t) - lapses(m, t)
@cell interest(m, t) = av_pp(m, t - 1) * cred_rate(m, t) / 12.0
@cell av_pp(m, t) = t == 0 ? m.av0 : av_pp(m, t - 1) + interest(m, t)
@cell death_benefit(m, t) = deaths(m, t) * av_pp(m, t)
@cell surrender_benefit(m, t) = lapses(m, t) * av_pp(m, t) * (1.0 - sc_rate(m, t))
@cell expense(m, t) = pols_if(m, t - 1) * 5.0 * m.infl[t+1]
@cell net_cf(m, t) = death_benefit(m, t) + surrender_benefit(m, t) + expense(m, t)

function scenario_cells(b::Book, rate, T)
    infl = inflation_series(T); cf = zeros(T + 1); av = zeros(T + 1)
    m = Cells(0.0, 0.0, 0.0, 0.0, 0.0, rate, infl, zeros(T + 1, length(CELL_IDS)), fill(false, T + 1, length(CELL_IDS)))
    for i in eachindex(b.av0)
        m.av0 = b.av0[i]; m.guar = b.guar[i]; m.sc0 = b.sc0[i]; m.qx = b.qx[i]; m.lapse0 = b.lapse0[i]
        fill!(m.has, false)                    # explicit cache disposal, once per policy
        for t in 1:T
            cf[t+1] += net_cf(m, t)
            av[t+1] += pols_if(m, t) * av_pp(m, t)
        end
    end
    return finish(cf, rate, T)
end

# ------------------------------------------------------------------ vcells: a vector per month
struct VModel
    b::Book
    rate::Vector{Float64}
    vec::Dict{Symbol,Vector{Vector{Float64}}}     # per-instrument variables: [month] -> vector
    vhas::Dict{Symbol,Vector{Bool}}
    sca::Dict{Symbol,Vector{Float64}}             # totals: [month] -> number
    shas::Dict{Symbol,Vector{Bool}}
    T::Int
end
const VNAMES = Symbol[]; const SNAMES = Symbol[]
VModel(b, rate, T) = VModel(b, rate,
    Dict(n => [Float64[] for _ in 0:T] for n in VNAMES), Dict(n => fill(false, T + 1) for n in VNAMES),
    Dict(n => zeros(T + 1) for n in SNAMES), Dict(n => fill(false, T + 1) for n in SNAMES), T)
macro vcell(def)       # a variable with one value per instrument
    sig, body = def.args; name, m, t = sig.args; q = QuoteNode(name)
    push!(VNAMES, name)
    quote
        function $(esc(name))($(esc(m))::VModel, $(esc(t))::Int)
            has = $(esc(m)).vhas[$q]; store = $(esc(m)).vec[$q]
            has[$(esc(t))+1] && return store[$(esc(t))+1]
            v::Vector{Float64} = $(esc(body))
            store[$(esc(t))+1] = v; has[$(esc(t))+1] = true
            return v
        end
    end
end
macro scell(def)       # a total: one number per month
    sig, body = def.args; name, m, t = sig.args; q = QuoteNode(name)
    push!(SNAMES, name)
    quote
        function $(esc(name))($(esc(m))::VModel, $(esc(t))::Int)
            has = $(esc(m)).shas[$q]; store = $(esc(m)).sca[$q]
            has[$(esc(t))+1] && return store[$(esc(t))+1]
            v::Float64 = $(esc(body))
            store[$(esc(t))+1] = v; has[$(esc(t))+1] = true
            return v
        end
    end
end
"Explicit disposal: drop the vectors of one month (the cache then holds a moving window)."
function release!(m::VModel, t)
    for s in values(m.vec)
        s[t+1] = Float64[]
    end
end

@vcell v_mort_rate(m, t) = t == 0 ? copy(m.b.qx) : v_mort_rate(m, t - 1) .* 1.001
@vcell v_sc_months(m, t) = t == 0 ? copy(m.b.sc0) : fmax.(v_sc_months(m, t - 1) .- 1.0, 0.0)
@vcell v_sc_rate(m, t) = 0.07 .* v_sc_months(m, t) ./ 84.0
@vcell v_cred_rate(m, t) = fmax.(m.b.guar, m.rate[t+1] - 0.015)
@vcell function v_lapse_rate(m, t)
    shortfall = fmax.(m.rate[t+1] .- v_cred_rate(m, t) .- v_sc_rate(m, t), 0.0)
    fmin.(m.b.lapse0 .* (1.0 .+ 20.0 .* shortfall), 1.0) ./ 12.0
end
@vcell v_deaths(m, t) = v_pols_if(m, t - 1) .* v_mort_rate(m, t)
@vcell v_lapses(m, t) = (v_pols_if(m, t - 1) .- v_deaths(m, t)) .* v_lapse_rate(m, t)
@vcell v_pols_if(m, t) = t == 0 ? ones(length(m.b.av0)) : v_pols_if(m, t - 1) .- v_deaths(m, t) .- v_lapses(m, t)
@vcell v_interest(m, t) = v_av_pp(m, t - 1) .* v_cred_rate(m, t) ./ 12.0
@vcell v_av_pp(m, t) = t == 0 ? copy(m.b.av0) : v_av_pp(m, t - 1) .+ v_interest(m, t)
@vcell v_death_benefit(m, t) = v_deaths(m, t) .* v_av_pp(m, t)
@vcell v_surrender_benefit(m, t) = v_lapses(m, t) .* v_av_pp(m, t) .* (1.0 .- v_sc_rate(m, t))
@scell v_inflation(m, t) = t == 0 ? 1.0 : v_inflation(m, t - 1) * 1.0016515813019202
@vcell v_expense(m, t) = v_pols_if(m, t - 1) .* 5.0 .* v_inflation(m, t)
@vcell v_net_cf(m, t) = v_death_benefit(m, t) .+ v_surrender_benefit(m, t) .+ v_expense(m, t)
@scell v_total_cf(m, t) = sum_over(v_net_cf(m, t))
@scell v_account_value(m, t) = sum_over(v_pols_if(m, t) .* v_av_pp(m, t))
@scell v_discount(m, t) = t == 0 ? 1.0 : v_discount(m, t - 1) / (1.0 + m.rate[t+1] / 12.0)
@scell v_pv_cf(m, t) = t == 0 ? 0.0 : v_pv_cf(m, t - 1) + v_total_cf(m, t) * v_discount(m, t)

function scenario_vcells(b::Book, rate, T; window=true)
    m = VModel(b, rate, T)
    cf = zeros(T); pv = zeros(T)
    for t in 1:T
        cf[t] = v_total_cf(m, t); pv[t] = v_pv_cf(m, t); v_account_value(m, t)
        window && t >= 2 && release!(m, t - 2)
    end
    return cf, pv
end
