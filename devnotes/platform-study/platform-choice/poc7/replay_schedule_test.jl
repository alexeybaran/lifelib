# Run inside an isolated POC7_REPLAY CPU stage with its pinned RT module.
using Test
include(joinpath(pwd(),"main.jl"))

const REPLAY_SAMPLE = """
module Fixture
using ..NativeCells
struct Refs end
struct Data
    rate::Float64
    use_bad::Bool
end
@cells begin
    @cell function proj_len()::Int
        return 5
    end
    @cell function point_id()::Int
        return idx
    end
    @cell function annual()::Float64
        return data.rate
    end
    @cell function monthly()::Float64
        return (1 + annual()) ^ (1 / 12) - 1
    end
    @cell function checked(t, selector)::Float64
        sub = t - 1
        if sub < 0
            error("not yet valid")
        end
        return Float64(selector) + data.rate
    end
    @cell function total(t)::Float64
        if t == 0 && !data.use_bad
            return monthly()
        end
        return (checked(t, 1) + checked(t, 2)) * (1 + monthly())
    end
    @cell function carried(t)::Float64
        return t < 2 ? total(t) : total(t) + carried(t - 2)
    end
    @cell function forward(t)::Float64
        return t < 4 ? carried(t + 1) : 0.0
    end
end
end
"""
@testset "Handover monthly schedule" begin
    m = build_model(REPLAY_SAMPLE,"","fixture.jl"; recursive=false)
    Base.invokelatest() do
        code, make = scheduled_report(m,[["total"],["forward"]],[],m.Data(0.125,false),m.Refs(),5)
        Core.eval(m,code)
        Base.invokelatest() do
            @test m.SCHEDULE_REPLAY
            @test m.INTERIOR_START == 1
            # total inherits the month-dependent guard from both keyed reads.
            @test m.REPLAY_MONTH_CACHED == (Instance(:checked,(1,)),
                                            Instance(:checked,(2,)), Instance(:total,()))
            @test length(m.REPLAY_CONSTANTS) == 2
            @test :stable_rate in m.REPLAY_STABLE
            @test :growth in m.REPLAY_STABLE
            worker = make()
            @test isempty(worker.powers)
            v = zeros(5,2,1)
            function runrow()
                m.report!(worker,v,zeros(Int,5,0,1),zeros(Int,1),1,0)
            end
            for rate in (0.125,0.25)
                worker.data = m.Data(rate,false)
                runrow()
                r = expm1(log1p(rate)/12)
                a = (3 + 2rate)*(1 + r)
                @test v[:,1,1] ≈ [r,a,a,a,a]
                @test v[:,2,1] ≈ [a,a+r,2a,2a+r,0.]
            end
            @test worker.recoveries == 0
            totals, recovered = replay_loop(m.report!, make, 5, 2, 1, 4)
            @test recovered == 0
            worker.data = m.Data(0.125,false)
            runrow()
            @test totals == 4 .* v[:,:,1]
            worker.data = m.Data(0.5,true)
            @test_throws ErrorException("not yet valid") runrow()
            @test worker.recoveries == 1
        end
    end
end
