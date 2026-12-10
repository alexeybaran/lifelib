# Accuracy of the runtime's expm1_dd/log1p_dd against glibc (f64; f32 = f64 result rounded once against expm1f/log1pf),
# and their PTX for sm_86.  Build: mojo build --fp-mode contract=off -I rt tools/acc_expm1_log1p.mojo
from rt import *
from std.ffi import external_call
from max.gpu import global_idx
from max.gpu.host import get_gpu_target
from max.gpu.host.compile import _compile_code

def kern(d: UnsafePointer[Float64, MutUntrackedOrigin], f: UnsafePointer[Float32, MutUntrackedOrigin]):
    var i = Int(global_idx.x)
    d[i] = expm1_x(d[i]) + log1p_x(d[i + 1])
    f[i] = expm1_x(f[i]) + log1p_x(f[i + 1])

def sweep(lo: Float64, hi: Float64, step: Float64, both: Bool) -> String:
    var we = 0.0
    var wl = 0.0
    var wef = 0.0
    var wlf = 0.0
    var ne = 0
    var nl = 0
    var n = 0
    var a = lo
    while a <= hi:
        for sgn in range(2 if both else 1):
            var x = a if sgn == 0 else -a
            var re = external_call["expm1", Float64](x)
            var ee = expm1_dd(x)
            if ee != re: ne += 1
            if re != 0 and re == re and abs(re) < 1e300:
                var e1 = abs(ee - re) / abs(re)
                we = e1 if e1 > we else we
            if x > -1.0:
                var rl = external_call["log1p", Float64](x)
                var ll = log1p_dd(x)
                if ll != rl: nl += 1
                if rl != 0:
                    var l1 = abs(ll - rl) / abs(rl)
                    wl = l1 if l1 > wl else wl
            var xf = Float32(x)
            var ref_ = external_call["expm1f", Float32](xf)
            if ref_ != 0 and abs(ref_) < 1e37:
                var ef = Float64(abs(Float32(expm1_dd(Float64(xf))) - ref_) / abs(ref_))
                wef = ef if ef > wef else wef
            if xf > -1.0:
                var rlf = external_call["log1pf", Float32](xf)
                if rlf != 0:
                    var lf = Float64(abs(Float32(log1p_dd(Float64(xf))) - rlf) / abs(rlf))
                    wlf = lf if lf > wlf else wlf
            n += 1
        a *= step
    return String("n ") + String(n) + " | f64 expm1 worst rel " + String(we) + " (differ " + String(ne) + ") log1p " + String(wl) + " (differ " + String(nl) + ") | f32 expm1 " + String(wef) + " log1p " + String(wlf)

def main() raises:
    var asm = String(_compile_code[kern, target=get_gpu_target["sm_86"]()]().asm)
    var f = open("k2.ptx", "w")
    f.write(asm)
    f.close()
    print("1e-6..0.1 both signs:", sweep(1e-6, 0.1, 1.00003, True))
    print("1e-300..700 both signs:", sweep(1e-300, 700.0, 1.0007, True))
    print("log1p up to 1e300 (x>0):", sweep(1e-3, 1e300, 1.01, False))
