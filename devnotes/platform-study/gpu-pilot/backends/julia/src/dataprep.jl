# Native data preparation (the owner's "connect native data layers"): `./run.sh data-prep MODEL OUT`.
# The Julia data layer of task P2 (src/data/datalib.jl and one builder per model, src/data/<model>.jl) reads
# the stored model folder lifelib/libraries/uslib/products/<product>/<MODEL>/ and its CSVs (no modelx, no
# Python) and writes OUT/data.json and OUT/data/NAME.bin (float64/int64, column-major): every input field the
# schedule names, with the schedule's names, types and shapes. loop-run, gpu-run and gpu-check-cpu then read
# OUT (recorded in build/data_<model>.path) instead of the old prepared folders.
module DataPrep

using JSON
include(joinpath(@__DIR__, "data", "datalib.jl"))

const PRODUCTS = Dict("myga" => ("fixed_deferred_annuity", "MYGA_US_SEC"),
                      "ulsg" => ("guaranteed_ul", "ULSG_US_SEC"),
                      "va" => ("variable_annuity", "VA_US_SEC"))

"The stored model folder: PILOT_MODEL_DIR, else lifelib's own copy beside this folder."
function model_dir(here, model)
    haskey(ENV, "PILOT_MODEL_DIR") && return ENV["PILOT_MODEL_DIR"]
    prod, name = PRODUCTS[model]
    return normpath(joinpath(here, "..", "..", "..", "..", "..", "lifelib", "libraries", "uslib", "products", prod, name))
end

"Build the model's data values with its builder (in a module of its own)."
function build(here, model)
    m = Module(:Builder)
    Core.eval(m, :(const DataLib = $DataLib))
    Core.eval(m, :(using .DataLib))
    Base.include(m, joinpath(@__DIR__, "data", model * ".jl"))
    return Base.invokelatest(getfield(m, :build_data), model_dir(here, model))
end

"""Prepare MODEL into OUT. Checks every schedule field against the prepared values: present, dtype, shape,
and a scalar's value equal to the schedule's. Returns the summary."""
function prepare(here, sched, model, out)
    t0 = time_ns()
    D = build(here, model)
    S = JSON.parsefile(sched)
    mkpath(joinpath(out, "data"))
    meta = Dict{String,Any}()
    nfields = 0; problems = String[]
    for f in S["inputs"]["fields"]
        nm = f["name"]
        haskey(D, nm) || (push!(problems, "$nm: not produced"); continue)
        v = D[nm]
        nfields += 1
        if f["role"] == "scalar"
            meta[nm] = Dict("kind" => "scalar", "value" => v)
            Float64(v) == Float64(f["value"] isa Bool ? Int(f["value"]) : f["value"]) ||
                push!(problems, "$nm: $v, schedule $(f["value"])")
            continue
        end
        a = f["dtype"] == "i64" ? Array{Int64}(v) : Array{Float64}(v)
        collect(size(a)) == Int.(f["shape"]) || push!(problems, "$nm: shape $(size(a)), schedule $(f["shape"])")
        write(joinpath(out, "data", nm * ".bin"), a)
        meta[nm] = Dict("kind" => "array", "dtype" => f["dtype"] == "i64" ? "int64" : "float64", "shape" => collect(size(a)))
    end
    open(io -> JSON.print(io, meta, 1), joinpath(out, "data.json"), "w")
    secs = (time_ns() - t0) / 1e9
    return Dict("fields" => nfields, "schedule_fields" => length(S["inputs"]["fields"]), "built_values" => length(D),
                "problems" => problems, "prepare_s" => secs, "model_dir" => model_dir(here, model), "out" => out)
end


"""DV01: every field that MYGA's data layer also produces is taken from it (the policy and table fields are the
MYGA model's, checked equal); the rest stay as shipped files (`SHIPPED`): the ESG price table esg_P and the
key-rate shock months. The item parameters and imports are set at run time and have no file."""
const SHIPPED = ("esg_P", "shock_key_months")
function prepare_dv01(here, sched, shipped_dir, out)
    t0 = time_ns()
    D = build(here, "myga")
    S = JSON.parsefile(sched)
    fields = Dict{String,Any}()
    for X in (S, S["levels"][1]["schedule"]), f in X["inputs"]["fields"]
        fields[f["name"]] = f
    end
    mkpath(joinpath(out, "data"))
    meta = Dict{String,Any}(); from_layer = String[]; from_ship = String[]; problems = String[]
    for (nm, f) in sort(collect(fields); by = first)
        f["role"] in ("item_param", "import") && continue
        if f["role"] == "scalar"
            v = haskey(D, nm) ? D[nm] : f["value"]
            meta[nm] = Dict("kind" => "scalar", "value" => v)
            haskey(D, nm) ? push!(from_layer, nm) : push!(from_ship, nm)
            continue
        end
        if nm in SHIPPED || !haskey(D, nm)
            # the pilot's original DV01 inputs (round2/pilot-inputs/dv01): esg_P.bin at its top, the rest in data/
            src = isfile(joinpath(shipped_dir, nm * ".bin")) ? joinpath(shipped_dir, nm * ".bin") : joinpath(shipped_dir, "data", nm * ".bin")
            cp(src, joinpath(out, "data", nm * ".bin"); force = true)
            meta[nm] = Dict("kind" => "array", "dtype" => f["dtype"] == "i64" ? "int64" : "float64", "shape" => Int.(f["shape"]))
            filesize(src) == 8 * prod(Int.(f["shape"])) || push!(problems, "$nm: $(filesize(src)) bytes")
            push!(from_ship, nm)
        else
            a = f["dtype"] == "i64" ? Array{Int64}(D[nm]) : Array{Float64}(D[nm])
            collect(size(a)) == Int.(f["shape"]) || push!(problems, "$nm: shape $(size(a)), schedule $(f["shape"])")
            write(joinpath(out, "data", nm * ".bin"), a)
            meta[nm] = Dict("kind" => "array", "dtype" => f["dtype"] == "i64" ? "int64" : "float64", "shape" => collect(size(a)))
            push!(from_layer, nm)
        end
    end
    open(io -> JSON.print(io, meta, 1), joinpath(out, "data.json"), "w")
    return Dict("fields_from_data_layer" => from_layer, "fields_shipped" => from_ship,
                "run_time_fields" => sort([k for (k, f) in fields if f["role"] in ("item_param", "import")]),
                "problems" => problems, "prepare_s" => (time_ns() - t0) / 1e9, "out" => out)
end
end
