using JSON
using Profile
include("NativeCells.jl")
using .NativeCells
include("revise.jl")
include("FastMonth.jl")

# Binary data and JSON here are the published test book interface. The live
# compiler only consumes the model's native methods and Julia expressions.
struct Book
    dir::String
    metadata::Dict
    assumptions::Dict
    table_schema::Dict
    policy_metadata::Vector
end

function book(dir, supplement=nothing)
    fixture(name) = JSON.parsefile(joinpath(dir, name * ".json"); dicttype=Dict{String,Any})
    raw = fixture("refs")["refs"]
    values = Dict(k => (v["kind"] == "float" ? parse(Float64, v["value"]) : v["value"]) for (k,v) in raw)
    schema = fixture("data")
    metadata = []
    if supplement !== nothing
        extra = JSON.parsefile(supplement; dicttype=Dict{String,Any})
        merge!(values, extra["assumptions"])
        for (name, data) in extra["numeric"]
            schema[name] = Dict("kind" => "inline", "values" => data)
        end
        metadata = extra["policy_metadata"]
    end
    return Book(dir, fixture("results"), values, schema, metadata)
end

function typed_assumptions(model, inputs)
    R = model.Refs
    return R((convert(fieldtype(R, i), inputs.assumptions[String(name)])
               for (i, name) in enumerate(fieldnames(R)))...)
end

function typed_data(model, inputs)
    fields = map(fieldnames(model.Data)) do name
        meta = inputs.table_schema[String(name)]
        meta["kind"] == "scalar" && return meta["value"]
        meta["kind"] == "inline" && return Float64.(meta["values"])
        dtype = meta["dtype"] == "float64" ? Float64 : Int64
        data = read(joinpath(inputs.dir, "data", String(name) * ".bin"))
        return reshape(copy(reinterpret(dtype, data)), Tuple(Int.(meta["shape"])))
    end
    return model.Data(fields...)
end

function roots(model, inputs)
    spec = inputs.metadata
    calls = get(spec, "calls", Dict())
    roots = map(spec["quantities"]) do q
        name, extra... = get(calls, q, [q])
        keys = [a isa Int ? a : inputs.assumptions[a] for a in extra]
        NativeCells.Key(model.CELL_IDS[name], 0, keys...)
    end
    return NativeCells.Key(model.CELL_IDS["proj_len"]), roots
end

function load_model(source, path)
    container = Module(:NativeActuarialModel)
    Core.eval(container, :(const NativeCells = $NativeCells))
    return Base.include_string(container, source, path)
end

emit(value) = (println(JSON.json(value)); flush(stdout))
elapsed(start) = (time_ns() - start) / 1e9

function compile_report(model, seconds)
    edges = Dict{String,Int}()
    for (_, _, kind) in model.NATIVE_DEPENDENCIES[]
        edges[kind] = get(edges, kind, 0) + 1
    end
    emit(Dict("step"=>"registration", "seconds"=>seconds, "analysis_s"=>model.NATIVE_ANALYSIS_NS / 1e9,
              "generation_s"=>model.NATIVE_GENERATION_NS / 1e9, "cells"=>length(model.CELL_IDS), "edges"=>edges))
end

function run_projection(model, inputs, request, compiled=nothing)
    start = time_ns()
    data, assumptions = typed_data(model, inputs), typed_assumptions(model, inputs)
    load_s = elapsed(start)
    length_key, output_keys = roots(model, inputs)
    spec = inputs.metadata
    book_name = request["book"]
    shipped = book_name == "shipped"
    policies = Int(spec["points"])
    n = shipped ? policies : book_name == "timing" ? Int(spec["timing_policies"]) : parse(Int, book_name)
    months, count = Int(spec["T"]), length(output_keys)
    workers = Int(request["workers"])
    dense = get(request, "densecache", get(request, "denseCache", true)) ? months : 0
    planning = @timed if request["mode"] == "replay"
        trace_policy = NativeCells.Policy(data, assumptions, 0; months=dense, cells=length(model.CELL_IDS))
        map(0:policies-1) do row
            NativeCells.reset!(trace_policy, row)
            NativeCells.record!(trace_policy, model, length_key, output_keys, months)
        end
    else
        NativeCells.Plan[]
    end
    plans = planning.value
    plan_s = planning.time
    fallback = Threads.Atomic{Int}(0)

    function projection()
        parts = [zeros(months, count) for _ in 1:workers]
        series = zeros(months, count, shipped ? n : 0)
        Threads.@threads :static for w in 1:workers
            policy = NativeCells.Policy(data, assumptions, 0;
                months=request["mode"] == "recursive" ? dense : 0, cells=length(model.CELL_IDS))
            loop_policy = if compiled isa FastMonthProgram
                fast_workspace(compiled)
            elseif compiled !== nothing
                recursive_counts = request["mode"] == "native-recursive" ? model.RECURSIVE_COUNTS : nothing
                NativeCells.LoopPolicy(data, assumptions, 0, model.LOOP_SIZES; recursive_counts, months)
            end
            buffer = zeros(months, count)
            for position in w:workers:n
                row = mod(position - 1, policies)
                if compiled isa FastMonthProgram
                    destination = shipped ? view(series, :, :, position) : parts[w]
                    fast_project!(compiled, destination, loop_policy, data, assumptions, row, position, Val(!shipped))
                    continue
                end
                NativeCells.reset!(policy, row)
                fill!(buffer, 0.0)
                plan = isempty(plans) ? nothing : plans[row + 1]
                replayed = false
                if compiled !== nothing
                    NativeCells.reset!(loop_policy, row)
                    try
                        compiled(buffer, loop_policy)
                        replayed = true
                    catch error
                        error isa NativeCells.LoopOverlap || rethrow()
                        Threads.atomic_add!(fallback, 1)
                        fill!(buffer, 0.0)
                    end
                elseif plan !== nothing
                    try
                        NativeCells.replay!(buffer, policy, model.dispatch, plan)
                        replayed = true
                    catch error
                        error isa NativeCells.Replan || rethrow()
                        Threads.atomic_add!(fallback, 1)
                        NativeCells.reset!(policy, row)
                        fill!(buffer, 0.0)
                    end
                end
                if !replayed
                    horizon = Int(model.query(policy, length_key))
                    0 <= horizon <= months || error("Invalid projection horizon $horizon")
                    for t in 0:horizon-1, (q, root) in enumerate(output_keys)
                        buffer[t + 1, q] = model.query(policy, NativeCells.Key(root.id, t, root.b, root.c))
                    end
                end
                if shipped
                    @views series[:, :, position] .= buffer
                else
                    parts[w] .+= buffer
                end
            end
        end
        return shipped ? series : reduce(+, parts)
    end

    cold = @timed projection()
    warm = [(@timed projection()).time for _ in 1:Int(request["reps"])]
    if get(request, "profile", false)
        Profile.clear()
        Profile.@profile projection()
        Profile.print(; format=:flat, mincount=3, sortedby=:count)
    end
    write(request["output"], cold.value)
    max_slots = maximum(p -> p.slots, plans; init=0)
    plan_steps = sum(p -> length(p.steps), plans; init=0)
    emit(Dict("step"=>"run", "Policies"=>n, "Mode"=>request["mode"], "Workers"=>workers,
              "DataSeconds"=>load_s, "PlanSeconds"=>plan_s, "PlanCompileSeconds"=>planning.compile_time, "ColdSeconds"=>cold.time,
              "ColdCompileSeconds"=>cold.compile_time, "WarmSeconds"=>warm, "BestPoliciesPerSecond"=>n/minimum(warm),
              "Fallbacks"=>fallback[], "PeakRamBytes"=>Sys.maxrss(), "MaxPlanSlots"=>max_slots, "PlanSteps"=>plan_steps,
              "PlanReads"=>sum(p -> length(p.reads), plans; init=0)))
end

function session(model, text, inputs, path, mode)
    assumptions, data = typed_assumptions(model, inputs), typed_data(model, inputs)
    policies = Dict{Int, NativeCells.Policy}()
    plans = Dict{Int, NativeCells.Plan}()
    program = nothing
    direct = mode in ("loop", "static", "fast", "native-recursive")
    months = Int(inputs.metadata["T"])
    for line in eachline(stdin)
        start = time_ns()
        try
            request = JSON.parse(line; dicttype=Dict{String,Any})
            action = request["command"]
            if action in ("cell", "project", "metadata", "series")
                row = Int(request["policy"])
                0 <= row < inputs.metadata["points"] || error("Policy row out of range")
                if action == "metadata"
                    emit(Dict("step"=>action, "value"=>inputs.policy_metadata[row + 1]))
                elseif action in ("cell", "series")
                    policy = get!(() -> Base.invokelatest(NativeCells.Policy, data, assumptions, row), policies, row)
                    name = request["cell"]
                    haskey(Base.invokelatest(getfield, model, :CELL_IDS), name) || error("Unknown Cell $name")
                    cell = Base.invokelatest(getfield, model, Symbol(name))
                    keys = Int.(request["args"])
                    result = @timed if action == "cell"
                        Base.invokelatest(cell, policy, keys...)
                    else
                        first, count = Int(request["start"]), Int(request["count"])
                        0 <= first <= months - count && count >= 0 || error("Invalid series interval")
                        [Base.invokelatest(cell, policy, t, keys...) for t in first:first+count-1]
                    end
                    emit(Dict("step"=>action, "value"=>result.value, "seconds"=>elapsed(start), "compile_s"=>result.compile_time))
                else
                    result = @timed if direct
                        cached = program !== nothing
                        lowering_started = time_ns()
                        if !cached
                            program = Base.invokelatest(compile_projection, model, text, path, inputs, mode; report=false)
                        end
                        lowering = cached ? 0.0 : elapsed(lowering_started)
                        values = Base.invokelatest(project_compiled_one, program, model, data, assumptions, row, inputs, months, request, mode)
                        merge(values, Dict("plan_reused"=>cached, "plan_s"=>lowering, "replanned"=>false))
                    else
                        Base.invokelatest(project_one, model, data, assumptions, row, inputs, months, plans, request)
                    end
                    emit(merge(result.value, Dict("step"=>action, "seconds"=>elapsed(start), "compile_s"=>result.compile_time)))
                end
            elseif action == "inspect"
                result = Base.invokelatest(typed_cell_report, model, data, assumptions, request["cell"], length(request["args"]))
                emit(result)
            elseif action == "assumption"
                name = request["name"]
                old = get(inputs.assumptions, name, nothing)
                old isa Real && !(old isa Bool) || error("Unknown numeric assumption $name")
                value = convert(typeof(old), request["value"])
                isfinite(value) || error("Assumptions must be finite")
                inputs.assumptions[name] = value
                assumptions = Base.invokelatest(typed_assumptions, model, inputs)
                empty!(policies)
                emit(Dict("step"=>action, "seconds"=>elapsed(start)))
            elseif action == "reload"
                revised = get(request, "source") do
                    read(path, String)
                end
                replacement, changed, dependencies, layout = Base.invokelatest(revise_model, model, text, revised, path)
                if layout
                    data = Base.invokelatest(typed_data, replacement, inputs)
                    assumptions = Base.invokelatest(typed_assumptions, replacement, inputs)
                end
                model, text = replacement, revised
                empty!(policies)
                if dependencies || layout || (mode == "fast" && changed > 0)
                    empty!(plans)
                    program = nothing
                end
                emit(Dict("step"=>action, "seconds"=>elapsed(start), "changed_cells"=>changed,
                          "dependency_change"=>dependencies, "layout_change"=>layout))
            else
                error("Unknown session command $action")
            end
        catch err
            emit(Dict("error"=>sprint(showerror, err)))
        end
    end
end

function typed_cell_report(model, data, assumptions, name, arity)
    body = getfield(model, Symbol(:body_, name))
    policy_type = typeof(NativeCells.Policy(data, assumptions, 0))
    code, result = only(Base.code_typed(body, Tuple{policy_type, ntuple(_ -> Int, arity)...}; optimize=true))
    edges = [(callee, relation) for (caller, callee, relation) in model.NATIVE_DEPENDENCIES[] if caller == Symbol(name)]
    return Dict("step"=>"inspect", "inferred_return"=>string(result), "ir_statements"=>length(code.code), "edges"=>edges)
end

function project_one(model, data, assumptions, row, inputs, months, plans, request)
    policy = NativeCells.Policy(data, assumptions, row; months, cells=length(model.CELL_IDS))
    horizon, keys = roots(model, inputs)
    out = zeros(months, length(keys))
    reused = haskey(plans, row)
    fallback = false
    plan_s = 0.0
    for attempt in 1:2
        if !haskey(plans, row)
            start = time_ns()
            plans[row] = NativeCells.record!(policy, model, horizon, keys, months)
            plan_s += elapsed(start)
            NativeCells.reset!(policy, row)
        end
        try
            NativeCells.replay!(out, policy, model.dispatch, plans[row])
            break
        catch err
            # An old calculation can become unreachable after an assumption edit.
            # Recording again checks the active calculation and propagates its errors.
            retryable = err isa Union{NativeCells.Replan,ArgumentError,BoundsError,DivideError,DomainError,ErrorException,OverflowError}
            (retryable && attempt == 1) || rethrow()
            fallback = true
            delete!(plans, row)
            NativeCells.reset!(policy, row)
            fill!(out, 0.0)
        end
    end
    q = findfirst(==(request["cell"]), inputs.metadata["quantities"])
    return Dict("value"=>out[Int(request["month"]) + 1, q], "plan_reused"=>reused && !fallback,
                "replanned"=>fallback, "plan_s"=>plan_s)
end

function project_compiled_one(program, model, data, assumptions, row, inputs, months, request, mode)
    names = inputs.metadata["quantities"]
    q = findfirst(==(request["cell"]), names)
    q === nothing && error("Unknown projection quantity")
    out = zeros(months, length(names))
    if program isa FastMonthProgram
        fast_project!(program, out, fast_workspace(program), data, assumptions, row, 1)
    else
        recursive_counts = mode == "native-recursive" ? model.RECURSIVE_COUNTS : nothing
        policy = NativeCells.LoopPolicy(data, assumptions, row, model.LOOP_SIZES; recursive_counts, months)
        program(out, policy)
    end
    return Dict("value"=>out[Int(request["month"]) + 1, q])
end

function month_schedule(model, inputs, probes; report=true)
    start = time_ns()
    probes.metadata["quantities"] == inputs.metadata["quantities"] || error("Calibration and production output quantities differ")
    data, assumptions = typed_data(model, probes), typed_assumptions(model, probes)
    length_key, output_keys = roots(model, probes)
    spec = probes.metadata
    measured = @timed NativeCells.temporal_schedule(model, data, assumptions, length_key, output_keys,
                                                    Int(spec["T"]), Int(spec["points"]))
    schedule = measured.value
    report && emit(Dict("step"=>"static_schedule", "seconds"=>elapsed(start), "instances"=>length(schedule.order),
              "discovery_s"=>measured.time, "discovery_jit_s"=>measured.compile_time,
              "state"=>count(x -> x.state, schedule.order), "flush"=>schedule.flush,
              "warm"=>count(x -> x.state && x.depth > 0, schedule.order),
              "history"=>maximum(x -> x.depth, schedule.order)))
    return schedule
end

function compile_projection(model, text, path, inputs, mode; report=true, probes=inputs)
    mode == "fast" && return compile_fast(model, text, path, inputs; probes, report)
    mode in ("loop", "static", "native-recursive") || return nothing
    schedule = mode == "static" ? month_schedule(model, inputs, probes; report) : nothing
    start = time_ns()
    Core.eval(model, NativeCells.month_program(model, inputs, schedule; warm=mode != "native-recursive"))
    report && emit(Dict("step"=>"loop_generation", "seconds"=>elapsed(start), "typed_slots"=>sum(model.LOOP_SIZES)))
    return Base.invokelatest(getfield, model, :compiled_project!)
end

include("artifact.jl")

function entry(action, request)
    action == "build" && return build_image(request)
    action == "artifact" && return reload_image(request)
    if action in ("gpu-build", "gpu", "gpu-check-cpu")
        include("gpu.jl")
        request["action"] = action
        return Base.invokelatest(Base.invokelatest(getfield, @__MODULE__, :gpu_entry), request)
    end
    inputs = book(request["inputs"], get(request, "supplement", nothing))
    path = request["source"]
    start = time_ns()
    text = read(path, String)
    model = load_model(text, path)
    Base.invokelatest(compile_report, model, elapsed(start))
    if action == "session"
        Base.invokelatest(session, model, text, inputs, path, request["mode"])
    else
        probes = haskey(request, "probeInputs") ? book(request["probeInputs"], get(request, "probeSupplement", nothing)) : inputs
        program = Base.invokelatest(compile_projection, model, text, path, inputs, request["mode"]; probes)
        if action == "compare"
            recursive = merge(request, Dict("mode"=>"recursive", "output"=>request["recursiveOutput"]))
            Base.invokelatest(run_projection, model, inputs, recursive)
        end
        Base.invokelatest(run_projection, model, inputs, request, program)
    end
end

if abspath(PROGRAM_FILE) == @__FILE__
    entry(only(ARGS), JSON.parse(readline(stdin); dicttype=Dict{String,Any}))
end
