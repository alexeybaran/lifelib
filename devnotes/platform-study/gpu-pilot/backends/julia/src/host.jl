# Host side shared by every form: the generated model module loaded from its source, the book's data laid
# out as the generated code reads it, the error summary and the output files.
module Host

using JSON
using ..RT

"""The generated source's identity: the schedule's and the generator's bytes, the precision, the double set, the
generator's switches and the Julia version. Equal keys give the same source."""
function gen_key(schedule, prec, double)
    sw = [get(ENV, v, "") for v in ("PILOT_GEN_INLINE", "PILOT_ROUND_F64", "PILOT_F32_REDUCE")]
    return string(hash((read(schedule), read(joinpath(@__DIR__, "gen.jl")), prec, double, sw, string(VERSION))); base = 16)
end

"""Generate (src/gen.jl) and write the model's source; returns (path, meta, generate_s). The source written by an
earlier build or run is reused when its key (`gen_key`) is unchanged (speed round: generation costs about 5 s of
JIT each process); PILOT_GEN_CACHE=0 always regenerates."""
function generate(gen, schedule, prec, dir; double = nothing)
    t = time_ns()
    mkpath(dir)
    path = joinpath(dir, "model_$(prec).jl"); mpath = joinpath(dir, "meta_$(prec).json")
    kpath = joinpath(dir, "model_$(prec).key")
    key = gen_key(schedule, prec, double)
    if get(ENV, "PILOT_GEN_CACHE", "1") == "1" && isfile(path) && isfile(mpath) && isfile(kpath) && read(kpath, String) == key
        return path, JSON.parsefile(mpath), (time_ns() - t) / 1e9
    end
    src, meta = gen.gen_model(schedule, prec; double = double)
    write(path, src)
    write(mpath, JSON.json(meta))
    write(kpath, key)
    return path, meta, (time_ns() - t) / 1e9
end

"The generated module's functions and sizes as one value (its type specialises the drivers)."
model_tuple(GM) = (constants = GM.constants, month = GM.month, month_ng = GM.month_ng, Q = GM.Q, T = GM.T, P = GM.P, DMAX = GM.DMAX,
                   NDISC = GM.NDISC, QDELAY = GM.QDELAY, DDELAY = GM.DDELAY, NSLOT_F = GM.NSLOT_F,
                   NSLOT_D = GM.NSLOT_D, NSLOT_I = GM.NSLOT_I)

"Load a generated source; returns the module holding its model modules (GM, and GV for a nested model)."
function load_container(path)
    m = Module(:Loaded)
    Core.eval(m, :(const RT = $RT))
    Base.include(m, path)
    return m
end

"Load a generated model source into a fresh module under `parent` (the module is named GM inside)."
function load_model(parent::Module, path)
    m = Module(:Loaded)
    Core.eval(m, :(const RT = $RT))
    Base.include(m, path)
    return Base.invokelatest(getfield, m, :GM)
end

"Generate and load a model in memory, with an optional native expression transformation."
function compile_model(gen, schedule, prec; transform=identity)
    t = time_ns()
    source, meta = gen.gen_model(schedule, prec)
    generated = (time_ns() - t) / 1e9
    t = time_ns()
    container = Module(:Loaded)
    Core.eval(container, :(const RT = $RT))
    Base.include_string(transform, container, source, "$(schedule)[$prec]")
    return Base.invokelatest(getfield, container, :GM), meta, generated, (time_ns() - t) / 1e9
end

"""The book's data as the generated code reads it: shared tables once, per-row fields with `nrows` rows
(row r = shipped row r mod P). Floats of the single-precision store are rounded to binary32 once, here."""
function layout_data(GM, inputs, nrows)
    meta = JSON.parsefile(joinpath(inputs, "data.json"))
    P = GM.P
    df = zeros(Float32, GM.FIX.df + GM.PERROW.df * nrows)
    dd = zeros(Float64, GM.FIX.dd + GM.PERROW.dd * nrows)
    di = zeros(Int64, GM.FIX.di + GM.PERROW.di * nrows)
    st = (df = df, dd = dd, di = di)
    for (name, s, shared, base, n) in GM.LAYOUT
        dt = meta[name]["dtype"] == "float64" ? Float64 : Int64
        src = reinterpret(dt, read(joinpath(inputs, "data", name * ".bin")))
        dest = st[s]; fix = GM.FIX[s]; E = eltype(dest)
        if shared
            length(src) == n || error("$name: $(length(src)) elements, expected $n")
            for j in 1:n
                dest[base + j] = E(src[j])
            end
        else
            length(src) == P * n || error("$name: $(length(src)) elements, expected $(P * n)")
            for j in 0:n-1, r in 0:nrows-1
                dest[fix + nrows * (base + j) + r + 1] = E(src[(r % P) + P * j + 1])
            end
        end
    end
    return df, dd, di
end

"""As layout_data, with the per-row fields materialised for a book of N policies whose policy n reads data
row rowof(n) (0-based): the nested model's books (twins1050: n mod 7; N: n mod 14)."""
function layout_data_rows(GM, inputs, N, rowof)
    meta = JSON.parsefile(joinpath(inputs, "data.json"))
    P = GM.P
    df = zeros(Float32, GM.FIX.df + GM.PERROW.df * N)
    dd = zeros(Float64, GM.FIX.dd + GM.PERROW.dd * N)
    di = zeros(Int64, GM.FIX.di + GM.PERROW.di * N)
    st = (df = df, dd = dd, di = di)
    for (name, s, shared, base, n) in GM.LAYOUT
        dt = meta[name]["dtype"] == "float64" ? Float64 : Int64
        src = reinterpret(dt, read(joinpath(inputs, "data", name * ".bin")))
        dest = st[s]; fix = GM.FIX[s]; E = eltype(dest)
        if shared
            for j in 1:n
                dest[base + j] = E(src[j])
            end
        else
            for j in 0:n-1, r in 0:N-1
                dest[fix + N * (base + j) + r + 1] = E(src[rowof(r) + P * j + 1])
            end
        end
    end
    return df, dd, di
end

"Errors of a run: {policies, flags, first_policy, first_cell_id} (BACKEND-TASK section 4)."
errs_json(cnt, flags, firstp, cell) = Dict("policies" => cnt, "flags" => flags,
                                           "first_policy" => firstp < 0 ? nothing : firstp,
                                           "first_cell_id" => cell == 0 ? nothing : cell)

book_n(meta, book) = book == "shipped" ? meta["P"] : book == "timing" ? meta["timing_policies"] : parse(Int, book)

function out_path(meta, book, out)
    mkpath(out)
    book == "shipped" && return joinpath(out, meta["check"]["shipped_out"])
    book == "timing" && return joinpath(out, meta["check"]["timing_out"])
    return joinpath(out, "totals_$(parse(Int, book)).bin")
end

"Row-major [Q][T] file from totals tot[t, q]."
write_totals(path, tot::Matrix{Float64}) = write(path, vec(tot))   # column-major [T, Q] = row-major [Q][T]

end
