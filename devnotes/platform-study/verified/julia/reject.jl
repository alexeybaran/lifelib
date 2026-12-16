include("compiler.jl")

source = read(joinpath(@__DIR__, "../../native-study/julia/models/va.jl"), String)
needle = "return (acq + per_contract + per_av) * pols_if(t)"
for (delta, message) in [
        ("premiums(t - 2)", "unsafe read"),
        ("premiums(t + 1)", "unsupported time"),
        ("(t >= 2 ? 0.02 * premiums(t - 2) : 0.0)", "unsupported delta"),
        ("rand()", "unsupported")]
    changed = replace(source, needle => needle * " + " * delta)
    try
        compile_slice(changed; export_edit=true)
        error("unexpected success")
    catch e
        occursin(message,sprint(showerror,e)) || rethrow()
        println("Rejected ",e)
    end
end
