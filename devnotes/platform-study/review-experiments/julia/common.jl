# Inputs of the study's toys (experiments/toy/ref.py and relproj/run_liab.py), same generator,
# so results can be compared byte for byte with the study's outputs.
mutable struct LCG
    x::UInt64
end
@inline function u!(g::LCG)
    g.x = g.x * 0x5851f42d4c957f2d + 0x14057b7ef767814f
    return Float64(g.x >> 11) * (1.0 / 9007199254740992.0)
end
const TENORS = (24, 60, 120, 240, 360)
const SPR = (0.002, 0.006, 0.012, 0.025)
const KMAX = 360

struct BondInputs
    tenor::Vector{Int}; m0::Vector{Int}; c0::Vector{Float64}; bucket::Vector{Int}   # bucket is 1-based
    w::Float64; rates::Vector{Vector{Float64}}; liab::Vector{Float64}; shape::Vector{Float64}
end
function make_inputs(N, S, T)
    g = LCG(12345)
    tenor = zeros(Int, N); m0 = zeros(Int, N); c0 = zeros(N); bucket = zeros(Int, N)
    for i in 0:N-1
        tenor[i+1] = TENORS[i%5+1]
        m0[i+1] = 1 + trunc(Int, u!(g) * tenor[i+1])
        c0[i+1] = 0.02 + 0.04 * u!(g)
        bucket[i+1] = (i ÷ 5) % 4 + 1
    end
    sq3 = sqrt(3.0); sq12 = sqrt(1.0 / 12.0)
    rates = [zeros(T + 1) for _ in 1:S]          # rates[s][t+1] is the rate of month t
    for s in 1:S
        r = 0.03
        rates[s][1] = r
        for t in 1:T
            z = (u!(g) + u!(g) + u!(g) + u!(g) - 2.0) * sq3
            r = r + 0.05 * (0.03 - r) / 12.0 + 0.01 * sq12 * z
            rates[s][t+1] = r
        end
    end
    l0 = 0.006 * N * 1000.0
    liab = [l0 / (1.0 + t / 120.0) for t in 0:T]
    shape = [0.01 * k / (k + 60.0) for k in 0:KMAX]
    return BondInputs(tenor, m0, c0, bucket, 1.0 / N, rates, liab, shape)
end

struct Book
    av0::Vector{Float64}; guar::Vector{Float64}; sc0::Vector{Float64}; qx::Vector{Float64}; lapse0::Vector{Float64}
end
function liab_inputs(N)
    g = LCG(777)
    b = Book(zeros(N), zeros(N), zeros(N), zeros(N), zeros(N))
    for i in 1:N
        b.av0[i] = 10000.0 + 90000.0 * u!(g)
        b.guar[i] = 0.01 + 0.02 * u!(g)
        b.sc0[i] = Float64(trunc(Int, u!(g) * 84.0))
        b.qx[i] = (0.0005 + 0.002 * u!(g)) / 12.0
        b.lapse0[i] = 0.03 + 0.05 * u!(g)
    end
    return b
end

# max and min with the study's semantics (a plain comparison; Base.max treats NaN and -0.0 specially)
@inline fmax(x, y) = ifelse(y > x, y, x)
@inline fmin(x, y) = ifelse(y < x, y, x)
"Sum in index order: the study's numerical contract. Base.sum is pairwise and gives other bits."
@inline function sum_over(v)
    s = 0.0
    @inbounds for x in v
        s += x
    end
    return s
end

function write_out(path, parts...)
    open(path, "w") do fh
        for p in parts, v in p
            write(fh, v)
        end
    end
end
