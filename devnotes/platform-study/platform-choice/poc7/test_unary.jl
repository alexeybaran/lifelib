using Test
module NativeCells
include(joinpath(ENV["KIT"], "pilot/julia/src/Cells.jl"))
end
const POC7_UNARY = true
include("unary_slot.jl")
const Cells = NativeCells.Cells

@testset "Native unary cache hits and growth" begin
    for start in (0,-3,19)
        c = Cells.Cache1{Float64,Float64}()
        r = Cells.Cache1{Float64,Float64}()
        Cells.slot!(c, start)
        Cells.slot!(r, start)
        for t in (0,1,1,64,62,192,365,2048,4095,3)
            @test space_slot!(c,t) == Cells.slot!(r,t)
            @test c.lo == r.lo
            @test isequal(c.v,r.v)
            @test (c.ulo,c.uhi) == (r.ulo,r.uhi)
        end
        for bad in (-1,4096,typemax(Int),typemin(Int))
            @test_throws ArgumentError space_slot!(c,bad)
        end
    end
end
