include("main.jl")
using InteractiveUtils

const SOURCE = """
module Probe
using ..NativeCells
struct Refs
    rate::Float64
end
@cells begin
    @cell function point_id()::Int
        return data.ids[idx + 1]
    end
    @cell function proj_len()::Int
        return 9
    end
    @cell function premium(t)::Float64
        return data.prem[t + 1]
    end
    @cell function expense(t)::Float64
        return rate
    end
    @cell function unrelated(t)::Int
        error("queried an unrelated branch")
    end
    @cell function keyed(t, k)::Int
        return k
    end
    @cell function cyclic(t)::Int
        return cyclic(t)
    end
end
end
"""

const VALUES = (; ids=Int64[2^53, 2^53 + 1], prem=[19324.641075617797; zeros(8)])

function edit(signature, scale, lag)
    return """
    function expense(t::Int)::Float64
        return t < $lag ? 0.0 : fee_by_amount(premium(t - $lag))
    end
    function fee_by_amount(x::$signature)::Float64
        return $scale * rate * x
    end
    """
end

function observe(model, rate, month)
    counter = NativeCells.Counters(0, 0)
    p = NativeCells.Policy(VALUES, model.Refs(rate), 0, model.SCALAR_COUNTS,
                           model.INDEXED_COUNTS, 9; counters=counter)
    amount = model.expense(p, month)
    @assert model.expense(p, month) === amount
    @assert counter.hits == 1 && counter.misses == (iszero(amount) ? 1 : 2)
    @assert model.point_id(p) === VALUES.ids[1]
    @assert model.keyed(p, month, typemax(Int)) === typemax(Int)
    @assert model.keyed(p, month, -42) === -42
    @assert !applicable(model.keyed, p, month, true)
    for _ in 1:2
        try
            model.cyclic(p, 0)
            error("cycle returned")
        catch err
            @assert err isa NativeCells.Cycle
        end
    end
    p.epoch = typemax(Int32)
    NativeCells.reset!(p, 1)
    @assert p.epoch === Int32(1)
    @assert model.point_id(p) === VALUES.ids[2]
    return (; amount, hits=counter.hits, misses=counter.misses)
end

function query(m, rate, month)
    return Base.invokelatest(observe, m, rate, month)
end

function observe_schedule(m, rate, lag)
    @assert !isdefined(m, :premium)
    code, make_policy = scheduled_report(m, [["expense"]], [], VALUES, m.Refs(rate), 9)
    Core.eval(m, code)
    p = make_policy()
    values = zeros(9, 1, 2)
    ids = zeros(Int64, 2)
    discrete = zeros(Int64, 9, 0, 2)
    f = Base.invokelatest(getfield, m, :report!)
    for row in 0:1
        Base.invokelatest(f, p, values, discrete, ids, row + 1, row)
    end
    @assert ids == VALUES.ids
    @assert values[lag + 1, 1, 1] == rate * VALUES.prem[1]
    @assert values[lag + 1, 1, 2] == rate * VALUES.prem[1]
    @assert count(!iszero, values) == 2
    plan = Base.invokelatest(getfield, m, :SCHEDULE_PLAN)
    premise = only(row for row in plan if row[1].name === :premium)
    @assert premise[4] == lag
    @assert premise[5].length == nextpow(2, lag + 1)
    println("lag ", lag, " history depth ", premise[4], " slot count ", premise[5].length)
    return code, f, p, values, discrete, ids
end

function diagnostics()
    original = build_model(SOURCE, edit("Float64", 1.0, 2), "probe.jl")
    rate_only = build_model(SOURCE, edit("Real", 1.25, 2), "probe.jl")
    new_lag = build_model(SOURCE, edit("Real", 1.25, 5), "probe.jl")
    returned = build_model(SOURCE, edit("Float64", 1.0, 2), "probe.jl")
    done = Threads.@spawn query(original, 0.02, 2)
    changed = query(rate_only, 0.02, 2)
    result = fetch(done)
    @assert result.amount == 0.02 * VALUES.prem[1]
    @assert changed.amount == 0.025 * VALUES.prem[1]
    @assert query(new_lag, 0.02, 2).amount == 0.0
    @assert query(new_lag, 0.02, 5).amount == changed.amount
    @assert query(original, 0.01, 2).amount == 0.01 * VALUES.prem[1]
    @assert query(returned, 0.02, 2) == result
    broken = build_model(SOURCE, edit("Int", 1.0, 2), "probe.jl")
    try
        query(broken, 0.02, 2)
        error("narrow overload accepted")
    catch err
        @assert err isa MethodError
    end
    @assert query(original, 0.02, 2) == result
    println("original ", result)
    println("changed helper ", changed)
    println("changed lag ", query(new_lag, 0.02, 5))
    println("rollback ", query(returned, 0.02, 2))
    for lag in (2, 5)
        model = build_model(SOURCE, edit("Real", 1.0, lag), "probe.jl"; recursive=false)
        code, f, p, values, discrete, ids = Base.invokelatest(observe_schedule, model, 0.02, lag)
        if !isempty(ARGS)
            target = mkpath(first(ARGS))
            open(joinpath(target, "schedule-$lag.jl"), "w") do io
                print(io, Base.remove_linenums!(code))
            end
            open(joinpath(target, "schedule-$lag.llvm"), "w") do io
                Base.invokelatest(code_llvm, io, f,
                    (typeof(p), typeof(values), typeof(discrete), typeof(ids), Int, Int);
                    debuginfo=:none, optimize=true)
            end
        end
    end
end

diagnostics()
