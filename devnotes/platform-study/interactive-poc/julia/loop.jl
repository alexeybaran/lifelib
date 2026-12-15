using JSON
const BACKEND = ARGS[1]
const BUILD = ARGS[2]
const INPUTS = ARGS[3]
const PREC = ARGS[4]
const BOOK = ARGS[5]
const WORKERS = parse(Int, ARGS[6])
const OUT = ARGS[7]
const MODE = ARGS[8]
const REPS = parse(Int, get(ENV, "PILOT_REPS", "3"))

for file in ("runtime.jl", "gen.jl", "host.jl", "loop.jl")
    include(joinpath(BACKEND, "src", file))
end

function runtime_helpers(prec)
    ftype = prec == "f32" ? "Float32" : "Float64"
    """
    @inline poc_float(x) = $ftype(x)
    @inline poc_truth(x) = !iszero(x)
    @inline poc_int(x) = trunc(Int, x)
    @inline poc_div(c, a, b) = fdiv_checked(c, poc_float(a), poc_float(b))
    @inline poc_fld(c, a::Integer, b::Integer) = ifloordiv(c, Int(a), Int(b))
    @inline poc_fld(c, a, b) = ffloordiv(c, poc_float(a), poc_float(b))
    @inline poc_mod(c, a::Integer, b::Integer) = imod_py(c, Int(a), Int(b))
    @inline poc_mod(c, a, b) = fmod_py(c, poc_float(a), poc_float(b))
    @inline poc_pow(c, a::Integer, b::Integer) = ipow(c, Int(a), Int(b))
    @inline poc_pow(c, a, b) = pypow(c, poc_float(a), poc_float(b))
    """
end

function generate(schedule)
    src, meta = Gen.gen_module(schedule, PREC, Set{String}(), "GM", joinpath(BUILD, "live-model"))
    src = replace(src, "module GM\nusing ..RT\n" => "module GM\nusing ..RT\n" * runtime_helpers(PREC); count=1)
    return src, meta
end

function run_loop(gm, meta, host=Host, loop=Loop, rt=RT)
    start = time_ns()
    M = host.model_tuple(gm)
    n = host.book_n(meta, BOOK)
    df, dd, di = host.layout_data(gm, INPUTS, gm.P)
    load_s = (time_ns() - start) / 1e9
    shipped = BOOK == "shipped"
    ord = nothing
    if WORKERS > 1 && !shipped
        ctx = loop.newctx(M, df, dd, di, gm.P)
        horizon = [M.constants(rt.withtid(ctx, 1, row))[2] for row in 1:gm.P]
        ord = sortperm(0:n-1; by=policy -> -horizon[mod(policy, gm.P) + 1]) .- 1
    end
    project() = loop.run_book(M, df, dd, di, n, WORKERS; shipped, ord)
    cold = @timed project()
    warm = [(@timed project()).time for _ in 1:REPS]
    tot, pp, disc, err = cold.value
    path = host.out_path(meta, BOOK, OUT)
    if shipped
        write(path, pp)
        write(joinpath(OUT, "discrete_shipped.bin"), disc)
    else
        host.write_totals(path, tot)
    end
    err.cnt == 0 || error("Policy failures: $(err.cnt), flags: $(err.flags)")
    return Dict("policies" => n, "data_loading_s" => load_s, "cold_s" => cold.time,
                "cold_compile_s" => cold.compile_time, "cold_recompile_s" => cold.recompile_time,
                "runs_s" => warm, "best_s" => minimum(warm), "out" => path,
                "policies_per_s" => n / minimum(warm))
end

function evaluate_model(src)
    container = Module(:Loaded)
    Core.eval(container, :(const RT = $RT))
    Base.include_string(container, src, joinpath(BUILD, "live-model"))
    return Base.invokelatest(getfield, container, :GM)
end

include("artifact.jl")

function live_session()
    compiled = Dict{String,Tuple{Module,Dict}}()
    for line in eachline(stdin)
        try
            request = JSON.parse(line; dicttype=Dict{String,Any})
            id = request["revision"]
            reused = haskey(compiled, id)
            generation_s = 0.0
            load_s = 0.0
            gm, meta = get!(compiled, id) do
                t = time_ns()
                src, meta = generate(request["schedule"])
                generation_s = (time_ns() - t) / 1e9
                t = time_ns()
                gm = evaluate_model(src)
                load_s = (time_ns() - t) / 1e9
                gm, meta
            end
            result = Base.invokelatest(run_loop, gm, meta)
            result["reused_model"] = reused
            result["generate_s"] = generation_s
            result["model_loading_s"] = load_s
            println(JSON.json(result))
        catch err
            println(JSON.json(Dict("error" => sprint(showerror, err))))
        end
        flush(stdout)
    end
end

function main()
    if MODE == "session"
        live_session()
        return
    elseif MODE == "artifact"
        println(JSON.json(reload_image()))
        return
    end
    start = time_ns()
    src, meta = generate(JSON.parse(read(stdin, String); dicttype=Dict{String,Any}))
    generation_s = (time_ns() - start) / 1e9
    if MODE == "generate"
        result = build_image(src, meta)
    else
        start = time_ns()
        gm = evaluate_model(src)
        load_s = (time_ns() - start) / 1e9
        if MODE in ("gpu", "gpu-build")
            include("gpu_run.jl")
            result = Base.invokelatest() do
                MODE == "gpu" ? run_gpu(gm, meta) : PTX.compile_ptx(gm, GPU, Host; cubin=false)
            end
        else
            result = Base.invokelatest(run_loop, gm, meta)
        end
        result["model_loading_s"] = load_s
    end
    result["generate_s"] = generation_s
    println(JSON.json(result))
end

main()
