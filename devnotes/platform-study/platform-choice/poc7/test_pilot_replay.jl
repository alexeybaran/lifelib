# Run from the staged native-performance-recovery/jl directory in replay mode.
using Test
include(joinpath(pwd(), "main.jl"))

const REPLAY_SAMPLE = """
module ReplaySample
using ..NativeCells
struct Refs
    select_key::Int
end
struct Data
    ids::Vector{Int}
    charges::Vector{Float64}
end
@cells begin
    @cell function proj_len()::Int
        return 2
    end
    @cell function point_id()::Int
        return data.ids[idx + 1]
    end
    @cell function premium()::Float64
        return data.charges[idx + 1]
    end
    @cell function projected(t::Int)::Float64
        return premium() ^ (t + 1)
    end
    @cell function selected(t::Int, k::Int)::Float64
        return projected(t) + k
    end
    @cell function fee(t::Int)::Float64
        return 0.0
    end
end
end
"""

function replay_probe(m)
    book = m.Data([17, 19], [2.5, 3.5])
    refs = m.Refs(2)
    original = sprint(show, m.DEFINITIONS[:projected].body)
    code, make = space_report(m, [["selected","select_key"], ["fee"]], [], book, refs, 2)
    @test original == sprint(show, m.DEFINITIONS[:projected].body)
    @test occursin("pypow", sprint(show,code))
    @test occursin("pyround", sprint(show,code))
    Core.eval(m, code)
    Base.invokelatest(replay_check, m, book, refs, make)
end

function replay_check(m, book, refs, make)
    cells = NativeCells.Cells
    @test m.RECURSIVE_BACKEND == :PilotCoreSpace
    @test isempty(m.Projection_NOMEMO)
    @test isempty(m.Projection_GROUPS)
    @test !isdefined(m, :POWER_SITES)
    @test Tuple(m.Projection_CELLS) == (:proj_len,:point_id,:premium,:projected,:selected,:fee)
    model = m.Model(refs,book)
    space = Val(:Projection)
    item = cells.space_item(model,space,0)
    @test item.c_premium isa cells.Cache0
    @test item.c_projected isa cells.Cache1
    @test item.c_selected isa cells.Cache2
    @test !item.c_premium.ok
    @test m.proj_len(item) == 2
    @test m.selected(item,1,2) == 8.25
    @test m.selected(item,1,1) == 7.25
    @test item.c_premium.ok
    @test isempty(item.c_fee.v)
    @test_throws ArgumentError m.selected(item,1,16)
    @test_throws ArgumentError m.projected(item,-1)
    @test_throws ArgumentError m.projected(item,4096)
    cells.release!(model,space)
    next = cells.space_item(model,space,1)
    @test next === item
    @test !next.c_premium.ok
    @test m.selected(next,1,2) == 14.25
    cells.release!(model,space)
    out = zeros(2,2,1)
    ids = zeros(Int,1)
    worker = make()
    m.report!(worker,out,zeros(Int,2,0,1),ids,1,0)
    @test ids[1] == 17
    @test out[:,:,1] == [4.5 2.5; 8.25 6.25]
    @test isempty(worker.model.Projection)
    # Use the actual pinned driver, including its registry and worker stride.
    qs = ((m.selected,(2,)), (m.fee,()))
    expanded = select_policies(book, (:ids,:charges), [0,1,0,1])
    full, count = run_book(m,:Projection,refs,expanded,qs,4,2,2,"shipped")
    @test count == 4
    @test full[:,:,1] == full[:,:,3] == out[:,:,1]
    @test full[:,:,2] == full[:,:,4] == [5.5 3.5; 14.25 12.25]
    for w in (1,2)
        totals, count = run_book(m,:Projection,refs,expanded,qs,4,2,w,"timing")
        @test count == 4
        @test totals == dropdims(sum(full;dims=3);dims=3)
    end
end

@testset "Toolkit per-item replay with native edits" begin
    @test space_replay()
    edit = "function fee(t::Int)::Float64; return modelround(projected(t), 2); end"
    m = build_model(REPLAY_SAMPLE, edit, "probe.jl"; recursive=false)
    Base.invokelatest(replay_probe,m)
end
