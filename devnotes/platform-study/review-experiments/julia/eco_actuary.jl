# Do the JuliaActuary packages load and work on the current stable Julia? Load times and one use each.
# Usage: julia --project=ENV eco_actuary.jl
for pkg in (:MortalityTables, :ActuaryUtilities, :LifeContingencies, :FinanceModels)
    t = @elapsed @eval using $pkg
    println("using $pkg: $(round(t, digits=2)) s")
end
try
    println("ActuaryUtilities.present_value(0.03, [10, 10, 110]) = ", ActuaryUtilities.present_value(0.03, [10.0, 10.0, 110.0]))
    println("ActuaryUtilities.duration(0.03, [10, 10, 110]) = ", ActuaryUtilities.duration(0.03, [10.0, 10.0, 110.0]))
catch e
    println("ActuaryUtilities use FAILED: ", first(split(sprint(showerror, e), '\n')))
end
try
    tbl = MortalityTables.table("2012 IAM Period Table – Male, ANB")
    println("MortalityTables: bundled table loaded, q at age 65 = ", tbl.ultimate[65])
catch e
    println("MortalityTables bundled table lookup FAILED: ", first(split(sprint(showerror, e), '\n')))
end
