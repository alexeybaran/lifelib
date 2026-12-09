# The liability toy as plain recursive functions memoised by the registry package Memoize.jl
# (a Dict per function, keyed by the arguments): the "no framework of our own" form.
# Usage: julia --project=ENV eco_memoize.jl
t0 = time(); using Memoize; t_load = time() - t0
include("common.jl")
const POL = Ref((av0=0.0, guar=0.0, sc0=0.0, qx=0.0, lapse0=0.0)); const RATE = Ref(Float64[]); const INFL = Ref(Float64[])
@memoize mort_rate(t::Int)::Float64 = t == 0 ? POL[].qx : mort_rate(t - 1) * 1.001
@memoize sc_months(t::Int)::Float64 = t == 0 ? POL[].sc0 : fmax(sc_months(t - 1) - 1.0, 0.0)
@memoize sc_rate(t::Int)::Float64 = 0.07 * sc_months(t) / 84.0
@memoize cred_rate(t::Int)::Float64 = fmax(POL[].guar, RATE[][t+1] - 0.015)
@memoize lapse_rate(t::Int)::Float64 = fmin(POL[].lapse0 * (1.0 + 20.0 * fmax(RATE[][t+1] - cred_rate(t) - sc_rate(t), 0.0)), 1.0) / 12.0
@memoize deaths(t::Int)::Float64 = pols_if(t - 1) * mort_rate(t)
@memoize lapses(t::Int)::Float64 = (pols_if(t - 1) - deaths(t)) * lapse_rate(t)
@memoize pols_if(t::Int)::Float64 = t == 0 ? 1.0 : pols_if(t - 1) - deaths(t) - lapses(t)
@memoize interest(t::Int)::Float64 = av_pp(t - 1) * cred_rate(t) / 12.0
@memoize av_pp(t::Int)::Float64 = t == 0 ? POL[].av0 : av_pp(t - 1) + interest(t)
@memoize death_benefit(t::Int)::Float64 = deaths(t) * av_pp(t)
@memoize surrender_benefit(t::Int)::Float64 = lapses(t) * av_pp(t) * (1.0 - sc_rate(t))
@memoize expense(t::Int)::Float64 = pols_if(t - 1) * 5.0 * INFL[][t+1]
@memoize net_cf(t::Int)::Float64 = death_benefit(t) + surrender_benefit(t) + expense(t)
const ALL = (mort_rate, sc_months, sc_rate, cred_rate, lapse_rate, deaths, lapses, pols_if, interest, av_pp, death_benefit, surrender_benefit, expense, net_cf)
function scenario(b, rate, T)
    RATE[] = rate; INFL[] = ones(T + 1)
    for t in 1:T
        INFL[][t+1] = INFL[][t] * 1.0016515813019202
    end
    cf = zeros(T + 1)
    for i in eachindex(b.av0)
        POL[] = (av0=b.av0[i], guar=b.guar[i], sc0=b.sc0[i], qx=b.qx[i], lapse0=b.lapse0[i])
        foreach(f -> empty!(memoize_cache(f)), ALL)             # explicit cache disposal per policy
        for t in 1:T
            cf[t+1] += net_cf(t)
            pols_if(t) * av_pp(t)
        end
    end
    disc = 1.0; pv = 0.0; pvs = zeros(T)
    for t in 1:T
        disc = disc / (1.0 + rate[t+1] / 12.0); pv = pv + cf[t+1] * disc; pvs[t] = pv
    end
    return cf[2:end], pvs
end
N, S, T = 1000, 4, 600
b = liab_inputs(N); rates = make_inputs(N, S, T).rates
t1 = @elapsed scenario(b, rates[1], 3)
t = @elapsed res = [scenario(b, r, T) for r in rates]
println("julia-liab-Memoize.jl N=$N S=$S T=$T threads=1 compute_s=$(round(t, digits=3)) ns_per_variable_value=$(round(t * 1e9 / (N * S * T * 19), digits=1)) ",
        "(x16 for S=64: $(round(16t, digits=1)) s) package_load_s=$(round(t_load, digits=2)) first_call_s=$(round(t1, digits=2))")
write_out(ARGS[1], (r[1] for r in res), (r[2] for r in res))
