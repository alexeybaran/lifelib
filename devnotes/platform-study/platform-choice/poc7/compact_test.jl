using Test
include(joinpath(pwd(), "main.jl"))
cache = ScheduledPolicy(nothing, nothing, Dict(:reals=>1,:integers=>1,:booleans=>1,:powers=>1))
for pair in ((0.0,3),(-0.0,3),(-0.0,3.0),(2.0,3),(2.0,3.0),(4.0,0.5),(2.0,typemax(Int)),(NaN,2))
    x, y = pair
    @test isequal(scheduled_power(cache, 1, x, y), x^y)
end
@test_throws DomainError scheduled_power(cache,1,-1.0,0.5)
@test scheduled_power(cache,1,-1.0,2)==1.0
model = """
module CrossGroup
using ..NativeCells
struct Refs end
struct Data
    demand::Bool
end
@cells begin
    @cell function proj_len()::Int
        return 5
    end
    @cell function point_id()::Int
        return idx
    end
    @cell function z_last(t)::Float64
        if t==1
            throw(ErrorException("delayed failure"))
        end
        return 10.0 + Float64(t)
    end
    @cell function a_first(t)::Float64
        return t < 2 || (t == 3 && !data.demand) ? 0.0 : z_last(t - 2)
    end
    @cell function b0(t)::Float64
        return Float64(t)
    end
""" * join(["""
    @cell function b$(i)(t)::Float64
        return b$(i-1)(t)+1.0
    end
""" for i=1:20]) * """
end
end
"""
m = build_model(model, "", "edge.jl"; recursive=false)
code, create = scheduled_report(m, [["a_first"], ["b20"]], [], m.Data(false), m.Refs(), 5)
Core.eval(m,code)
p=create()
buf=zeros(5,2,1)
pass()=Base.invokelatest(m.report!,p,buf,zeros(Int,5,0,1),zeros(Int,1),1,0)
pass()
@test buf[:,:,1] == [0 20; 0 21; 10 22; 0 23; 12 24]
p.data=m.Data(true)
@test_throws ErrorException("delayed failure") pass()
p.data=m.Data(false)
pass()
@test buf[:,:,1] == [0 20; 0 21; 10 22; 0 23; 12 24]
@test m.SCHEDULE_COMPACT
@test p.recoveries == 3
@test any(x->x.inputs == 1, m.SCHEDULE_STORAGE)
println("pass")
totals=zeros(5,2,1)
Base.invokelatest(m.report!,p,WorkerTotals(totals,1),zeros(Int,5,0,1),zeros(Int,1),1,0)
@test totals == buf
@test p.recoveries == 4
@test !occursin("TickValue", sprint(show, code))
println("fused recovery pass")
