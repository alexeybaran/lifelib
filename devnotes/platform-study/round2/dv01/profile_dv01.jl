# Round 2: where the Julia DV01 time goes (sampling profile, flat, by self time). Usage: julia profile_dv01.jl GENERATED.jl DUMP
using Profile
include(ARGS[1]); 
const MONTHS = (-1, 11, 23); const NKEY = pylen(D_shock_key_months)
function work(mk, a, v, n)
    acc = 0.0
    for rep in 1:n, i in 0:6
        reset!(a); a.idx = i; a.scen_id = 1
        for m in MONTHS, key in -1:NKEY-1
            reset!(v); v.valuation_month = m; v.idx = i; v.scen_id = 1; v.shock = key; v.act = a
            acc += C_liability_pv(v)
        end
    end
    acc
end
mk = MarketBook(); a = Actual(mk); v = Valuation(mk)
work(mk, a, v, 1)
# count cell values per item
function count_cells(v)
    n = 0
    for f in fieldnames(typeof(v)); s = String(f); startswith(s, "h_") || continue; h = getfield(v, f); n += h isa Bool ? Int(h) : count(h); end
    n
end
reset!(v); v.valuation_month = -1; v.idx = 0; v.shock = -1; C_liability_pv(v); println("cell values in one base Valuation item (policy 0, close -1): ", count_cells(v))
t = @elapsed work(mk, a, v, 20); println("20 x 7 policies x 39 items: $(round(t, digits=3)) s = $(round(t / (20*7*39) * 1e6, digits=1)) us per item")
Profile.init(n = 10^7, delay = 0.0005)
@profile work(mk, a, v, 30)
Profile.print(format = :flat, sortedby = :count, mincount = 60, noisefloor = 0)
