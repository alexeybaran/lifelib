# Device maths self-test (run.sh gpu-mathtest PREC): pow (through py_pow, the models' path: CPython's special cases,
# then the GPU form's core), expm1 and log1p in the build's precision, one thread per argument, against the host C
# library in float64. The arguments (ARGS file, written by the adapter) are the traced arguments of the four models'
# shipped books (reference interpreter) plus a grid over each model's min..max.
#
#   mathtest_gpu run|emu ARGS OUT_JSON      run: on the GPU; emu: the same functions on the CPU
# ARGS: float64 values: n_pow, then n_pow (x, y) pairs; n_e, then n_e x; n_l, then n_l x.
from std.sys import argv, is_defined
from std.ffi import external_call
from max.gpu import global_idx
from max.gpu.host import DeviceContext
from rt import *
from io import *

comptime DT = DType.float32 if is_defined["PREC32"]() else DType.float64
comptime PF64 = UnsafePointer[Float64, MutUntrackedOrigin]


def k_pow(x: PF64, y: PF64, res: PF64, n: Int64):
    var i = Int(global_idx.x)
    if Int64(i) < n:
        var e: Int64 = 0
        res[i] = Float64(py_pow[DT](e, Scalar[DT](x[i]), Scalar[DT](y[i])))


def k_expm1(x: PF64, res: PF64, n: Int64):
    var i = Int(global_idx.x)
    if Int64(i) < n:
        res[i] = Float64(expm1_x[DT](Scalar[DT](x[i])))


def k_log1p(x: PF64, res: PF64, n: Int64):
    var i = Int(global_idx.x)
    if Int64(i) < n:
        res[i] = Float64(log1p_x[DT](Scalar[DT](x[i])))


def rel(a: Float64, r: Float64) -> Float64:
    """Relative difference of a from r; NaN/inf: 0 when both agree, else +inf."""
    if r != r or a != a:
        return 0.0 if (r != r and a != a) else Float64(1e308) * 10.0
    if not finite(r) or not finite(a):
        return 0.0 if a == r else Float64(1e308) * 10.0
    if r == 0.0:
        return abs(a)
    return abs(a - r) / abs(r)


def worst(name: String, got: PF64, want: List[Float64], x: PF64, y: PF64, n: Int, two: Bool) -> String:
    var w: Float64 = 0
    var k = -1
    var bad = 0
    var ulp = 1.1102230246251565e-16 if DT == DType.float64 else 5.960464477539063e-08
    for i in range(n):
        var e = rel(got[i], want[i])
        if e > 4.0 * ulp:
            bad += 1
        if e > w:
            w = e
            k = i
    var s = "\"" + name + "\": {\"n\": " + String(n) + ", \"worst_rel\": " + fstr(w) + ", \"worst_ulps\": " +
            fstr(w / ulp) + ", \"over_4_ulps\": " + String(bad)
    if k >= 0:
        s += ", \"at_x\": " + fstr(x[k]) + (", \"at_y\": " + fstr(y[k]) if two else String("")) +
             ", \"got\": " + fstr(got[k]) + ", \"libm\": " + fstr(want[k])
    return s + "}"


def same_bits(name: String, a: PF64, b: PF64, n: Int) -> String:
    var d = 0
    var w: Float64 = 0
    for i in range(n):
        if a[i] != b[i] and not (a[i] != a[i] and b[i] != b[i]):
            d += 1
            w = max(w, rel(a[i], b[i]))
    return "\"" + name + "\": {\"differ\": " + String(d) + ", \"of\": " + String(n) + ", \"max_rel\": " + fstr(w) + "}"


def main() raises:
    var a = argv()
    var mode = String(a[1])
    var raw = read_file(String(a[2]))
    var v = raw.unsafe_ptr().bitcast[Float64]()
    var np_ = Int(v[0])
    var px = shared_f64(np_ + 1)
    var py = shared_f64(np_ + 1)
    for i in range(np_):
        px[i] = Float64(Scalar[DT](v[1 + 2 * i]))           # the argument as the build's precision holds it
        py[i] = Float64(Scalar[DT](v[2 + 2 * i]))
    var o = 1 + 2 * np_
    var ne = Int(v[o])
    var ex = shared_f64(ne + 1)
    for i in range(ne):
        ex[i] = Float64(Scalar[DT](v[o + 1 + i]))
    o += 1 + ne
    var nl = Int(v[o])
    var lx = shared_f64(nl + 1)
    for i in range(nl):
        lx[i] = Float64(Scalar[DT](v[o + 1 + i]))
    var gp = shared_f64(np_ + 1)
    var ge = shared_f64(ne + 1)
    var gl = shared_f64(nl + 1)
    # the same functions on the CPU (this binary's host code): what gpu-check-cpu's execution computes
    var cp = shared_f64(np_ + 1)
    var ce = shared_f64(ne + 1)
    var cl = shared_f64(nl + 1)
    for i in range(np_):
        var e: Int64 = 0
        cp[i] = Float64(py_pow[DT](e, Scalar[DT](px[i]), Scalar[DT](py[i])))
    for i in range(ne):
        ce[i] = Float64(expm1_x[DT](Scalar[DT](ex[i])))
    for i in range(nl):
        cl[i] = Float64(log1p_x[DT](Scalar[DT](lx[i])))
    var where: String
    if mode == "emu":
        where = "CPU execution of the device functions"
        for i in range(np_):
            gp[i] = cp[i]
        for i in range(ne):
            ge[i] = ce[i]
        for i in range(nl):
            gl[i] = cl[i]
    else:
        var ctx = DeviceContext()
        where = ctx.name()
        var dx = ctx.enqueue_create_buffer[DType.float64](np_ + 1)
        var dy = ctx.enqueue_create_buffer[DType.float64](np_ + 1)
        var dp = ctx.enqueue_create_buffer[DType.float64](np_ + 1)
        var de = ctx.enqueue_create_buffer[DType.float64](ne + 1)
        var dge = ctx.enqueue_create_buffer[DType.float64](ne + 1)
        var dl = ctx.enqueue_create_buffer[DType.float64](nl + 1)
        var dgl = ctx.enqueue_create_buffer[DType.float64](nl + 1)
        ctx.enqueue_copy(dx, px)
        ctx.enqueue_copy(dy, py)
        ctx.enqueue_copy(de, ex)
        ctx.enqueue_copy(dl, lx)
        var fp = ctx.compile_function[k_pow]()
        var fe = ctx.compile_function[k_expm1]()
        var fl = ctx.compile_function[k_log1p]()
        ctx.enqueue_function(fp, dx, dy, dp, Int64(np_), grid_dim=(np_ + 127) // 128, block_dim=128)
        ctx.enqueue_function(fe, de, dge, Int64(ne), grid_dim=(ne + 127) // 128, block_dim=128)
        ctx.enqueue_function(fl, dl, dgl, Int64(nl), grid_dim=(nl + 127) // 128, block_dim=128)
        ctx.enqueue_copy(gp, dp)
        ctx.enqueue_copy(ge, dge)
        ctx.enqueue_copy(gl, dgl)
        ctx.synchronize()
    # the host C library in float64 on the same (precision-rounded) arguments; f32: rounded once to float32
    var rp = List[Float64](length=np_ + 1, fill=0.0)
    var re = List[Float64](length=ne + 1, fill=0.0)
    var rl = List[Float64](length=nl + 1, fill=0.0)
    for i in range(np_):
        var e: Int64 = 0
        # CPython's special cases around the C library's pow, as the models use it
        var r: Float64
        if py[i] == 0.0:
            r = 1.0
        elif px[i] == 0.0 and py[i] < 0.0:
            r = 0.0
        else:
            r = external_call["pow", Float64](px[i], py[i])
        rp[i] = Float64(Scalar[DT](r))
    for i in range(ne):
        re[i] = Float64(Scalar[DT](external_call["expm1", Float64](ex[i])))
    for i in range(nl):
        var x = lx[i]
        rl[i] = Float64(Scalar[DT](external_call["log1p", Float64](x)))
    var s = "{\"precision\": \"" + ("f32" if DT == DType.float32 else "f64") + "\", \"where\": \"" + where + "\", "
    s += worst("pow", gp, rp, px, py, np_, True) + ", "
    s += worst("expm1", ge, re, ex, ex, ne, False) + ", "
    s += worst("log1p", gl, rl, lx, lx, nl, False) + ", "
    # device against the CPU execution of the same functions: how many results differ in any bit (a last-bit
    # difference here can move a round_n tie or a comparison, which the CPU checks would not see)
    s += "\"device_vs_cpu\": {" + same_bits("pow", gp, cp, np_) + ", " + same_bits("expm1", ge, ce, ne) + ", " + \
         same_bits("log1p", gl, cl, nl) + "}}"
    var f = open(String(a[3]), "w")
    f.write(s)
    f.close()
    print("RESULT " + s)
