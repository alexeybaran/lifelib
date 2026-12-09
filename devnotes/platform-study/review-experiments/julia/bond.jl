# The study's bond toy (experiments/toy/ref.py) in Julia.
#   direct   one sequential loop, a port of ref.py (compare toy/rust/src/main.rs)
#   rel      the same model as relationships (compare relproj/bond_model.py), scheduled by
#            @relmodel; discount tables, bond price and par coupon are direct code (kernels)
# Usage: julia -t THREADS bond.jl FORM N S T [out.bin]
# Environment EXP=libm uses the C library's exp (the study's contract: ref.py uses math.exp);
# the default is Julia's own exp.
const T0 = time()
include("common.jl"); include("relmodel.jl")

const LIBM_EXP = get(ENV, "EXP", "julia") == "libm"
@inline cexp(x::Float64) = LIBM_EXP ? ccall((:exp, "libm.so.6"), Float64, (Float64,), x) : exp(x)

# ------------------------------------------------------------------ kernels: direct code
"Discount factors of one month: df[k+1, b] for k = 0..360 months and bucket b = 1..4."
function discount_tables!(df::Matrix{Float64}, r, shape)
    @inbounds for b in 1:4, k in 0:KMAX
        df[k+1, b] = cexp(-(r + shape[k+1] + SPR[b]) * (k / 12.0))
    end
    return df
end
@inline function bond_price(df, b, coupon, m::Int)
    a = 0.0; k = m
    @inbounds while k > 0
        a += df[k+1, b]; k -= 6
    end
    return @inbounds coupon * 0.5 * a + df[m+1, b]
end
@inline function par_coupon(df, b, ten::Int)
    a = 0.0
    @inbounds for k in 6:6:ten
        a += df[k+1, b]
    end
    return @inbounds 2.0 * (1.0 - df[ten+1, b]) / a
end

# ------------------------------------------------------------------ direct
function scenario_direct(inp::BondInputs, rate, T)
    N = length(inp.m0)
    m = copy(inp.m0); c = copy(inp.c0); units = fill(1000.0, N); v = zeros(N); cash = 0.0
    df = zeros(KMAX + 1, 4); out_mv = zeros(T); out_cash = zeros(T)
    @inbounds for t in 1:T
        discount_tables!(df, rate[t+1], inp.shape)
        for i in 1:N
            m[i] -= 1
            mi = m[i]
            if mi % 6 == 0
                cash += units[i] * c[i] * 0.5
            end
            if mi == 0
                cash += units[i]
                units[i] = 0.0
                c[i] = par_coupon(df, inp.bucket[i], inp.tenor[i])
                m[i] = inp.tenor[i]
            end
        end
        cash -= inp.liab[t+1]
        mv = 0.0
        for i in 1:N
            v[i] = bond_price(df, inp.bucket[i], c[i], m[i])
            mv += units[i] * v[i]
        end
        excess = cash - 0.02 * (mv + cash)
        if excess > 0.0
            for i in 1:N
                units[i] += excess * inp.w / v[i]
            end
            cash -= excess; mv += excess
        elseif excess < 0.0 && mv > 0.0
            f = min(1.0, -excess / mv)
            for i in 1:N
                units[i] *= 1.0 - f
            end
            cash += f * mv; mv -= f * mv
        end
        out_mv[t] = mv; out_cash[t] = cash
    end
    return out_mv, out_cash
end

# ------------------------------------------------------------------ rel
@relmodel bond_rel begin
    @inputs tenor m0 c0 bucket
    @series rate liability
    @params weight curve_shape table
    @aux df(t) = discount_tables!(table, rate(t), curve_shape)
    months_before(t) = months(t - 1) - 1
    matured(t) = months_before(t) == 0
    months(t) = t == 0 ? m0 : (matured(t) ? tenor : months_before(t))
    coupon(t) = t == 0 ? c0 : (matured(t) ? par_coupon(df(t), bucket, tenor) : coupon(t - 1))
    coupon_cash(t) = Int(months_before(t)) % 6 == 0 ? units(t - 1) * coupon(t - 1) * 0.5 : 0.0
    redemption(t) = matured(t) ? units(t - 1) : 0.0
    units_held(t) = matured(t) ? 0.0 : units(t - 1)
    price(t) = bond_price(df(t), bucket, coupon(t), Int(months(t)))
    @total cash_before(t) = cash(t - 1) + sum_over(coupon_cash(t) + redemption(t)) - liability(t)
    @total value_before(t) = sum_over(units_held(t) * price(t))
    @total excess(t) = cash_before(t) - 0.02 * (value_before(t) + cash_before(t))
    @total purchase(t) = fmax(excess(t), 0.0)
    @total sale_fraction(t) = (excess(t) < 0.0 && value_before(t) > 0.0) ? fmin(1.0, -excess(t) / value_before(t)) : 0.0
    units(t) = t == 0 ? 1000.0 : units_held(t) * (1.0 - sale_fraction(t)) + purchase(t) * weight / price(t)
    @total cash(t) = t == 0 ? 0.0 : cash_before(t) - purchase(t) + sale_fraction(t) * value_before(t)
    @total market_value(t) = value_before(t) + purchase(t) - sale_fraction(t) * value_before(t)
end
function scenario_rel(inp::BondInputs, rate, T)
    r = bond_rel(T; tenor=inp.tenor, m0=inp.m0, c0=inp.c0, bucket=inp.bucket, rate=rate, liability=inp.liab,
                 weight=inp.w, curve_shape=inp.shape, table=zeros(KMAX + 1, 4))
    return r.market_value, r.cash
end

function run_all(f, inp, rates, T)
    res = Vector{Tuple{Vector{Float64},Vector{Float64}}}(undef, length(rates))
    Threads.@threads :static for s in eachindex(rates)
        res[s] = f(inp, rates[s], T)
    end
    return res
end
function main()
    form = ARGS[1]; N, S, T = parse.(Int, ARGS[2:4])
    f = form == "direct" ? scenario_direct : scenario_rel
    inp = make_inputs(N, S, T)
    t1 = time(); run_all(f, inp, inp.rates[1:min(S, Threads.nthreads())], min(T, 3)); first = time() - t1
    best = Inf; res = nothing
    for _ in 1:(S > 8 ? 2 : 3)
        t = @elapsed res = run_all(f, inp, inp.rates, T)
        best = min(best, t)
    end
    println("julia-bond-$form exp=$(LIBM_EXP ? "libm" : "julia") N=$N S=$S T=$T threads=$(Threads.nthreads()) compute_s=$(round(best, digits=4)) ",
            "first_call_s=$(round(first, digits=2)) load_to_first_result_s=$(round(t1 + first - T0, digits=2))")
    length(ARGS) > 4 && write_out(ARGS[5], (r[1] for r in res), (r[2] for r in res))
end
main()
