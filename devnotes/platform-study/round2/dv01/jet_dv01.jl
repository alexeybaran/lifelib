# Round 2: static analysis (JET) of the generated DV01 model: errors and run-time dispatch found without running it.
# Usage: julia --project=/root/alm_build/platform-review/julia/env jet_dv01.jl GENERATED.jl
using JET
include(ARGS[1])
t = @elapsed r = JET.report_call(C_liability_pv, (Valuation,))
println("JET error analysis of Valuation.liability_pv and everything it reaches: $(length(JET.get_reports(r))) report(s) in $(round(t, digits=1)) s")
for x in JET.get_reports(r)[1:min(end, 5)]; println("    ", split(sprint(show, x), "\n")[1][1:min(end, 200)]); end
t = @elapsed r2 = JET.report_opt(C_liability_pv, (Valuation,))
reps = JET.get_reports(r2)
println("JET optimisation analysis (run-time dispatch): $(length(reps)) report(s) in $(round(t, digits=1)) s")
for x in reps[1:min(end, 8)]; println("    ", replace(sprint(show, x), "\n" => " ")[1:min(end, 220)]); end
