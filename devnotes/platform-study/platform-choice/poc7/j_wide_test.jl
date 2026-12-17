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

# Compile a separate fixture with the optimized stages enabled. The ordinary
# wide tests above still exercise the original checked tail.
for switch in (:POC7_TURBO, :POC7_VA22, :POC7_FLUSH, :POC7_INTERIOR, :POC7_DENSE, :POC7_RANGE)
    isdefined(@__MODULE__, switch) || @eval const $switch = true
end

mixed_source = """
module MixedSelectors
using ..NativeCells
struct Refs end
struct Data
    point_id::Vector{Int}
    selectors::Matrix{Int}
    widths::Vector{Int}
    active::Bool
    hit::Int
    fail::Int
end
@cells begin
    @cell function proj_len()::Int
        return 6
    end
    @cell function point_id()::Int
        return data.point_id[idx + 1]
    end
    @cell function width()::Int
        return data.widths[idx + 1]
    end
    @cell function pick(j)::Int
        return data.selectors[idx + 1, j + 1]
    end
    @cell function account(t, k)::Float64
        if k == 0
            throw(ErrorException("invalid account"))
        end
        return Float64(k) + (t == 0 ? 0.0 : account(t - 1, k))
    end
    @cell function total(t)::Float64
        if !data.active
            return 0.0
        end
        value = 0.0
        for j in 0:(width() - 1)
            k = pick(j)
            value = 10.0 * value + account(t, k)
        end
        return value
    end
    @cell function event(t)::Bool
        if t == data.fail
            throw(ErrorException("failed event"))
        end
        return t == data.hit
    end
    @cell function in_pair(t)::Bool
        start = t - mod(t, 2)
        for u in start:(start + 1)
            if event(u)
                return true
            end
        end
        return false
    end
end
end
"""
mixed = build_model(mixed_source, "", "mixed_selectors.jl"; recursive=false)
mixed_book = mixed.Data([31,32,33,34], [2 5 0; 5 2 0; 5 2 0; 5 2 5],
                        [2,2,2,3], true, 2, -1)
mixed_code, mixed_worker = scheduled_report(mixed, [["total"]], [["in_pair"]],
                                           mixed_book, mixed.Refs(), 6)
Core.eval(mixed, mixed_code)
function mixed_pass(p, book, row)
    p.data = book
    values, flags, ids = zeros(6,1,1), zeros(Int,6,1,1), zeros(Int,1)
    Base.invokelatest(mixed.report!, p, WorkerTotals(values, 1), flags, ids, 1, row)
    @test only(ids) == book.point_id[row + 1]
    vec(values), vec(flags)
end

@testset "ordered selectors and repeated intervals" begin
    # The first row and the most common vector have identical bit masks.
    # A noncommutative reduction exposes sorting, deduplication and stale lags.
    @test mixed.DENSE_KEYS == (5,2)
    @test mixed.DENSE_SELECTORS == 1
    @test mixed.DENSE_SKIPPED > 0
    @test mixed.INTERVAL_SITES == 1
    @test mixed.INTERIOR_START == 1
    p = mixed_worker()
    months = collect(1:6)
    middle = [0,0,1,1,0,0]
    @test mixed_pass(p, mixed_book, 1) == (52 .* months, middle)
    @test p.dense_misses == p.recoveries == 0
    @test mixed_pass(p, mixed_book, 0) == (25 .* months, middle)
    @test mixed_pass(p, mixed_book, 3) == (525 .* months, middle)
    @test mixed_pass(p, mixed_book, 2) == (52 .* months, middle)
    @test p.dense_misses == p.recoveries == 2

    # Reuse the compiled schedule after exchanging the book and wrapping
    # the epoch. An unmatched key and an empty vector use the checked graph.
    changed = mixed.Data([71,72,73], [5 2; 3 2; 0 0], [2,2,0], true, 5, -1)
    p.epoch = typemax(Int32)
    final_pair = [0,0,0,0,1,1]
    @test mixed_pass(p, changed, 0) == (52 .* months, final_pair)
    @test p.epoch == 1
    @test mixed_pass(p, changed, 1) == (32 .* months, final_pair)
    @test mixed_pass(p, changed, 2) == (zeros(6), final_pair)
    @test p.dense_misses == 4

    # A failed lookup during mask validation is only observable on demand.
    broken = mixed.Data([41], [5 2], [3], false, -1, -1)
    @test mixed_pass(p, broken, 0) == (zeros(6), zeros(Int,6))
    @test_throws BoundsError mixed_pass(p, mixed.Data([41], [5 2], [3], true, -1, -1), 0)
    @test_throws ErrorException("invalid account") mixed_pass(p, mixed.Data([41], [5 0], [2], true, -1, -1), 0)

    # A speculative failure on the second month of a pair is harmless if
    # the first month succeeds. A demanded failure must survive replay.
    misses, recoveries = p.dense_misses, p.recoveries
    masked = mixed.Data([51], [5 2], [2], true, 2, 3)
    @test mixed_pass(p, masked, 0) == (52 .* months, middle)
    @test p.dense_misses == misses
    @test p.recoveries == recoveries + 1
    @test_throws ErrorException("failed event") mixed_pass(p, mixed.Data([51], [5 2], [2], true, -1, 3), 0)
    @test mixed_pass(p, mixed_book, 1) == (52 .* months, middle)
end
