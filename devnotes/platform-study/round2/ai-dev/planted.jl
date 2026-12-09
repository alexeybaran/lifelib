# Round 2: which planted mistakes in a formula of the generated VA_US_SEC model are reported (a) when the file is
# loaded, (b) by JET without running, (c) only when the formula runs. Usage: julia --project=ENV planted.jl GENERATED.jl
using JET
src = read(ARGS[1], String)
function try_variant(name, old, new)
    occursin(old, src) || (println("$name: pattern not found"); return)
    m = Module(:V); Core.eval(m, :(include(x) = Base.include($m, x)))
    path = tempname() * ".jl"; write(path, replace(src, old => new; count = 1))
    at_load = try; Base.include(m, path); "accepted"; catch e; "rejected at load: " * first(split(sprint(showerror, e), "\n")); end
    startswith(at_load, "rejected") && (println("$name: $at_load"); return)
    f = Core.eval(m, :C_net_cf); P = Core.eval(m, :Proj)
    t = @elapsed reps = JET.get_reports(Base.invokelatest(JET.report_call, f, (P, Int)))
    jet = isempty(reps) ? "JET: nothing" : "JET: $(length(reps)) report(s) in $(round(t, digits=1)) s, first: " * replace(sprint(show, reps[1]), "\n" => " ")[1:min(end, 110)]
    run = try
        p = Base.invokelatest(P); Base.invokelatest(Core.eval(m, :reset!), p, 2); acc = 0.0
        for t in 0:Base.invokelatest(Core.eval(m, :C_proj_len), p)-1; acc += Base.invokelatest(f, p, t); end
        "runs; sum of net_cf for point 2 = $acc"
    catch e; "fails at run: " * first(split(sprint(showerror, e), "\n"))[1:min(end, 120)]; end
    println("$name: at load $at_load; $jet; $run")
end
try_variant("0 unchanged model         ", "C_maint_fee_pp_due(p, v_t)", "C_maint_fee_pp_due(p, v_t)")
try_variant("1 misspelt cell name      ", "C_maint_fee_pp_due(p, v_t)", "C_maint_fee_pp_duex(p, v_t)")
try_variant("2 missing argument        ", "C_av_pp_at(p, v_t, R_BEF_FEE)", "C_av_pp_at(p, v_t)")
try_variant("3 wrong time offset (t-1)  ", "return (C_maint_fee_pp_due(p, v_t) * C_charge_scale(p, v_t))", "return (C_maint_fee_pp_due(p, (v_t - 1)) * C_charge_scale(p, v_t))")
try_variant("4 integer where a rate is  ", "return (C_maint_fee_pp_due(p, v_t) * C_charge_scale(p, v_t))", "return v_t > 5 ? 0 : (C_maint_fee_pp_due(p, v_t) * C_charge_scale(p, v_t))")
try_variant("5 string where a number is ", "return (C_maint_fee_pp_due(p, v_t) * C_charge_scale(p, v_t))", "return v_t > 5 ? \"none\" : (C_maint_fee_pp_due(p, v_t) * C_charge_scale(p, v_t))")
try_variant("6 misspelt field of the item", "p.h_maint_fee_pp[", "p.h_maint_fee_ppx[")
try_variant("7 read past the cache (t+2000)", "return (C_maint_fee_pp_due(p, v_t) * C_charge_scale(p, v_t))", "return (C_maint_fee_pp_due(p, v_t + 2000) * C_charge_scale(p, v_t))")
