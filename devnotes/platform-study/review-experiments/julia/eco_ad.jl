# Sensitivity by automatic differentiation: d(pv of liability cash flows)/d(parallel rate shift)
# through the @relmodel-generated code, with ForwardDiff (dual numbers), against bump-and-revalue.
# Usage: julia --project=ENV eco_ad.jl
t0 = time(); using ForwardDiff; t_load = time() - t0
include("common.jl"); include("relmodel.jl"); include("liab_rel.jl")
N, T = 1000, 600
b = liab_inputs(N); rate = make_inputs(N, 1, T).rates[1]
pv(shift) = liab_fused(T; av0=b.av0, guar=b.guar, sc0=b.sc0, qx=b.qx, lapse0=b.lapse0, rate=rate .+ shift).pv_cf[end]
pv(0.0); t_val = minimum(@elapsed(pv(0.0)) for _ in 1:5)
t_first = @elapsed d = ForwardDiff.derivative(pv, 0.0)
t_ad = minimum(@elapsed(ForwardDiff.derivative(pv, 0.0)) for _ in 1:5)
h = 1e-6; fd = (pv(h) - pv(-h)) / 2h
# a gradient with respect to 12 key-rate shifts in one pass
bumps(k) = [((t - 1) ÷ 50 + 1 == k) ? 1.0 : 0.0 for t in 0:T]
B = hcat((bumps(k) for k in 1:12)...)
pvk(s) = liab_fused(T; av0=b.av0, guar=b.guar, sc0=b.sc0, qx=b.qx, lapse0=b.lapse0, rate=rate .+ B * s).pv_cf[end]
g = ForwardDiff.gradient(pvk, zeros(12)); t_grad = minimum(@elapsed(ForwardDiff.gradient(pvk, zeros(12))) for _ in 1:3)
println("ForwardDiff load $(round(t_load, digits=2)) s; one valuation $(round(t_val * 1e3, digits=2)) ms; derivative by AD $(round(t_ad * 1e3, digits=2)) ms ",
        "(first call $(round(t_first, digits=2)) s); AD = $d, central difference = $fd, relative gap $(abs(d - fd) / abs(d))")
println("12 key-rate sensitivities in one pass: $(round(t_grad * 1e3, digits=2)) ms (bump-and-revalue would be 24 valuations = $(round(24 * t_val * 1e3, digits=2)) ms); sum of key rates = $(sum(g))")
