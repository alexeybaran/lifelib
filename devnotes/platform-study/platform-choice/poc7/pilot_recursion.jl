# Run from a staged native-performance-recovery/jl directory.
# Public queries memoize in both configurations. Counters intentionally
# route internal reads of trivial Cells through their public caches for
# query diagnostics. Never extrapolate those counts to the uninstrumented
# portfolio worker, which can inline such reads.
using Test
include(joinpath(pwd(), "main.jl"))
@test NativeCells.PILOT_RECURSION

source = """
module RecursionProbe
using ..NativeCells
struct Refs
    floor::Int
end
@cells begin
    @cell function scalar()::Int
        return floor
    end
    @cell function row_id()::Int
        return data.ids[idx + 1]
    end
    @cell function path(t)::Int
        return t == 130 ? t : path(t+1)-1
    end
    @cell function two(t,k)::Int
        return k
    end
    @cell function three(t,k,j)::Int
        return t+10*k+100*j
    end
    @cell function fee(t)::Float64
        return 2.0
    end
    @cell function interrupted(t)::Int
        if data.cancel[]
            throw(InterruptException())
        end
        return t == 0 ? 1 : interrupted(t-1)+1
    end
    @cell function indirect(t)::Int
        return t
    end
    @cell function unused(t)::Int
        error("unrelated computation requested")
    end
end
end
"""

edits = """
function indirect(t::Int)::Int
    return bridge(t)
end
function bridge(t::Int)::Int
    return indirect(t)
end
function fee(t::Int)::Float64
    return rate(t)+rate(1.0)
end
function rate(x::Int)::Float64
    return x/2
end
function rate(x::Float64)::Float64
    return x/4
end
"""

function probe(m, counts)
    input = (; ids=[2^53, 2^53+1], cancel=Ref(true))
    p = NativeCells.Policy(input,m.Refs(typemin(Int)),0,m.SCALAR_COUNTS,m.INDEXED_COUNTS,140;
                           counters=counts)
    @test p.pool.memo_path isa NativeCells.Cells.Cache1
    @test p.pool.memo_two isa NativeCells.Cells.Cache2
    @test p.pool.memo_three isa NativeCells.Cells.Cache3
    @test m.row_id(p) === 2^53
    @test m.scalar(p) === typemin(Int)
    @test m.path(p,0) == 0
    @test m.path(p,90) == 90
    @test m.fee(p,8) == 4.25
    @test m.two(p,1,1) == 1
    @test m.two(p,130,15) == 15
    @test m.two(p,1,1) == 1
    @test m.two(p,0,typemin(Int)) === typemin(Int)
    @test m.two(p,-8,typemax(Int)) === typemax(Int)
    @test m.three(p,0,0,1) == 100
    @test m.three(p,139,15,12) == 1489
    @test m.three(p,0,0,1) == 100
    if counts !== nothing
        before = (counts.hits,counts.misses)
        m.two(p,0,typemin(Int))
        m.scalar(p)
        @test (counts.hits,counts.misses) == (before[1]+2,before[2])
    end
    for _ in 1:2
        @test_throws NativeCells.Cycle m.indirect(p,0)
        @test_throws NativeCells.Cycle m.indirect(p,-1)
        @test_throws InterruptException m.interrupted(p,4)
    end
    input.cancel[] = false
    @test m.interrupted(p,4) == 5
    p.epoch = typemax(Int32)
    old = p.pool.memo_three.v
    NativeCells.reset!(p,1)
    @test p.epoch === Int32(1)
    @test p.pool.memo_three.v === old
    @test m.row_id(p) === 2^53+1
    @test m.three(p,0,0,1) == 100
    @test m.path(p,0) == 0
end

m = build_model(source,edits,"probe.jl")
@testset "PilotCore native demand" begin
    for counts in (nothing,NativeCells.Counters(0,0))
        Base.invokelatest(probe,m,counts)
    end
end
