# Review experiment: compile latency and the edit-to-result cycle in one Julia session.
# For each relationship form: first call (compiles), second call, then ONE relationship is
# changed (the surrender-charge rate 0.07 -> 0.08) and the model is run again.
# Usage: julia latency.jl
t_start = time()
include("common.jl"); include("liab_forms.jl"); include("relmodel.jl")
t_macro = @elapsed include("liab_rel.jl")
b = liab_inputs(1000); rates = make_inputs(1000, 2, 600).rates
println("load of the sources: $(round(time() - t_start, digits=2)) s (of which expanding @relmodel for 19 variables: $(round(t_macro, digits=3)) s)")
for (name, f) in (("cells (memoised, scalar)", scenario_cells), ("vcells (memoised, vectors)", scenario_vcells), ("fused (@relmodel)", scenario_fused))
    t1 = @elapsed r1 = f(b, rates[1], 600)
    t2 = @elapsed f(b, rates[1], 600)
    println("$name: first call $(round(t1, digits=3)) s, second call $(round(t2, digits=4)) s, pv = $(r1[2][end])")
end
# ---- the edit: one relationship changes
t = @elapsed begin
    @eval @cell sc_rate(m, t) = 0.08 * sc_months(m, t) / 84.0
    r = scenario_cells(b, rates[1], 600)
end
println("cells: edit one relationship -> new result in $(round(t, digits=3)) s, pv = $(r[2][end])")
t = @elapsed begin
    @eval @vcell v_sc_rate(m, t) = 0.08 .* v_sc_months(m, t) ./ 84.0
    r = scenario_vcells(b, rates[1], 600)
end
println("vcells: edit one relationship -> new result in $(round(t, digits=3)) s, pv = $(r[2][end])")
t = @elapsed begin
    include_string(Main, replace(read("liab_rel.jl", String), "0.07 * sc_months" => "0.08 * sc_months"))
    r = scenario_fused(b, rates[1], 600)
end
println("fused: edit one relationship (whole model re-expanded and recompiled) -> new result in $(round(t, digits=3)) s, pv = $(r[2][end])")

# ---- the five planted mistakes of the study (experiments/relproj/mistakes.py), on @relmodel
src = read("liab_rel.jl", String)
for (title, old, new) in (
        ("1. circular definition inside a month", "interest(t) = av_pp(t - 1) * cred_rate(t) / 12.0", "interest(t) = av_pp(t) * cred_rate(t) / 12.0"),
        ("3. lag outside the window", "deaths(t) = pols_if(t - 1) * mort_rate(t)", "deaths(t) = pols_if(t - 2) * mort_rate(t)"),
        ("4. misspelt variable name", "(pols_if(t - 1) - deaths(t)) * lapse_rate(t)", "(pols_if(t - 1) - death(t)) * lapse_rate(t)"),
        ("5. missing opening value", "av_pp(t) = t == 0 ? av0 : av_pp(t - 1) + interest(t)", "av_pp(t) = av_pp(t - 1) + interest(t)"))
    occursin(old, src) || error("probe text not found: $old")
    try
        include_string(Main, replace(src, old => new, "liab_fused" => "liab_broken"))
        println("$title: NOT caught at definition")
    catch e
        msg = sprint(showerror, e isa LoadError ? e.error : e)
        println("$title: caught at definition: ", first(split(msg, '\n')))
    end
end
