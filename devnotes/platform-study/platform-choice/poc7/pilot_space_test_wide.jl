# Run from a staged recursive worker with POC7_WIDE=1.
using Test
include(joinpath(pwd(),"main.jl"))

const WIDE_MODEL = """
module Interest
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
    @cell function cash(t)::Float64
        return spread ^ (1.0/2.0)
    end
end
end
"""

const WIDE_EDIT = """
function cash(t::Int)::Float64
    return charge(spread ^ (1.0/2.0)) + spread ^ 2
end
function charge(x::Float64)::Float64
    return x + spread
end
"""

function wide_report(m)
    book = m.Data([2^53,2^53+1])
    refs = m.Refs(4.0)
    before = sprint(show,m.DEFINITIONS[:cash].body)
    helper = sprint(show,m.EDIT_HELPERS)
    code, make = space_report(m,[["cash"]],[],book,refs,2)
    @test before == sprint(show,m.DEFINITIONS[:cash].body)
    @test helper == sprint(show,m.EDIT_HELPERS)
    Core.eval(m,code)
    Base.invokelatest(check_wide,m,make)
end

function check_wide(m,make)
    @test m.RECURSIVE_BACKEND == :PilotCoreSpace
    @test m.POWER_ENGINE == bytes2hex(sha256(read("loop.jl")))
    @test m.POWER_SITES == 1
    v = zeros(2,1,1)
    d = zeros(Int64,2,0,1)
    ids = zeros(Int64,1)
    a,b = make(),make()
    for w in (a,b)
        m.report!(w,v,d,ids,1,0)
        @test ids[1] == 2^53
        @test vec(v) == [22.,22.]
        @test w.model.holders[:PowerSites].powers == [(4.0,0.5,false,2.0)]
    end
    bank = a.model.holders[:PowerSites]
    @test bank !== b.model.holders[:PowerSites]
    m.report!(a,v,d,ids,1,1)
    @test ids[1] == 2^53+1
    @test bank === a.model.holders[:PowerSites]
    a.data = m.Data([11,12])
    m.report!(a,v,d,ids,1,0)
    @test ids[1] == 11
    @test bank !== a.model.holders[:PowerSites]
end

@testset "Native powers and typed captured references" begin
    @test space_wide()
    m = build_model(WIDE_MODEL,WIDE_EDIT,"probe.jl"; recursive=false)
    Base.invokelatest(wide_report,m)
    b = SpacePowerBank(1)
    @test isequal(scheduled_power(b,1,0.0,3),0.0)
    @test isequal(scheduled_power(b,1,-0.0,3),-0.0)
    @test b.powers[1][3]
    @test isequal(scheduled_power(b,1,-0.0,3.0),-0.0)
    @test !b.powers[1][3]
    prior = b.powers[1]
    @test_throws DomainError scheduled_power(b,1,-2.0,0.5)
    @test isequal(b.powers[1],prior)
    @test scheduled_power(b,1,-1.0,2^53+1) == -1.0
    @test isequal(b.powers[1],prior)
    @test early_read(:(t >= 1 ? cash(t-2) : 0.0),m.DEFINITIONS)
    @test !early_read(:(t >= 2 ? cash(t-2) : 0.0),m.DEFINITIONS)
end
