# Accuracy of the runtime's pow_dd (f64 double-double) against glibc's pow, relative error, over actuarial shapes and
# a wide grid. Built with and without contraction to see FMA fusion's effect (alignment round R2).
#   mojo build [--fp-mode contract=off] -I rt tools/acc_pow_dd.mojo
from std.ffi import external_call
from rt import *


def main():
    var worst: Float64 = 0
    var wx: Float64 = 0
    var wy: Float64 = 0
    var n = 0
    for i in range(1, 2001):
        var x = 0.5 + Float64(i) * 0.00075                      # rates 1 + r and survival bases in (0.5, 2.0]
        for j in range(-600, 601):
            var y = Float64(j) / 12.0 + Float64(j % 7) * 0.013   # monthly and fractional exponents
            var r = pow_dd(x, y)
            var g = external_call["pow", Float64](x, y)
            var e = abs(r - g) / abs(g)
            n += 1
            if e > worst:
                worst = e
                wx = x
                wy = y
    for i in range(1, 401):
        var x = Float64(i) * 0.37 + 1e-3
        for j in range(-200, 201):
            var y = Float64(j) * 0.731
            var g = external_call["pow", Float64](x, y)
            if g == 0.0 or g > 1e300:
                continue
            var e = abs(pow_dd(x, y) - g) / abs(g)
            n += 1
            if e > worst:
                worst = e
                wx = x
                wy = y
    print("pow_dd vs glibc pow:", n, "points, worst relative", worst, "at x =", wx, "y =", wy)
