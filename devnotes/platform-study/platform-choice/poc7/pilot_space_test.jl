# Run from the staged native-performance-recovery/jl directory.
using Test
include(joinpath(pwd(),"main.jl"))

const sample = """
module Conditional
using ..NativeCells
struct Refs
    spread::Float64
end
struct Data
    ids::Vector{Int}
end
@cells begin
    @cell function proj_len()::Int
        return 2
    end
    @cell function point_id()::Int
        return data.ids[idx + 1]
    end
    @cell function fee(t)::Float64
        return 2.0
    end
    @cell function keyed(t,i)::Int
        return i
    end
end
end
"""

function worker(source)
    m = build_model(sample, source, "fixture.jl"; recursive=false)
    return Base.invokelatest(make_test_worker,m)
end

function make_test_worker(m)
    book = m.Data([2^53,2^53+1])
    refs = m.Refs(1.25)
    code, make = space_report(m,[["fee"]],[],book,refs,2)
    Core.eval(m,code)
    Base.invokelatest(check_worker,m,make)
end

function check_worker(m,make)
    v = zeros(2,1,1)
    d = zeros(Int64,2,0,1)
    ids = zeros(Int64,1)
    w = make()
    m.report!(w,v,d,ids,1,0)
    @test ids[1] == 2^53
    m.report!(w,v,d,ids,1,1)
    @test ids[1] == 2^53+1
    w.data = m.Data([17,19])
    m.report!(w,v,d,ids,1,0)
    @test ids[1] == 17
    return m.RECURSIVE_BACKEND, vec(v)
end

@testset "PilotCore eligibility and book isolation" begin
    @test worker("""
        function fee(t::Int)::Float64
            return adjust(spread)
        end
        function adjust(x::Float64)::Float64
            return x*2
        end
    """) == (:PilotCoreSpace,[2.5,2.5])
    @test worker("""
        function fee(t::Int)::Float64
            return adjust(spread)
        end
        function adjust(x::Float64)::Float64
            return x + spread
        end
    """) == (:PilotPool,[2.5,2.5])
    @test worker("""
        function fee(t::Int)::Float64
            return Float64(keyed(t,1000000000))
        end
    """) == (:PilotPool,[1e9,1e9])
    @test_throws ErrorException worker("""
        function fee(t::Int)::Float64
            return fee(t)
        end
    """)
end
