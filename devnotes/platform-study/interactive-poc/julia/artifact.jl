using SHA

image_name() = Symbol("ActuarialProduction_", bytes2hex(sha256(BUILD))[1:16])

function build_image(src, meta)
    root = joinpath(BUILD, "packages")
    name = image_name()
    dir = joinpath(root, string(name), "src")
    mkpath(dir)
    write(joinpath(dir, "model.jl"), src)
    entry = """
    module $name
    include($(repr(joinpath(BACKEND, "src", "runtime.jl"))))
    include($(repr(joinpath(BACKEND, "src", "host.jl"))))
    include($(repr(joinpath(BACKEND, "src", "loop.jl"))))
    include("model.jl")
    function warm(data)
        model = Host.model_tuple(GM)
        df, dd, di = Host.layout_data(GM, data, GM.P)
        Loop.run_book(model, df, dd, di, GM.P, 1; shipped=true, ord=nothing)
    end
    if ccall(:jl_generating_output, Cint, ()) == 1
        warm($(repr(INPUTS)))
    end
    end
    """
    write(joinpath(dir, string(name) * ".jl"), entry)
    write(joinpath(BUILD, "meta.json"), JSON.json(meta))
    pushfirst!(LOAD_PATH, root)
    id = Base.identify_package(string(name))
    start = time_ns()
    image = Base.compilecache(id)
    image isa Exception && throw(image)
    return Dict("image_paths" => collect(image), "compile_s" => (time_ns() - start) / 1e9,
                "artifact_bytes" => sum(filesize(path) for path in image if path !== nothing))
end

function reload_image()
    pushfirst!(LOAD_PATH, joinpath(BUILD, "packages"))
    id = Base.identify_package(string(image_name()))
    id === nothing && error("Production package image has no source entry point")
    Base.isprecompiled(id) || error("Julia package image is missing or stale. Rebuild the model.")
    start = time_ns()
    package = Base.require(Main, image_name())
    load_s = (time_ns() - start) / 1e9
    result = Base.invokelatest(run_loop, package.GM, JSON.parsefile(joinpath(BUILD, "meta.json")),
                               package.Host, package.Loop, package.RT)
    result["artifact_load_s"] = load_s
    return result
end
