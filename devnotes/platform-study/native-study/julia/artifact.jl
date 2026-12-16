using SHA

image_name(directory) = Symbol("NativeActuarial_", bytes2hex(sha256(abspath(directory)))[1:16])

function build_image(request)
    directory = request["artifact"]
    name = image_name(directory)
    source_dir = joinpath(directory, string(name), "src")
    mkpath(source_dir)
    model_path = joinpath(source_dir, "model.jl")
    cp(request["source"], model_path; force=true)
    props = Dict("fixture_product" => basename(request["inputs"]),
                "source_sha256" => bytes2hex(sha256(read(model_path))), "julia_version" => string(VERSION))
    write(joinpath(directory, "manifest.json"), JSON.json(props))
    for file in ("run.jl", "NativeCells.jl", "NativeLoop.jl", "TemporalSchedule.jl", "StaticDevice.jl", "FastMonth.jl", "revise.jl", "artifact.jl")
        cp(joinpath(@__DIR__, file), joinpath(source_dir, file); force=true)
    end
    mode = request["mode"]
    calibration = "book($(repr(request["inputs"])), $(repr(get(request, "supplement", nothing))))"
    fast_container = mode == "fast" ? "module FastCode\nimport ..NativeCells\nend" : ""
    compile_program = if mode == "fast"
        "compile_fast(PRODUCT, read(path, String), path, $calibration; container=FastCode)"
    else
        "compile_projection(PRODUCT, read(path, String), path, $calibration, $(repr(mode)))"
    end
    statement = """
    module $name
    include("run.jl")
    const PRODUCT = include("model.jl")
    $fast_container
    const PROGRAM = if $(mode in ("loop", "static", "fast", "native-recursive"))
        path = joinpath(@__DIR__, "model.jl")
        $compile_program
    end
    function project(req)
        run_projection(PRODUCT, book(req["inputs"], get(req, "supplement", nothing)), req, PROGRAM)
    end
    if ccall(:jl_generating_output, Cint, ()) == 1
        project($(repr(merge(request, Dict("book"=>"shipped", "workers"=>1, "reps"=>1,
                  "output"=>joinpath(directory, "warmup.bin"))))))
    end
    end
    """
    write(joinpath(source_dir, string(name) * ".jl"), statement)
    pushfirst!(LOAD_PATH, directory)
    start = time_ns()
    artifacts = Base.compilecache(Base.identify_package(string(name)))
    artifacts isa Exception && throw(artifacts)
    emit(Dict("step"=>"artifact_build", "seconds"=>elapsed(start), "bytes"=>sum(filesize, filter(!isnothing, collect(artifacts))),
              "paths"=>collect(artifacts)))
end

function reload_image(request)
    directory = request["artifact"]
    name = image_name(directory)
    pushfirst!(LOAD_PATH, directory)
    id = Base.identify_package(string(name))
    (id !== nothing && Base.isprecompiled(id)) || error("Package image is missing or stale")
    start = time_ns()
    package = Base.require(@__MODULE__, name)
    emit(Dict("step"=>"artifact_load", "seconds"=>elapsed(start)))
    Base.invokelatest(package.project, request)
end
