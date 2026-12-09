# Review experiment: the liability toy as a Julia package with a precompile workload, to measure
# time-to-first-result (1) as a plain script, (2) as a precompiled package, (3) from a
# PackageCompiler system image, and (4) as a JuliaC executable (main below).
module LiabApp
using PrecompileTools
include("common.jl"); include("relmodel.jl"); include("liab_rel.jl")     # copies of the files one level up
function run(N, S, T)
    b = liab_inputs(N); rates = make_inputs(N, S, T).rates
    s = 0.0
    for r in rates
        s += liab_fused(T; av0=b.av0, guar=b.guar, sc0=b.sc0, qx=b.qx, lapse0=b.lapse0, rate=r).pv_cf[end]
    end
    return s
end
function (@main)(args::Vector{String})
    n = length(args) >= 3 ? parse(Int, args[1]) : 1000
    s = length(args) >= 3 ? parse(Int, args[2]) : 4
    t = length(args) >= 3 ? parse(Int, args[3]) : 600
    println(Core.stdout, "sum of pv = ", run(n, s, t))
    return 0
end
@setup_workload begin
    @compile_workload begin
        run(10, 1, 12)
    end
end
end
