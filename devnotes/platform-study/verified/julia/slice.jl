include("compiler.jl")
println("Julia ", VERSION)
generated = @timed compile_slice(read("va.jl",String))
println("capture_including_jit_s=", generated.time)
Core.eval(Main, generated.value)
include(joinpath(ARGS[1], "NativeCells.jl"))
include("va.jl")
include("inputs.jl")
refs = VA.Refs((getproperty(values,k) for k in fieldnames(VA.Refs))...)
data = VA.Data((getproperty(fields,k) for k in fieldnames(VA.Data))...)
function oracle(data, refs)
    p = NativeCells.Policy(data, refs, 0; months=735, cells=length(VA.CELL_IDS))
    inputs = zeros(735, 6, 23)
    active = fill(false, 735, 23)
    out = zeros(735, 2, 23)
    for row in 0:22
        NativeCells.reset!(p,row)
        for t in 0:VA.proj_len(p)-1
            out[t+1,1,row+1] = VA.premiums(p,t)
            out[t+1,2,row+1] = VA.expenses(p,t)
            if VA.is_active(p,t)
                active[t+1,row+1] = true
                inputs[t+1,:,row+1] .= (1.0, VA.duration_mth(p,t), VA.av_pp(p,t),
                    VA.pols_if(p,t), VA.inflation_factor(p,t), VA.premium_pp(p,t))
            end
        end
    end
    inputs, active, out
end
inputs, active, expected = oracle(data, refs)
output = similar(expected)
@assert Base.return_types(worker!, (typeof(output),typeof(inputs),typeof(refs))) == [Nothing]
@assert Base.return_types(VA.expenses, (typeof(NativeCells.Policy(data,refs,0)),Int)) == [Float64]
worker!(output,inputs,refs)
@assert all(isfinite,output) && output == expected
for k in 1:7
    m = @timed worker!(output,inputs,refs)
    @assert output == expected
    println("warm_s=", m.time, " bytes=", m.bytes)
end
write("out.bin", output)
write("active.bin", active)
