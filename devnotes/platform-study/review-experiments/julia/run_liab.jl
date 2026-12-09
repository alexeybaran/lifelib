# Usage: julia -t THREADS run_liab.jl FORM N S T [out.bin]     FORM: seq blocked cells vcells vcells_all fused
const T0 = time()
include("common.jl"); include("liab_forms.jl"); include("relmodel.jl"); include("liab_rel.jl")
function run_all(f, b, rates, T)
    S = length(rates)
    res = Vector{Tuple{Vector{Float64},Vector{Float64}}}(undef, S)
    Threads.@threads :static for s in 1:S
        res[s] = f(b, rates[s], T)
    end
    return res
end
function main()
    form = ARGS[1]; N, S, T = parse.(Int, ARGS[2:4])
    f = Dict("seq" => scenario_seq, "blocked" => scenario_blocked, "cells" => scenario_cells,
             "vcells" => scenario_vcells, "vcells_all" => (b, r, T) -> scenario_vcells(b, r, T; window=false),
             "fused" => scenario_fused)[form]
    rates = make_inputs(N, S, T).rates; b = liab_inputs(N)
    t1 = time(); run_all(f, b, rates[1:min(S, Threads.nthreads())], min(T, 3)); first = time() - t1   # compiles
    best = Inf; res = nothing; alloc = 0
    for _ in 1:3
        alloc = @allocated begin
            t = @elapsed res = run_all(f, b, rates, T)
        end
        best = min(best, t)
    end
    println("julia-liab-$form N=$N S=$S T=$T threads=$(Threads.nthreads()) compute_s=$(round(best, digits=4)) ",
            "ns_per_variable_value=$(round(best * 1e9 / (N * S * T * 19), digits=3)) first_call_s=$(round(first, digits=2)) ",
            "load_to_first_result_s=$(round(t1 + first - T0, digits=2)) allocated_MB=$(alloc >> 20) maxrss_MB=$(Sys.maxrss() >> 20)")
    length(ARGS) > 4 && write_out(ARGS[5], (r[1] for r in res), (r[2] for r in res))
end
main()
