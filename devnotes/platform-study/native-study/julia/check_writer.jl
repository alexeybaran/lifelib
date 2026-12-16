# Host I/O regression in isolation. No CUDA, projection or pricing validation.
macro cuda(args...)
    :(error("This test must never launch a device kernel"))
end
module NativeCells
struct DeviceHistory{T} end
Base.zero(::Type{DeviceHistory{T}}) where {T} = DeviceHistory{T}()
StaticDevicePolicy(data, assumptions, row, real, integer, boolean, errors, lane, epoch) = (data, row, lane)
end
elapsed(t) = (time_ns() - t) / 1e9
emit(x) = @assert !x["gpu_execution"]
include(isempty(ARGS) ? "gpu_static.jl" : abspath(only(ARGS)))

function copy_lane(policy, series)
    data, row, lane = policy
    @views series[:, :, lane] .= data.values[:, :, row+1]
    return Int32(0)
end

mktempdir() do folder
    # Every lane and coordinate is distinct. A padded or stale lane cannot match.
    values = reshape(collect(1.0:338100.0), 735, 20, 23)
    output = joinpath(folder, "series.bin")
    for chunk in (7, 1, 4, 23, 24)
        request = Dict("action"=>"gpu-check-cpu", "book"=>"shipped",
                       "output"=>output, "reps"=>1, "gpuChunk"=>chunk)
        run_static_device(copy_lane, (;values), nothing, (1,1,1), Float64,
                          request, nothing, 23, 735, 20)
        println("chunk=$chunk bytes=", filesize(output))
        @assert read(output) == reinterpret(UInt8, vec(values))
    end
end
