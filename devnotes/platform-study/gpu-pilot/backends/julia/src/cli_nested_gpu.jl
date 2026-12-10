# GPU commands of a nested model (DV01), loaded with the GPU code. See src/gpu_nested.jl.
function nested_gpu_models(m, prec)
    GM, GV, MT, MV, L0, dT, dV, meta, gs, ls = nested_model(m, prec)
    MTg, MVg = Base.invokelatest(Main.GPUNested.gpu_models, MT, MV, GM, GV)
    return GM, GV, MTg, MVg, L0, dT, dV, meta, gs, ls
end

function nested_gpu_build(m, prec)
    GM, GV, MTg, MVg, L0, dT, dV, meta, gs, ls = nested_gpu_models(m, prec)
    t = time_ns()
    info = Base.invokelatest(Main.PTXNested.compile_nested, MTg, MVg, L0, Main.GPUNested; cubin = false)
    return Dict("route" => "native", "generate_s" => gs, "build_s" => ls + (time_ns() - t) / 1e9,
                "toolchain" => gpu_toolchain(), "ptx_bytes" => info["ptx_bytes"])
end

"Data materialised for the device: N rows, row n = book row of policy n."
function nested_book_data(GM, GV, meta, N, rowof, m)
    dT = Host.layout_data_rows(GM, data_dir(m, meta), N, rowof)
    dV = Host.layout_data_rows(GV, data_dir(m, meta), N, rowof)
    return dT, dV
end

function nested_check_cpu(m, prec)
    GM, GV, MTg, MVg, L0, _, _, meta, _, _ = nested_gpu_models(m, prec)
    checks = Any[]
    try
        info = Base.invokelatest(Main.PTXNested.compile_nested, MTg, MVg, L0, Main.GPUNested; cubin = true)
        push!(checks, Dict("what" => "ptx-sm_86", "ok" => true,
                           "detail" => "policy, item and reduce kernels to PTX for sm_86 ($(info["ptx_bytes"]) bytes), ptxas cubin: $(info["ptxas"])"))
        push!(checks, Dict("what" => "fma-contraction", "ok" => nothing,
                           "detail" => "information (CUDA.jl's default contraction): $(info["ptx_fma"]) fma.rn, $(info["fusable"]) mul/add/sub without a rounding modifier; float64 instructions per kernel: $(info["f64_instructions"])"))
    catch e
        push!(checks, Dict("what" => "ptx-sm_86", "ok" => false, "detail" => sprint(showerror, e)[1:min(end, 2000)]))
    end
    out = joinpath(BUILD, "check", m, prec)
    chk = normpath(joinpath(BACK, "schedule", meta["check"]["script"]))
    chkin = normpath(joinpath(BACK, "schedule", meta["check"]["inputs_dir"]))
    for book in ("shipped", "twins1050")
        N = nested_n(book); rowof = nested_rowof(book)
        dT, dV = nested_book_data(GM, GV, meta, N, rowof, m)
        C = min(cld(N, 128) * 128, 4096)
        t = time_ns()
        lp, lptot, cf, bpe, e = Base.invokelatest(Main.GPUNested.emulate_nested, MTg, MVg, L0, dT, dV, N, C)
        secs = (time_ns() - t) / 1e9
        cv = Nested.newctx(MVg, dV..., N)
        # written (spec section 10, step 4): dv01 and cs01's base from the copied-back per-policy liability_pv
        # summed on the host in index order; cs01's cash flows from the device reduction
        dv01, cs01 = Base.invokelatest(Nested.report, MVg, L0, lp, cf, bpe, N, cv)
        o = joinpath(out, book)
        nested_write(o, lp, dv01, cs01)
        # the device-reduced report, for comparison (the GPU result), also as files for the runner
        gdv, gcs = Base.invokelatest(Main.GPUNested.report_totals, MVg, L0, lptot, cf, bpe, cv)
        write(joinpath(o, "dv01_device.bin"), gdv); write(joinpath(o, "cs01_device.bin"), gcs)
        line = try
            last(split(strip(read(pipeline(ignorestatus(`python3 $chk $book $o $chkin`); stderr = devnull), String)), '\n'))
        catch
            "checker not run"
        end
        push!(checks, Dict("what" => "cpu-execution-$book", "ok" => prec == "f64" ? occursin("PASS", line) : nothing,
                           "detail" => "policy and item kernels' per-thread code on the CPU (item-major blocks of 128, warp tree, warps and blocks in order), $N policies × 39 items, $(round(secs, digits = 1)) s; checker: $line; dv01 from the device reduction vs the host's index-order sums: max |diff| $(maximum(abs.(gdv .- dv01))) (cs01 $(maximum(abs.(gcs .- cs01)))); errors $(e[1])",
                           "out" => o))
    end
    return Dict("precision" => prec, "checks" => checks, "ok" => all(c -> c["ok"] !== false, checks), "out" => out,
                "note" => "No GPU execution was done in the cloud")
end

function nested_gpu_run(m, book, prec, out)
    CUDA = Main.CUDA
    CUDA.functional() || error("no usable CUDA device (CUDA.functional() == false)")
    GM, GV, MTg, MVg, L0, _, _, meta, _, _ = nested_gpu_models(m, prec)
    N = nested_n(book); rowof = nested_rowof(book)
    dT, dV = nested_book_data(GM, GV, meta, N, rowof, m)
    G = Main.GPUNested
    r = Base.invokelatest() do
        d0 = G.upload(MTg, MVg, L0, dT, dV, N, 128)
        tc = @elapsed G.run_device!(MTg, MVg, L0, d0; nmax = min(N, 128))
        d0 = nothing; GC.gc(); CUDA.reclaim()
        C = 4096
        th = @elapsed (d = G.upload(MTg, MVg, L0, dT, dV, N, min(C, cld(N, 128) * 128)); CUDA.synchronize())
        if N > 8192                                  # chunk: time 8,192 policies, scale to about 0.25 s
            t8 = @elapsed G.run_device!(MTg, MVg, L0, d; nmax = 8192)
            C = clamp(cld(round(Int, 8192 * 0.25 / max(t8, 1e-6)), 128) * 128, 1024, 262144)
            C = min(C, cld(N, 128) * 128)
            if C != d.C
                d = nothing; GC.gc(); CUDA.reclaim()
                th = @elapsed (d = G.upload(MTg, MVg, L0, dT, dV, N, C); CUDA.synchronize())
            end
        end
        warm = @elapsed G.run_device!(MTg, MVg, L0, d)
        runs = Float64[]; launches = 0
        for _ in 1:REPS
            push!(runs, @elapsed(launches = G.run_device!(MTg, MVg, L0, d)))
        end
        td = @elapsed (lp = Array(d.lp); lptot = Array(d.lptot); cft = Array(d.cftot))
        e = Array(d.errs)
        (tc, th, d.C, warm, runs, launches, td, lp, lptot, reshape(cft, MVg.T, length(L0.closes)), e, d.bytes, CUDA.name(CUDA.device()))
    end
    tc, th, C, warm, runs, launches, td, lp, lptot, cf, e, bytes, dev = r
    cv = Nested.newctx(MVg, dV..., N)
    dv01, cs01 = Base.invokelatest(Nested.report, MVg, L0, lp, cf, e[4], N, cv)      # written (index order)
    gdv, gcs = Base.invokelatest(Main.GPUNested.report_totals, MVg, L0, lptot, cf, e[4], cv)   # device reduction
    path = nested_write(out, lp, dv01, cs01)
    write(joinpath(out, "dv01_device.bin"), gdv); write(joinpath(out, "cs01_device.bin"), gcs)   # device block order
    best = minimum(runs)
    return Dict("route" => "native", "book" => book, "policies" => N, "precision" => prec, "device" => dev,
                "compile_s" => tc, "h2d_s" => th, "warmup_s" => warm, "runs_s" => runs, "best_s" => best,
                "d2h_s" => td, "peak_device_mb" => bytes / 2^20, "chunk" => C, "launches" => launches,
                "policies_per_s" => N / best, "dv01_device_reduction_max_diff" => maximum(abs.(gdv .- dv01)), "cs01_device_reduction_max_diff" => maximum(abs.(gcs .- cs01)),
                "errors" => Host.errs_json(e[1], e[2], e[1] == 0 ? -1 : e[3] ÷ 1024, e[1] == 0 ? 0 : e[3] % 1024),
                "out" => path, "toolchain" => gpu_toolchain())
end
