include("compiler.jl")

function encode(x)
    if x isa Symbol
        return repr(String(x))
    elseif x isa Real
        return repr(x)
    elseif x isa Expr && x.head in (:if, :call)
        args = x.head == :if ? Any[:if,x.args...] : x.args
        return "[" * join(encode.(args), ",") * "]"
    end
    error("unsupported $x")
end

source = read(joinpath(@__DIR__, "../../native-study/julia/models/va.jl"), String)
needle = "return (acq + per_contract + per_av) * pols_if(t)"
count(needle,source) == 1 || error("unknown expense body")
records = map(1:2) do lag
    edited = replace(source, needle => needle * " + " * replace(strip(read(joinpath(@__DIR__, "fee.txt"), String)), "LAG" => string(lag)))
    delta = compile_slice(edited; export_edit=true)
    "\"$lag\":" * encode(delta)
end
println("{",join(records,","),"}")
