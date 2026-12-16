using JSON
using SHA

const BACKEND = popfirst!(ARGS)
const SRC = joinpath(BACKEND, "julia", "src")
include(joinpath(SRC, "runtime.jl"))
include(joinpath(SRC, "gen.jl"))
include(joinpath(SRC, "host.jl"))
include(joinpath(SRC, "loop.jl"))

const LOOP_REVISION = "0925d0bcbf2df6463226c3f0ef8d5129e7c94c1c"
digest(path) = bytes2hex(sha256(read(path)))
without_lines(value) = value isa Expr ? Base.remove_linenums!(deepcopy(value)) : value
statements(block) = filter(child -> !(child isa LineNumberNode), block.args)
source_form(expr) = sprint(io -> Base.show_unquoted(io, expr))

function single_return(fn, signature)
    fn isa Expr && fn.head === :function && without_lines(fn.args[1]) == signature ||
        error("Expected ordinary typed method ", signature)
    result = only(statements(fn.args[2]))
    result isa Expr && result.head === :return || error("Expected a single return in ", signature)
    return only(result.args)
end

function bind_fee(path)
    declarations = statements(Meta.parseall(read(path, String); filename=path))
    length(declarations) == 2 || error("Expected a fee helper and an expense fee method")
    helper, customer = declarations
    helper.head === :function &&
        without_lines(helper.args[1]) == :(fee_by_amount(x::Float64)::Float64) ||
        error("Expected ordinary fee_by_amount(x::Float64)::Float64")
    policy = without_lines(single_return(customer, :(expense_fee(t::Int)::Float64)))
    policy isa Expr && policy.head === :if || error("Expected a guarded expense fee")
    guard, applied, zero_fee = policy.args
    guard isa Expr && guard.head === :call && length(guard.args) == 3 ||
        error("Expected a lower bound on the fee month")
    comparison, clock, guard_month = guard.args
    comparison === :>= && clock === :t && guard_month isa Int ||
        error("Expected fee guard t >= integer")
    applied isa Expr && applied.head === :call && length(applied.args) == 2 ||
        error("Expected a fee helper applied to premiums")
    call, dependency = applied.args
    call === :fee_by_amount && dependency isa Expr && dependency.head === :call &&
        length(dependency.args) == 2 && first(dependency.args) === :premiums ||
        error("Expected fee_by_amount(premiums(t - lag))")
    past = last(dependency.args)
    past isa Expr && past.head === :call && length(past.args) == 3 ||
        error("Expected a fixed lag")
    minus, variable, lag = past.args
    minus === :- && variable === :t && lag isa Int && 0 <= lag <= guard_month && zero_fee === 0.0 ||
        error("The guard must prove the history address is nonnegative")
    return (; helper, guard, guard_month, lag)
end

function unique_cell(cells, name)
    index = only(findall(c -> c["name"] == name, cells))
    return cells[index], index
end

function add_reports!(schedule, columns)
    quantities = schedule["quantities"]
    length(quantities) == columns && return
    length(quantities) == 20 && columns == 22 || error("Unexpected output contract")
    for name in ("lapse_wd_factor", "bonus_pp")
        cell, _ = unique_cell(schedule["month"]["cells"], name)
        push!(quantities, Dict("name" => name, "cell" => name,
                               "index" => length(quantities), "delay" => cell["delay"]))
    end
end

function schedule_fee!(schedule, fee)
    month = schedule["month"]
    get(month, "start", nothing) === nothing || error("Unsupported nonzero scheduling origin")
    producer, p_order = unique_cell(month["cells"], "premiums")
    consumer, c_order = unique_cell(month["cells"], "expenses")
    source_delay, dest_delay = producer["delay"], consumer["delay"]
    distance = dest_delay - source_delay + fee.lag
    distance >= 0 || error("The fee would read a future producer")
    distance > 0 || p_order < c_order || error("Same-tick producer is ordered after its consumer")
    producer["type"] == "f64" || error("Expected FP64 premium storage")
    previous_depth = producer["ring_depth"]
    previous_size = producer["ring_size"]
    depth = max(previous_depth, distance)
    size = max(previous_size, nextpow(2, depth + 1))
    producer["ring_depth"] = depth
    producer["ring_size"] = size
    return (; lag=fee.lag, source_delay, dest_delay, producer_order=p_order, consumer_order=c_order,
            distance, previous_depth, previous_size, depth, size)
end

function specialize_expenses(source, fee, plan)
    pattern = r"(?m)^@?[^\n]*function m_expenses\(ctx, k::K, t::Int64, u_pols_if::Float64\)::Float64\n.*?^end$"s
    block = only(collect(eachmatch(pattern, source))).match
    wrapper = Meta.parse(block)
    fn = wrapper.head === :macrocall ? last(wrapper.args) : wrapper
    fn.head === :function || error("Expected a prepared expense method")
    branch = only(filter(node -> node isa Expr && node.head === :if, fn.args[2].args))
    expected_guard = :(!h_is_active(ctx, t + 10, t))
    without_lines(branch.args[1]) == expected_guard || error("Prepared active guard has changed")
    result = last(statements(branch.args[3]))
    result.head === :return || error("Prepared active expense return has changed")
    history = :(h_premiums(ctx, t + $(plan.dest_delay - plan.source_delay), t - $(fee.lag)))
    rewritten = Expr(:if, fee.guard, :(fee_by_amount($history)), 0.0)
    value = only(result.args)
    result.args[1] = :(($value + $rewritten)::Float64)
    return replace(source, block => source_form(without_lines(fee.helper)) * "\n" *
                   source_form(without_lines(wrapper)); count=1), rewritten
end

# Restricted equivalence check against the prepared emitter's two-input
# FP64 multiply instruction. Richer helpers stay in the native route.
function prepared_expense!(schedule, fee, plan)
    expression = single_return(fee.helper, :(fee_by_amount(x::Float64)::Float64))
    expression isa Expr && expression.head === :call && length(expression.args) == 3 ||
        error("Prepared-equivalent expansion requires a literal times x")
    operator, rate, input = expression.args
    operator === :* && rate isa Float64 && isfinite(rate) && input === :x ||
        error("Prepared-equivalent expansion requires a finite Float64 literal times x")

    fp(op; fields...) = Dict{String,Any}("op" => op, "type" => "f64", "p" => "r",
                                         (String(name) => value for (name, value) in fields)...)
    integer(value) = Dict("op" => "const", "type" => "i64", "value" => value)
    month = Dict("op" => "month", "type" => "i64")
    past = Dict("op" => "sub", "type" => "i64", "a" => month, "b" => integer(fee.lag))
    history = fp("hist"; name="premiums", t=past, shift=plan.dest_delay - plan.source_delay)
    guard = Dict("op" => "ge", "type" => "bool", "a" => month, "b" => integer(fee.guard_month))
    amount = fp("mul"; a=fp("const"; value=rate), b=history)
    addition = fp("select"; c=guard, a=amount, b=fp("const"; value=0.0))
    cell, _ = unique_cell(schedule["month"]["cells"], "expenses")
    branch = only(cell["stmts"])
    branch["s"] == "if" || error("Prepared expense guard changed")
    result = last(branch["else"])
    result["s"] == "return" || error("Prepared expense return changed")
    result["x"] = fp("add"; a=result["x"], b=addition)
    return Expr(:if, fee.guard, :($rate * h_premiums(ctx, t + $(plan.dest_delay - plan.source_delay),
                                                   t - $(fee.lag))), 0.0)
end

function emit_json(path, record)
    tempfile, io = mktemp(dirname(path))
    try
        JSON.print(io, record)
        println(io)
        close(io)
        mv(tempfile, path; force=true)
    finally
        isopen(io) && close(io)
        isfile(tempfile) && rm(tempfile)
    end
end

function build(case, out, columns, matched)
    case in ("base-2", "amount2-2", "new1-2", "matched-amount2-2", "matched-new1-2") ||
        error("Unknown VA case $case")
    columns in (20, 22) || error("Only the pinned VA 20 or 22 output contracts are supported")
    pristine = joinpath(BACKEND, "schedule", "va.json")
    control = startswith(case, "matched-")
    prepared = control ? matched : pristine
    schedule = JSON.parsefile(prepared; dicttype=Dict{String,Any})
    cold = time_ns()
    if control && columns == 20
        resize!(schedule["quantities"], 20)
    end
    add_reports!(schedule, columns)
    variant = case == "amount2-2" ? "amount2" : case == "new1-2" ? "new1" : nothing
    fee_path = isnothing(variant) ? nothing :
        get(ENV, "POC5_JULIA_FEE_SOURCE", joinpath(@__DIR__, "models", variant * ".jl"))
    fee = isnothing(fee_path) ? nothing : bind_fee(fee_path)
    plan = isnothing(fee) ? nothing : schedule_fee!(schedule, fee)
    inline = get(ENV, "PILOT_GEN_INLINE", "all")
    inline in ("all", "auto") || error("Expected PILOT_GEN_INLINE=all or auto")
    lowering = get(ENV, "POC5_JULIA_LOWERING", "native")
    lowering in ("native", "prepared-equivalent") || error("Unknown authored fee lowering")
    rewrite_prepared = fee !== nothing && lowering == "prepared-equivalent"
    rewritten = rewrite_prepared ? prepared_expense!(schedule, fee, plan) : nothing
    source, meta = Gen.gen_module(schedule, "f64", Set{String}(), "GM", pristine)
    if fee !== nothing && !rewrite_prepared
        source, rewritten = specialize_expenses(source, fee, plan)
    end
    mkpath(out)
    generated = joinpath(out, "model_f64.jl")
    active_plan = joinpath(out, "layout-plan.json")
    write(generated, source)
    emit_json(active_plan, (; origin=prepared, revision=LOOP_REVISION,
                             prepared_sha256=digest(prepared), source_derived_edit=plan,
                             prepared_plan=schedule))
    fee === nothing || cp(fee_path, joinpath(out, "authored.jl"); force=true)
    fee === nothing || write(joinpath(out, "rewritten.jl.txt"), source_form(rewritten) * "\n")
    receipt = (; case, columns, provenance="prepared-layout edit bridge",
               loop_revision=LOOP_REVISION, julia=string(VERSION),
               generator_inline=inline, lowering,
               generation_seconds=(time_ns() - cold) / 1e9,
               original_schedule=digest(pristine), prepared_schedule=digest(prepared),
               plan_sha256=digest(active_plan), generated_sha256=digest(generated),
               authored_sha256=fee === nothing ? nothing : digest(fee_path),
               qdelay=[q["delay"] for q in schedule["quantities"]], metadata=meta)
    emit_json(joinpath(out, "manifest.json"), receipt)
    println(JSON.json(receipt))
end

function check_book_contract(data)
    original = normpath(joinpath(BACKEND, "..", "..", "round2", "va-inputs"))
    for filename in ("data.json", "refs.json")
        supplied = JSON.parsefile(joinpath(data, filename))
        expected = JSON.parsefile(joinpath(original, filename))
        supplied == expected || error("Input $filename does not match the prepared VA contract")
    end
    return nothing
end

function run_loaded(loaded, receipt, book, workers, data, out, artifact)
    model = Host.model_tuple(loaded)
    expected_columns = receipt["columns"]
    model.Q == expected_columns || error("Unexpected generated report field count")
    shipped = book == "shipped"
    count = Host.book_n(receipt["metadata"], book)
    count >= 1 || error("Empty VA book")
    df, dd, di = Host.layout_data(loaded, data, model.P)
    ord = nothing
    if workers > 1 && !shipped && get(ENV, "PILOT_CPU_SORT", "1") == "1"
        ctx = Loop.newctx(model, df, dd, di, model.P)
        horizons = [model.constants(RT.withtid(ctx, 1, row))[2] for row in 1:model.P]
        ord = sortperm(0:count-1; by=index -> -horizons[mod(index, model.P) + 1]) .- 1
    end
    project() = Loop.run_book(model, df, dd, di, count, workers; shipped, ord)
    begin_ns = time_ns()
    first = project()
    warmup_seconds = (time_ns() - begin_ns) / 1e9
    runs_s = Float64[]
    result = first
    if !shipped
        for _ in 1:parse(Int, get(ENV, "PILOT_REPS", "1"))
            t0 = time_ns()
            result = project()
            push!(runs_s, (time_ns() - t0) / 1e9)
            # Sorted work is dynamically partitioned between workers.
            isapprox(first[1], result[1]; atol=1e-6, rtol=1e-10) || error("Unstable totals")
        end
    end
    totals, values, discrete, errors = result
    errors.cnt == errors.flags == first[4].cnt == first[4].flags == 0 ||
        error("Prepared worker flagged cell $(errors.cell), policy $(errors.firstp)")
    all(isfinite, totals) && all(isfinite, values) || error("Nonfinite projection")
    mkpath(out)
    if shipped
        ids = read(joinpath(data, "data", "point_id.bin"))
        length(ids) == count * sizeof(Int64) || error("Wrong ID length")
        allunique(reinterpret(Int64, ids)) || error("Duplicate policy IDs")
        write(joinpath(out, "ids.bin"), ids)
        write(joinpath(out, "flags.bin"), zeros(Int64, count))
        write(joinpath(out, "discrete.bin"), discrete)
        write(joinpath(out, "values.bin"), values)
    else
        write(joinpath(out, "totals.bin"), totals)
    end
    paths = (shipped ? ("ids.bin", "flags.bin", "discrete.bin", "values.bin") : ("totals.bin",))
    println(JSON.json((; book, count, workers, pid=getpid(), columns=model.Q, warmup_seconds, runs_s,
                        generated_sha256=receipt["generated_sha256"],
                        plan_sha256=receipt["plan_sha256"], manifest_sha256=digest(joinpath(artifact, "manifest.json")),
                        output_sha256=Dict(path => digest(joinpath(out, path)) for path in paths),
                        slots=(model.NSLOT_F, model.NSLOT_D, model.NSLOT_I), flags=errors.flags,
                        generator_inline=receipt["generator_inline"],
                        cpu_sort=get(ENV, "PILOT_CPU_SORT", "1"), julia=string(VERSION))))
end

function load_artifact(artifact)
    receipt = JSON.parsefile(joinpath(artifact, "manifest.json"))
    generated = joinpath(artifact, "model_f64.jl")
    receipt["julia"] == string(VERSION) || error("Runtime version changed")
    receipt["generated_sha256"] == digest(generated) || error("Generated code changed")
    receipt["plan_sha256"] == digest(joinpath(artifact, "layout-plan.json")) || error("Prepared plan changed")
    if receipt["authored_sha256"] !== nothing
        receipt["authored_sha256"] == digest(joinpath(artifact, "authored.jl")) || error("Authored source changed")
    end
    return Host.load_model(Main, generated), receipt
end

function run(artifact, book, workers, data, out)
    check_book_contract(data)
    loaded, receipt = load_artifact(artifact)
    Base.invokelatest(run_loaded, loaded, receipt, book, workers, data, out, artifact)
end

function run_pair(artifact, workers, first_data, first_out, second_data, second_out)
    check_book_contract(first_data)
    check_book_contract(second_data)
    loaded, receipt = load_artifact(artifact)
    for (data, out) in ((first_data, first_out), (second_data, second_out))
        Base.invokelatest(run_loaded, loaded, receipt, "shipped", workers, data, out, artifact)
    end
end

action = popfirst!(ARGS)
if action == "build"
    case, out, columns, matched = ARGS
    build(case, out, parse(Int, columns), matched)
elseif action == "run"
    artifact, book, threads, data, out = ARGS
    workers = parse(Int, threads)
    workers == Threads.nthreads() || error("Worker count and Julia thread count differ")
    run(artifact, book, workers, data, out)
elseif action == "run-pair"
    artifact, threads, first_data, first_out, second_data, second_out = ARGS
    workers = parse(Int, threads)
    workers == Threads.nthreads() || error("Worker count and Julia thread count differ")
    run_pair(artifact, workers, first_data, first_out, second_data, second_out)
else
    error("Unknown prepared bridge action $action")
end
