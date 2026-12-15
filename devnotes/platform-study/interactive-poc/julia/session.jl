using JSON

const ROOT = dirname(@__DIR__)
const TOOLKIT = ARGS[1]
const SOURCE = ARGS[2]
const INPUTS = ARGS[3]
const TASK = ARGS[4]
const MODE = ARGS[5]
const SRC = joinpath(TOOLKIT, "pilot", "julia", "src")

include(joinpath(SRC, "Common.jl"))
include(joinpath(SRC, "Cells.jl"))
include(joinpath(SRC, "ModelIO.jl"))
include(joinpath(SRC, "proj_driver.jl"))
include("revise.jl")

function load_model(source)
    container = Module(:ActuarialModel)
    for (name, value) in (:Cells => Cells, :ModelIO => ModelIO)
        Core.eval(container, :(const $name = $value))
    end
    Base.include_string(container, source, SOURCE)
end

function cell(model, data, refs, cache, idx, name, args)
    item = get!(cache, idx) do
        Cells.space_item(model.Model(refs, data), Val(:Projection), idx)
    end
    getfield(model, Symbol(name))(item, args...)
end

function with_assumption(refs::T, value) where {T}
    return T((name === :expense_maint ? Float64(value) : getfield(refs, name)
              for name in fieldnames(T))...)
end

function emit(result)
    println(JSON.json(result))
    flush(stdout)
end

function main()
    start = time_ns()
    model_source = read(SOURCE, String)
    model = load_model(model_source)
    model_loading_s = (time_ns() - start) / 1e9
    if MODE == "recursive"
        out, book, workers = ARGS[6:8]
        Base.invokelatest(ProjDriver.main, model, :Projection, TASK, INPUTS,
                          out, book, parse(Int, workers))
        emit(Dict("model_loading_s" => model_loading_s, "mode" => "recursive"))
        return
    end

    start = time_ns()
    refs, data, _, _, _ = Base.invokelatest(ProjDriver.load_book, model, INPUTS, "shipped")
    original_refs = refs
    cache = Dict{Int, Any}()
    emit(Dict("model_loading_s" => model_loading_s, "data_loading_s" => (time_ns() - start) / 1e9,
              "expense_maint" => refs.expense_maint))
    for line in eachline(stdin)
        start = time_ns()
        try
            request = JSON.parse(line)
            command = request["command"]
            result = Dict{String,Any}()
            if command == "cell"
                sample = @timed Base.invokelatest(cell, model, data, refs, cache,
                    Int(request["policy"]), request["cell"], Int.(request["args"]))
                result["value"] = sample.value
                result["compile_s"] = sample.compile_time
                result["recompile_s"] = sample.recompile_time
            elseif command == "assumption"
                refs = Base.invokelatest(with_assumption, refs, request["value"])
                empty!(cache)
            elseif command == "reload"
                new_source = request["source"]
                changed = Base.invokelatest(revise_bodies!, model, model_source, new_source)
                if changed === nothing
                    new_model = load_model(new_source)
                    new_refs, new_data, _, _, _ = Base.invokelatest(ProjDriver.load_book, new_model, INPUTS, "shipped")
                    refs = Base.invokelatest(with_assumption, new_refs, refs.expense_maint)
                    model, original_refs, data = new_model, new_refs, new_data
                end
                model_source = new_source
                result["replaced_methods"] = changed
                empty!(cache)
            elseif command == "reset"
                refs = original_refs
                empty!(cache)
            else
                error("Unknown session command $command")
            end
            result["elapsed_s"] = (time_ns() - start) / 1e9
            emit(result)
        catch err
            emit(Dict("error" => sprint(showerror, err)))
        end
    end
end

main()
