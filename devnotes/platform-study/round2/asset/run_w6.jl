# Round 2: check the Julia port of the W6 asset step against the project's plain-Python reference and time it.
# Usage: julia -t THREADS run_w6.jl DUMP_DIR
t0 = time(); include(joinpath(@__DIR__, "w6step.jl")); t_inc = time() - t0
dir = ARGS[1]
t_load = @elapsed L = load_w6(dir)
meta = read(joinpath(dir, "meta.json"), String)
trials = [reinterpret(Float64, parse(UInt64, "0")) for _ in 1:0]
hexs = [m.captures[1] for m in eachmatch(r"\"(-?0x[0-9a-f.]+p[-+]?\d+)\"", meta)]
pyhex(s) = ccall(:strtod, Float64, (Cstring, Ptr{Cvoid}), s, C_NULL)
trials = pyhex.(hexs)
NQ = nq(L); NB = length(trials)
ref = reshape(reinterpret(Float64, read(joinpath(dir, "ref_months.bin"))), NQ, L.T, NB)
ninst = [parse(Int, x.match) for x in eachmatch(r"\d+", match(r"\"n_inst\": \[([^\]]*)\]", meta).captures[1])]
NINST = maximum(ninst); refu = permutedims(reshape(reinterpret(Float64, read(joinpath(dir, "ref_units.bin"))), NINST, NB))
out = zeros(NQ, L.T)
t_first = @elapsed run_w6!(out, L, trials[1])
tot = 0; eq = 0; ueq = 0; utot = 0; worst = 0.0
for (ib, b) in enumerate(trials)
    u, ig = run_w6!(out, L, b)
    global tot += length(out); global eq += count(out .== view(ref, :, :, ib))
    global worst = max(worst, maximum(abs.(out .- view(ref, :, :, ib)) ./ max.(abs.(view(ref, :, :, ib)), 1e-300)))
    global utot += ninst[ib]; global ueq += (length(u) == ninst[ib]) ? count(u .== view(refu, ib, 1:ninst[ib])) : 0
end
println("W6 asset step, $(L.nopen) opening instruments, $(L.T) months, $NB trial amounts: $eq of $tot monthly values bit-equal to the Python reference ",
        "(max relative difference $worst); final units $ueq of $utot bit-equal; instruments after the run (trial 1): $(ninst[1])")
rep = minimum(1:15) do _; @elapsed run_w6!(out, L, trials[1]); end
rep0 = minimum(1:15) do _; @elapsed run_w6!(nothing, L, trials[1]); end
alloc = @allocated run_w6!(out, L, trials[1])
tsolve = minimum(1:3) do _; @elapsed solve_w6(L, 0.0; trials = 12); end
bstar = solve_w6(L, 0.0; trials = 40)
gc0 = Base.gc_num().total_time
nt = Threads.nthreads(); nruns = 64
tpar = minimum(1:3) do _
    @elapsed Threads.@threads :static for k in 1:nruns
        run_w6!(nothing, L, trials[1] + 0.0 * k)
    end
end
tser = minimum(1:2) do _; @elapsed for k in 1:nruns; run_w6!(nothing, L, trials[1]); end; end
println("  load average $(read("/proc/loadavg", String)[1:14]); include $(round(t_inc, digits=2)) s, load inputs $(round(t_load, digits=2)) s, first run (compiles) $(round(t_first * 1e3, digits=1)) ms")
println("  repeat run, recording 34 quantities per month: $(round(rep * 1e3, digits=2)) ms; without recording: $(round(rep0 * 1e3, digits=2)) ms; allocated per run $(round(alloc / 1024, digits=1)) KB")
println("  funding solve by bisection, 12 trials: $(round(tsolve * 1e3, digits=1)) ms = $(round(tsolve / 12 * 1e3, digits=2)) ms per trial; amount with final value 0: $(bstar) (base $(L.ratio * L.liab0))")
println("  $nruns runs: $(round(tser, digits=3)) s serial, $(round(tpar, digits=3)) s on $nt thread(s) (shared read-only inputs); maxrss $(Sys.maxrss() >> 20) MB; GC time in the parallel part $(round((Base.gc_num().total_time - gc0) / 1e6, digits=1)) ms")
