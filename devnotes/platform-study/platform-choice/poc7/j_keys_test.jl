using Test
include("../../native-performance-recovery/jl/main.jl")

# A compact recurrent key, a leaf feeding the recurrence, one independent
# direct output, and a selector that can fail only when actually requested.
source = """
module KeyFixture
using ..NativeCells
struct Refs end
struct Data
    selectors::Vector{Int}
    n::Int
    active::Bool
end
@cells begin
    @cell function proj_len()::Int
        return 2
    end
    @cell function point_id()::Int
        return idx + 1
    end
    @cell function width()::Int
        return data.n
    end
    @cell function pick(j)::Int
        return data.selectors[j + 1]
    end
    @cell function input(t, k)::Float64
        if k < 1 || k > 3
            throw(ErrorException("invalid demanded key"))
        end
        return Float64(k)
    end
    @cell function account(t, k)::Float64
        return input(t, k) + (t == 0 ? 0.0 : account(t - 1, k))
    end
    @cell function total(t)::Float64
        if !data.active
            return 0.0
        end
        s = 0.0
        for j in 0:(width() - 1)
            k = pick(j)
            s = s + account(t, k)
        end
        return s
    end
end
end
"""
m = build_model(source, "", "key_fixture.jl"; recursive=false)
code, create = scheduled_report(m, [["total"], ["account", "3"]], [],
                                m.Data([1], 1, true), m.Refs(), 2)
Core.eval(m, code)
p = create()
function run_case(ids; n=length(ids), active=true)
    p.data = m.Data(ids, n, active)
    result = zeros(2, 2, 1)
    Base.invokelatest(m.report!, p, result, zeros(Int, 2, 0, 1), zeros(Int, 1), 1, 0)
    result[:, :, 1]
end

@test run_case([1]) == [1 3; 2 6]
@test isempty(p.reals.failures)
@test run_case([2,1,2]) == [5 3; 10 6]
@test isempty(p.reals.failures)
@test run_case(Int[]) == [0 3; 0 6]
@test isempty(p.reals.failures)
@test run_case(Int[]; n=1, active=false) == [0 3; 0 6]
@test_throws BoundsError run_case(Int[]; n=1)
@test_throws BoundsError run_case([NativeCells.COMPACT_KEY_COUNT])
@test_throws ErrorException("invalid demanded key") run_case([0])
@test run_case([2]) == [2 3; 4 6]
@test isempty(p.reals.failures)
