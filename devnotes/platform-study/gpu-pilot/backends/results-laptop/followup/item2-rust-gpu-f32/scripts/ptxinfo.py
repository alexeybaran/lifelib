"""Item 2a: compare GPU kernels from their PTX. For each PTX file:
  - the driver's JIT (cuModuleLoadDataEx, verbose info log = ptxas's report for this device: registers, stack frame,
    spill stores/loads) and cuFuncGetAttribute per entry (registers, local bytes per thread, static shared bytes);
  - static PTX counts per entry: ld/st local, global, shared, param; atomics; f64 instructions (and cvt between f32
    and f64) in the kernel; calls; and the same counts inside the entry's loops (between a backward-branch target
    label and its branch), as an approximation of the month loop.
No CUDA toolkit is needed: only libcuda (the driver). Usage: ptxinfo.py LABEL=PTX [LABEL=PTX ...] [--json OUT]"""
import ctypes, json, re, sys, collections
args = [a for a in sys.argv[1:] if not a.startswith("--")]
jout = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
if jout in args: args.remove(jout)
cu = None
for p in ("/usr/lib/wsl/lib/libcuda.so.1", "libcuda.so.1"):
    try:
        cu = ctypes.CDLL(p); break
    except OSError:
        pass
def ck(r, what):
    if r != 0: raise RuntimeError(f"{what}: CUDA error {r}")
ck(cu.cuInit(0), "cuInit")
dev = ctypes.c_int(); ck(cu.cuDeviceGet(ctypes.byref(dev), 0), "cuDeviceGet")
ctx = ctypes.c_void_p(); ck(cu.cuCtxCreate_v2(ctypes.byref(ctx), 0, dev), "cuCtxCreate")
def counts(lines):
    c = collections.Counter()
    for l in lines:
        s = l.strip()
        if not s or s.startswith("//"): continue
        ins = s.split()[0].lstrip("@!%p0123456789")
        if s.startswith("@"): ins = s.split()[1]
        for k in ("ld.local", "st.local", "ld.global", "st.global", "ld.shared", "st.shared", "ld.param", "atom", "red."):
            if ins.startswith(k): c[k] += 1
        if ".f64" in ins: c["f64 ops"] += 1
        if ins.startswith("cvt") and ".f64" in ins and ".f32" in ins: c["cvt f32<->f64"] += 1
        if ins.startswith("call"): c["call"] += 1
        if ins.startswith(("ld.", "st.")) and ".v2" not in ins and ".v4" not in ins: c["ld/st scalar"] += 1
        c["instructions"] += 1
    return c
res = {}
for a in args:
    label, path = a.split("=", 1)
    ptx = open(path).read()
    # entries and their bodies
    ents = {}
    for m in re.finditer(r"\.entry\s+(\w+)\s*\(", ptx):
        start = m.start(); depth = 0; i = ptx.index("{", start)
        j = i
        while True:
            if ptx[j] == "{": depth += 1
            elif ptx[j] == "}":
                depth -= 1
                if depth == 0: break
            j += 1
        ents[m.group(1)] = ptx[i:j].splitlines()
    # functions (non-inlined device functions) are counted with their callers only by name
    nfunc = len(re.findall(r"^\.(?:visible\s+|weak\s+)?\.func", ptx, re.M))
    # JIT with the verbose log
    LOG = 1 << 16
    info = ctypes.create_string_buffer(LOG); err = ctypes.create_string_buffer(LOG)
    opts = (ctypes.c_int * 5)(3, 4, 5, 6, 12)
    vals = (ctypes.c_void_p * 5)(ctypes.cast(info, ctypes.c_void_p), ctypes.c_void_p(LOG), ctypes.cast(err, ctypes.c_void_p), ctypes.c_void_p(LOG), ctypes.c_void_p(1))
    mod = ctypes.c_void_p()
    data = ctypes.create_string_buffer(ptx.encode() + b"\0")
    r = cu.cuModuleLoadDataEx(ctypes.byref(mod), data, 5, opts, vals)
    if r != 0: raise RuntimeError(f"{label}: JIT failed {r}: {err.value.decode()[:2000]}")
    out = {"ptx": path, "ptx_bytes": len(ptx), "device_functions": nfunc, "jit_log": info.value.decode(), "entries": {}}
    for name, body in ents.items():
        f = ctypes.c_void_p(); ck(cu.cuModuleGetFunction(ctypes.byref(f), mod, name.encode()), "getfn")
        at = {}
        for k, code in (("registers", 4), ("local_bytes_per_thread", 3), ("static_shared_bytes", 1), ("const_bytes", 2), ("max_threads_per_block", 0)):
            v = ctypes.c_int(); ck(cu.cuFuncGetAttribute(ctypes.byref(v), code, f), "attr"); at[k] = v.value
        # loops: a label L, later a branch back to L
        labels = {}
        loops = []
        for i, l in enumerate(body):
            mm = re.match(r"\s*(\$?\w+):", l)
            if mm: labels[mm.group(1)] = i
            mb = re.search(r"\bbra(?:\.uni)?\s+(\$?\w+);", l)
            if mb and mb.group(1) in labels and labels[mb.group(1)] < i:
                loops.append((labels[mb.group(1)], i))
        inloop = set()
        for s0, s1 in loops: inloop.update(range(s0, s1 + 1))
        out["entries"][name] = {**at, "counts_kernel": dict(counts(body)),
                                "counts_in_loops": dict(counts([body[i] for i in sorted(inloop)])),
                                "loops": len(loops), "lines": len(body)}
    res[label] = out
    print(f"===== {label} ({path}): {len(ptx)} bytes of PTX, {len(ents)} entries, {nfunc} .func")
    for l in out["jit_log"].splitlines():
        if re.search(r"registers|stack|spill|Compiling|Function properties|bytes", l): print("  jit:", l.strip()[:200])
    for name, e in out["entries"].items():
        print(f"  entry {name[:60]}: regs {e['registers']}, local {e['local_bytes_per_thread']} B, shared {e['static_shared_bytes']} B, loops {e['loops']}")
        print(f"    kernel: {e['counts_kernel']}")
        print(f"    loops : {e['counts_in_loops']}")
if jout: json.dump(res, open(jout, "w"), indent=1)
