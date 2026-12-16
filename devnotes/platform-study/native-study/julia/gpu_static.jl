@inline function project_lane!(project, data, assumptions, real, integer, boolean, errors, series, row, lane, epoch)
    policy = NativeCells.StaticDevicePolicy(data, assumptions, row, real, integer, boolean, errors, lane, epoch)
    @inbounds errors[lane] = project(policy, series)
    return
end

function static_kernel(project, data, assumptions, real, integer, boolean, errors, series,
                       first::Int, count::Int, policies::Int, epoch::Int32)
    lane = (Int(blockIdx().x) - 1) * Int(blockDim().x) + Int(threadIdx().x)
    lane <= count || return
    project_lane!(project, data, assumptions, real, integer, boolean, errors, series,
                  mod(first + lane - 1, policies), lane, epoch)
end

function static_kernel_source(project, data, assumptions, real)
    db(T) = CuDeviceMatrix{NativeCells.DeviceHistory{T},CUDA.AS.Global}
    types = Tuple{typeof(project), device_type(data), typeof(assumptions),db(real),db(Int),db(Bool),
        CuDeviceVector{Int32,CUDA.AS.Global},CuDeviceArray{Float64,3,CUDA.AS.Global},Int,Int,Int,Int32}
    cfg = CUDACOMPILER._compiler_config(nothing; arch=v"8.6", name="native_month_program")
    job = GPUCOMPILER.CompilerJob(GPUCOMPILER.methodinstance(typeof(static_kernel), types), cfg)
    return GPUCOMPILER.JuliaContext() do _
        GPUCOMPILER.compile(:asm, job)[1]
    end
end

function gpu_static_entry(device, cpu, inputs, request, real)
    data, assumptions = typed_data(cpu, inputs), typed_assumptions(cpu, inputs)
    length_key, output_keys = roots(cpu, inputs)
    spec = inputs.metadata
    rows, months, quantities = Int(spec["points"]), Int(spec["T"]), length(spec["quantities"])
    start = time_ns()
    schedule = NativeCells.temporal_schedule(cpu, data, assumptions, length_key, output_keys, months, rows)
    native, widths = NativeCells.device_month_program(cpu, inputs, schedule, real)
    Core.eval(device, native)
    project = Base.invokelatest(getfield, device, :static_project)
    emit(Dict("step"=>"static_schedule", "seconds"=>elapsed(start), "instances"=>length(schedule.order),
              "flush"=>schedule.flush, "typed_slots"=>sum(widths)))
    fields = book_fields(data, real, identity)
    refs = book_fields(assumptions, real, x -> x isa AbstractVector ? Tuple(x) : x)
    return Base.invokelatest(run_static_device, project, fields, refs, widths, real, request, spec, rows, months, quantities)
end

function run_static_device(project, fields, refs, widths, real, request, spec, rows, months, quantities)
    action = request["action"]
    start = time_ns()
    if action == "gpu-build"
        assembly = static_kernel_source(project, fields, refs, real)
        write(request["artifact"] * ".ptx", assembly)
        emit(Dict("step"=>"static_ptx", "compile_s"=>elapsed(start), "bytes"=>sizeof(assembly),
                  "precision"=>string(real), "gpu_execution"=>false))
        return
    end
    host = action == "gpu-check-cpu"
    (host || CUDA.functional()) || error("CUDA.jl requires an accessible NVIDIA driver and device")
    book = request["book"]
    shipped = book == "shipped"
    n = shipped ? rows : book == "timing" ? Int(spec["timing_policies"]) : parse(Int, book)
    chunk = min(n, Int(get(request, "gpuChunk", 256)))
    chunk > 0 || throw(ArgumentError("Device chunk must be positive"))
    alloc(::Type{T}, dims...) where T = (host ? identity : CuArray)(fill(zero(T), dims...))
    data = host ? fields : map(x -> x isa AbstractArray ? CuArray(x) : x, fields)
    history = map((width, type) -> alloc(NativeCells.DeviceHistory{type}, width, chunk), widths, (real, Int, Bool))
    errors = alloc(Int32, chunk)
    series = alloc(Float64, months, quantities, chunk)
    host || CUDA.synchronize()
    h2d = elapsed(start)
    start = time_ns()
    kernel = if !host
        @cuda launch=false static_kernel(project, data, refs, history..., errors, series, 0, chunk, rows, Int32(1))
    end
    compile_s = elapsed(start)
    totals = zeros(months, quantities)
    kernels, kernel_jit, end_to_end = Float64[], Float64[], Float64[]
    epoch = Int32(0)
    for _ in 0:Int(request["reps"])
        fill!(totals, 0)
        kernel_s = 0.0
        jit_s = 0.0
        start = time_ns()
        stream = shipped ? open(request["output"], "w") : nothing
        try
            for first in 0:chunk:n-1
                count = min(n-first, chunk)
                epoch += Int32(1)
                fill!(series, 0)
                host || CUDA.synchronize()
                measured = @timed if host
                    for lane in 1:count
                        project_lane!(project, data, refs, history..., errors, series, mod(first+lane-1,rows), lane, epoch)
                    end
                else
                    kernel(project, data, refs, history..., errors, series, first, count, rows, epoch;
                           threads=128, blocks=cld(count,128))
                    CUDA.synchronize()
                end
                kernel_s += measured.time
                jit_s += measured.compile_time
                results = Array(errors)
                for i in 1:count
                    flag = results[i]
                    iszero(flag) && continue
                    row = first + i - 1
                    flag < 0 && error("Invalid projection horizon for policy $row")
                    q, month = divrem(flag - 1, months)
                    name = spec["quantities"][q + 1]
                    error("Missing or invalid scheduled value for policy $row, $name at month $month")
                end
                if shipped
                    write(stream, @view Array(series)[:, :, 1:count])
                else
                    totals .+= dropdims(Array(sum(series; dims=3)); dims=3)
                end
            end
            if shipped
                position(stream) == n * quantities * months * sizeof(Float64) ||
                    error("Incomplete shipped output")
            end
        finally
            shipped && close(stream)
        end
        push!(kernels, kernel_s)
        push!(kernel_jit, jit_s)
        push!(end_to_end, elapsed(start))
    end
    shipped || write(request["output"], totals)
    emit(Dict("step"=>"static_device_run", "precision"=>string(real), "policies"=>n, "chunk"=>chunk, "compile_s"=>compile_s,
              "h2d_s"=>h2d, "kernel_s"=>kernels, "kernel_jit_s"=>kernel_jit,
              "end_to_end_s"=>end_to_end, "gpu_execution"=>!host,
              "peak_ram_bytes"=>Sys.maxrss(),
              "allocated_array_bytes"=>sum(sizeof, history)+sizeof(series)+sizeof(errors)+
                   sum(sizeof, (x for x in values(fields) if x isa AbstractArray))))
end
