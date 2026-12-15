using CUDA
include(joinpath(BACKEND, "src", "gpu.jl"))
include(joinpath(BACKEND, "src", "ptx.jl"))

function run_gpu(gm, meta)
    CUDA.functional() || error("No usable NVIDIA device")
    model = Host.model_tuple(gm)
    kernel = GPU.gpu_model(model, gm)
    n = Host.book_n(meta, BOOK)
    shipped = BOOK == "shipped"
    if shipped
        df, dd, di = Host.layout_data(gm, INPUTS, n)
    else
        df0, dd0, di0 = Host.layout_data(gm, INPUTS, gm.P)
        ctx = Loop.newctx(model, df0, dd0, di0, gm.P)
        horizon = [gm.constants(RT.withtid(ctx, 1, row))[2] for row in 1:gm.P]
        perm = sortperm(0:n-1; by=policy -> -horizon[mod(policy, gm.P) + 1])
        df, dd, di = Host.layout_data_rows(gm, INPUTS, n, row -> mod(perm[row + 1] - 1, gm.P))
    end
    chunk = min(262144, cld(n, 128) * 128)
    upload(c) = GPU.upload(gm, df, dd, di, n, c; shipped)
    h2d = @elapsed begin
        device_book = upload(chunk)
        CUDA.synchronize()
    end
    compile_s = @elapsed GPU.compile_kernels!(kernel, device_book, gm.T; shipped)
    if !shipped
        chunk = GPU.calibrate(kernel, device_book, gm.T)
        if chunk != device_book.C
            device_book = nothing
            GC.gc()
            CUDA.reclaim()
            h2d += @elapsed begin
                device_book = upload(chunk)
                CUDA.synchronize()
            end
        end
    end
    function project()
        GPU.reset!(device_book)
        return @elapsed GPU.launch_all!(kernel, device_book, gm.T; shipped)
    end
    cold = project()
    warm = [project() for _ in 1:REPS]
    d2h = @elapsed begin
        totals, errors = Array(device_book.totals), Array(device_book.errs)
        per_policy = shipped ? Array(device_book.perpol) : Float64[]
        discrete = shipped ? Array(device_book.disc) : Int64[]
    end
    errors[1] == 0 || error("GPU policy failures: $errors")
    path = Host.out_path(meta, BOOK, OUT)
    write(path, shipped ? per_policy : totals)
    shipped && write(joinpath(OUT, "discrete_shipped.bin"), discrete)
    return Dict("route" => "native", "policies" => n, "compile_s" => compile_s,
                "h2d_s" => h2d, "d2h_s" => d2h, "warmup_s" => cold, "runs_s" => warm,
                "best_s" => minimum(warm), "policies_per_s" => n / minimum(warm), "out" => path)
end
