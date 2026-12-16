# The common commands (BACKEND-TASK section 4); run.sh starts Julia on this file. One JSON object on the last
# line of stdout; everything else goes to stderr. Loop commands do not load CUDA.jl.
const SRC = @__DIR__
const HERE = normpath(joinpath(SRC, ".."))
const BACK = normpath(joinpath(HERE, ".."))
const BUILD = get(ENV, "PILOT_BUILD_DIR", joinpath(HERE, "build"))
const REPS = parse(Int, get(ENV, "PILOT_REPS", "3"))

using JSON
include(joinpath(SRC, "runtime.jl")); include(joinpath(SRC, "gen.jl")); include(joinpath(SRC, "host.jl"))
include(joinpath(SRC, "loop.jl")); include(joinpath(SRC, "nested.jl"))
using .RT, .Host, .Loop, .Nested

schedule_path(model) = joinpath(BACK, "schedule", "$model.json")
"A model with nested item levels (DV01 at 1 bp or 25 bp): its schedule has `levels`."
is_nested(model) = isfile(schedule_path(model)) && occursin("\"levels\"", read(schedule_path(model), String))
toolchain() = "Julia $(VERSION) (LLVM $(Base.libllvm_version)), JIT; FMA contraction as Julia's default: none (Julia emits no fused multiply-add without muladd/@fastmath), no fast-math"
checkprec(p) = p in ("f64", "f32", "mixed") || error("PREC must be f64, f32 or mixed")

function emit(d)
    redirect_stdout(stdout)
    println(stdout, JSON.json(d)); flush(stdout)
end

"""The declared double set for the mixed build: PILOT_DOUBLE (comma-separated) if set, else double.json in this
folder for the model if it has an entry (DV01: found by this back end), else the schedule's precision.double."""
function double_set(modelname)
    haskey(ENV, "PILOT_DOUBLE") && return [x for x in split(ENV["PILOT_DOUBLE"], ",") if !isempty(x)]
    f = joinpath(HERE, "double.json")
    if isfile(f)
        d = JSON.parsefile(f)
        haskey(d, modelname) && return String.(d[modelname]["double"])
    end
    return nothing
end

"Generate and load the model for PREC, using the source cache unless in-memory compilation is requested."
function model(modelname, prec)
    checkprec(prec)
    is_nested(modelname) && error("internal: a nested model goes through nested_model")
    if get(ENV, "PILOT_IN_MEMORY", "0") == "1"
        return Host.compile_model(Gen, schedule_path(modelname), prec)
    end
    path, meta, gs = Host.generate(Gen, schedule_path(modelname), prec, joinpath(BUILD, modelname))
    t = time_ns()
    GM = Host.load_model(Main, path)
    return GM, meta, gs, (time_ns() - t) / 1e9
end

# ---------------------------------------------------------------------------------------------------- data
"""The prepared data of a single-level model: PILOT_DATA (a folder, or `legacy` for the old prepared folder the
schedule names), else the folder `./run.sh data-prep MODEL OUT` recorded in build/data_<model>.path."""
function data_dir(m, meta)
    d = get(ENV, "PILOT_DATA", "")
    d == "legacy" && return meta["inputs_dir"]
    isempty(d) || return d
    p = joinpath(BUILD, "data_$m.path")
    isfile(p) || error("no prepared data for $m: run ./run.sh data-prep $m OUT first (or PILOT_DATA=legacy for the old prepared folder)")
    return strip(read(p, String))
end

function data_prep(m, out)
    m in ("myga", "ulsg", "va") || is_nested(m) || error("data-prep: MODEL must be myga, ulsg, va, dv01 or dv01_25bp")
    include(joinpath(SRC, "dataprep.jl"))
    out = abspath(out)
    if is_nested(m)
        # the pilot's original DV01 inputs (esg_P, shock_key_months): PILOT_DV01_SHIPPED or round2/pilot-inputs/dv01
        shipped = get(ENV, "PILOT_DV01_SHIPPED", normpath(joinpath(BACK, "..", "..", "round2", "pilot-inputs", "dv01")))
        r = Base.invokelatest(Main.DataPrep.prepare_dv01, HERE, schedule_path(m), shipped, out)
    else
        r = Base.invokelatest(Main.DataPrep.prepare, HERE, schedule_path(m), m, out)
    end
    isempty(r["problems"]) || error("data-prep $m: " * join(r["problems"], "; "))
    mkpath(BUILD); write(joinpath(BUILD, "data_$m.path"), out)
    return r
end

# ---------------------------------------------------------------------------------------------------- nested (DV01)
function nested_model(modelname, prec)
    checkprec(prec)
    path, meta, gs = Host.generate(Gen, schedule_path(modelname), prec, joinpath(BUILD, modelname);
                                   double = prec == "mixed" ? double_set(modelname) : nothing)
    t = time_ns()
    cont = Host.load_container(path)
    GM = Base.invokelatest(getfield, cont, :GM); GV = Base.invokelatest(getfield, cont, :GV)
    ls = (time_ns() - t) / 1e9
    MT = Base.invokelatest(Host.model_tuple, GM)
    MV = Base.invokelatest(() -> merge(Host.model_tuple(GV), (set_param_ix! = GV.set_param_ix!, set_import_ix! = GV.set_import_ix!,
                                        start = GV.start, k0 = GV.k0, price = GV.q_mkt_price)))
    rep = meta["report"]; lv = meta["level"]
    vq = Base.invokelatest(() -> collect(GV.QNAMES))
    inames = Base.invokelatest(() -> collect(GV.IMPORT_NAMES)); pnames = Base.invokelatest(() -> collect(GV.PARAM_NAMES))
    tq = Base.invokelatest(() -> collect(GM.QNAMES))
    L0 = (closes = Tuple(Int.(rep["closes"])), curves = Tuple(Int.(rep["curves"])),
          impq = Tuple(findfirst(==(i["from_quantity"]), tq) for i in lv["imports"]),
          impj = Tuple(findfirst(==(i["field"]), inames) for i in lv["imports"]),
          pvm = findfirst(==("valuation_month"), pnames), psh = findfirst(==("shock"), pnames),
          qcf = findfirst(==("net_cf"), vq), qpv = findfirst(==("pv_acc"), vq))
    dT = Host.layout_data(GM, data_dir(modelname, meta), GM.P)
    dV = Host.layout_data(GV, data_dir(modelname, meta), GV.P)
    return GM, GV, MT, MV, L0, dT, dV, meta, gs, ls
end

nested_n(book) = book == "shipped" ? 14 : book == "twins1050" ? 1050 : parse(Int, book)
nested_rowof(book) = book == "shipped" ? (n -> n) : book == "twins1050" ? (n -> n % 7) : (n -> n % 14)

function nested_write(out, lp, dv01, cs01)
    mkpath(out)
    write(joinpath(out, "liability_pv.bin"), lp)
    write(joinpath(out, "dv01.bin"), dv01)
    write(joinpath(out, "cs01.bin"), cs01)
    return joinpath(out, "liability_pv.bin")
end

function nested_loop_build(m, prec)
    GM, GV, MT, MV, L0, dT, dV, meta, gs, ls = nested_model(m, prec)
    t = time_ns()
    Base.invokelatest(Nested.run_book, MT, MV, L0, dT, dV, 1, 1, n -> n)   # JIT compile: one policy, its 39 items
    bs = ls + (time_ns() - t) / 1e9
    return Dict("precision" => prec, "generate_s" => gs, "build_s" => bs, "toolchain" => toolchain(),
                "note" => "build_s = loading the generated source (policy and valuation levels) and the JIT compile of one policy with its 39 valuation items; Julia compiles again in each process (loop-run's warmup_s includes it)")
end

function nested_loop_run(m, book, workers, prec, out)
    W = parse(Int, workers)
    W == Threads.nthreads() || W == 1 || error("run.sh starts Julia with -t WORKERS; have $(Threads.nthreads())")
    GM, GV, MT, MV, L0, dT, dV, meta, _, _ = nested_model(m, prec)
    N = nested_n(book); rowof = nested_rowof(book)
    run() = Base.invokelatest() do
        lp, cf, bpe, w = Nested.run_book(MT, MV, L0, dT, dV, N, W, rowof)
        cv = Nested.newctx(MV, dV..., MV.P)
        dv01, cs01 = Nested.report(MV, L0, lp, cf, bpe, N, cv)
        (lp, dv01, cs01, w)
    end
    t = time_ns(); r = run(); warm = (time_ns() - t) / 1e9
    runs = Float64[]
    for _ in 1:REPS
        t = time_ns(); r = run(); push!(runs, (time_ns() - t) / 1e9)
    end
    lp, dv01, cs01, w = r
    path = nested_write(out, lp, dv01, cs01)
    best = minimum(runs)
    return Dict("book" => book, "policies" => N, "workers" => W, "precision" => prec, "warmup_s" => warm,
                "runs_s" => runs, "best_s" => best, "policies_per_s" => N / best,
                "valuation_items_per_s" => N * 39 / best, "double" => meta["double"],
                "errors" => Host.errs_json(w.cnt, w.flags, w.firstp, w.cell), "out" => path,
                "toolchain" => toolchain() * "; workers = Julia threads (-t W), tasks from an atomic counter")
end

function write_outputs(meta, GM, book, out, tot, pp, disc)
    path = Host.out_path(meta, book, out)
    if book == "shipped"
        write(path, pp)
        write(joinpath(out, "discrete_shipped.bin"), disc)
    else
        Host.write_totals(path, tot)
    end
    return path
end

# ---------------------------------------------------------------------------------------------------- loop
function loop_build(m, prec)
    is_nested(m) && return nested_loop_build(m, prec)
    GM, meta, gs, ls = model(m, prec)
    M = Base.invokelatest(Host.model_tuple, GM)
    df, dd, di = Base.invokelatest(Host.layout_data, GM, data_dir(m, meta), M.P)
    t = time_ns()
    Base.invokelatest(Loop.run_book, M, df, dd, di, 1, 1)       # JIT compile of the loop form (one policy)
    bs = ls + (time_ns() - t) / 1e9
    return Dict("precision" => prec, "generate_s" => gs, "build_s" => bs, "toolchain" => toolchain(),
                "note" => "build_s = loading the generated source and the JIT compile of one policy; Julia compiles again in each process (loop-run's warmup_s includes it)")
end

function loop_run(m, book, workers, prec, out)
    is_nested(m) && return nested_loop_run(m, book, workers, prec, out)
    W = parse(Int, workers)
    W == Threads.nthreads() || W == 1 || error("run.sh starts Julia with -t WORKERS; have $(Threads.nthreads())")
    GM, meta, generate_s, code_load_s = model(m, prec)
    M = Base.invokelatest(Host.model_tuple, GM)
    N = Host.book_n(meta, book)
    df, dd, di = Base.invokelatest(Host.layout_data, GM, data_dir(m, meta), M.P)
    shipped = book == "shipped"
    # multi-worker timing books: policies taken longest horizon first (free summation order, 66aa99f7), so the
    # last tasks are short; PILOT_CPU_SORT=0 keeps book order. Per-policy outputs are indexed by book policy.
    ord = nothing
    if W > 1 && get(ENV, "PILOT_CPU_SORT", "1") == "1"
        srt = Base.invokelatest(horizon_rows, GM, data_dir(m, meta), N, n -> n % GM.P; book = book)
        srt === nothing || (ord = srt[2] .- 1)
    end
    run() = Base.invokelatest(Loop.run_book, M, df, dd, di, N, W; shipped = shipped, ord = ord)
    t = time_ns(); r = run(); warm = (time_ns() - t) / 1e9
    runs = Float64[]
    for _ in 1:REPS
        t = time_ns(); r = run(); push!(runs, (time_ns() - t) / 1e9)
    end
    tot, pp, disc, w = r
    path = write_outputs(meta, GM, book, out, tot, pp, disc)
    best = minimum(runs)
    return Dict("book" => book, "policies" => N, "workers" => W, "precision" => prec, "warmup_s" => warm,
                "generate_s" => generate_s, "code_load_s" => code_load_s,
                "runs_s" => runs, "best_s" => best, "policies_per_s" => N / best,
                "errors" => Host.errs_json(w.cnt, w.flags, w.firstp, w.cell), "out" => path,
                "toolchain" => toolchain() * "; workers = Julia threads (-t W), tasks from an atomic counter")
end

# ---------------------------------------------------------------------------------------------------- GPU
gpu_loaded = false
function load_gpu()
    global gpu_loaded
    gpu_loaded && return
    Core.eval(Main, :(using CUDA))
    include(joinpath(SRC, "gpu.jl")); include(joinpath(SRC, "ptx.jl")); include(joinpath(SRC, "gpu_nested.jl"))
    include(joinpath(SRC, "cli_nested_gpu.jl"))
    gpu_loaded = true
end
gpu_toolchain() = "CUDA.jl $(pkgversion(Main.CUDA)) (native Julia kernels, GPUCompiler/LLVM NVPTX, CUDA $(Main.CUDA.runtime_version()) artifacts), Julia $(VERSION); FMA contraction as CUDA.jl ships it (on: its NVPTX back end contracts multiply-adds, as nvcc does), no fast-math, libdevice maths"

function gpu_build(m, prec)
    is_nested(m) && return Base.invokelatest(Main.nested_gpu_build, m, prec)
    load_gpu()
    GM, meta, gs, ls = model(m, prec)
    t = time_ns()
    info = Base.invokelatest(Main.PTX.compile_ptx, GM, Main.GPU, Main.Host; cubin = false)
    return Dict("route" => "native", "generate_s" => gs, "build_s" => ls + (time_ns() - t) / 1e9,
                "toolchain" => gpu_toolchain(), "ptx_bytes" => info["ptx_bytes"],
                "note" => "build = generate + PTX for sm_86 (no device needed); CUDA.jl compiles again at the first launch (compile_s)")
end

"""Book order on the device (owner's correction 66aa99f7: summation order is free): the book's policies sorted by
projection horizon, longest first, so that the threads of a warp have equal horizons. Horizons are computed once per
shipped data row on the CPU with the model's own `constants`, outside the timer. Returns `rowof(r)`, the shipped
data row of device row r, and `perm` (device row r + 1 holds book policy perm[r + 1] - 1), or nothing for the book's
own order (the shipped book, or PILOT_SORT=0). Per-policy outputs are mapped back to book order with `perm`."""
function horizon_rows(GM, ddir, N, rowof; book)
    (book == "shipped" || get(ENV, "PILOT_SORT", "1") == "0") && return nothing
    P = GM.P
    M = Host.model_tuple(GM)
    df, dd, di = Host.layout_data(GM, ddir, P)
    ctx0 = Loop.newctx(M, df, dd, di, P)
    Lrow = [M.constants(RT.withtid(ctx0, 1, r + 1))[2] for r in 0:P-1]
    perm = sortperm(0:N-1; by = n -> -Lrow[rowof(n) + 1])            # stable: equal horizons keep book order
    return (r -> rowof(perm[r+1] - 1)), perm
end

"Per-policy blocks of `w` values from device order back to book order."
function unpermute(a, perm, w)
    b = similar(a)
    for r in eachindex(perm), j in 1:w
        @inbounds b[(perm[r] - 1) * w + j] = a[(r - 1) * w + j]
    end
    return b
end
"The first raising policy: device row -> book index."
bookpol(e3, srt) = (srt === nothing || e3 < 0) ? e3 : srt[2][e3 + 1] - 1

function gpu_run(m, book, prec, out)
    is_nested(m) && return Base.invokelatest(Main.nested_gpu_run, m, book, prec, out)
    load_gpu()
    CUDA = Main.CUDA
    CUDA.functional() || error("no usable CUDA device (CUDA.functional() == false)")
    GM, meta, _, _ = model(m, prec)
    M = Base.invokelatest(() -> Main.GPU.gpu_model(Host.model_tuple(GM), GM))
    N = Host.book_n(meta, book)
    shipped = book == "shipped"
    srt = Base.invokelatest(horizon_rows, GM, data_dir(m, meta), N, n -> n % GM.P; book = book)
    df, dd, di = srt === nothing ? Host.layout_data(GM, data_dir(m, meta), N) :      # materialised: one row per policy
                 Host.layout_data_rows(GM, data_dir(m, meta), N, srt[1])           # in horizon order (default)
    G = Main.GPU
    r = Base.invokelatest() do
        CUDA.reclaim()
        free0 = G.free_mem(); minfree = free0
        note!() = (f = G.free_mem(); f >= 0 && (minfree = min(minfree, f)); nothing)
        C = min(262144, cld(N, 128) * 128)
        th = @elapsed (db = G.upload(GM, df, dd, di, N, C; shipped = shipped); CUDA.synchronize())    # transfer
        note!()
        tc = @elapsed G.compile_kernels!(M, db, GM.T; shipped = shipped)       # R4 compile_s: no launch
        if !shipped
            C = G.calibrate(M, db, GM.T)                   # time a first chunk of 8,192, scale to about 0.25 s
            if C != db.C
                db = nothing; GC.gc(); CUDA.reclaim()
                th += @elapsed (db = G.upload(GM, df, dd, di, N, C; shipped = shipped); CUDA.synchronize())
                note!()
            end
        end
        G.reset!(db)
        warm = @elapsed G.launch_all!(M, db, GM.T; shipped = shipped)
        runs = Float64[]; launches = 0
        for _ in 1:REPS
            G.reset!(db)                                   # not timed
            push!(runs, @elapsed(launches = G.launch_all!(M, db, GM.T; shipped = shipped)))   # R4 best_s
        end
        note!()
        td = @elapsed begin
            tot = Array(db.totals)
            pp = shipped ? Array(db.perpol) : Float64[]
            disc = shipped ? Array(db.disc) : Int64[]
        end
        e = Array(db.errs)
        (tc, th, C, warm, runs, launches, td, tot, pp, disc, e, free0 >= 0 ? free0 - minfree : -1, CUDA.name(CUDA.device()))
    end
    tc, th, C, warm, runs, launches, td, tot, pp, disc, e, peakb, dev = r
    path = write_outputs(meta, GM, book, out, reshape(tot, GM.T, GM.Q), pp, disc)
    best = minimum(runs)
    return Dict("route" => "native", "book" => book, "policies" => N, "precision" => prec, "device" => dev,
                "compile_s" => tc, "h2d_s" => th, "warmup_s" => warm, "runs_s" => runs, "best_s" => best,
                "d2h_s" => td, "transfer_s" => th + td, "report_s" => nothing,
                "peak_device_mb" => peakb >= 0 ? peakb / 2^20 : nothing, "chunk" => C, "launches" => launches,
                "policies_per_s" => N / best, "book_order" => srt === nothing ? "book" : "horizon",
                "errors" => Host.errs_json(e[1], e[2], e[1] == 0 ? -1 : bookpol(e[3] ÷ 1024, srt), e[1] == 0 ? 0 : e[3] % 1024),
                "out" => path, "toolchain" => gpu_toolchain(),
                "timing_note" => "best_s: kernel launches of one pass (all chunks, main and reduce kernels), synchronised; compile_s: @cuda launch=false (Julia -> PTX -> cubin -> loaded module); peak_device_mb: driver free memory before allocation minus the lowest seen; report_s: null (no host report for this model)")
end

function gpu_check_cpu(m, prec)
    is_nested(m) && return Base.invokelatest(Main.nested_check_cpu, m, prec)
    load_gpu()
    GM, meta, _, _ = model(m, prec)
    M = Base.invokelatest(() -> Main.GPU.gpu_model(Host.model_tuple(GM), GM))
    checks = Any[]
    # 1. the kernels compiled for sm_86 without a device: PTX, then ptxas to a cubin (registers, stack, spills)
    try
        info = Base.invokelatest(Main.PTX.compile_ptx, GM, Main.GPU, Main.Host; cubin = true)
        push!(checks, Dict("what" => "ptx-sm_86", "ok" => true,
                           "detail" => "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX $(info["ptx_version"]) for sm_86 ($(info["ptx_bytes"]) bytes; policy kernel PTX in $(round(info["ptx_s"], digits = 1)) s, ptxas in $(round(info["ptxas_s"], digits = 1)) s) and assembled by ptxas to a cubin: $(info["ptxas"])"))
        push!(checks, Dict("what" => "fma-contraction", "ok" => nothing,
                           "detail" => "information (spec 6a: the platform's default contraction): probe kernel a*b+c: $(info["probe"]); policy kernel PTX: $(info["ptx_fma"]) fma.rn, $(info["fusable"]) mul/add/sub without a rounding modifier (ptxas may fuse these too)"))
    catch e
        push!(checks, Dict("what" => "ptx-sm_86", "ok" => false, "detail" => sprint(showerror, e)[1:min(end, 2000)]))
    end
    # 2. the kernel's per-thread code on the CPU, same blocks, lanes and addition order; shipped and timing books
    out = joinpath(BUILD, "check", m, prec)
    mkpath(out)
    for book in ("shipped", "timing")
        N = Host.book_n(meta, book)
        srt = Base.invokelatest(horizon_rows, GM, data_dir(m, meta), N, n -> n % GM.P; book = book)
        df, dd, di = srt === nothing ? Host.layout_data(GM, data_dir(m, meta), N) :
                     Host.layout_data_rows(GM, data_dir(m, meta), N, srt[1])
        C = min(cld(N, 128) * 128, 262144)
        t = time_ns()
        tot, pp, disc, e = Base.invokelatest(Main.GPU.emulate_book, M, GM, df, dd, di, N, C; shipped = book == "shipped")
        secs = (time_ns() - t) / 1e9
        path = write_outputs(meta, GM, book, out, reshape(tot, GM.T, GM.Q), pp, disc)
        refname = book == "shipped" ? "results_shipped.bin" : "expected_timing.bin"
        ref = reinterpret(Float64, read(joinpath(meta["inputs_dir"], refname)))
        a = book == "shipped" ? pp : tot
        d = abs.(a .- ref); okv = (d .<= 1e-6 .+ 1e-10 .* abs.(ref)) .| (a .== ref)
        rel = maximum(d ./ ifelse.(ref .== 0, 1.0, abs.(ref)))
        push!(checks, Dict("what" => "cpu-execution-$book", "ok" => prec == "f64" ? all(okv) : nothing,
                           "detail" => "kernel per-thread code on the CPU (blocks of 128, warp-shuffle tree, warps and blocks in order), $book book ($N policies, $(srt === nothing ? "book order" : "horizon order"), $(round(secs, digits = 1)) s): $(count(okv))/$(length(a)) within the checker's tolerance, $(count(a .== ref)) bit-equal, max rel diff $(round(rel, sigdigits = 3)) against the shipped reference; errors $(e[1])",
                           "out" => path))
    end
    ok = all(c -> c["ok"] !== false, checks)
    return Dict("precision" => prec, "checks" => checks, "ok" => ok, "out" => out,
                "note" => "No GPU execution was done in the cloud")
end

# ---------------------------------------------------------------------------------------------------- main
function main(args)
    cmd = isempty(args) ? "" : args[1]
    a = args[2:end]
    base = Dict{String,Any}("platform" => "julia", "command" => cmd, "model" => isempty(a) ? nothing : a[1])
    try
        r = cmd == "loop-build" ? loop_build(a[1], a[2]) :
            cmd == "loop-run" ? loop_run(a[1:5]...) :
            # CUDA.jl is loaded at run time: the GPU commands run in the newer world
            cmd == "gpu-build" ? (load_gpu(); Base.invokelatest(gpu_build, a[1], a[2])) :
            cmd == "gpu-run" ? (load_gpu(); Base.invokelatest(gpu_run, a[1:4]...)) :
            cmd == "gpu-check-cpu" ? (load_gpu(); Base.invokelatest(gpu_check_cpu, a[1], a[2])) :
            cmd == "gpu-routes" ? Dict("routes" => ["native"]) :
            cmd == "data-prep" ? data_prep(a[1], a[2]) :
            error("unknown command $cmd")
        base["ok"] = true; base["error"] = nothing
        merge!(base, r)
    catch e
        base["ok"] = false
        base["error"] = sprint(showerror, e)[1:min(end, 3000)]
        base["traceback"] = sprint(Base.show_backtrace, catch_backtrace())[1:min(end, 3000)]
    end
    emit(base)
end

main(ARGS)
