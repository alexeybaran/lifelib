using CUDA

const CUDACOMPILER = isdefined(CUDA, :CUDACore) ? CUDA.CUDACore : CUDA
const GPUCOMPILER = CUDACOMPILER.GPUCompiler

struct PolicySpan
    first_step::Int32
    last_step::Int32
    first_output::Int32
    last_output::Int32
    horizon_step::Int32
    horizon::Int32
end

function strategy(plans)
    steps = NativeCells.Step[]
    reads = NativeCells.Read[]
    outputs = NativeCells.Output[]
    spans = PolicySpan[]
    for plan in plans
        read_offset, step_offset = length(reads), length(steps)
        first_output = length(outputs) + 1
        append!(reads, plan.reads)
        for step in plan.steps
            push!(steps, NativeCells.Step(step.key, step.slot, step.first_read + read_offset, step.last_read + read_offset))
        end
        for output in plan.outputs
            push!(outputs, NativeCells.Output(output.at + step_offset, output.slot, output.month, output.quantity))
        end
        push!(spans, PolicySpan(step_offset + 1, length(steps), first_output, length(outputs),
                               step_offset + plan.horizon_step, plan.horizon))
    end
    return steps, reads, outputs, spans
end

function replay_kernel(dispatch, data, assumptions, steps, reads, outputs, spans, marks, slots, series,
                       first::Int, count::Int, width::Int)
    lane = (Int(blockIdx().x) - 1) * Int(blockDim().x) + Int(threadIdx().x)
    lane > count && return
    replay_lane!(dispatch, data, assumptions, steps, reads, outputs, spans, marks, slots, series, first, lane, width)
    return
end

function replay_lane!(dispatch, data, assumptions, steps, reads, outputs, spans, marks, slots, series,
                      first, lane, width)
    row = mod(first + lane - 1, length(spans))
    span = @inbounds spans[row + 1]
    policy = NativeCells.DevicePolicy(data, assumptions, row, reads, marks, slots, lane, (lane - 1) * width)
    terminal = Int(span.first_output)
    @inbounds marks[3, lane] = Int32(0)
    for i in Int(span.first_step):Int(span.last_step)
        step = @inbounds steps[i]
        @inbounds marks[1, lane], marks[2, lane] = step.first_read, step.last_read
        value = dispatch(policy, step.key)
        if (@inbounds marks[3, lane]) != 0 || (@inbounds marks[1, lane]) != step.last_read + Int32(1) ||
            (i == Int(span.horizon_step) && value != span.horizon)
            @inbounds marks[3, lane] = Int32(1)
            return
        end
        @inbounds slots[policy.base + step.slot] = value
        while terminal <= span.last_output && (@inbounds outputs[terminal].at) == i
            item = @inbounds outputs[terminal]
            @inbounds series[item.month + 1, item.quantity, lane] = Float64(slots[policy.base + item.slot])
            terminal += 1
        end
    end
    return
end

convert_gpu(::Type{T}, x::AbstractFloat) where T = T(x)
convert_gpu(::Type{T}, x::AbstractArray) where T = eltype(x) <: AbstractFloat ? T.(x) : x
convert_gpu(::Type, x) = x

function book_fields(data, real, transform)
    fields = fieldnames(typeof(data))
    return NamedTuple{fields}(Tuple(transform(convert_gpu(real, getfield(data, f))) for f in fields))
end

device_type(x) = typeof(x)
device_type(x::AbstractArray{T,N}) where {T,N} = CuDeviceArray{T,N,CUDA.AS.Global}
device_type(x::NamedTuple{N}) where N = NamedTuple{N,Tuple{map(device_type, values(x))...}}

function kernel_source(dispatch, data, assumptions, real)
    types = Tuple{typeof(dispatch), device_type(data), typeof(assumptions),
        CuDeviceVector{NativeCells.Step,CUDA.AS.Global}, CuDeviceVector{NativeCells.Read,CUDA.AS.Global},
        CuDeviceVector{NativeCells.Output,CUDA.AS.Global}, CuDeviceVector{PolicySpan,CUDA.AS.Global},
        CuDeviceMatrix{Int32,CUDA.AS.Global}, CuDeviceVector{real,CUDA.AS.Global},
        CuDeviceArray{Float64,3,CUDA.AS.Global},Int,Int,Int}
    cfg = CUDACOMPILER._compiler_config(nothing; arch=v"8.6", name="native_projection")
    job = GPUCOMPILER.CompilerJob(GPUCOMPILER.methodinstance(typeof(replay_kernel), types), cfg)
    return GPUCOMPILER.JuliaContext() do _
        GPUCOMPILER.compile(:asm, job)[1]
    end
end

function gpu_run(model, cpu, inputs, request, real)
    data = typed_data(cpu, inputs)
    assumptions = typed_assumptions(cpu, inputs)
    host_data = book_fields(data, real, identity)
    refs = book_fields(assumptions, real, x -> x isa AbstractVector ? Tuple(x) : x)
    start = time_ns()
    if request["action"] == "gpu-build"
        ptx = kernel_source(model.dispatch, host_data, refs, real)
        write(request["artifact"] * ".ptx", ptx)
        emit(Dict("step"=>"ptx", "precision"=>string(real), "bytes"=>sizeof(ptx),
                  "compile_s"=>elapsed(start), "gpu_execution"=>false))
        return
    end
    host = request["action"] == "gpu-check-cpu"
    (host || CUDA.functional()) || error("CUDA.jl requires an accessible NVIDIA driver and device")
    spec = inputs.metadata
    nrows, months, quantities = Int(spec["points"]), Int(spec["T"]), length(spec["quantities"])
    length_key, output_keys = roots(cpu, inputs)
    policy = NativeCells.Policy(data, assumptions, 0)
    plans = map(0:nrows-1) do row
        NativeCells.reset!(policy, row)
        NativeCells.record!(policy, cpu, length_key, output_keys, months)
    end
    steps, reads, outputs, spans = strategy(plans)
    plan_s = elapsed(start)
    if host
        return check_device_on_host(model.dispatch, host_data, refs, steps, reads, outputs, spans,
                                    maximum(p.slots for p in plans), request, inputs, real, plan_s)
    end
    start = time_ns()
    device_data = book_fields(data, real, x -> x isa AbstractArray ? CuArray(x) : x)
    dsteps, dreads, doutputs, dspans = CuArray(steps), CuArray(reads), CuArray(outputs), CuArray(spans)
    n = request["book"] == "shipped" ? nrows :
        request["book"] == "timing" ? Int(spec["timing_policies"]) : parse(Int, request["book"])
    shipped = request["book"] == "shipped"
    chunk = min(n, 256)
    width = maximum(p.slots for p in plans)
    slots = CuArray{real}(undef, width * chunk)
    marks = CUDA.zeros(Int32, 3, chunk)
    series = CUDA.zeros(Float64, months, quantities, chunk)
    CUDA.synchronize()
    h2d = elapsed(start)
    start = time_ns()
    kernel = @cuda launch=false replay_kernel(model.dispatch, device_data, refs, dsteps, dreads, doutputs,
        dspans, marks, slots, series, 0, chunk, width)
    compile_s = elapsed(start)
    totals = zeros(months, quantities)
    passes, end_to_end = Float64[], Float64[]
    for _ in 0:Int(request["reps"])
        fill!(totals, 0)
        gpu_s = 0.0
        start = time_ns()
        for first in 0:chunk:n-1
            count = min(n-first, chunk)
            fill!(series, 0)
            CUDA.synchronize()
            t = time_ns()
            kernel(model.dispatch, device_data, refs, dsteps, dreads, doutputs, dspans, marks, slots,
                series, first, count, width; threads=128, blocks=cld(count, 128))
            CUDA.synchronize()
            gpu_s += elapsed(t)
            any(!iszero, Array(marks)[3, 1:count]) && error("GPU plan diverged from its recorded dependencies")
            if shipped
                write(request["output"], Array(series))
            else
                totals .+= dropdims(Array(sum(series; dims=3)); dims=3)
            end
        end
        push!(passes, gpu_s)
        push!(end_to_end, elapsed(start))
    end
    shipped || write(request["output"], totals)
    emit(Dict("step"=>"gpu_run", "policies"=>n, "plan_s"=>plan_s, "compile_s"=>compile_s,
              "h2d_s"=>h2d, "kernel_s"=>passes, "end_to_end_s"=>end_to_end,
              "allocated_array_bytes"=>sum(sizeof, (series, marks, slots, dsteps, dreads, doutputs, dspans)) +
                  sum(sizeof, (x for x in values(host_data) if x isa AbstractArray)), "gpu_execution"=>true))
end

function check_device_on_host(dispatch, data, refs, steps, reads, outputs, spans, width, request, inputs, real, plan_s)
    spec = inputs.metadata
    request["book"] == "shipped" || error("The Julia device host check uses the shipped book")
    n, months, quantities = Int(spec["points"]), Int(spec["T"]), length(spec["quantities"])
    series = zeros(months, quantities, n)
    marks = zeros(Int32, 3, n)
    slots = Vector{real}(undef, width * n)
    start = time_ns()
    for lane in 1:n
        replay_lane!(dispatch, data, refs, steps, reads, outputs, spans, marks, slots, series, 0, lane, width)
    end
    any(!iszero, marks[3, :]) && error("Device formula dependencies diverged on policies $(findall(!iszero, marks[3, :]) .- 1)")
    write(request["output"], series)
    emit(Dict("step"=>"device_host_check", "precision"=>string(real), "policies"=>n,
              "plan_s"=>plan_s, "seconds"=>elapsed(start), "gpu_execution"=>false))
end

include("gpu_static.jl")

function gpu_entry(request)
    inputs = book(request["inputs"], get(request, "supplement", nothing))
    path = request["source"]
    text = read(path, String)
    real = request["precision"] == "f32" ? Float32 : Float64
    cpu = load_model(text, path)
    static = request["mode"] == "static"
    accelerator_macro = static ? "@staticdevicecells" : "@devicecells"
    device_text = replace(text, "@cells begin" => "const DEVICE_REAL = $real\n$accelerator_macro begin"; count=1)
    device = load_model(device_text, path)
    return Base.invokelatest(static ? gpu_static_entry : gpu_run, device, cpu, inputs, request, real)
end
