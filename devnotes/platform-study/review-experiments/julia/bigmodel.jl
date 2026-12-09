# Review experiment: compile time and speed of @relmodel on a model with hundreds of variables:
# the liability toy declared K times with distinct names, interleaved (as scaling/bigmodel.py).
# Usage: julia bigmodel.jl K N S
include("common.jl"); include("relmodel.jl")
K, N, S = parse.(Int, ARGS[1:3]); T = 600
src = read("liab_rel.jl", String)
blk = Meta.parse(src[findfirst("begin", src)[1]:findfirst("\nend", src)[end]])
defs = [x for x in blk.args if !(x isa LineNumberNode)]
isdirective(d) = d isa Expr && d.head == :macrocall && d.args[1] in (Symbol("@inputs"), Symbol("@series"))
name_of(d) = (d isa Expr && d.head == :macrocall) ? d.args[end].args[1].args[1] : d.args[1].args[1]
names = Set(name_of(d) for d in defs if !isdirective(d))
rename(e, k) = e isa Symbol ? (e in names ? Symbol(e, "_", k) : e) : e isa Expr ? Expr(e.head, (rename(a, k) for a in e.args)...) : e
big = Expr(:block, filter(isdirective, defs)..., (rename(d, k) for d in defs if !isdirective(d) for k in 1:K)...)
t_expand = @elapsed code = RelModel.build(:bigmodel, big)
t_eval = @elapsed eval(code)
b = liab_inputs(N); rates = make_inputs(N, S, T).rates
run() = [bigmodel(T; av0=b.av0, guar=b.guar, sc0=b.sc0, qx=b.qx, lapse0=b.lapse0, rate=r).pv_cf_1[end] for r in rates]
t_first = @elapsed Base.invokelatest(run)
t_run = minimum(@elapsed(Base.invokelatest(run)) for _ in 1:3)
println("julia-relmodel-big variables=$(19K) N=$N S=$S T=$T: macro $(round(t_expand, digits=2)) s, eval $(round(t_eval, digits=2)) s, ",
        "first call (compile + run) $(round(t_first, digits=2)) s, run $(round(t_run, digits=3)) s = $(round(t_run * 1e9 / (N * S * T * 19K), digits=3)) ns per variable value")
