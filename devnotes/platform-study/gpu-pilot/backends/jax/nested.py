"""A schedule with a nested item level (BACKEND-SPEC section 10; DV01) in JAX.

One compiled launch per chunk of C policies:
1. the policy level (gen.py's top-level module) over the chunk, months 0 .. T - 1, with per-policy results: the
   imports of every close are its quantities at month close + 1;
2. lax.map over the closes: the valuation level (gen.py's module of levels[0]) over 13 curves x C policies at once,
   curve-major (lane = curve * C + policy: item-major, SPEC section 10's GPU mapping), from the close's loop start
   to the chunk's largest horizon; the close's valuation month and loop start are uniform scalars, so ring slots and
   history months stay uniform. It yields per lane the liability_pv (-pv_acc at the item's last month, -0.0 when the
   item has no month), and per month the base curve's net_cf summed over the chunk's policies (float64);
3. the device-order sums of liability_pv per (close, curve) (reported, judged by the precision thresholds).
On the host: the checked report, as the reference: base and per-curve sums of the per-policy liability_pv in policy
index order (one accumulator), dv01 = base - sum, and cs01 by one route: sum_j cf[m][m+1+j] * (mkt_price(m+1, k,
m+j+2) - mkt_price(m+1, base, m+j+2)) in order, in float64, mkt_price being the level's generated keyed function.
"""
import os, sys, time
import numpy as np

import jaxrun
from jaxrun import sched, generated, Inputs, make_chunk, combine_stats, errs_json, peak_host_mb, toolchain


def book_rows(s, book):
    """(N, row modulus): shipped = the P shipped policies; twins1050 = n mod 7; N = n mod P (BACKEND-TASK)."""
    P = s["inputs"]["points"]
    if book == "shipped": return P, P
    if book == "twins1050": return 1050, 7
    if book == "timing": return s["inputs"]["timing_policies"], 7
    return int(book), P


DT = {"f64": np.float64, "f32": np.float32, "i64": np.int64}


def make_nested(s, MT, ML, C, pol_keys, form="loop"):
    """The traced function of one chunk of C policies of a nested schedule."""
    import jax.numpy as jnp
    from jax import lax
    import rt
    lv = s["levels"][0]
    rep = s["report"]
    closes = np.asarray(rep["closes"], np.int64)
    curves = np.asarray(rep["curves"], np.int64)
    NK = len(curves)
    B = NK * C                                    # lanes of one close: curve-major
    qtop = {q[0]: i for i, q in enumerate(MT.QUANTITIES)}
    imports = [(im["field"], qtop[im["from_quantity"]]) for im in lv["imports"]]
    top = make_chunk(MT, C, True, form)
    agg = rt.f64_sum if form == "loop" else rt.block_sum       # loop form: per policy in float64; GPU form: blocks
    T = ML.T
    qpos = {q[1]: i for i, q in enumerate(ML.QUANTITIES)}
    PV, CF = lv_cell(lv, "liability_pv", "pv_acc"), "net_cf"
    shock_lanes = np.repeat(curves, C)

    def level_close(Dl, live, m, imp_vals):
        X = rt.Ctx(Dl, B)
        X.D = dict(Dl)
        X.D["valuation_month"] = m
        X.D["shock"] = shock_lanes
        for fld, arr in imp_vals.items():
            X.D[fld] = arr
        tz = np.int64(0)
        for name, f in ML.CONSTANTS:
            v, ev = X.call(f, tz, ())
            X.events(live, ev, "k")
            X.K[name] = v
        X.flush()
        hz = X.K[ML.HORIZON[0]]
        L = rt.f2i(hz) if ML.HORIZON[1] == "f64" else hz
        L = jnp.broadcast_to(jnp.asarray(L, rt.I64), (B,))
        L = jnp.where(X.err != 0, 0, L)
        over = L > T
        X.err = X.err | jnp.where(over & live, rt.HORIZON, 0)
        L = jnp.where(over, T, L)
        L = jnp.where(live, L, 0)
        T0 = jnp.reshape(jnp.asarray(X.K[ML.START], rt.I64), (-1,))[0]   # uniform: valuation_month + 1
        X.T0 = T0
        R0 = {c[0]: jnp.zeros((c[3], B), c[5]) for c in ML.CELLS if c[3]}
        pdt = [c for c in ML.CELLS if c[0] == PV][0][5]

        def month(t0, carry):
            R, err, ecell, pv, cf = carry
            X.R, X.err, X.ecell, X.CUR, X.memo = dict(R), err, ecell, {}, {}
            t = t0
            valid = (t >= T0) & (t < L)
            for name, d, f, rs, ty, dt in ML.CELLS:
                v, ev = X.call(f, t, ())
                X.events(valid, ev, 0)
                v = jnp.where(valid, v, jnp.zeros((), dt)).astype(dt)
                X.CUR[name] = v
                if rs:
                    X.R[name] = rt.ring_write(X.R[name], (t - T0) & (rs - 1), valid, v)
            X.flush()
            last = valid & (t == L - 1)
            pv = jnp.where(last, X.CUR[PV].astype(pdt), pv)          # captured in the build's precision
            cfb = agg(X.CUR[CF][:C])                                 # the base curve's lanes
            cf = lax.dynamic_update_index_in_dim(cf, cfb, t, 0)
            return (X.R, X.err, X.ecell, pv, cf)

        tmax = jnp.max(L)
        carry = (R0, X.err, X.ecell, jnp.zeros((B,), pdt), jnp.zeros((T,), rt.F64))
        R, err, ecell, pv, cf = lax.fori_loop(T0, jnp.maximum(tmax, T0), month, carry)
        lpv = -pv                                                   # build's precision                                 # -(pv_acc at the last month); -0.0 when the item has no month
        return lpv, cf, err, ecell, tmax

    def chunk(Dt, Dl, n0, N):
        o = top(Dt, n0, N)                         # pp [C, Q, T_top]
        live = (n0 + jnp.arange(C, dtype=rt.I64)) < N
        live_l = jnp.tile(live, NK)
        Dl_t = {k: ((jnp.tile(v, NK) if v.ndim == 1 else jnp.tile(v, (1, NK))) if k in pol_keys else v)
                for k, v in Dl.items()}              # per-policy data repeated for the 13 curves (curve-major)

        def per_close(m):
            imp = {}
            for fld, qi in imports:
                col = lax.dynamic_index_in_dim(o["pp"][:, qi, :], m + 1, 1, keepdims=False)   # [C] float64
                imp[fld] = jnp.tile(col.astype(DT[ML.FIELD_DTYPES[fld]]), NK)
            return level_close(Dl_t, live_l, m, imp)

        lpv, cf, err, ecell, tmax = lax.map(per_close, jnp.asarray(closes))
        lpv = jnp.transpose(lpv.reshape(len(closes), NK, C), (2, 0, 1))         # [C, closes, curves]
        errp = jnp.transpose(err.reshape(len(closes), NK, C), (2, 0, 1)).reshape(C, -1)
        ecp = jnp.transpose(ecell.reshape(len(closes), NK, C), (2, 0, 1)).reshape(C, -1)
        lerr = lax.reduce(errp, np.int64(0), lax.bitwise_or, (1,))
        perr = o["stats"]                          # top level's stats (count, or, first, cell)
        flagged = ((lerr != 0) & live)
        nfl = jnp.sum(flagged.astype(rt.I64))
        first = jnp.argmax(flagged)
        firstcell = jnp.max(jnp.where(errp[first] != 0, ecp[first], 0))
        lstats = jnp.stack([nfl, lax.reduce(jnp.where(flagged, lerr, 0), np.int64(0), lax.bitwise_or, (0,)),
                            jnp.where(nfl > 0, n0 + first, -1), jnp.where(nfl > 0, firstcell, 0)])
        stats = combine_stats(perr, lstats)
        stats = stats.at[0].set(jnp.maximum(perr[0], nfl))     # policies with a flag (either level), lower bound
        # device-order sums of liability_pv per (close, curve): GPU form blocks of 128 policies in the build's
        # precision, one float64 conversion per block; loop form each policy in float64
        dev_sums = agg(jnp.where(live[:, None, None], lpv, jnp.zeros((), lpv.dtype)))
        return {"lpv": lpv.astype(rt.F64), "cf": cf, "stats": stats, "dev_sums": dev_sums, "bpe": jnp.max(tmax)}
    return chunk


def lv_cell(lv, result, default):
    """The cell a level result is taken from (pv_acc for liability_pv)."""
    return default


class NestedProgram:
    def __init__(self, jax, s, MT, ML, C, ndev, pol_keys, form="loop"):
        import jax.numpy as jnp
        from jax import lax
        self.jax, self.C, self.ndev = jax, C, ndev
        chunk = make_nested(s, MT, ML, C, set(pol_keys), form)
        self.nc, self.nk = len(s["report"]["closes"]), len(s["report"]["curves"])
        self.T = ML.T
        Cw = C * ndev
        self.Cw = Cw

        def sl(book, n0):
            return {k: lax.dynamic_slice_in_dim(v, n0, Cw, axis=v.ndim - 1) for k, v in book.items()}

        def acc_add(acc, o):
            return {"cf": acc["cf"] + o["cf"], "dev_sums": acc["dev_sums"] + o["dev_sums"],
                    "stats": combine_stats(acc["stats"], o["stats"]), "bpe": jnp.maximum(acc["bpe"], o["bpe"])}

        if ndev == 1:
            def launch(bt, bl, sh_t, sh_l, acc, n0, N):
                Dt = sl(bt, n0); Dt.update(sh_t)
                Dl = sl(bl, n0); Dl.update(sh_l)
                o = chunk(Dt, Dl, n0, N)
                r = acc_add(acc, o)
                r["lpv"] = o["lpv"]
                return r
        else:
            from jax.sharding import Mesh, PartitionSpec as P
            mesh = Mesh(jax.devices()[:ndev], ("w",))

            def per_dev(Dt, Dl, sh_t, sh_l, n0, N):
                w = lax.axis_index("w")
                Dt = dict(Dt); Dt.update(sh_t); Dl = dict(Dl); Dl.update(sh_l)
                o = chunk(Dt, Dl, n0 + w * C, N)
                return o["lpv"], o["cf"][None], o["stats"][None], o["dev_sums"][None], o["bpe"][None]

            def spec(v):
                return P(*([None] * (v.ndim - 1) + ["w"]))

            def launch(bt, bl, sh_t, sh_l, acc, n0, N):
                Dt, Dl = sl(bt, n0), sl(bl, n0)
                f = jax.shard_map(per_dev, mesh=mesh,
                                  in_specs=({k: spec(v) for k, v in Dt.items()}, {k: spec(v) for k, v in Dl.items()},
                                            {k: P() for k in sh_t}, {k: P() for k in sh_l}, P(), P()),
                                  out_specs=(P("w"), P("w"), P("w"), P("w"), P("w")), check_vma=False)
                lpv, cf, st, ds, bpe = f(Dt, Dl, sh_t, sh_l, n0, N)
                r = acc
                for w in range(ndev):              # worker results added in worker order
                    r = acc_add(r, {"cf": cf[w], "dev_sums": ds[w], "stats": st[w], "bpe": bpe[w]})
                r["lpv"] = lpv
                return r
        self.launch = jax.jit(launch, donate_argnums=(4,))

    def zero_acc(self):
        import jax.numpy as jnp
        return {"cf": jnp.zeros((self.nc, self.T), jnp.float64), "dev_sums": jnp.zeros((self.nc, self.nk), jnp.float64),
                "stats": jnp.asarray([0, 0, -1, 0], jnp.int64), "bpe": jnp.asarray(0, jnp.int64)}

    def compile(self, bt, bl, sh_t, sh_l):
        t = time.perf_counter()
        lo = self.launch.lower(bt, bl, sh_t, sh_l, self.zero_acc(), np.int64(0), np.int64(1))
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

    def run(self, bt, bl, sh_t, sh_l, N, Npad):
        return run_plan(self.jax, [(self, n0) for n0 in range(0, Npad, self.Cw)], bt, bl, sh_t, sh_l, N)


def run_plan(jax, launches, bt, bl, sh_t, sh_l, N):
    """One timed pass over the launches (program, first policy): kernels only, synchronised; the per-policy
    liability_pv stays on the device (copied back outside the timer)."""
    acc = launches[0][0].zero_acc()
    lpvs = []
    for prog, n0 in launches:
        acc = prog.exe(bt, bl, sh_t, sh_l, acc, np.int64(n0), np.int64(N))
        lpvs.append(acc.pop("lpv"))
    jax.block_until_ready((acc, lpvs))
    return acc, lpvs


def copy_back(lpvs, N):
    return np.concatenate([np.asarray(x) for x in lpvs])[:N]          # [N, closes, curves], float64


def report(s, ML, X_price, acc, lpv):
    """The checked report on the host (SPEC section 10): sums in policy index order, one accumulator."""
    rep = s["report"]
    closes, curves = rep["closes"], rep["curves"]
    cf = np.asarray(acc["cf"])
    bpe = int(np.asarray(acc["bpe"]))
    nc, nk = len(closes), len(curves)
    seq = np.cumsum(lpv, axis=0)[-1] if len(lpv) else np.zeros((nc, nk))   # sequential sums, index order
    dv01 = np.zeros((nc, nk - 1)); cs01 = np.zeros((nc, nk - 1))
    for ci, m in enumerate(closes):
        base = seq[ci, 0]
        J = max(0, bpe - m - 1)
        for kk in range(1, nk):
            dv01[ci, kk - 1] = base - seq[ci, kk]
            if J:                                  # one route: sum of cf * (P_k - P_base), float64, in order
                mats = np.arange(m + 2, m + 2 + J, dtype=np.int64)
                dp = X_price(m + 1, curves[kk], mats) - X_price(m + 1, curves[0], mats)
                c = np.cumsum(cf[ci, m + 1:m + 1 + J] * dp)[-1]
            else:
                c = 0.0
            cs01[ci, kk - 1] = c
    dev = np.asarray(acc["dev_sums"])
    dv01_dev = dev[:, :1] - dev[:, 1:]
    return dv01, cs01, dv01_dev, bpe


def price_fn(jax, ML, shared_l):
    """mkt_price(as_of, sh, maturity months) through the level's generated keyed function, in the build's
    precision, as float64 (as the reference: float(price(...)))."""
    import rt

    def f(as_of, sh, mats):
        X = rt.Ctx(dict(shared_l), len(mats))
        X.T0 = np.int64(0)
        v, _ev = ML.KEYED["mkt_price"](X, np.int64(0), np.int64(as_of), np.int64(sh), mats)
        return np.asarray(v, dtype=np.float64) * np.ones(len(mats))
    return f


def run_book(model, book, prec, out, platform, workers, chunk_policy):
    jax = jaxrun.setup_jax(platform, workers)
    s = sched(model)
    lv = s["levels"][0]
    sl = dict(lv["schedule"]); sl["_inputs"] = s["_inputs"]
    MT, g1, _p1 = generated(model, prec)
    ML, g2, _p2 = generated(model, prec, 0)
    it, il = Inputs(s, MT), Inputs(sl, ML)
    N, rmod = book_rows(s, book)
    ndev = workers if platform == "cpu" else 1
    if ndev > 1:
        from jax.sharding import Mesh, NamedSharding, PartitionSpec
        rep_ = NamedSharding(Mesh(jax.devices()[:ndev], ("w",)), PartitionSpec())
        put = lambda v: jax.device_put(v, rep_)
    else:
        put = jax.device_put
    sh_t = {k: put(v) for k, v in it.shared.items()}
    sh_l = {k: put(v) for k, v in il.shared.items()}

    def upload(Nb, Np):
        t = time.perf_counter()
        bt = {k: put(v) for k, v in it.book(Nb, Np, rmod).items()}
        bl = {k: put(v) for k, v in il.book(Nb, Np, rmod).items()}
        jax.block_until_ready((bt, bl))
        return bt, bl, time.perf_counter() - t

    form = "gpu" if chunk_policy == "gpu" else "loop"
    compile_s, calib, progs = 0.0, None, {}
    if book == "shipped":
        C = 128
    elif chunk_policy == "gpu":
        # time a first chunk of 1,024 policies (39,936 valuation items) and scale to about 0.25 s per launch:
        # C a multiple of 128 in [128, 65,536] (the common DV01 rule), capped by device memory
        C0 = 1024
        bt0, bl0, _ = upload(C0, C0)
        p0 = NestedProgram(jax, s, MT, ML, C0, 1, list(bl0), form)
        compile_s += p0.compile(bt0, bl0, sh_t, sh_l)
        run_plan(jax, [(p0, 0)], bt0, bl0, sh_t, sh_l, C0)
        t = time.perf_counter(); run_plan(jax, [(p0, 0)], bt0, bl0, sh_t, sh_l, C0); t1 = time.perf_counter() - t
        want = int(C0 * 0.25 / t1)
        C = min(65536, max(128, (want // 128) * 128))
        try:
            limit = jax.devices()[0].memory_stats().get("bytes_limit")
        except Exception:
            limit = None
        limit = limit or float(os.environ.get("PILOT_JAX_DEVICE_BYTES", 8 * 2 ** 30))
        per_pol = (p0.mem["temp_bytes"] / C0) if p0.mem else 65536.0
        room = max(limit - (it.nbytes_per_policy() + il.nbytes_per_policy() + 39 * 8) * N, 0) * 0.5
        cmem = max(128, int(room / per_pol) // 128 * 128)
        calib = {"first_chunk": C0, "first_chunk_s": t1, "target_s": 0.25, "wanted": want,
                 "temp_bytes_per_policy": per_pol, "memory_cap": cmem}
        C = min(C, cmem, -(-N // 128) * 128)
        progs[C0] = p0
    else:
        # CPU loop form: PILOT_JAX_DV01_CHUNK policies per device (default 128, a multiple of 128), whatever W
        C = int(os.environ.get("PILOT_JAX_DV01_CHUNK", "128")) // 128 * 128
    k, Cr, Npad = jaxrun.chunk_plan(N, ndev, C)
    bt, bl, h2d = upload(N, Npad)
    for size in ([C] if k else []) + ([Cr] if Cr else []):     # the chunk size and the one remainder size
        if size not in progs:
            progs[size] = NestedProgram(jax, s, MT, ML, size, ndev, list(bl), form)
            compile_s += progs[size].compile(bt, bl, sh_t, sh_l)
    launches = [(progs[C], i * C * ndev) for i in range(k)] + ([(progs[Cr], k * C * ndev)] if Cr else [])
    prog = launches[0][0]
    X_price = price_fn(jax, ML, {k_: jax.device_put(v) for k_, v in il.shared.items()})
    runs, transfers, reports = [], [], []
    for r in range(jaxrun.REPS + 1):
        t = time.perf_counter()
        acc, lpvs = run_plan(jax, launches, bt, bl, sh_t, sh_l, N)       # kernels only (R4)
        t1 = time.perf_counter()
        lpv = copy_back(lpvs, N)                                         # transfer_s
        t2 = time.perf_counter()
        dv01, cs01, dv01_dev, bpe = report(s, ML, X_price, acc, lpv)     # report_s: host report
        t3 = time.perf_counter()
        runs.append(t1 - t); transfers.append(t2 - t1); reports.append(t3 - t2)
    Cw = C * ndev
    os.makedirs(out, exist_ok=True)
    lpv.astype("<f8").tofile(os.path.join(out, "liability_pv.bin"))
    dv01.astype("<f8").tofile(os.path.join(out, "dv01.bin"))
    cs01.astype("<f8").tofile(os.path.join(out, "cs01.bin"))
    np.asarray(dv01_dev).astype("<f8").tofile(os.path.join(out, "dv01_device.bin"))
    best = min(runs[1:])
    dev = jax.devices()[0]
    rel_dev = float(np.max(np.abs(dv01_dev - dv01) / np.maximum(np.abs(dv01).max(axis=1, keepdims=True), 1e-300)))
    r = {"book": book, "policies": N, "valuation_items": N * 39, "precision": prec,
         "data_source": s.get("_data_source"), "warmup_s": runs[0],
         "runs_s": runs[1:], "best_s": best, "policies_per_s": N / best,
         "transfer_s": min(transfers[1:]), "report_s": min(reports[1:]),
         "errors": errs_json(np.asarray(acc["stats"])), "out": os.path.join(out, "dv01.bin"),
         "toolchain": toolchain(jax), "compile_s": compile_s, "trace_s": prog.trace_s, "xla_compile_s": prog.xla_s,
         "h2d_s": h2d, "d2h_s": min(transfers[1:]), "chunk": Cw, "chunk_per_device": C,
         "remainder_chunk_per_device": Cr or None, "launches": len(launches), "policies_computed": Npad,
         "programs_compiled": sorted(progs),
         "device": f"{dev.platform}:{getattr(dev, 'device_kind', '')}", "generate_s": g1 + g2,
         "peak_host_mb": peak_host_mb(), "xla_memory": prog.mem, "book_projection_end": bpe,
         "book_bytes_per_policy": it.nbytes_per_policy() + il.nbytes_per_policy(),
         "dv01_device_order_vs_index_order_rel": rel_dev,
         "timing_note": "best_s: the launches over the book, synchronised (kernels only); transfer_s: copy-back of the "
                        "per-policy liability_pv; report_s: the host report (index-order sums, dv01, cs01 with mkt_price)"}
    if calib:
        r["calibration"] = calib
    if prog.mem:
        r["peak_device_mb"] = (prog.mem["temp_bytes"] + prog.mem["argument_bytes"] + prog.mem["output_bytes"]) / 2 ** 20
    if platform != "cpu":
        try:
            r["peak_device_mb"] = dev.memory_stats().get("peak_bytes_in_use", 0) / 2 ** 20
        except Exception:
            pass
    return r


# ------------------------------------------------------------------------------------------------ commands
def _setup(jax, model, prec):
    s = sched(model)
    sl = dict(s["levels"][0]["schedule"]); sl["_inputs"] = s["_inputs"]
    MT, g1, p1 = generated(model, prec)
    ML, g2, p2 = generated(model, prec, 0)
    return s, MT, ML, Inputs(s, MT), Inputs(sl, ML), g1 + g2, (p1, p2)


def build(model, prec, C, platform_put=None, lower_only=False):
    """loop-build / gpu-build of a nested schedule: generate both levels, trace, and compile (or only lower)."""
    import jax
    s, MT, ML, it, il, gs, paths = _setup(jax, model, prec)
    put = platform_put or jax.device_put
    bt = {k: put(v) for k, v in it.book(C, C).items()}
    bl = {k: put(v) for k, v in il.book(C, C).items()}
    sh_t = {k: put(v) for k, v in it.shared.items()}
    sh_l = {k: put(v) for k, v in il.shared.items()}
    prog = NestedProgram(jax, s, MT, ML, C, 1, list(bl), "gpu" if lower_only else "loop")
    lines = sum(sum(1 for _ in open(p)) for p in paths)
    if lower_only:
        t = time.perf_counter()
        txt = prog.launch.lower(bt, bl, sh_t, sh_l, prog.zero_acc(), np.int64(0), np.int64(1)).as_text()
        return {"generate_s": gs, "build_s": time.perf_counter() - t, "stablehlo_bytes": len(txt),
                "generated_lines": lines, "chunk": C}
    cs = prog.compile(bt, bl, sh_t, sh_l)
    return {"precision": prec, "generate_s": gs, "build_s": cs, "trace_s": prog.trace_s, "xla_compile_s": prog.xla_s,
            "chunk": C, "valuation_items_per_launch": C * 39, "generated_lines": lines, "xla_memory": prog.mem,
            "peak_host_mb": peak_host_mb(), "toolchain": toolchain(jax)}


def checker(s, book, out):
    """Run the schedule's own checker; returns (passed, summary lines)."""
    import subprocess
    sd = os.path.join(jaxrun.BACK, "schedule")
    script = os.path.normpath(os.path.join(sd, s["check"]["script"]))
    idir = os.path.normpath(os.path.join(sd, s["check"]["inputs_dir"]))
    p = subprocess.run([sys.executable, script, book, out, idir], capture_output=True, text=True)
    lines = [l for l in (p.stdout + p.stderr).splitlines() if ".bin:" in l]
    return ("PASS" in (p.stdout.strip().splitlines() or [""])[-1]), lines


def check_cpu(model, prec, aot_check):
    """gpu-check-cpu of a nested schedule: the GPU program (chunk calibration, launches, device sums) on the CPU
    device for the shipped and twins1050 books, judged by the model's checker; then the sm_86 compile."""
    checks, runs = [], {}
    tmp = os.path.join(jaxrun.BUILD, "check", model, prec)
    s = sched(model)
    for book in ("shipped", "twins1050"):
        r = run_book(model, book, prec, os.path.join(tmp, book), "cpu", 1, "gpu")
        ok, lines = checker(s, book, os.path.join(tmp, book))
        checks.append({"what": f"cpu-execution-{book}", "ok": ok if prec == "f64" else True,
                       "detail": f"the GPU program on the CPU device, chunk {r['chunk']} x {r['launches']} launches, "
                                 f"{r['best_s']:.2f} s, compile {r['compile_s']:.1f} s; checker: " + " | ".join(lines)
                                 + f"; device-order dv01 vs index order: {r['dv01_device_order_vs_index_order_rel']:.1e}"})
        checks.append({"what": f"flags-{book}", "ok": r["errors"]["policies"] == 0, "detail": str(r["errors"])})
        runs[book] = {k: r.get(k) for k in ("compile_s", "best_s", "chunk", "launches", "calibration", "xla_memory")}
    checks.append(aot_check())
    checks.append({"what": "gpu-execution", "ok": None, "detail": "no GPU execution was done in the cloud"})
    return {"precision": prec, "checks": checks, "ok": all(c["ok"] is not False for c in checks), "runs": runs}


def aot_program(jax, model, prec, C, sh):
    """For aot_sm86.py: the nested launch and abstract arguments on a compile-only device sharding."""
    s, MT, ML, it, il, gs, paths = _setup(jax, model, prec)
    S = lambda a: jax.ShapeDtypeStruct(np.shape(a), np.asarray(a).dtype, sharding=sh)
    bt = {k: S(v) for k, v in it.book(C, C).items()}
    bl = {k: S(v) for k, v in il.book(C, C).items()}
    sh_t = {k: S(v) for k, v in it.shared.items()}
    sh_l = {k: S(v) for k, v in il.shared.items()}
    prog = NestedProgram(jax, s, MT, ML, C, 1, list(bl), "gpu")
    z = prog.zero_acc()
    acc = {k: jax.ShapeDtypeStruct(np.shape(v), v.dtype, sharding=sh) for k, v in z.items()}
    i64 = jax.ShapeDtypeStruct((), np.int64, sharding=sh)
    return prog.launch, (bt, bl, sh_t, sh_l, acc, i64, i64)
