# ulp error of libdevice's __nv_pow/expm1/log1p (+ f variants), run on the CPU (IR retargeted to x86, NVVM intrinsics
# emulated exactly except two approximate-reciprocal seeds), and of glibc, against mpmath (correctly rounded)
import ctypes, math, random, struct, sys, mpmath
mpmath.mp.prec = 200
L = ctypes.CDLL(sys.argv[1]); M = ctypes.CDLL("libm.so.6")
D, F = ctypes.c_double, ctypes.c_float
def fn(lib, name, t, n):
    f = getattr(lib, name); f.restype = t; f.argtypes = [t] * n; return f
def f32(x): return struct.unpack("f", struct.pack("f", x))[0]
def ulp32(x):
    x = abs(f32(x)); b = struct.unpack("I", struct.pack("f", x))[0]
    return struct.unpack("f", struct.pack("I", b + 1))[0] - x if x > 0 else 1.4e-45
def err(y, ref, single):
    if math.isinf(ref) or math.isnan(ref): return 0.0 if (y == ref or (math.isnan(y) and math.isnan(ref))) else float("inf")
    u = ulp32(ref) if single else math.ulp(ref)
    return abs(y - ref) / u
random.seed(1)
N = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
cases = {
  "pow": [lambda: (random.uniform(0.5, 2.0), random.uniform(-100, 100)), lambda: (math.exp(random.uniform(-7, 7)), random.uniform(-20, 20)),
          lambda: (random.uniform(0.9, 1.1), float(random.randint(-1200, 1200)) / 12)],
  "expm1": [lambda: (random.uniform(-1, 1),), lambda: (random.uniform(-20, 20),), lambda: (math.copysign(math.exp(random.uniform(-30, 0)), random.random() - .5),)],
  "log1p": [lambda: (random.uniform(-0.999, 1),), lambda: (math.exp(random.uniform(-30, 7)),), lambda: (-math.exp(random.uniform(-30, -0.001)),)],
}
ref = {"pow": lambda a, b: mpmath.power(mpmath.mpf(a), mpmath.mpf(b)), "expm1": lambda a: mpmath.expm1(mpmath.mpf(a)),
       "log1p": lambda a: mpmath.log1p(mpmath.mpf(a))}
print(f"{'function':10s} {'libdevice max ulp':>18s} {'mean':>8s} {'glibc max ulp':>14s} {'mean':>8s}  samples")
for name, gens in cases.items():
    for single in (False, True):
        k = 2 if name == "pow" else 1
        nv = fn(L, "t_" + name + ("f" if single else ""), F if single else D, k)
        gl = fn(M, name + ("f" if single else ""), F if single else D, k)
        mx = [0.0, 0.0]; sm = [0.0, 0.0]; n = 0
        for g in gens:
            for _ in range(N):
                a = g()
                if single: a = tuple(f32(x) for x in a)
                rr = ref[name](*a)
                lim = (1.2e-38, 3.4e38) if single else (2.3e-308, 1.7e308)
                if not (lim[0] < abs(float(rr)) < lim[1]): continue     # outside the format's normal range
                for j, f in enumerate((nv, gl)):
                    y = f(*a)
                    e = abs(mpmath.mpf(y) - rr) / mpmath.mpf(ulp32(float(rr)) if single else math.ulp(float(rr))) if math.isfinite(float(rr)) and float(rr) != 0 else (0 if y == float(rr) else float("inf"))
                    e = float(e); mx[j] = max(mx[j], e); sm[j] += e
                n += 1
        print(f"{name + ('f' if single else ''):10s} {mx[0]:18.3f} {sm[0]/n:8.3f} {mx[1]:14.3f} {sm[1]/n:8.3f}  {n}")
