# Round 2: check a py2jl2.py translation against every value live modelx cached (dump_model.py), and time it.
# Usage: julia -t 1 check_model.jl GENERATED.jl DUMP_DIR [DRIVER_CELL=net_cf]
t0 = time(); include(ARGS[1]); t_include = time() - t0
dump = ARGS[2]; driver = length(ARGS) > 2 ? ARGS[3] : "net_cf"
function parse_ref(path)
    txt = read(path, String); out = Dict{String,Int}()
    for m in eachmatch(r"\"(\w+)\": \{\s*\"rows\": (\d+),\s*\"nargs\": (\d+)", txt); out[m.captures[1]] = parse(Int, m.captures[3]); end
    return out
end
nargs = parse_ref(joinpath(dump, "ref.json"))
refs = Dict(c => permutedims(reshape(reinterpret(Float64, read(joinpath(dump, "ref", c * ".bin"))), 5, :)) for c in keys(nargs) if haskey(CELLS, c))
missing_cells = sort([c for c in keys(nargs) if !haskey(CELLS, c)])
call(f, p, r, n) = n == 0 ? f(p) : n == 1 ? f(p, Int(r[2])) : n == 2 ? f(p, Int(r[2]), Int(r[3])) : f(p, Int(r[2]), Int(r[3]), Int(r[4]))
function replay!(p, point, refs, nargs, stats, bad)
    reset!(p, point)
    for (c, rows) in refs
        f = CELLS[c]; n = nargs[c]
        for k in axes(rows, 1)
            rows[k, 1] == point || continue
            v = Float64(call(f, p, view(rows, k, :), n)); w = rows[k, 5]; stats[1] += 1
            if v === w || v == w; stats[2] += 1
            else stats[3] = max(stats[3], abs(v - w) / max(abs(w), 1e-300)); stats[4] += 1; bad[c] = get(bad, c, 0) + 1; end
        end
    end
end
npoints = length(D_point_id.a); p = Proj(); stats = zeros(4); bad = Dict{String,Int}()
t_check = @elapsed for point in 0:npoints-1; replay!(p, point, refs, nargs, stats, bad); end
println("check against live modelx: $(Int(stats[1])) values of $(length(refs)) cells over $npoints points: $(Int(stats[2])) bit-equal, $(Int(stats[4])) differ, max relative difference $(stats[3])",
        isempty(bad) ? "" : "; cells that differ: $bad", isempty(missing_cells) ? "" : "; reference cells with no translation: $missing_cells")
const DRV = CELLS[driver]
function run_driver(p, f::F, npoints) where {F}
    months = 0; acc = 0.0
    for point in 0:npoints-1
        reset!(p, point); n = C_proj_len(p); months += n
        for t in 0:n-1; acc += f(p, t); end
    end
    return months, acc
end
tc = @elapsed run_driver(p, DRV, npoints)
months, acc = run_driver(p, DRV, npoints)
t = minimum(1:7) do _; @elapsed run_driver(p, DRV, npoints); end
println("include $(round(t_include, digits=2)) s; first driver run (compiles) $(round(tc, digits=2)) s; $driver over $npoints points, $months policy-months: $(round(t*1e3, digits=2)) ms = $(round(t/months*1e6, digits=2)) us per policy-month, 1 thread; sum $(acc); maxrss $(Sys.maxrss() >> 20) MB")
