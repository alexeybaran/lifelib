# Review experiment: on the Julia translation of VA_US_SEC, (1) the edit-to-result time when one
# relationship changes in a running session, (2) how an error in one relationship shows up,
# (3) what a static analyser (JET) reports before anything runs.
# Usage: julia --project=ENV va_edit.jl GENERATED.jl
include(ARGS[1])
function total(p, point)
    reset!(p, point); s = 0.0
    for t in 0:C_proj_len(p)-1
        s += C_net_cf(p, t)
    end
    return s
end
p = Proj()
t1 = @elapsed a = total(p, 1)
t2 = @elapsed total(p, 1)
println("first projection of point 2 (compiles): $(round(t1, digits=2)) s; again: $(round(t2 * 1e3, digits=2)) ms; sum of net_cf = $a")

# (1) change one relationship: the dollar maintenance fee is doubled. Only this method is redefined.
src = read(ARGS[1], String)
m = match(r"function B_maint_fee_pp\(.*?\nend\n"s, src)
t = @elapsed begin
    include_string(Main, replace(m.match, "return " => "return 2 * "; count=1))
    b = Base.invokelatest(total, p, 1)
end
println("edit one relationship (maint_fee_pp) -> new result in $(round(t, digits=2)) s; sum of net_cf = $b")
include_string(Main, m.match)

# (2) a mistake: a misspelt variable inside one relationship
bad = replace(m.match, r"C_(\w+)\(p" => s"C_\1x(p"; count=1)
bad == m.match && error("probe text not found")
try
    include_string(Main, bad)
    println("misspelt name: accepted at definition (no error until the formula runs)")
    Base.invokelatest(total, p, 1)
catch e
    println("misspelt name: reported when run: ", first(split(sprint(showerror, e), '\n')))
    for (k, fr) in enumerate(stacktrace(catch_backtrace())[1:4])
        println("    ", fr.func, " at line ", fr.line)
    end
end

# (3) the same mistake under JET, without running the model
using JET
tj = @elapsed rep = JET.report_call(total, (Proj, Int))
errs = JET.get_reports(rep)
println("JET on the whole model with the mistake in place: $(length(errs)) report(s) in $(round(tj, digits=1)) s")
for r in errs[1:min(end, 3)]
    println("    ", first(split(sprint(show, r), '\n'), 3))
end
include_string(Main, m.match)
tj2 = @elapsed rep2 = JET.report_call(total, (Proj, Int))
println("JET on the correct model: $(length(JET.get_reports(rep2))) report(s) in $(round(tj2, digits=1)) s")
tj3 = @elapsed rep3 = JET.report_opt(total, (Proj, Int))
println("JET optimisation analysis (runtime dispatch = type instability): $(length(JET.get_reports(rep3))) report(s) in $(round(tj3, digits=1)) s")
