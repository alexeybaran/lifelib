# Review experiment: run the Julia translation of VA_US_SEC (py2jl.py) and check it against the
# live modelx model: every scalar value the live model cached, for every cell, every argument
# and every model point (dump_va.py), is recomputed here and compared.
# Usage: julia -t THREADS run_va.jl GENERATED.jl DUMP_DIR [COPIES]
t0 = time()
include(ARGS[1])
t_include = time() - t0
dump = ARGS[2]; copies = length(ARGS) > 2 ? parse(Int, ARGS[3]) : 1

# the reference values: per cell, rows of [point, a1, a2, a3, value]
function parse_ref(path)          # a tiny reader for the flat ref.json written by dump_va.py
    txt = read(path, String); out = Dict{String,Int}()
    for m in eachmatch(r"\"(\w+)\": \{\s*\"rows\": (\d+),\s*\"nargs\": (\d+)", txt)
        out[m.captures[1]] = parse(Int, m.captures[3])
    end
    return out
end
nargs = parse_ref(joinpath(dump, "ref.json"))
refs = Dict(c => permutedims(reshape(reinterpret(Float64, read(joinpath(dump, "ref", c * ".bin"))), 5, :)) for c in keys(nargs) if haskey(CELLS, c))

call(f, p, r, n) = n == 0 ? f(p) : n == 1 ? f(p, Int(r[2])) : n == 2 ? f(p, Int(r[2]), Int(r[3])) : f(p, Int(r[2]), Int(r[3]), Int(r[4]))

"Recompute every reference value of one point; returns (values compared, bit-equal, max relative difference)."
function replay!(p::Proj, point::Int, refs, nargs, stats)
    reset!(p, point)
    for (c, rows) in refs
        f = CELLS[c]; n = nargs[c]
        for k in axes(rows, 1)
            rows[k, 1] == point || continue
            v = Float64(call(f, p, view(rows, k, :), n)); w = rows[k, 5]
            stats[1] += 1
            if v === w || v == w
                stats[2] += 1
            else
                stats[3] = max(stats[3], abs(v - w) / max(abs(w), 1e-300))
                stats[4] += 1
            end
        end
    end
end

# typed driver for timing: evaluate, in order of t, every cell the model's four result tables list.
# The calls are written out so that each is a direct, typed call (a loop over a tuple of functions is dispatched at run time).
@inline outputs(p::Proj, t::Int) = C_pols_if(p, t) + C_premiums(p, t) + C_asset_charges(p, t) + C_fees_glwb(p, t) + C_fees_gmdb(p, t) + C_maint_fees(p, t) + C_withdrawals(p, t) + C_glwb_payments(p, t) + C_expenses(p, t) + C_commissions(p, t) + C_premium_taxes(p, t) + C_net_cf(p, t) + C_pols_death(p, t) + C_pols_lapse(p, t) + C_pols_maturity(p, t) + C_pols_new_biz(p, t) + C_asset_charge_pp(p, t) + C_av_pp(p, t) + C_fee_glwb_pp(p, t) + C_fee_gmdb_pp(p, t) + C_fund_expense_pp(p, t) + C_maint_fee_pp(p, t) + C_surr_benefit_pp(p, t) + C_adj_pp(p, t) + C_bb_pp(p, t) + C_db_pp(p, t) + C_gawa_pp(p, t) + C_gmdb_claim_pp(p, t) + C_gwb_pp(p, t) + C_moneyness_glwb(p, t) + C_moneyness_gmdb(p, t) + C_np_pp(p, t) + C_rb_pp(p, t) + C_rp_pp(p, t) + C_wd_pp(p, t)
function project!(p::Proj, point::Int)
    reset!(p, point)
    n = C_proj_len(p); acc = 0.0
    for t in 0:n-1
        acc += outputs(p, t)
        for kind in (R_DEATH, R_LAPSE, R_MATURITY)
            acc += C_claims(p, t, kind)
        end
        acc += C_av_pp_at(p, t, R_BEF_FEE) + C_pols_if_at(p, t, R_AFT_DECR)
        for j in 0:C_subaccount_count(p)-1
            acc += C_sa_pp(p, t, C_subaccount_id(p, j))
        end
    end
    return n, acc
end

npoints = length(D_point_id.a)
p = Proj()
t_first = @elapsed project!(p, 0)
stats = [0.0, 0.0, 0.0, 0.0]
t_check = @elapsed for point in 0:npoints-1
    replay!(p, point, refs, nargs, stats)
end
println("check against live modelx: $(Int(stats[1])) values of $(length(refs)) cells over $npoints points: $(Int(stats[2])) bit-equal, ",
        "$(Int(stats[4])) differ, max relative difference $(stats[3])")
months = 0
t_run = minimum(1:5) do _
    @elapsed for point in 0:npoints-1
        global months += project!(p, point)[1]
    end
end
months ÷= 5
book = repeat(collect(0:npoints-1), copies)
ps = [Proj() for _ in 1:Threads.nthreads()]
t_par = minimum(1:3) do _
    @elapsed Threads.@threads :static for th in 1:Threads.nthreads()
        for k in th:Threads.nthreads():length(book)
            project!(ps[th], book[k])
        end
    end
end
println("julia VA_US_SEC: include+compile of the generated file $(round(t_include, digits=1)) s, first projection $(round(t_first, digits=2)) s; ",
        "$npoints points, $months policy-months in $(round(t_run * 1e3, digits=2)) ms on one thread = $(round(t_run / months * 1e6, digits=2)) us per policy-month")
t_net = minimum(1:5) do _
    @elapsed for point in 0:npoints-1
        reset!(p, point)
        for t in 0:C_proj_len(p)-1
            C_net_cf(p, t)
        end
    end
end
println("  net_cf only: $(round(t_net * 1e3, digits=2)) ms = $(round(t_net / months * 1e6, digits=2)) us per policy-month")
println("  book x$copies on $(Threads.nthreads()) threads: $(round(t_par * 1e3, digits=1)) ms = $(round(t_par / (months * copies) * 1e6, digits=2)) us per policy-month; maxrss $(Sys.maxrss() >> 20) MB")
