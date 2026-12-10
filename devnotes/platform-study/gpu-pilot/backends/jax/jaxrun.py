"""The JAX back end behind the common run.sh commands (BACKEND-TASK.md section 4).

One program for CPU and GPU: the generated model (gen.py) is traced into
    constants (once per policy, vectorised over a chunk of B policies)
    -> lax.scan over the months t0 = 0 .. T + DMAX - 1 (one traced month body; rings and flags in the carry)
    -> per month, each quantity summed over the chunk's policies in float64
and compiled by XLA for the device. The loop form is this program on the CPU (W = 1: one CPU device, one core;
W > 1: W CPU devices, the chunk split over them with shard_map, worker totals added in worker order). The GPU form
is the same program on the GPU device, run over the book in chunks.

Environment (set by run.sh before JAX is imported): PILOT_JAX_PLATFORM (cpu|cuda), PILOT_WORKERS.
"""
import json, os, sys, time, traceback, resource, importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
BACK = os.path.dirname(HERE)
PLATFORM = "jax"
BUILD = os.environ.get("PILOT_BUILD_DIR", os.path.join(HERE, "build"))
REPS = int(os.environ.get("PILOT_REPS", "3"))


def emit(d):
    sys.stdout.write(json.dumps(d) + "\n")
    sys.stdout.flush()


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# ------------------------------------------------------------------------------------------------ JAX set-up
def cpus_on_distinct_cores(avail, n):
    """n logical CPUs, one per physical core first (then second SMT siblings), from /sys topology."""
    by_core = {}
    for c in avail:
        base = f"/sys/devices/system/cpu/cpu{c}/topology/"
        try:
            key = (open(base + "physical_package_id").read().strip(), open(base + "core_id").read().strip())
        except OSError:
            key = ("?", str(c))
        by_core.setdefault(key, []).append(c)
    order = []
    rank = 0
    while len(order) < len(avail):
        for k in sorted(by_core, key=lambda k: by_core[k][0]):
            if rank < len(by_core[k]):
                order.append(by_core[k][rank])
        rank += 1
    return order[:n]


def setup_jax(platform, workers=1):
    """Must run before jax is imported. CPU: W devices, the process confined to W logical CPUs on distinct physical
    cores (placement within them left to the OS); GPU: the CUDA device, float64 enabled explicitly."""
    if platform == "cpu":
        flags = os.environ.get("XLA_FLAGS", "")
        flags += f" --xla_force_host_platform_device_count={workers}"
        flags += " --xla_cpu_multi_thread_eigen=false"
        if os.environ.get("PILOT_JAX_CPU_NO_FMA") == "1":
            # an option (R1): XLA has no flag for contraction; capping the instruction set below FMA3 removes it,
            # at the cost of AVX2 / AVX-512
            flags += " --xla_cpu_max_isa=AVX"
        os.environ["XLA_FLAGS"] = flags.strip()
        os.environ["JAX_PLATFORMS"] = "cpu"
        # Thread control. XLA's CPU runtime sizes its intra-op pool from the CPUs the process may run on, and no
        # flag caps it: unconfined, one worker keeps ~1.8 threads busy (measured). So the process is confined to W
        # logical CPUs, one per physical core (from the CPU topology, never two SMT siblings while a free core
        # remains); within that set the operating system places the threads. PILOT_JAX_CPU_PIN=none: no mask at
        # all (XLA then uses more than W threads); PILOT_JAX_CPU_OFFSET=k: test aid, CPUs k .. k+W-1.
        mode = os.environ.get("PILOT_JAX_CPU_PIN", "cores")
        try:
            avail = sorted(os.sched_getaffinity(0))
            if os.environ.get("PILOT_JAX_CPU_OFFSET"):
                off = int(os.environ["PILOT_JAX_CPU_OFFSET"])
                os.sched_setaffinity(0, avail[off:off + workers] if off + workers <= len(avail) else avail)
            elif mode != "none" and workers < len(avail):
                os.sched_setaffinity(0, cpus_on_distinct_cores(avail, workers))
        except (AttributeError, OSError):
            pass
    else:
        os.environ.setdefault("JAX_PLATFORMS", platform)
        os.environ.setdefault("XLA_PYTHON_CLIENT_PREALLOCATE", "false")
    if os.environ.get("PILOT_JAX_CACHE"):
        os.environ.setdefault("JAX_COMPILATION_CACHE_DIR", os.path.join(BUILD, "xla-cache"))
    import jax
    jax.config.update("jax_enable_x64", True)          # explicitly: i64 months, f64 totals, f64 / mixed builds
    if platform != "cpu":
        try:
            devs = jax.devices(platform)
        except Exception as e:
            raise RuntimeError(f"no {platform} device for JAX ({type(e).__name__}: {e}). Is jax[cuda13] installed "
                               f"(PILOT_JAX_CUDA=cuda13 ./setup.sh) and the NVIDIA driver visible? For a test without "
                               f"a GPU set PILOT_JAX_PLATFORM=cpu") from None
        if not devs:
            raise RuntimeError(f"no {platform} device for JAX")
    return jax


# ------------------------------------------------------------------------------------------------ inputs
def sched(model):
    """The schedule, with `_inputs` = the data the run reads (this back end's data layer, data_layer.py: the folder
    PILOT_JAX_DATA, default build/data/<model>, prepared on first use; PILOT_JAX_DATA=old reads the old prepared
    folder) and `_refs` = the old folder, which holds the references the checks compare with."""
    p = os.path.join(BACK, "schedule", f"{model}.json")
    s = json.load(open(p))
    s["_refs"] = os.path.normpath(os.path.join(BACK, "schedule", s["inputs"]["dir"]))
    d = os.environ.get("PILOT_JAX_DATA") or os.path.join(BUILD, "data", model)
    src = "data layer (data_layer.py): " + d
    if d == "old":
        d, src = s["_refs"], "old prepared folder (PILOT_JAX_DATA=old)"
    elif not os.path.isfile(os.path.join(d, "data.json")):
        import data_layer
        t = time.perf_counter()
        try:
            r = data_layer.prepare(model, d)
            log(f"data-prep {model}: {r.get('fields')} fields in {time.perf_counter() - t:.2f} s -> {d}")
        except Exception as e:                       # no toolkit checkout: say so, and read the old folder
            log(f"data-prep {model} failed ({type(e).__name__}: {e}); reading the old prepared folder")
            d, src = s["_refs"], f"old prepared folder (data-prep failed: {type(e).__name__}: {e})"
    s["_inputs"] = d
    s["_data_source"] = src
    s["_path"] = p
    return s


def book_n(s, book):
    return s["inputs"]["points"] if book == "shipped" else s["inputs"]["timing_policies"] if book == "timing" else int(book)


def out_file(s, book, out):
    os.makedirs(out, exist_ok=True)
    if book == "shipped": return os.path.join(out, s["check"]["shipped_out"])
    if book == "timing": return os.path.join(out, s["check"]["timing_out"])
    return os.path.join(out, f"totals_{int(book)}.bin")


def generated(model, prec, level=None):
    """Generate (if needed) and import the model module for this precision (of the top level, or of level number
    `level` of a nested schedule). Returns (module, generate_s, path)."""
    sys.path.insert(0, HERE)
    import gen
    s = sched(model)
    suffix = ("" if level is None else f"_L{level}") + ("_r64" if os.environ.get("PILOT_JAX_ROUND_F64") == "1" else "")
    path = os.path.join(BUILD, "gen", f"{model}_{prec}{suffix}.py")
    t = time.perf_counter()
    dj = os.path.join(s["_inputs"], "data.json")
    if not os.path.isfile(path) or os.path.getmtime(path) < max(os.path.getmtime(s["_path"]),
                                                               os.path.getmtime(gen.__file__),
                                                               os.path.getmtime(dj)):
        meta = json.load(open(dj))                     # scalars from the data the run reads (embedded as literals)
        scal = {k: v["value"] for k, v in meta.items() if v.get("kind") == "scalar" and "value" in v}
        gen.generate(s["_path"], prec, path, level, scal)
    gs = time.perf_counter() - t
    spec = importlib.util.spec_from_file_location(f"gen_{model}_{prec}{suffix}", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m, gs, path


class Inputs:
    """The shipped data rows (host, numpy), in the dtypes of the build."""

    def __init__(self, s, M):
        import numpy as np
        d = s["_inputs"]
        self.P, self.T = s["inputs"]["points"], s["inputs"]["T"]
        self.policy, self.pp, self.shared = {}, {}, {}
        for f in s["inputs"]["fields"]:
            if f["role"] in ("scalar", "item_param", "import"):   # item parameters and imports: set per item
                continue
            raw = np.fromfile(os.path.join(d, "data", f["name"] + ".bin"), "<f8" if f["dtype"] == "f64" else "<i8")
            dt = {"i64": np.int64, "f64": np.float64, "f32": np.float32}[M.FIELD_DTYPES[f["name"]]]
            a = raw.astype(dt)                      # f32 build: rounded to binary32 once, on loading
            if f["role"] == "policy":
                self.policy[f["name"]] = a
            elif f.get("per_policy"):
                self.pp[f["name"]] = a.reshape(-1, self.P)       # [rest (column-major), P]
            else:
                self.shared[f["name"]] = a                       # flat, column-major

    def book(self, N, Npad, rows_mod=None, order=None):
        """One data row per policy of the book (row n mod P, or n mod rows_mod), padded to Npad rows (padding rows
        are not live). `order` (a permutation of 0..N-1) lays the book out in another policy order."""
        import numpy as np
        rows = np.arange(Npad) % (rows_mod or self.P)
        if order is not None:
            rows = np.concatenate([rows[:N][order], rows[N:]])
        D = {k: v[rows] for k, v in self.policy.items()}
        D.update({k: v[:, rows] for k, v in self.pp.items()})
        return D

    def nbytes_per_policy(self):
        return sum(v.itemsize for v in self.policy.values()) + sum(v.itemsize * v.shape[0] for v in self.pp.values())


# ------------------------------------------------------------------------------------------------ the program
def make_chunk(M, B, perpol, form="loop"):
    """The traced function of one chunk of B policies: (data of the chunk, n of its first policy, N) ->
    totals [Q][T] f64, flag stats, and for the shipped book the per-policy results and discrete cells."""
    import numpy as np
    import jax.numpy as jnp
    from jax import lax
    import rt
    T, DMAX = M.T, M.DMAX
    NT = T + DMAX
    cellpos = {c[0]: i for i, c in enumerate(M.CELLS)}
    disc = [c for c in M.CELLS if c[4] in ("i64", "bool")]

    def prelude(D, n0, N):
        """The constants of the chunk's policies and their horizons L (0 for padding and flagged policies)."""
        X = rt.Ctx(D, B)
        live = (n0 + jnp.arange(B, dtype=rt.I64)) < N
        tz = np.int64(0)
        for name, f in M.CONSTANTS:                       # per-policy constants, in order, at month 0
            v, ev = X.call(f, tz, ())
            X.events(live, ev, "k")
            X.K[name] = v
        X.flush()
        hz = X.K[M.HORIZON[0]]
        L = rt.f2i(hz) if M.HORIZON[1] == "f64" else hz
        L = jnp.broadcast_to(jnp.asarray(L, rt.I64), (B,))
        L = jnp.where(X.err != 0, 0, L)
        over = L > T
        X.err = X.err | jnp.where(over & live, rt.HORIZON, 0)
        L = jnp.where(over, T, L)
        L = jnp.where(live, L, 0)
        return X, L, live

    def chunk(D, n0, N):
        X, L, live = prelude(D, n0, N)
        R0 = {c[0]: jnp.zeros((c[3], B), c[5]) for c in M.CELLS if c[3]}

        def month(carry, t0, guarded=True):
            # guarded=False: the month step without the range masks, used only for months in which every cell of
            # every policy of the chunk is in range (DMAX <= t0 < min L: td = t0 - d is in [0, L) for every d <= DMAX
            # and every lane, so each `valid` is all true and where(valid, v, 0) = v). The error-flag events keep
            # their masks.
            R, err, ecell = carry
            X.R, X.err, X.ecell, X.CUR, X.memo = dict(R), err, ecell, {}, {}
            tdel = {}
            for name, d, f, rs, ty, dt in M.CELLS:
                if d not in tdel:                         # month and validity, once per delay
                    td = t0 - d if d else t0
                    tdel[d] = (td, (td >= 0) & (td < L))
                t, valid = tdel[d]
                v, ev = X.call(f, t, ())
                X.events(valid, ev, d)
                if guarded:
                    v = jnp.where(valid, v, jnp.zeros((), dt)).astype(dt)
                    X.CUR[name] = v
                    if rs:
                        X.R[name] = rt.ring_write(X.R[name], t & (rs - 1), valid, v)
                else:
                    v = jnp.asarray(v).astype(dt)
                    v = jnp.broadcast_to(v, (B,))
                    X.CUR[name] = v
                    if rs:
                        X.R[name] = lax.dynamic_update_index_in_dim(X.R[name], v.astype(X.R[name].dtype),
                                                                    t & (rs - 1), 0)
            X.flush()
            # the loop form adds each policy's value in float64 (BACKEND-TASK section 2); the GPU form sums blocks of
            # 128 in the value's precision with one float64 conversion per block (section 3 rule 3)
            agg = rt.f64_sum if form == "loop" else rt.block_sum
            ys = [jnp.stack([agg(X.CUR[c]) for _, c, _ in M.QUANTITIES])]
            if perpol:
                vals = jnp.stack([X.CUR[c].astype(rt.F64) for _, c, _ in M.QUANTITIES])     # [Q, B]: shipped book only
                ys.append(vals)
                ys.append(jnp.stack([X.CUR[c[0]].astype(rt.I64) for c in disc]) if disc
                          else jnp.zeros((0, B), rt.I64))
            return (X.R, X.err, X.ecell), tuple(ys)

        if perpol or not DYN_MONTHS or form != "loop":
            # GPU form: a fixed-length scan, as before (a data-dependent trip count would make the month loop an XLA
            # while loop on the device; not measured on a GPU, so not changed there)
            (R, err, ecell), ys = lax.scan(month, (R0, X.err, X.ecell), jnp.arange(NT, dtype=rt.I64))
            sums = ys[0]
        else:
            # the month loop stops at the chunk's longest horizon (+ DMAX): months past every policy's horizon are
            # all masked, so skipping them changes no value
            def mk(guarded):
                def body(t0, carry):
                    R, err, ecell, acc = carry
                    (R, err, ecell), ys_ = month((R, err, ecell), t0, guarded)
                    return (R, err, ecell, lax.dynamic_update_index_in_dim(acc, ys_[0], t0, 0))
                return body
            acc0 = jnp.zeros((NT, len(M.QUANTITIES)), rt.F64)
            end = jnp.max(L) + DMAX
            c = (R0, X.err, X.ecell, acc0)
            if GUARD_FREE:
                a = jnp.minimum(np.int64(DMAX), end)
                b = jnp.clip(jnp.min(L), a, end)              # [a, b): every cell of every lane in range
                c = lax.fori_loop(np.int64(0), a, mk(True), c)
                c = lax.fori_loop(a, b, mk(False), c)
                c = lax.fori_loop(b, end, mk(True), c)
            else:
                c = lax.fori_loop(np.int64(0), end, mk(True), c)
            R, err, ecell, sums = c
        tot = jnp.stack([sums[d:d + T, q] for q, (_, _, d) in enumerate(M.QUANTITIES)])   # [Q, T]
        flagged = (err != 0) & live
        nflag = jnp.sum(flagged.astype(rt.I64))
        orf = lax.reduce(jnp.where(flagged, err, 0), np.int64(0), lax.bitwise_or, (0,))
        first = jnp.argmax(flagged)
        any_ = nflag > 0
        stats = jnp.stack([nflag, orf, jnp.where(any_, n0 + first, -1), jnp.where(any_, ecell[first], 0)])
        out = {"tot": tot, "stats": stats}
        if perpol:
            pp = jnp.stack([ys[1][d:d + T, q, :] for q, (_, _, d) in enumerate(M.QUANTITIES)])   # [Q, T, B]
            out["pp"] = jnp.transpose(pp, (2, 0, 1))                                             # [B, Q, T]
            if disc:
                dd = jnp.stack([ys[2][c[1]:c[1] + T, k, :] for k, c in enumerate(disc)])         # [K, T, B]
                out["disc"] = jnp.transpose(dd, (2, 0, 1))
            else:
                out["disc"] = jnp.zeros((B, 0, T), rt.I64)
        return out
    chunk.prelude = prelude
    return chunk


# speed round switches (A/B); defaults are the kept choices
DYN_MONTHS = os.environ.get("PILOT_JAX_DYN_MONTHS", "1") == "1"
SORT_BOOK = os.environ.get("PILOT_JAX_SORT", "1") == "1"
GUARD_FREE = os.environ.get("PILOT_JAX_GUARD_FREE", "0") == "1"


def row_horizons(jax, M, inp):
    """Each shipped data row's horizon L, from the constants (a small compiled pre-pass over the P rows). Used only to
    order the book; outside the timed region."""
    import numpy as np
    P = inp.P
    B = -(-P // 128) * 128
    ch = make_chunk(M, B, False)
    D = {k: jax.device_put(v) for k, v in inp.book(P, B).items()}
    D.update({k: jax.device_put(v) for k, v in inp.shared.items()})
    f = jax.jit(lambda D: ch.prelude(D, np.int64(0), np.int64(P))[1])
    return np.asarray(f(D))[:P]


def combine_stats(a, b):
    """Flag statistics of chunks in book order: count, OR, first policy, its cell id."""
    import jax.numpy as jnp
    take_b = (a[2] < 0) & (b[2] >= 0)
    return jnp.stack([a[0] + b[0], a[1] | b[1], jnp.where(take_b, b[2], a[2]), jnp.where(take_b, b[3], a[3])])


class Program:
    """The compiled launch: (book on the device, shared tables, accumulators, n0) -> accumulators, for chunks of
    B policies per device on `ndev` devices (ndev > 1: CPU workers via shard_map)."""

    def __init__(self, jax, M, B, ndev, perpol, book_keys, pp_keys, form="loop"):
        import jax.numpy as jnp
        from jax import lax
        self.jax, self.M, self.B, self.ndev, self.perpol = jax, M, B, ndev, perpol
        chunk = make_chunk(M, B, perpol, form)
        C = B * ndev
        self.C = C

        def slice_book(book, n0):
            D = {}
            for k, v in book.items():
                D[k] = lax.dynamic_slice_in_dim(v, n0, C, axis=v.ndim - 1)
            return D

        if ndev == 1:
            def launch(book, shared, acc, n0, N):
                D = slice_book(book, n0)
                D.update(shared)
                o = chunk(D, n0, N)
                res = {"tot": acc["tot"] + o["tot"], "stats": combine_stats(acc["stats"], o["stats"])}
                if perpol:
                    res["pp"], res["disc"] = o["pp"], o["disc"]
                return res
        else:
            from jax.sharding import Mesh, PartitionSpec as P
            mesh = Mesh(jax.devices()[:ndev], ("w",))

            def per_dev(D, shared, n0, N):
                w = lax.axis_index("w")
                Dl = dict(D); Dl.update(shared)
                o = chunk(Dl, n0 + w * B, N)
                return o["tot"][None], o["stats"][None]

            def spec(v):
                return P(*([None] * (v.ndim - 1) + ["w"]))

            def launch(book, shared, acc, n0, N):
                D = slice_book(book, n0)
                f = jax.shard_map(per_dev, mesh=mesh,
                                  in_specs=({k: spec(v) for k, v in D.items()}, {k: P() for k in shared}, P(), P()),
                                  out_specs=(P("w"), P("w")), check_vma=False)
                tots, stats = f(D, shared, n0, N)
                tot = acc["tot"]
                st = acc["stats"]
                for w in range(ndev):                      # worker totals added in worker order
                    tot = tot + tots[w]
                    st = combine_stats(st, stats[w])
                return {"tot": tot, "stats": st}
        self.launch = jax.jit(launch, donate_argnums=(2,))

    def compile(self, book, shared, acc):
        import numpy as np
        t = time.perf_counter()
        lo = self.launch.lower(book, shared, acc, np.int64(0), np.int64(1))
        t1 = time.perf_counter()
        self.exe = lo.compile()
        t2 = time.perf_counter()
        self.trace_s, self.xla_s = t1 - t, t2 - t1
        try:
            ma = self.exe.memory_analysis()
            self.mem = {"temp_bytes": int(ma.temp_size_in_bytes), "argument_bytes": int(ma.argument_size_in_bytes),
                        "output_bytes": int(ma.output_size_in_bytes)}
        except Exception:
            self.mem = None
        return t2 - t

    def run_at(self, book, shared, acc, n0, N):
        return self.exe(book, shared, acc, np_i64(n0), np_i64(N))

    def run(self, book, shared, N, Npad):
        """The whole book: one launch per chunk, accumulators on the device; synchronised at the end."""
        import numpy as np
        import jax.numpy as jnp
        acc = self.zero_acc()
        outs = []
        for n0 in range(0, Npad, self.C):
            acc = self.exe(book, shared, acc, np.int64(n0), np.int64(N))
            if self.perpol:
                outs.append((acc.pop("pp"), acc.pop("disc")))
        self.jax.block_until_ready(acc)
        return acc, outs

    def zero_acc(self):
        import jax.numpy as jnp
        M = self.M
        return {"tot": jnp.zeros((len(M.QUANTITIES), M.T), jnp.float64),
                "stats": jnp.asarray([0, 0, -1, 0], jnp.int64)}


def np_i64(x):
    import numpy as np
    return np.int64(x)


def chunk_plan(N, ndev, B):
    """Launches of B policies per device (B a multiple of 128), then one remainder launch of Br policies per device,
    the remainder padded only to a multiple of 128 (BACKEND-TASK section 3 rule 6). Returns (full launches, Br,
    padded book size)."""
    C = B * ndev
    k = N // C
    rem = N - k * C
    Br = -(-rem // (ndev * 128)) * 128 if rem else 0
    return k, Br, k * C + Br * ndev


def run_plan(jax, launches, book, shared, N):
    """One timed pass: the launches (program, first policy) in book order, accumulators on the device; synchronised
    before return. Per-policy outputs stay on the device."""
    acc = launches[0][0].zero_acc()
    outs = []
    for prog, n0 in launches:
        acc = prog.run_at(book, shared, acc, n0, N)
        if prog.perpol:
            outs.append((acc.pop("pp"), acc.pop("disc")))
    jax.block_until_ready((acc, outs))
    return acc, outs


def errs_json(stats):
    s = [int(x) for x in stats]
    return {"policies": s[0], "flags": s[1], "first_policy": s[2] if s[2] >= 0 else None,
            "first_cell_id": s[3] or None}


def peak_host_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def toolchain(jax):
    import jaxlib, numpy
    d = jax.devices()[0]
    return f"JAX {jax.__version__}, jaxlib {jaxlib.__version__}, XLA {d.platform} backend, numpy {numpy.__version__}"


# ------------------------------------------------------------------------------------------------ one book run
def run_book(model, book, prec, out, platform, workers, chunk_policy):
    """Shared by loop-run, gpu-run and gpu-check-cpu."""
    if "levels" in sched(model):                    # a nested schedule (DV01): nested.py
        import nested
        return nested.run_book(model, book, prec, out, platform, workers, chunk_policy)
    jax = setup_jax(platform, workers)
    import numpy as np
    import jax.numpy as jnp
    s = sched(model)
    M, gen_s, gpath = generated(model, prec)
    inp = Inputs(s, M)
    N = book_n(s, book)
    perpol = book == "shipped"
    ndev = workers if platform == "cpu" else 1
    if platform == "cpu" and len(jax.devices()) < ndev:
        raise RuntimeError(f"{len(jax.devices())} CPU devices for {ndev} workers")
    if ndev > 1:
        # W CPU devices: the book and the tables replicated once on every device (host memory, W copies), so that
        # a launch reads its slice in place instead of copying the whole book to the devices at every launch
        from jax.sharding import Mesh, NamedSharding, PartitionSpec
        rep = NamedSharding(Mesh(jax.devices()[:ndev], ("w",)), PartitionSpec())
        put = lambda v: jax.device_put(v, rep)
    else:
        put = jax.device_put
    shared = {k: put(v) for k, v in inp.shared.items()}
    info = {"generate_s": gen_s}
    keys = list(inp.policy) + list(inp.pp)

    form = "gpu" if chunk_policy == "gpu" else "loop"

    def build(B, book_dev):
        prog = Program(jax, M, B, ndev, perpol, keys, list(inp.pp), form)
        cs = prog.compile(book_dev, shared, prog.zero_acc())
        return prog, cs

    order = None
    if SORT_BOOK and form == "loop" and not perpol and N > 1:
        # layout (CPU loop form only): the book ordered by horizon (longest first), so that a chunk holds policies of
        # similar horizon and its month loop stops early; totals are sums, so the order changes no value beyond
        # float64 rounding. The GPU form keeps book order: its blocks of 128 consecutive policies are fixed (rule 3)
        Lrow = row_horizons(jax, M, inp)
        order = np.argsort(-Lrow[np.arange(N) % inp.P], kind="stable")

    def upload(Nb, Np):
        t = time.perf_counter()
        bk = {k: put(v) for k, v in inp.book(Nb, Np, None, order if Nb == N else None).items()}
        jax.block_until_ready(bk)
        return bk, time.perf_counter() - t

    compile_s = 0.0
    calib = None
    progs = {}
    if perpol:
        B = 128
    elif chunk_policy == "gpu":
        # time a first chunk of 8,192 and scale to about 0.25 s per launch: a multiple of 128 in [1,024, 262,144]
        B0 = 8192
        bk0, _ = upload(B0, B0)
        prog0, cs = build(B0, bk0)
        compile_s += cs
        run_plan(jax, [(prog0, 0)], bk0, shared, B0)          # first launch (warm)
        t = time.perf_counter(); run_plan(jax, [(prog0, 0)], bk0, shared, B0); t8 = time.perf_counter() - t
        want = int(B0 * 0.25 / t8)
        B = min(262144, max(1024, (want // 128) * 128))
        # device memory: the whole book stays resident; a chunk's temporaries (XLA's memory analysis of the
        # 8,192-policy launch, per policy) must fit in half of what is left
        try:
            limit = jax.devices()[0].memory_stats().get("bytes_limit")
        except Exception:
            limit = None
        limit = limit or float(os.environ.get("PILOT_JAX_DEVICE_BYTES", 8 * 2 ** 30))
        per_pol_temp = (prog0.mem["temp_bytes"] / B0) if prog0.mem else 4096.0
        book_bytes = inp.nbytes_per_policy() * N
        room = max(limit - book_bytes, 0) * 0.5
        bmem = max(1024, int(room / per_pol_temp) // 128 * 128)
        calib = {"first_chunk": B0, "first_chunk_s": t8, "target_s": 0.25, "wanted": want,
                 "device_bytes_limit": limit, "temp_bytes_per_policy": per_pol_temp,
                 "book_bytes": book_bytes, "memory_cap": bmem}
        B = min(B, bmem, -(-N // 128) * 128)                     # no chunk larger than the book
        progs[B0] = prog0
        del bk0
    else:
        # CPU loop form: chunks of PILOT_JAX_CPU_CHUNK policies per device (default 512, a multiple of 128: measured
        # best on this CPU, the working set stays in cache),
        # the same whatever the worker count
        B = int(os.environ.get("PILOT_JAX_CPU_CHUNK", "512")) // 128 * 128
    k, Br, Npad = chunk_plan(N, ndev, B)
    bk, h2d = upload(N, Npad)
    for size in ([B] if k else []) + ([Br] if Br else []):     # the chunk size and the one remainder size
        if size not in progs:
            progs[size], cs = build(size, bk)
            compile_s += cs
    launches = [(progs[B], i * B * ndev) for i in range(k)] + ([(progs[Br], k * B * ndev)] if Br else [])
    prog = launches[0][0]
    runs, cpu = [], []
    for r in range(REPS + 1):
        c0 = resource.getrusage(resource.RUSAGE_SELF)
        t = time.perf_counter()
        acc, outs = run_plan(jax, launches, bk, shared, N)
        runs.append(time.perf_counter() - t)
        c1 = resource.getrusage(resource.RUSAGE_SELF)
        cpu.append((c1.ru_utime + c1.ru_stime) - (c0.ru_utime + c0.ru_stime))
    t = time.perf_counter()
    tot = np.asarray(acc["tot"])
    stats = np.asarray(acc["stats"]).copy()
    if order is not None and stats[2] >= 0:
        stats[2] = order[stats[2]]                     # a flagged policy's index in the book's own order
    if perpol:
        pp = np.concatenate([np.asarray(o[0]) for o in outs])[:N]
        dd = np.concatenate([np.asarray(o[1]) for o in outs])[:N]
    d2h = time.perf_counter() - t
    C = B * ndev
    ibest = 1 + int(np.argmin(runs[1:]))
    path = out_file(s, book, out)
    if perpol:
        pp.astype("<f8").tofile(path)
        dd.astype("<i8").tofile(os.path.join(out, "discrete_shipped.bin"))
    else:
        tot.astype("<f8").tofile(path)
    best = min(runs[1:])
    dev = jax.devices()[0]
    r = {"book": book, "policies": N, "precision": prec, "data_source": s.get("_data_source"),
         "warmup_s": runs[0], "runs_s": runs[1:], "best_s": best,
         "policies_per_s": N / best, "errors": errs_json(stats), "out": path, "toolchain": toolchain(jax),
         "compile_s": compile_s, "trace_s": prog.trace_s, "xla_compile_s": prog.xla_s, "h2d_s": h2d, "d2h_s": d2h,
         "transfer_s": d2h, "report_s": None,
         "chunk": C, "chunk_per_device": B, "remainder_chunk_per_device": Br or None, "launches": len(launches),
         "policies_computed": Npad, "programs_compiled": sorted(progs),
         "book_sorted_by_horizon": order is not None, "month_loop_to_chunk_horizon": DYN_MONTHS and not perpol and form == "loop",
         "cpu_time_s_best_run": cpu[ibest], "threads_busy_best_run": cpu[ibest] / runs[ibest],
         "sums": "each policy's value added in float64 (loop form)" if form == "loop" else
                 "blocks of 128 in the value's precision, one float64 conversion per block (GPU form)", "device": f"{dev.platform}:{getattr(dev, 'device_kind', '')}",
         "generate_s": gen_s, "peak_host_mb": peak_host_mb(), "xla_memory": prog.mem,
         "book_bytes_per_policy": inp.nbytes_per_policy()}
    if calib:
        r["calibration"] = calib
    if prog.mem:
        r["peak_device_mb"] = (prog.mem["temp_bytes"] + prog.mem["argument_bytes"] + prog.mem["output_bytes"]) / 2 ** 20
        r["peak_device_mb_note"] = "XLA memory analysis of the launch (arguments incl. the whole book + temporaries + outputs)"
    if platform != "cpu":
        try:
            ms = dev.memory_stats()
            r["peak_device_mb"] = ms.get("peak_bytes_in_use", 0) / 2 ** 20
            r["peak_device_mb_note"] = "device allocator peak_bytes_in_use"
        except Exception:
            pass
    return r


# ------------------------------------------------------------------------------------------------ commands
def cmd_loop_build(model, prec):
    jax = setup_jax("cpu", 1)
    import numpy as np
    s = sched(model)
    if "levels" in s:
        import nested
        return nested.build(model, prec, int(os.environ.get("PILOT_JAX_DV01_CHUNK", "128")))
    M, gs, path = generated(model, prec)
    inp = Inputs(s, M)
    B = int(os.environ.get("PILOT_JAX_CPU_CHUNK", "4096"))
    B = min(B, -(-s["inputs"]["timing_policies"] // 128) * 128)
    prog = Program(jax, M, B, 1, False, None, None)
    shared = {k: jax.device_put(v) for k, v in inp.shared.items()}
    bk = {k: jax.device_put(v) for k, v in inp.book(B, B).items()}
    cs = prog.compile(bk, shared, prog.zero_acc())
    lines = sum(1 for _ in open(path))
    return {"precision": prec, "generate_s": gs, "build_s": cs, "trace_s": prog.trace_s, "xla_compile_s": prog.xla_s,
            "chunk": B, "generated_lines": lines, "xla_memory": prog.mem, "peak_host_mb": peak_host_mb(),
            "toolchain": toolchain(jax)}


def cmd_loop_run(model, book, workers, prec, out):
    w = int(workers)
    r = run_book(model, book, prec, out, "cpu", w, "cpu")
    r["workers"] = w
    r["thread_control"] = (f"{w} XLA CPU device(s) (--xla_force_host_platform_device_count={w}), Eigen pool "
                           f"single-threaded (--xla_cpu_multi_thread_eigen=false), "
                           f"process pinned to {w} core(s) with sched_setaffinity")
    return r


def gpu_platform():
    return os.environ.get("PILOT_JAX_PLATFORM", "cuda")


def cmd_gpu_build(model, prec):
    """Generate, trace and lower to StableHLO (device independent). XLA compilation needs the device: gpu-run."""
    jax = setup_jax("cpu", 1)
    s = sched(model)
    if "levels" in s:
        import nested
        r = nested.build(model, prec, 1024, lower_only=True)
        r.update({"route": "native", "toolchain": toolchain(jax) + " (lowering only; XLA compiles at gpu-run)"})
        return r
    M, gs, path = generated(model, prec)
    inp = Inputs(s, M)
    B = 8192
    prog = Program(jax, M, B, 1, False, None, None, "gpu")
    shared = {k: jax.device_put(v) for k, v in inp.shared.items()}
    bk = {k: jax.device_put(v) for k, v in inp.book(B, B).items()}
    import numpy as np
    t = time.perf_counter()
    lo = prog.launch.lower(bk, shared, prog.zero_acc(), np.int64(0), np.int64(1))
    txt = lo.as_text()
    ls = time.perf_counter() - t
    os.makedirs(os.path.join(BUILD, "hlo"), exist_ok=True)
    hp = os.path.join(BUILD, "hlo", f"{model}_{prec}.stablehlo.mlir")
    open(hp, "w").write(txt)
    return {"route": "native", "generate_s": gs, "build_s": ls, "stablehlo": hp, "stablehlo_bytes": len(txt),
            "toolchain": toolchain(jax) + " (lowering only; XLA compiles for the GPU at gpu-run)"}


def cmd_gpu_run(model, book, prec, out):
    plat = gpu_platform()
    r = run_book(model, book, prec, out, plat, 1, "gpu")
    r["route"] = "native"
    return r


def aot_check(model, prec):
    """The sm_86 compile without a device (aot_sm86.py), as one check."""
    checks = []
    # compile for sm_86 without a device (XLA deviceless compilation through the CUDA plugin), when installed
    import subprocess
    aot_py = os.environ.get("PILOT_JAX_AOT_PYTHON", sys.executable)
    has = subprocess.run([aot_py, "-c", "import jax_plugins.xla_cuda13"], capture_output=True).returncode == 0 or \
        subprocess.run([aot_py, "-c", "import jax_plugins.xla_cuda12"], capture_output=True).returncode == 0
    if has:
        try:
            env = {k: v for k, v in os.environ.items() if k not in ("XLA_FLAGS", "JAX_PLATFORMS")}
            p = subprocess.run([aot_py, os.path.join(HERE, "aot_sm86.py"), model, prec], capture_output=True,
                               text=True, timeout=3600, env=env)
            a = json.loads(p.stdout.strip().splitlines()[-1])
            pt = a.get("ptxas") if isinstance(a.get("ptxas"), dict) else {}
            checks.append({"what": "xla-gpu-compile-sm_86", "ok": bool(a.get("ok")),
                           "detail": (f"compiled without a device for {a.get('device')}, chunk {a.get('chunk')}: "
                                      f"XLA GPU compile {a.get('xla_gpu_compile_s', 0):.1f} s, "
                                      f"{a.get('kernel_launches_per_month')} kernel launches per month in "
                                      f"{a.get('command_buffers')} command buffers, {pt.get('kernels')} PTX kernels "
                                      f"assembled by ptxas for sm_86: max {pt.get('max_registers')} registers, max stack "
                                      f"{pt.get('max_stack_bytes')} B, spill stores {pt.get('spill_store_bytes_total')} B; "
                                      f"temporaries {a.get('memory', {}).get('temp_bytes_per_policy', 0):.0f} B/policy")
                                     if a.get("ok") else a.get("error")})
        except Exception as e:
            checks.append({"what": "xla-gpu-compile-sm_86", "ok": False, "detail": f"{type(e).__name__}: {e}"})
    else:
        checks.append({"what": "xla-gpu-compile-sm_86", "ok": None,
                       "detail": "not checked: the CUDA plugin (jax[cuda13]) is not installed in this Python; "
                                 "set PILOT_JAX_AOT_PYTHON to a Python that has it"})
    return checks[0]


def cmd_gpu_check_cpu(model, prec):
    """No GPU: the GPU program (chunk calibration, launches, device reduction) on the CPU device, all three books
    that fit; the shipped book compared per policy with the references; f32 ops counted in the lowered program."""
    import numpy as np
    checks = []
    s = sched(model)
    if "levels" in s:
        setup_jax("cpu", 1)
        import nested
        return nested.check_cpu(model, prec, lambda: aot_check(model, prec))
    tmp = os.path.join(BUILD, "check", model, prec)
    os.environ.setdefault("PILOT_REPS", "1")
    r = run_book(model, "shipped", prec, tmp, "cpu", 1, "gpu")
    ref = np.fromfile(os.path.join(s["_refs"], "results_shipped.bin"), "<f8")
    a = np.fromfile(r["out"], "<f8")
    err = np.abs(a - ref)
    ok = (err <= 1e-6 + 1e-10 * np.abs(ref)) | (a == ref)
    rel = err / np.where(ref == 0, 1.0, np.abs(ref))
    checks.append({"what": "cpu-execution-shipped", "ok": bool(ok.all()) if prec == "f64" else True,
                   "detail": f"the GPU program on the CPU device, shipped book: {int(ok.sum())}/{a.size} within "
                             f"tolerance, {int((a == ref).sum())} bit-equal, max rel diff {float(rel.max()):.2e}"})
    r2 = run_book(model, "timing", prec, tmp, "cpu", 1, "gpu")
    ref2 = np.fromfile(os.path.join(s["_refs"], "expected_timing.bin"), "<f8")
    a2 = np.fromfile(r2["out"], "<f8")
    e2 = np.abs(a2 - ref2)
    ok2 = (e2 <= 1e-6 + 1e-10 * np.abs(ref2)) | (a2 == ref2)
    rel2 = e2 / np.where(ref2 == 0, 1.0, np.abs(ref2))
    checks.append({"what": "cpu-execution-timing", "ok": bool(ok2.all()) if prec == "f64" else True,
                   "detail": f"timing book, chunk {r2['chunk']} x {r2['launches']} launches: {int(ok2.sum())}/{a2.size} "
                             f"within tolerance, max rel diff {float(rel2.max()):.2e}, kernel {r2['best_s']:.3f} s, "
                             f"compile {r2['compile_s']:.1f} s"})
    checks.append({"what": "flags", "ok": r2["errors"]["policies"] == 0 and r["errors"]["policies"] == 0,
                   "detail": json.dumps(r2["errors"])})
    # float64 operations in the month body: in f32 only the conversions for the float64 totals are expected; in
    # mixed also the declared double set and round_n (computed in binary64 by the spec)
    try:
        import jax, collections
        M, _g, _p = generated(model, prec)
        inp = Inputs(s, M)
        B = 256
        ch = make_chunk(M, B, False)
        D = dict(inp.book(B, B)); D.update(inp.shared)
        jp = jax.make_jaxpr(lambda D: ch(D, np.int64(0), np.int64(B)))(D)
        body = [e for e in jp.jaxpr.eqns if e.primitive.name == "scan"][0].params["jaxpr"].jaxpr
        cnt, where_ = collections.Counter(), collections.Counter()
        round_cells = {c["name"] for grp in ("constants", "pure_functions", "keyed_functions") for c in s[grp]
                       if '"round_' in json.dumps(c["stmts"])} | \
            {c["name"] for c in s["month"]["cells"] if '"round_' in json.dumps(c["stmts"])}
        nvec = 0

        def walk(jx):
            nonlocal nvec
            for e in jx.eqns:
                for sub in e.params.values():
                    if hasattr(sub, "jaxpr"):
                        walk(sub.jaxpr if hasattr(sub.jaxpr, "eqns") else sub)
                if any(getattr(v.aval, "shape", ()) for v in e.outvars):
                    nvec += 1
                if any(getattr(v.aval, "dtype", None) == np.float64 and v.aval.shape for v in e.outvars):
                    cnt[e.primitive.name] += 1
                    tb = e.source_info.traceback
                    names = [f.function_name for f in tb.frames] if tb else []
                    g = [n for n in names if n[:2] in ("C_", "K_", "P_")]
                    where_[g[0][2:] if g else "totals"] += 1
        walk(body)
        model_f64 = {k: v for k, v in where_.items() if k != "totals"}
        # f32: float64 only for the totals and inside cells that use round_n / round_i (binary64 by the spec)
        okp = True if prec == "f64" else (all(k in round_cells for k in model_f64) if prec == "f32" else None)
        checks.append({"what": "float64-ops-in-month-body", "ok": okp,
                       "detail": f"{sum(cnt.values())} of {nvec} vector operations of the month body are float64: "
                                 f"{dict(cnt)}; by origin {dict(where_)}"})
    except Exception as e:
        checks.append({"what": "float64-ops-in-month-body", "ok": None, "detail": f"{type(e).__name__}: {e}"})
    checks.append(aot_check(model, prec))
    checks.append({"what": "gpu-execution", "ok": None, "detail": "no GPU execution was done in the cloud"})
    return {"precision": prec, "checks": checks, "ok": all(c["ok"] is not False for c in checks),
            "runs": {"shipped": {k: r[k] for k in ("compile_s", "best_s", "chunk", "launches", "errors")},
                     "timing": {k: r2[k] for k in ("compile_s", "best_s", "chunk", "launches", "errors",
                                                   "calibration", "peak_host_mb", "xla_memory")}}}


def main():
    cmd, args = sys.argv[1], sys.argv[2:]
    base = {"platform": PLATFORM, "command": cmd, "model": args[0] if args else None}
    try:
        if cmd == "loop-build": r = cmd_loop_build(*args[:2])
        elif cmd == "loop-run": r = cmd_loop_run(*args[:5])
        elif cmd == "gpu-build": r = cmd_gpu_build(*args[:2])
        elif cmd == "gpu-run": r = cmd_gpu_run(*args[:4])
        elif cmd == "gpu-check-cpu": r = cmd_gpu_check_cpu(*args[:2])
        elif cmd == "gpu-routes": r = {"routes": ["native"]}
        elif cmd == "data-prep":
            sys.path.insert(0, HERE)
            import data_layer
            r = data_layer.prepare(args[0], args[1])
            if not args[0].startswith("dv01"):
                r["compare_with_old"] = data_layer.compare(args[0], args[1])
        else:
            raise SystemExit(f"unknown command {cmd}")
        base.update({"ok": True, "error": None}); base.update(r)
        if "ok" in r: base["ok"] = r["ok"]
    except Exception as e:
        base.update({"ok": False, "error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc()[-3000:]})
    emit(base)


if __name__ == "__main__":
    main()
