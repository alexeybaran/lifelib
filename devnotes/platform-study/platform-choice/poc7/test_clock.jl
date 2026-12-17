using Test
include("../../native-performance-recovery/jl/clock.jl")
env = Dict(:first => ClockBound(Dict(:logical_month=>1//1), -11, 0))
span = induction_bound(:(max(entry, first):(min(first+12, horizon)-1)), env, Dict())
@test span.terms == env[:first].terms
@test (span.low,span.high) == (-11,11)
quarter = induction_bound(:(1:(4-1)), env, Dict())
@test (quarter.low,quarter.high) == (1,3)
@test isnothing(induction_bound(:(1:unknown), env, Dict()))
@test isnothing(induction_bound(:(1:first), env, Dict()))

include("canonical.jl")
ex = Expr(:macrocall, Symbol("@inbounds"), LineNumberNode(17, Symbol(joinpath(@__DIR__, "loop.jl"))),
          :(x = "a temporary path string must survive"))
canonical = portable_report(deepcopy(ex))
@test canonical.args[2] == LineNumberNode(17, Symbol("loop.jl"))
@test canonical.args[3] == ex.args[3]
@test canonical.args[2] != ex.args[2]
@test portable_report(LineNumberNode(17, Symbol("/other/loop.jl"))) == LineNumberNode(17, Symbol("/other/loop.jl"))
