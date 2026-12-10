# Task P2: the general native data layer (Julia only): CSV reading and the operations the lifelib
# `Data` formulas use (column parsing, flags, groups in pandas' sorted order, numbering of a
# policy's key among a table's groups, step and keyed arrays), and the `Data` References read from
# the model's source. Per-model builders (src/data/<name>.jl) combine these.
module DataLib

export Table, read_csv, col, num, ints, flag, truthflag, sortkeys, keynumbers, groupby_sorted,
       groupby_sorted2, lookup, ints_or, keyof, sortrows, firstseen,
       data_refs, NAN

const NAN = NaN

"A CSV table: header and columns of raw strings."
struct Table
    header::Vector{String}
    cols::Dict{String,Vector{String}}
    n::Int
end

"Split one CSV line (double-quoted fields allowed)."
function splitcsv(line::AbstractString)
    out = String[]; buf = IOBuffer(); q = false
    for c in line
        if c == '"'
            q = !q
        elseif c == ',' && !q
            push!(out, String(take!(buf)))
        else
            write(buf, c)
        end
    end
    push!(out, String(take!(buf)))
    return out
end

function read_csv(path::AbstractString)
    lines = filter(!isempty, map(l -> rstrip(l, ['\r', '\n']), readlines(path)))
    header = splitcsv(lines[1])
    cols = Dict(h => String[] for h in header)
    for l in lines[2:end]
        f = splitcsv(l)
        for (k, h) in enumerate(header)
            push!(cols[h], k <= length(f) ? f[k] : "")
        end
    end
    return Table(header, cols, length(lines) - 1)
end

col(t::Table, c) = t.cols[c]
"pd.to_numeric(errors='coerce') as Float64 (empty or unparsable: NaN)"
num(t::Table, c) = [something(tryparse(Float64, strip(x)), NaN) for x in t.cols[c]]
"a whole-number column as Int (pandas reads '12' or '12.0')"
ints(t::Table, c) = [Int(parse(Float64, strip(x))) for x in t.cols[c]]
"(column == value) as 0/1"
flag(t::Table, c, v) = [x == v ? 1 : 0 for x in t.cols[c]]
"bool(value) of a pandas bool/number column as 0/1"
truthflag(t::Table, c) = [lowercase(strip(x)) in ("true", "1", "1.0", "yes") ? 1 :
                          (lowercase(strip(x)) in ("false", "0", "0.0", "", "no", "nan") ? 0 :
                           (something(tryparse(Float64, x), 1.0) != 0 ? 1 : 0)) for x in t.cols[c]]

"A key as pandas would compare it: a number if the text is one, else the text."
keyof(x::AbstractString) = (v = tryparse(Float64, strip(x)); v === nothing ? strip(x) : v)

"The distinct keys of a column in pandas groupby order (sorted; numbers numerically)."
function sortkeys(vals::AbstractVector)
    ks = unique(keyof.(vals))
    return sort(ks; lt = (a, b) -> (a isa Number && b isa Number) ? a < b : string(a) < string(b))
end

"For each row of `vals`, the 1-based number of its key among `keys` (0 if absent)."
keynumbers(keys, vals) = [something(findfirst(==(keyof(v)), keys), 0) for v in vals]

"Rows of a table grouped by a key column, in pandas groupby order: [(key, row indices)]."
groupby_sorted(t::Table, c) = [(k, findall(x -> keyof(x) == k, t.cols[c])) for k in sortkeys(t.cols[c])]

"Rows grouped by two key columns (pandas groupby([a, b]) order: sorted by a, then b)."
function groupby_sorted2(t::Table, a, b)
    ka = keyof.(t.cols[a]); kb = keyof.(t.cols[b])
    lt(x, y) = (x isa Number && y isa Number) ? x < y : string(x) < string(y)
    keys = sort(unique(collect(zip(ka, kb))); lt = (x, y) -> lt(x[1], y[1]) || (x[1] == y[1] && lt(x[2], y[2])))
    return [(k, findall(i -> (ka[i], kb[i]) == k, 1:t.n)) for k in keys]
end

"Row order of a table sorted by key columns (pandas sort_index on a MultiIndex)."
function sortrows(t::Table, cols...)
    ks = [keyof.(t.cols[c]) for c in cols]
    lt1(x, y) = (x isa Number && y isa Number) ? x < y : string(x) < string(y)
    function lt(i, j)
        for k in ks
            k[i] == k[j] && continue
            return lt1(k[i], k[j])
        end
        return false
    end
    return sort(collect(1:t.n); lt = lt)
end

"Number keys in order of first appearance along `order` (dict.fromkeys order): key -> 1, 2, ..."
function firstseen(vals, order)
    d = Dict{Any,Int}()
    for i in order
        k = keyof(vals[i]); haskey(d, k) || (d[k] = length(d) + 1)
    end
    return d
end

"Look up each policy's key in a table's key column: the row's value of column `c`, or NaN."
function lookup(t::Table, keycol, c, keys)
    kk = keyof.(t.cols[keycol]); v = num(t, c)
    return [(r = findfirst(==(keyof(x)), kk); r === nothing ? NaN : v[r]) for x in keys]
end

"Whole-number column with blanks as `missing_value` (pandas fillna)."
ints_or(t::Table, c, missing_value) = [(v = tryparse(Float64, strip(x)); v === nothing ? missing_value : Int(v)) for x in t.cols[c]]

"The References of a `Data` space source: `name = literal` lines (strings, ints, floats)."
function data_refs(path::AbstractString)
    out = Dict{String,Any}()
    for l in eachline(path)
        m = match(r"^([A-Za-z_]\w*) = (.+)$", l)
        m === nothing && continue
        v = strip(m.captures[2])
        if startswith(v, "\"") && endswith(v, "\"")
            out[m.captures[1]] = v[2:end-1]
        elseif (x = tryparse(Int, v)) !== nothing
            out[m.captures[1]] = x
        elseif (x = tryparse(Float64, v)) !== nothing
            out[m.captures[1]] = x
        end
    end
    return out
end

end
