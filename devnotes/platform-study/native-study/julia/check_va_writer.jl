# Host-only VA regression. The CUDA-only branch raises unconditionally.
include("run.jl")
macro cuda(args...)
    :(error("Device execution is disabled in this regression"))
end
# Import the unchanged field conversion functions without loading CUDA.jl.
source = read(joinpath(@__DIR__, "gpu.jl"), String)
include_string(Main, source[first(findfirst("convert_gpu(", source)):first(findfirst("device_type(", source))-1])
include("gpu_static.jl")
module Prior
using Main: NativeCells, elapsed, emit, @cuda
include(abspath(only(ARGS)))
end

function check()
    root = dirname(@__DIR__)
    inputs = book(joinpath(dirname(root), "round2/va-inputs"), joinpath(root, "fixtures/va.json"))
    path = joinpath(@__DIR__, "models/va.jl")
    text = read(path, String)
    cpu = load_model(text, path)
    device = load_model(replace(text, "@cells begin" => "const DEVICE_REAL = Float64\n@staticdevicecells begin"; count=1), path)
    Base.invokelatest(exercise, inputs, cpu, device)
end
function exercise(inputs, cpu, device)
    data, assumptions = typed_data(cpu, inputs), typed_assumptions(cpu, inputs)
    length_key, output_keys = roots(cpu, inputs)
    schedule = NativeCells.temporal_schedule(cpu, data, assumptions, length_key, output_keys, 735, 23)
    native, widths = NativeCells.device_month_program(cpu, inputs, schedule, Float64)
    Core.eval(device, native)
    project = Base.invokelatest(getfield, device, :static_project)
    fields = book_fields(data, Float64, identity)
    refs = book_fields(assumptions, Float64, x -> x isa AbstractVector ? Tuple(x) : x)
    mktempdir() do folder
        output = joinpath(folder, "series.bin")
        for (writer, chunks) in ((Prior.run_static_device, (7,)), (run_static_device, (1,4,7,23,24)))
            for chunk in chunks
                req = Dict("action"=>"gpu-check-cpu","book"=>"shipped","gpuChunk"=>chunk,"reps"=>1,"output"=>output)
                Base.invokelatest(writer, project, fields, refs, widths, Float64, req, inputs.metadata, 23, 735, 20)
                baseline = writer === Prior.run_static_device
                if baseline
                    @assert filesize(output) == 7 * 735 * 20 * 8
                else
                    @assert filesize(output) == 23 * 735 * 20 * 8
                    expected = reinterpret(Float64, read(joinpath(inputs.dir,"results_shipped.bin")))
                    actual = reinterpret(Float64, read(output))
                    @assert all(isfinite, actual) && all(isfinite, expected)
                    @assert all(abs.(actual .- expected) .<= 1e-6 .+ 1e-10 .* abs.(expected))
                    @assert all(iszero, actual[iszero.(expected)])
                end
                emit(Dict("baseline"=>baseline, "requested"=>chunk, "bytes"=>filesize(output)))
            end
        end
    end
end
check()
