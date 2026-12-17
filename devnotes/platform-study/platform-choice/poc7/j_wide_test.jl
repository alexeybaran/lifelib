# Run separately from the checked fixtures to keep the staging switches local.
const POC7_HANDOVER = true
const POC7_WIDE = true
include("j_keys_test.jl")
include("j_experiment_sum.jl")
@test m.SCHEDULE_WIDE
@test m.SCHEDULE_COMPACT

wide_source = """
module Shifted
using ..NativeCells
struct Refs end
struct Data
    base::Float64
    use_charge::Bool
    fail_at::Int
end
@cells begin
    @cell function proj_len()::Int
        return 4
    end
    @cell function point_id()::Int
        return idx + 1
    end
    @cell function a_opening(t)::Float64
        return data.base + t
    end
    @cell function initial()::Float64
        return a_opening(0)
    end
    @cell function charge(t)::Float64
        if t == data.fail_at
            throw(ErrorException("failed speculative step"))
        end
        return 1.0
    end
    @cell function ladder(k)::Float64
        if k <= 1
            return data.base
        end
        if k == 2
            throw(ErrorException("failed ordinal"))
        end
        if k == 3
            return 17.0
        end
        return ladder(k - 1) + 1.0
    end
    @cell function shifted(t)::Float64
        return a_opening(t + 1) + a_opening(t)
    end
    @cell function z_total(t)::Float64
        return a_opening(t) + initial() + ladder(t + 3) + (data.use_charge ? charge(t) : 0.0)
    end
end
end
"""

shifted = build_model(wide_source, "", "shifted.jl"; recursive=false)
wide_code, make_policy = scheduled_report(shifted, [["shifted"], ["z_total"]], [],
                                           shifted.Data(5.0, false, 2), shifted.Refs(), 4)
Core.eval(shifted, wide_code)
@test shifted.SCHEDULE_WIDE
@test any(step -> step[2] == 1, shifted.SCHEDULE_PLAN)
@test any(step -> step[3] == 1, shifted.SCHEDULE_PLAN)
@test !occursin("TickValue", sprint(show, wide_code))
worker = make_policy()
function shifted_run(data)
    worker.data = data
    values = zeros(4, 2, 1)
    Base.invokelatest(shifted.report!, worker, WorkerTotals(values, 1),
                      zeros(Int, 4, 0, 1), zeros(Int, 1), 1, 0)
    values[:,:,1]
end

# A failure at tick 2 must preserve two committed unshifted months but
# only one shifted month. Any duplicate write changes the fused totals.
@test shifted_run(shifted.Data(5.0, false, 2)) == [11 27; 13 29; 15 31; 17 33]
@test worker.recoveries == 1
@test_throws ErrorException("failed speculative step") shifted_run(shifted.Data(5.0, true, 2))
@test worker.recoveries == 2
worker.epoch = typemax(Int32)
@test shifted_run(shifted.Data(7.0, true, -1)) == [15 32; 17 34; 19 36; 21 38]
@test worker.recoveries == 2
@test worker.epoch == 1

# Test the ordinal cursor in both directions. An unused predecessor
# failure must be ignored when a later reset cuts that dependency.
at(k) = Base.invokelatest(shifted.ordered_ladder, worker, k)
@test at(6) == 20.0
@test at(1) == 7.0
@test_throws ErrorException("failed ordinal") at(2)
@test_throws ErrorException("failed ordinal") at(2)
@test at(4) == 18.0
@test at(3) == 17.0
