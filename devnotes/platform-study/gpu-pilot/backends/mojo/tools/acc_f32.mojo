# Accuracy of the float32-only powf_ff, expm1f_ff, log1pf_ff (rt/rt.mojo) against glibc's powf, expm1f, log1pf, in
# units in the last place of float32, and their PTX for sm_86 (must hold no float64 instruction).
#   mojo build --fp-mode contract=off -I rt tools/acc_f32.mojo
from rt import *
from std.ffi import external_call
from max.gpu import global_idx
from max.gpu.host import get_gpu_target
from max.gpu.host.compile import _compile_code


def kern(f: UnsafePointer[Float32, MutUntrackedOrigin]):
    var i = Int(global_idx.x)
    f[i] = powf_ff(f[i], f[i + 1]) + expm1f_ff(f[i + 2]) + log1pf_ff(f[i + 3])


@always_inline
def ulps(a: Float32, b: Float32) -> Float64:
    """|a - b| in units of the last place of b (float32)."""
    if a == b:
        return 0.0
    var e = Int((bitcast[DType.uint32](abs(b)) >> 23) & 0xFF) - 127
    e = e if e > -126 else -126
    return abs(Float64(a) - Float64(b)) / (2.0 ** Float64(e - 23))


def main() raises:
    var asm = String(_compile_code[kern, target=get_gpu_target["sm_86"]()]().asm)
    var fo = open("build/acc_f32.ptx", "w")
    fo.write(asm)
    fo.close()
    # powf: x in [0.01, 50], y in [-60, 60] and the actuarial shapes (1 + i) ** (1/12), v ** t
    var wp = 0.0
    var np_ = 0
    var dp = 0
    var x = Float32(0.01)
    while x < Float32(50.0):
        var y = Float32(-60.0)
        while y < Float32(60.0):
            var r = external_call["powf", Float32](x, y)
            if r > Float32(1e-37) and r < Float32(1e37):
                var u = ulps(powf_ff(x, y), r)
                wp = u if u > wp else wp
                np_ += 1
                if u != 0.0: dp += 1
            y += Float32(0.0371)
        x *= Float32(1.0037)
    var wa = 0.0
    var na = 0
    var i = Float32(-0.05)
    while i < Float32(0.2):
        for k in range(1, 800):
            var b = Float32(1.0) + i
            var ex = Float32(1.0) / Float32(12.0) if k % 2 == 0 else Float32(k)
            var r = external_call["powf", Float32](b, ex)
            if r > Float32(1e-37) and r < Float32(1e37):
                var u = ulps(powf_ff(b, ex), r)
                wa = u if u > wa else wa
                na += 1
        i += Float32(0.00037)
    # expm1f, log1pf: |x| from 1e-6 to 80 (expm1) / to 1e30 (log1p), both signs where defined
    var we = 0.0
    var wl = 0.0
    var ne = 0
    var nl = 0
    var a = Float32(1e-6)
    while a < Float32(1e30):
        for sg in range(2):
            var t = a if sg == 0 else -a
            if t < Float32(80.0):
                var re = external_call["expm1f", Float32](t)
                if re != Float32(0.0):
                    var u = ulps(expm1f_ff(t), re)
                    we = u if u > we else we
                    ne += 1
            if t > Float32(-1.0):
                var rl = external_call["log1pf", Float32](t)
                if rl != Float32(0.0) and rl == rl:
                    var u = ulps(log1pf_ff(t), rl)
                    wl = u if u > wl else wl
                    nl += 1
        a *= Float32(1.0001)
    print("powf grid: points", np_, "worst ulp", wp, "differ", dp, "| (1+i)**(1/12) and (1+i)**t: points", na, "worst ulp", wa)
    print("expm1f: points", ne, "worst ulp", we, "| log1pf: points", nl, "worst ulp", wl)
