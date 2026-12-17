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

# Fixed selectors share a slot even across nested calls. An index passed
# through a generic parameter stays dynamic after schedule expansion.
const REPLAY_NESTED = """
module NestedFixture
using ..NativeCells
struct Refs
    LEFT::Int
    RIGHT::Int
end
struct Data
    rate::Float64
end
@cells begin
    @cell function proj_len()::Int
        return 4
    end
    @cell function point_id()::Int
        return idx
    end
    @cell function by_year(year)::Float64
        n = year + 1
        if n <= 0
            error("invalid year")
        end
        return Float64(n)
    end
    @cell function factor(t)::Float64
        return by_year(fld(t,2))
    end
    @cell function period(t)::Int
        return fld(t,2)
    end
    @cell function derived_lookup(t)::Float64
        return by_year(period(t))
    end
    @cell function constant_factor(t)::Float64
        return by_year(0)
    end
    @cell function rate_at(t, key)::Float64
        if t < 0
            error("invalid month")
        end
        return 10.0 * key + t + data.rate
    end
    @cell function nested(t)::Float64
        return rate_at(t, LEFT) + rate_at(t, RIGHT) + rate_at(t + 1, 7)
    end
    @cell function aggregate(t)::Float64
        return nested(t) + factor(t) + constant_factor(t)
    end
    @cell function accumulated(t, i)::Float64
        prior = t == 0 ? 0.0 : accumulated(t - 1, i)
        return prior + rate_at(t, i)
    end
    @cell function output(t)::Float64
        return aggregate(t) + accumulated(t, 3) + accumulated(t, 4)
    end
end
end
"""

@testset "Nested lazy guards and selector identity" begin
    m = build_model(REPLAY_NESTED,"","nested.jl"; recursive=false)
    Base.invokelatest() do
        memo = Dict{Tuple{Symbol,Tuple},Bool}()
        @test !replay_raises(m.DEFINITIONS,:constant_factor,memo)
        @test !replay_raises(m.DEFINITIONS,:derived_lookup,memo)
        @test replay_raises(m.DEFINITIONS,:factor,memo)
        @test replay_raises(m.DEFINITIONS,:aggregate,memo)
        code, make = scheduled_report(m,[["output"]],[],m.Data(0.25),m.Refs(1,1),4)
        Core.eval(m,code)
        Base.invokelatest() do
            # The shifted read (7) and the forwarded keys (3,4) stay uncached.
            @test m.REPLAY_MONTH_CACHED == (Instance(:aggregate,()), Instance(:factor,()),
                                            Instance(:nested,()), Instance(:rate_at,(1,)))
            p = make()
            v = zeros(4,1,1)
            for (right,rate) in ((1,0.25),(2,0.5),(1,0.75))
                # RIGHT and LEFT coincide at generation, then diverge.
                p.assumptions = m.Refs(1,right)
                p.data = m.Data(rate)
                m.report!(p,v,zeros(Int,4,0,1),zeros(Int,1),1,0)
                for t in 0:3
                    at(u,k) = 10.0*k + u + rate
                    current = at(t,1) + at(t,right) + at(t+1,7) + fld(t,2) + 2
                    history = sum(at(u,3)+at(u,4) for u in 0:t)
                    @test v[t+1,1,1] == current + history
                end
            end
            @test p.recoveries == 0
        end
    end
end

@testset "Last-use bound for a delayed producer" begin
    lookup, future, root = (Instance(n, ()) for n in (:lookup,:future,:root))
    graph = Dict(root=>[(future,-1,-1)], future=>[(lookup,1,1)],
                 lookup=>Tuple{Instance,Int,Int}[])
    bounds = temporal_schedule(graph,[root]; trim_delayed=true)
    @test bounds.delays[future] == 1
    @test bounds.tail[future] == -1
    @test bounds.tail[lookup] == 0
    @test bounds.tail[root] == 0
    # A direct request must still evaluate the final forward read.
    direct = temporal_schedule(graph,[root,future]; trim_delayed=true)
    @test direct.tail[future] == 0
    @test direct.tail[lookup] == 1
end

const REPLAY_PERIOD = """
module PeriodFixture
using ..NativeCells
struct Refs end
struct Data
    rate::Float64
end
@cells begin
    @cell function proj_len()::Int
        return 9
    end
    @cell function point_id()::Int
        return idx
    end
    @cell function factor(k)::Float64
        if k <= 1
            return data.rate
        end
        return factor(k - 1) + data.rate
    end
    @cell function output(t)::Float64
        return factor(fld(t,3)+1)
    end
end
end
"""

@testset "Repeated period and backward lookup" begin
    m = build_model(REPLAY_PERIOD,"","period.jl"; recursive=false)
    Base.invokelatest() do
        code, make = scheduled_report(m,[["output"]],[],m.Data(0.25),m.Refs(),9)
        Core.eval(m,code)
        Base.invokelatest() do
            p = make()
            v = zeros(9,1,1)
            for rate in (0.25,0.5)
                p.data = m.Data(rate)
                m.report!(p,v,zeros(Int,9,0,1),zeros(Int,1),1,0)
                @test vec(v) == repeat(rate .* (1:3), inner=3)
                @test m.ordered_factor(p,2) == 2rate
                @test m.ordered_factor(p,3) == 3rate
                @test p.recoveries == 0
            end
        end
    end
end

# Different identifiers and period width from the production contract.
const PERIOD_SCAN_MODEL = """
module ScanFixture
using ..NativeCells
struct Refs end
struct Data
    elapsed::Int
    count::Int
    stop::Int
    seed::Bool
    hit::Int
end
@cells begin
    @cell function proj_len()::Int
        return data.count
    end
    @cell function point_id()::Int
        return idx
    end
    @cell function offset()::Int
        return data.elapsed
    end
    @cell function limit_age()::Int
        return data.stop
    end
    @cell function elapsed(t)::Int
        return offset() + t
    end
    @cell function covered(t)::Bool
        return 0 <= elapsed(t) < limit_age()
    end
    @cell function entry()::Int
        return max(0,-offset())
    end
    @cell function ordinal(t)::Int
        return fld(elapsed(t),3) + 1
    end
    @cell function date(k)::Int
        return k - offset()
    end
    @cell function closing(t)::Bool
        return covered(t) && mod(elapsed(t) + 1,3) == 0
    end
    @cell function last_tick(t)::Int
        return t + 2 - mod(elapsed(t),3)
    end
    @cell function carried()::Bool
        return data.seed
    end
    @cell function event(t)::Bool
        return t == data.hit
    end
    @cell function seen(t)::Bool
        if !covered(t)
            return false
        end
        start = date(3 * (ordinal(t) - 1))
        if start < entry() && carried()
            return true
        end
        for j in max(entry(),start):(min(start + 3,proj_len()) - 1)
            if event(j)
                return true
            end
        end
        return false
    end
    @cell function at_close(t)::Float64
        if !closing(t) || !covered(t)
            return 0.0
        end
        return seen(t) ? 1.0 : 0.0
    end
    @cell function future(t)::Float64
        return covered(t) && seen(last_tick(t)) ? 1.0 : 0.0
    end
end
end
"""

@testset "Period scan proof, horizon and edited readers" begin
    make_model(source) = build_model(source,"","period_scan.jl"; recursive=false)
    m = make_model(PERIOD_SCAN_MODEL)
    @test isempty(lower_period_scans!(copy(Base.invokelatest(getfield,m,:DEFINITIONS)),Set([:seen])))
    for (before,after) in (("t + 2 - mod","t + 1 - mod"),
                           ("if !closing(t) ||","if closing(t) ||"),
                           ("if event(j)","if event(j) && j > 1"),
                           ("fld(elapsed(t),3)","fld(elapsed(t),4)"),
                           ("start + 3","start + 4"),
                           ("seen(last_tick(t))","seen(t)"))
        amended = make_model(replace(PERIOD_SCAN_MODEL,before=>after))
        @test isempty(lower_period_scans!(copy(Base.invokelatest(getfield,amended,:DEFINITIONS)),Set{Symbol}()))
    end
    Base.invokelatest() do
        original = deepcopy(m.DEFINITIONS[:seen].body)
        cases = [m.Data(1,8,9,true,4), m.Data(-2,8,6,false,3),
                 m.Data(0,7,9,false,7), m.Data(0,7,9,false,6),
                 m.Data(0,7,7,false,6)]
        code, make = scheduled_report(m,[["at_close"],["future"]],[],first(cases),m.Refs(),8)
        @test m.DEFINITIONS[:seen].body == original
        Core.eval(m,code)
        Base.invokelatest() do
            @test m.REPLAY_PREFIXES == (:seen,)
            delays = Dict(node.name=>delay for (node,delay,rest...) in m.SCHEDULE_PLAN)
            @test delays[:seen] == delays[:at_close] == 0
            @test delays[:future] == 2
            @test m.INTERIOR_START == 2
            p = make()
            for data in cases
                p.data = data
                v = zeros(8,2,1)
                m.report!(p,v,zeros(Int,8,0,1),zeros(Int,1),1,0)
                for t in 0:data.count-1
                    start = t - mod(data.elapsed+t,3)
                    stop = start + 2
                    found = (start < 0 && data.seed) ||
                        max(start,0) <= data.hit < min(stop+1,data.count)
                    active = 0 <= data.elapsed+t < data.stop
                    @test v[t+1,1,1] == (active && stop==t && found)
                    @test v[t+1,2,1] == (active && data.elapsed+stop < data.stop && found)
                end
                @test all(iszero,v[data.count+1:end,:,:])
            end
        end
    end
end
