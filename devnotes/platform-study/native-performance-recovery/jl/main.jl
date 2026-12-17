using SHA
include("NativeCells.jl")
include("changes.jl")
include("clock.jl")
include("loop.jl")
csv_mode() = !isempty(get(ENV, "POC7_CSV_ROOT", ""))
csv_mode() && include("csvbook.jl")

tsv(file) = [split(line, '\t') for line in readlines(file)]

function loadbook(m, overrides)
    refs = Dict(k => (ty == "int" ? parse(Int, v) : parse(Float64, v)) for (k,ty,v) in tsv("refs"))
    for (key, value) in overrides
        refs[key] = value
    end
    r = m.Refs((refs[String(k)] for k in fieldnames(m.Refs))...)
    data = csv_mode() ? CSVBook.load(m, ENV["POC7_CSV_ROOT"]) : binary_book(m)
    if hasproperty(data, :fund_sub_count)
        all(count -> 0 <= count <= size(data.fund_sub_ids, 2), data.fund_sub_count) ||
            error("unsupported subaccount width")
    end
    return data, r
end

function binary_book(m)
    schema = Dict(key => spec for (key,spec...) in tsv("schema"))
    extra = Dict(key => parse.(Float64, nums) for (key,nums...) in tsv("inline"))
    arrays = map(fieldnames(m.Data)) do k
        key = String(k)
        haskey(extra, key) && return extra[key]
        kind, ty, value, shape... = schema[key]
        kind == "scalar" && return parse(Int, value)
        T = Dict("float64" => Float64, "int64" => Int64)[ty]
        reshape(copy(reinterpret(T, read("data/$key.bin"))), parse.(Int, shape)...)
    end
    return m.Data(arrays...)
end

function build_model(source, edits, file; recursive=true)
    owner = Module(gensym(:Revision))
    Core.eval(owner, :(const NativeCells = $NativeCells))
    Core.eval(owner, :(const RECURSIVE = $recursive))
    Core.eval(owner, :(const EDITS = $(QuoteNode(Meta.parseall(edits; filename="revision.jl")))))
    return Base.include_string(owner, source, file)
end

function make_report(m, continuous, discrete)
    writes = Expr[]
    for (target, columns) in ((:values, continuous), (:discrete, discrete))
        for (index, col) in enumerate(columns)
            name, extra... = col
            args = map(extra) do a
                key = tryparse(Int, a)
                isnothing(key) ? :(p.assumptions.$(Symbol(a))) : key
            end
            push!(writes, :(@inbounds $target[t + 1, $index, i] = $(Symbol(name))(p, t, $(args...))))
        end
    end
    return quote
        function report!(p, values, discrete, ids, i, row)
            NativeCells.reset!(p, row)
            ids[i] = point_id(p)
            h = proj_len(p)
            0 <= h <= size(values, 1) || error("invalid projection length $h")
            for t in 0:h-1
                $(writes...)
            end
            return nothing
        end
    end
end

function verify(f, p, months, policies, q, d, output)
    if isdir("baseline")
        csv_mode() && error("binary baseline not supported in CSV mode")
        # Run both books through the same loaded function and policy caches.
        changed = p.data
        arrays = map(fieldnames(typeof(changed))) do k
            original = getproperty(changed,k)
            file = joinpath("baseline",string(k,".bin"))
            isfile(file) || return original
            reshape(copy(reinterpret(eltype(original),read(file))),size(original))
        end
        p.data = typeof(changed)(arrays...)
        verify_book(f,p,months,policies,q,d,joinpath(dirname(output),"baseline"))
        p.data = changed
    end
    verify_book(f,p,months,policies,q,d,output)
end

function verify_book(f, p, months, policies, q, d, output)
    values = zeros(months, q, policies)
    discrete = zeros(Int64, months, d, policies)
    ids = zeros(Int64, policies)
    for i in 1:policies
        f(p, values, discrete, ids, i, i - 1)
    end
    all(isfinite, values) || error("nonfinite report")
    allunique(ids) || error("duplicate IDs")
    mkpath(output)
    for (name, data) in pairs((; ids, flags=zeros(Int64, policies), discrete, values))
        write(joinpath(output, "$name.bin"), data)
    end
    println("verified Julia report emitted ", output)
end

function cyclic!(f, workers, months, q, n, policies)
    count = length(workers)
    partials = zeros(months, q, count)
    Threads.@threads :static for worker in 1:count
        values = zeros(months, q, 1)
        discrete = zeros(Int64, months, 0, 1)
        ids = zeros(Int64, 1)
        for i in fld((worker - 1) * policies, count):fld(worker * policies, count)-1
            fill!(values, 0.0)
            f(workers[worker], values, discrete, ids, 1, mod(i, n))
            @views partials[:, :, worker] .+= values[:, :, 1]
        end
    end
    return dropdims(sum(partials; dims=3); dims=3)
end

function timing(f, make_policy, months, q, n, policies, output, mode, identity)
    workers = [make_policy() for _ in 1:Threads.nthreads()]
    args = (f, workers, months, q, n, policies)
    first = @timed cyclic!(args...)
    warm = [@timed(cyclic!(args...)) for _ in 1:(mode == "recursive" ? 3 : 1)]
    all(isfinite, first.value) && all(pass -> first.value == pass.value, warm) || error("unstable totals")
    mkpath(dirname(output))
    write(output, first.value)
    println("{\"runs_s\":[", join(map(x -> x.time, warm), ','),
            "],\"warmup_s\":", first.time, ",\"compile_s\":", first.compile_time,
            ",\"warm_allocated_bytes\":[", join(map(x -> x.bytes, warm), ','),
            "],\"policies\":", policies, ",\"columns\":", q, ",\"workers\":", length(workers),
            ",\"artifact_sha256\":\"", identity, "\",\"output_sha256\":\"",
            bytes2hex(sha256(read(output))), "\",\"flags\":0}")
end

function run(action, selected, mode, product, dest, extra...)
    mode in ("recursive", "cpu") || error("unsupported mode: $mode")
    options = filter(x -> x[3] == selected, jobs(product))
    if isempty(options) && product == "va" && endswith(selected, "-3")
        options = filter(x -> x[3] == chop(selected; tail=2) * "-2", jobs(product))
    end
    case, _, _, overrides = only(options)
    file = "models/$product.jl"
    source = read(file, String)
    override = "models/override.jl"
    edits = isfile(override) ? read(override, String) : revision(product, source, case)
    m = build_model(source, edits, file; recursive=mode == "recursive")
    Base.invokelatest(execute, m, action, mode, product, dest, source, edits, extra, overrides)
end

function show_query(m, data, assumptions, row, name, keys, months, revision)
    haskey(m.DEFINITIONS, name) || error("unknown Cell $name")
    length(keys) == length(m.DEFINITIONS[name].keys) || error("wrong number of keys for $name")
    counts = NativeCells.Counters(0, 0)
    policy = NativeCells.Policy(data, assumptions, row, m.SCALAR_COUNTS, m.INDEXED_COUNTS, months; counters=counts)
    cell = getfield(m, name)
    first = cell(policy, keys...)
    first_hits, first_misses = counts.hits, counts.misses
    second = cell(policy, keys...)
    isequal(first, second) || error("repeating $name returned a different value")
    counts.hits - first_hits == 1 && counts.misses == first_misses || error("expected a cached repeat of $name")
    println((; revision, row, name, keys, value=first, first_hits, first_misses,
              repeat_hits=counts.hits-first_hits, repeat_misses=counts.misses-first_misses))
end

function execute(m, action, mode, product, dest, source, edits, extra, overrides)
    months, count = parse.(Int, readlines("shape"))
    data, assumptions = loadbook(m, overrides)
    csv_mode() && (count = length(data.point_id))
    if action == "query"
        mode == "recursive" || error("query requires recursive mode")
        row, name = parse(Int, dest), Symbol(first(extra))
        0 <= row < count || error("invalid policy row $row")
        keys = parse.(Int, Base.tail(extra))
        show_query(m, data, assumptions, row, name, keys, months, "original")
        change = get(ENV, "POC5_JULIA_ASSUME", "")
        if !isempty(change)
            key, text = split(change, '='; limit=2)
            value = parse(fieldtype(m.Refs, Symbol(key)), text)
            isfinite(value) || error("nonfinite assumption $key")
            data, assumptions = loadbook(m, merge(overrides, Dict(key => value)))
            show_query(m, data, assumptions, row, name, keys, months, key)
        end
        return
    end
    reporting = action == "verify"
    report_to_disk = reporting || action == "verify-bench"
    continuous = tsv("outputs")
    columns = reporting ? length(continuous) + (product == "va" ? 2 : 0) : parse(Int, last(extra))
    allowed = product == "va" ? (20, 22) : (length(continuous),)
    columns in allowed || error("unexpected report column count $columns for $product; expected $allowed")
    if product == "va" && columns == 22
        append!(continuous, [["lapse_wd_factor"], ["bonus_pp"]])
    end
    discrete = reporting ? tsv("discrete") : []
    if mode == "recursive"
        code = make_report(m, continuous, discrete)
        make_policy = () -> NativeCells.Policy(data, assumptions, 0, m.SCALAR_COUNTS, m.INDEXED_COUNTS, months)
    else
        code, make_policy = scheduled_report(m, continuous, discrete, data, assumptions, months)
    end
    native = sprint(show, Base.remove_linenums!(deepcopy(code)))
    planner = mode == "cpu" ? join(read.(["loop.jl", "clock.jl"], String)) : ""
    csv_mode() && (planner *= read(joinpath(@__DIR__, "csvbook.jl"), String))
    identity = bytes2hex(sha256(join((source, edits, native, read("NativeCells.jl", String),
                                      read("main.jl", String), planner), '\0')))
    if haskey(ENV, "POC5_JULIA_ARTIFACTS")
        write_artifacts(ENV["POC5_JULIA_ARTIFACTS"], edits, native, identity)
    end
    Core.eval(m, code)
    f = Base.invokelatest(getfield, m, :report!)
    if mode == "cpu"
        audited = length(m.DEFINITIONS)
        any(name -> isdefined(m, name), keys(m.DEFINITIONS)) &&
            error("scheduled build contains an original demand Cell")
        plan = Base.invokelatest(getfield, m, :SCHEDULE_PLAN)
        if report_to_disk
            println("{\"demand_cell_methods\":0,\"cells_audited\":", audited,
                    ",\"scheduled_instances\":", length(plan),
                    ",\"artifact_sha256\":\"", identity, "\"}")
        end
    end
    if report_to_disk
        Base.invokelatest(verify, f, make_policy(), months, count, length(continuous), length(discrete), dest)
    else
        policies = parse(Int, first(extra))
        policies > 0 || error("empty timing book")
        if action == "profile"
            include("profile.jl")
            profile = Base.invokelatest(getfield, @__MODULE__, :profile_case)
            Base.invokelatest(profile, m, f, make_policy, months, length(continuous),
                              count, policies, dest, mode, identity)
        else
            Base.invokelatest(timing, f, make_policy, months, length(continuous), count, policies, dest, mode, identity)
        end
    end
end

function write_artifacts(dest, edits, native, identity)
    mkpath(dest)
    write(joinpath(dest, "revision.jl"), edits)
    write(joinpath(dest, "report.jl"), native)
    write(joinpath(dest, "artifact.sha256"), identity * "\n")
    # Full manifest includes inputs, while the artifact digest intentionally
    # excludes them so alternate books can prove executable identity.
    cp("inputs.sha256", joinpath(dest, "inputs.sha256"); force=true)
end

if abspath(PROGRAM_FILE) == @__FILE__
    run(ARGS...)
end
