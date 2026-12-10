// Nested models (BACKEND-SPEC 10; DV01): the loop form, the report, the CPU check of the GPU form and the GPU run.
// Included by pilot.cpp when the schedule has levels (META_NESTED). model.h holds both levels: the policy level
// (Book, State, PolInit, Month) and the valuation level (v_Book, v_State, v_PolInit, v_Month, v_SetItem).
// Books: shipped (policy n = shipped row n), twins1050 (n mod 7), N (n mod 14). Both levels' Books hold the shipped
// rows (nrows = P); data row = n mod rowmod.

static const int NC = META_NC, NK = META_NK;
static const int NITEMS = META_NC * META_NK;

static void dv_book(const std::string& book, i64& N, i64& rowmod) {
    if (book == "shipped") { N = META_P; rowmod = META_P; }
    else if (book == "twins1050") { N = 1050; rowmod = 7; }
    else { N = std::atoll(book.c_str()); rowmod = META_P; }
    if (N <= 0) throw std::runtime_error("book: shipped, twins1050 or a number of policies");
}

static inline void dv_note(i64* e, i64 n, i64 err, i64 cell, i64 item) {
    e[0] += 1;
    e[1] |= err;
    if (e[2] < 0 || n < e[2]) { e[2] = n; e[3] = cell; e[4] = item; }
}

// ---- the loop form ----------------------------------------------------------------------------------------------
// Per policy: the policy level's months; its quantities at each close's import month m + 1; then each close's
// items, base curve first, from those imports. lp[n][close][curve] = liability_pv; cf[close][t] += the base items'
// net_cf (this worker's totals).
static void dv_range(const Book* B, const v_Book* VB, i64 rowmod, i64 n0, i64 n1, double* lp, double* cf, i64* errs,
                     i64* maxL) {
    alignas(64) State s;                       // on the worker's own stack
    alignas(64) v_State v;
    pilot_out_t o[256];
    double cap[META_NC * PILOT_NQ];
    for (i64 n = n0; n < n1; ++n) {
        const i64 nd = n % rowmod;
        for (int k = 0; k < NC * PILOT_NQ; ++k) cap[k] = 0.0;
        const i64 L = PolInit(B, nd, &s, PILOT_T);
        for (i64 t0 = 0; t0 < L + PILOT_DMAX; ++t0) {
#if !defined(PILOT_NO_MONTHG) && defined(PILOT_HAS_MONTHG)
            if (t0 >= s.T0 + PILOT_DMAX && t0 < L) MonthG(B, nd, &s, t0, o);   // every cell in range (gen.py)
            else
#endif
            Month(B, nd, &s, t0, o);
            for (int ci = 0; ci < NC; ++ci)
                if (META_CLOSES[ci] + 1 == t0)
                    for (int q = 0; q < PILOT_NQ; ++q) cap[ci * PILOT_NQ + q] = o[q];
        }
        if (s.err) dv_note(errs, n, s.err, s.err_cell, -1);
        for (int ci = 0; ci < NC; ++ci)
            for (int kk = 0; kk < NK; ++kk) {
                v_SetItem(&v, META_CLOSES[ci], META_CURVES[kk], &cap[ci * PILOT_NQ]);
                const i64 Lv = v_PolInit(VB, nd, &v, V_PILOT_T);
                pilot_out_t pv = 0;
                for (i64 t0 = v.T0; t0 < Lv + V_PILOT_DMAX; ++t0) {
#if !defined(PILOT_NO_MONTHG) && defined(V_PILOT_HAS_MONTHG)
                    if (t0 >= v.T0 + V_PILOT_DMAX && t0 < Lv) v_MonthG(VB, nd, &v, t0, o);   // every cell in range
                    else
#endif
                    v_Month(VB, nd, &v, t0, o);
                    if (t0 < Lv) {
                        if (kk == 0) cf[ci * V_PILOT_T + t0] += o[V_Q_NET_CF];
                        if (t0 == Lv - 1) pv = o[V_Q_PV_ACC];
                    }
                }
                lp[(n * NC + ci) * NK + kk] = -pv;
                if (v.err) dv_note(errs, n, v.err, v.err_cell, ci * NK + kk);
                if (Lv > *maxL) *maxL = Lv;
            }
    }
}

// ---- the report (spec 10): base and dv01 from index-order sums, cs01 from the summed base cash flows --------------
static double mkt_price(const v_Book* VB, i64 as_of, i64 sh, i64 mat) {
    v_State v;
    std::memset(&v, 0, sizeof v);
    return (double)v_kf_mkt_price(VB, 0, &v, 0, as_of, sh, mat);
}

static void dv_report(const v_Book* VB, const double* lp, i64 N, const double* lptot, const double* cf, i64 bpe,
                      double* dv01, double* cs01) {
    // lptot null: book sums in policy index order, one accumulator from 0.0 each (CPU dv01); else the device totals
    std::vector<double> sums(NITEMS, 0.0);
    if (lptot) for (int k = 0; k < NITEMS; ++k) sums[k] = lptot[k];
    else
        for (int k = 0; k < NITEMS; ++k) {
            double acc = 0.0;
            for (i64 n = 0; n < N; ++n) acc = acc + lp[n * NITEMS + k];
            sums[k] = acc;
        }
    for (int ci = 0; ci < NC; ++ci) {
        const i64 m = META_CLOSES[ci];
        const double base = sums[ci * NK];
        for (int kk = 1; kk < NK; ++kk) {
            dv01[ci * (NK - 1) + kk - 1] = base - sums[ci * NK + kk];
            double c = 0.0;
            for (i64 j = 0; j < std::max<i64>(0, bpe - m - 1); ++j)
                // one route (BACKEND-SPEC 10): cf x (P_k - P_base); prices in the build's precision, the difference and
                // the sum in binary64
                c += cf[ci * V_PILOT_T + m + 1 + j] *
                     (mkt_price(VB, m + 1, META_CURVES[kk], m + j + 2) - mkt_price(VB, m + 1, -1, m + j + 2));
            cs01[ci * (NK - 1) + kk - 1] = c;
        }
    }
}

// the device-order dv01 (from the per-item block-partial totals), beside the checked outputs (BACKEND-TASK)
static void dv_write_device(const std::string& out, const double* dv01) {
    mkdirs(out);
    write_f64(out + "/dv01_device.bin", dv01, (size_t)NC * (NK - 1));
}

static void dv_write(const std::string& out, const double* lp, i64 N, const double* dv01, const double* cs01) {
    mkdirs(out);
    write_f64(out + "/liability_pv.bin", lp, (size_t)N * NITEMS);
    write_f64(out + "/dv01.bin", dv01, (size_t)NC * (NK - 1));
    write_f64(out + "/cs01.bin", cs01, (size_t)NC * (NK - 1));
}

struct DvBooks {
    HostBook top, val;
    // the shipped rows (the loop form reads row n mod rowmod)
    DvBooks() : top(load_book(META_FIELDS, META_FIELDS_N, data_dir(), META_P)),
                val(load_book(META_VFIELDS, META_VFIELDS_N, data_dir(), META_VP)) {}
    // materialised, one row per policy n = shipped row n mod rowmod (the GPU form, BACKEND-TASK rule 5)
    DvBooks(i64 N, i64 rowmod) : top(load_book(META_FIELDS, META_FIELDS_N, data_dir(), META_P, N, rowmod)),
                                 val(load_book(META_VFIELDS, META_VFIELDS_N, data_dir(), META_VP, N, rowmod)) {}
    const Book* B() const { return (const Book*)top.book(); }
    const v_Book* VB() const { return (const v_Book*)val.book(); }
};

static std::string loop_run(const std::string& book, int W, const std::string& out) {
    DvBooks bk;
    i64 N, rowmod;
    dv_book(book, N, rowmod);
    std::vector<double> lp((size_t)N * NITEMS), dv01(NC * (NK - 1)), cs01(NC * (NK - 1));
    std::vector<WorkerBuf> wb(W);              // per worker: cf totals, error record, largest horizon (rec[5])
    i64 task = (N + 8 * W - 1) / (8 * W), bpe = 0;
    task = std::min<i64>(std::max<i64>(task, 64), 4096);       // clamp(ceil(N / 8W), 64, 4096), as the spec says
    const i64 ntasks = (N + task - 1) / task;
    std::vector<double> loops;
    auto once = [&]() {
        const size_t ncf = (size_t)NC * V_PILOT_T;
        const double t0 = now_s();
        if (W == 1) {
            wb[0].alloc(ncf);
            dv_range(bk.B(), bk.VB(), rowmod, 0, N, lp.data(), wb[0].tot, wb[0].rec, &wb[0].rec[5]);
        } else {
#pragma omp parallel num_threads(W)
            {
                const int w = omp_get_thread_num();
                wb[w].alloc(ncf);
#pragma omp for schedule(dynamic, 1)
                for (i64 k = 0; k < ntasks; ++k)
                    dv_range(bk.B(), bk.VB(), rowmod, k * task, std::min(k * task + task, N), lp.data(), wb[w].tot,
                             wb[w].rec, &wb[w].rec[5]);
            }
        }
        std::vector<double> cf(wb[0].tot, wb[0].tot + ncf);
        for (int w = 1; w < W; ++w)                     // worker totals added in worker order
            for (size_t k = 0; k < ncf; ++k) cf[k] += wb[w].tot[k];
        const double t1 = now_s();
        bpe = 0;
        for (int w = 0; w < W; ++w) bpe = std::max(bpe, wb[w].rec[5]);
        dv_report(bk.VB(), lp.data(), N, nullptr, cf.data(), bpe, dv01.data(), cs01.data());
        const double t2 = now_s();
        loops.push_back(t1 - t0);
        return t2 - t0;
    };
    const double warm = once();
    loops.clear();
    std::vector<double> runs;
    for (int r = 0; r < reps(); ++r) runs.push_back(once());
    dv_write(out, lp.data(), N, dv01.data(), cs01.data());
    const double best = *std::min_element(runs.begin(), runs.end());
    JOut j;
    j.s("book", book).i("policies", N).i("items", N * NITEMS).i("workers", W).s("workers_kind", WORKERS_KIND)
     .i("task_policies", task).s("precision", META_PREC).s("double_set", META_DOUBLE_SET).s("data", abspath(data_dir())).d("warmup_s", warm)
     .arr("runs_s", runs).arr("loop_s", loops).d("best_s", best).d("policies_per_s", N / best)
     .i("book_projection_end", bpe).raw("errors", err_json(errors_of(wb, 5)))
     .s("worker_buffers", "per worker, allocated by the worker, 64-byte aligned and padded").s("out", abspath(out))
     .raw("toolchain", toolchain_json());
    return j.str();
}

// ---- the CPU check of the GPU form: kernel_dv01.cuh's per-thread code in the device's order ---------------------
// 128 lanes: the warp tree per warp, then the warps in order, in the device's reduction type (5a); binary64 once
static double block_sum(const pilot_red_t* x) {
    pilot_red_t acc = 0, v[32];
    for (int w = 0; w < 4; ++w) {
        for (int l = 0; l < 32; ++l) v[l] = x[w * 32 + l];
        for (int off = 16; off > 0; off >>= 1)
            for (int l = 0; l < off; ++l) v[l] = v[l] + v[l + off];
        acc = acc + v[0];
    }
    return (double)acc;
}

// ---- GPU horizon order (owner's correction: order free) -------------------------------------------------------
// Per shipped row: the policy kernel's month count (L + DMAX) and each item's (Lv + V_DMAX - T0), from the CPU code.
struct DvHz { std::vector<i64> pol; std::vector<i64> item; };   // item[p * NITEMS + k]
static DvHz dv_horizons() {
    DvBooks bk;
    DvHz h; h.pol.resize(META_P); h.item.resize((size_t)META_P * NITEMS);
    std::unique_ptr<State> s(new State());
    std::unique_ptr<v_State> v(new v_State());
    std::vector<pilot_out_t> o(256);
    std::vector<double> cap((size_t)NC * PILOT_NQ);
    for (i64 p = 0; p < META_P; ++p) {
        std::fill(cap.begin(), cap.end(), 0.0);
        const i64 L = PolInit(bk.B(), p, s.get(), PILOT_T);
        h.pol[p] = L + PILOT_DMAX;
        for (i64 t0 = 0; t0 < L + PILOT_DMAX; ++t0) {
            Month(bk.B(), p, s.get(), t0, o.data());
            for (int ci = 0; ci < NC; ++ci)
                if (META_CLOSES[ci] + 1 == t0) for (int q = 0; q < PILOT_NQ; ++q) cap[ci * PILOT_NQ + q] = o[q];
        }
        for (int ci = 0; ci < NC; ++ci)
            for (int kk = 0; kk < NK; ++kk) {
                v_SetItem(v.get(), META_CLOSES[ci], META_CURVES[kk], &cap[ci * PILOT_NQ]);
                const i64 Lv = v_PolInit(bk.VB(), p, v.get(), V_PILOT_T);
                h.item[p * NITEMS + ci * NK + kk] = std::max<i64>(Lv + V_PILOT_DMAX - v->T0, 0);
            }
    }
    return h;
}
// warp lane use (share of lane-months doing work, each warp running to its longest thread) of the policy kernel and
// the item kernel (each item's warps over the device rows), for device row r = policy perm[r], data row % rowmod
static void dv_lane_use(const DvHz& h, const std::vector<i64>& perm, i64 rowmod, double& pol, double& item) {
    double u = 0, r = 0, ui = 0, ri = 0;
    const size_t N = perm.size();
    for (size_t w = 0; w < N; w += 32) {
        const size_t e = std::min(N, w + 32);
        i64 mx = 0;
        for (size_t k = w; k < e; ++k) { const i64 x = h.pol[perm[k] % rowmod]; u += x; mx = std::max(mx, x); }
        r += 32.0 * mx;
        for (int it = 0; it < NITEMS; ++it) {
            i64 mi = 0;
            for (size_t k = w; k < e; ++k) { const i64 x = h.item[(perm[k] % rowmod) * NITEMS + it]; ui += x; mi = std::max(mi, x); }
            ri += 32.0 * mi;
        }
    }
    pol = r > 0 ? u / r : 1.0; item = ri > 0 ? ui / ri : 1.0;
}
static std::vector<i64> dv_order(const DvHz& h, i64 N, i64 rowmod, bool sorted) {
    std::vector<i64> perm((size_t)N);
    for (i64 i = 0; i < N; ++i) perm[i] = i;
    if (sorted)   // policy horizon, longest first; ties by the item kernel's total months (both longest first)
        std::stable_sort(perm.begin(), perm.end(), [&](i64 a, i64 b) {
            const i64 ra = a % rowmod, rb = b % rowmod;
            if (h.pol[ra] != h.pol[rb]) return h.pol[ra] > h.pol[rb];
            i64 sa = 0, sb = 0;
            for (int k = 0; k < NITEMS; ++k) { sa += h.item[ra * NITEMS + k]; sb += h.item[rb * NITEMS + k]; }
            return sa > sb; });
    return perm;
}

static i64 dv_shim(const Book* B, const v_Book* VB, i64 n0, i64 count, double* lp, double* lptot,
                   double* cftot, i64* maxL, i64* errinfo) {
    const i64 bpi = (count + BLOCK - 1) / BLOCK;
    std::vector<double> cap((size_t)count * NC * PILOT_NQ, 0.0), lppart((size_t)NITEMS * bpi),
        cfpart((size_t)NC * bpi * V_PILOT_T, 0.0);
    std::vector<pilot_out_t> o((size_t)BLOCK * 256);
    std::vector<v_State> st(BLOCK);
    std::vector<i64> L(BLOCK);
    pilot_red_t x[BLOCK];
    pilot_out_t pv[BLOCK], ot[256];
    State s;
    for (i64 i = 0; i < count; ++i) {                     // 1. dv01_policy
        const i64 n = n0 + i, nd = n;                       // materialised: data row = policy
        const i64 Lp = PolInit(B, nd, &s, PILOT_T);
        for (i64 t0 = 0; t0 < Lp + PILOT_DMAX; ++t0) {
            Month(B, nd, &s, t0, ot);
            for (int ci = 0; ci < NC; ++ci)
                if (META_CLOSES[ci] + 1 == t0)
                    for (int q = 0; q < PILOT_NQ; ++q) cap[(i * NC + ci) * PILOT_NQ + q] = ot[q];
        }
        if (s.err) dv_note(errinfo, n, s.err, s.err_cell, -1);
    }
    for (i64 blk = 0; blk < NITEMS * bpi; ++blk) {       // 2. dv01_item, blocks in launch order
        const int item = (int)(blk / bpi), ci = item / NK, kk = item % NK;
        const i64 b = blk % bpi;
        i64 Lmax = 0;
        for (int tid = 0; tid < BLOCK; ++tid) {
            const i64 i = b * BLOCK + tid;
            L[tid] = 0; pv[tid] = 0;
            std::memset(&st[tid], 0, sizeof(v_State));
            if (i < count) {
                v_SetItem(&st[tid], META_CLOSES[ci], META_CURVES[kk], &cap[(i * NC + ci) * PILOT_NQ]);
                L[tid] = v_PolInit(VB, n0 + i, &st[tid], V_PILOT_T);
            }
            Lmax = std::max(Lmax, L[tid]);
        }
        for (i64 t0 = META_CLOSES[ci] + 1; t0 < Lmax + V_PILOT_DMAX; ++t0) {
            for (int tid = 0; tid < BLOCK; ++tid) {
                const i64 i = b * BLOCK + tid;
                x[tid] = 0;
                if (i < count && t0 >= st[tid].T0 && t0 < L[tid] + V_PILOT_DMAX) {
                    v_Month(VB, n0 + i, &st[tid], t0, &o[(size_t)tid * 256]);
                    if (t0 == L[tid] - 1) pv[tid] = o[(size_t)tid * 256 + V_Q_PV_ACC];
                    if (t0 < L[tid]) x[tid] = (pilot_red_t)o[(size_t)tid * 256 + V_Q_NET_CF];
                }
            }
            if (kk == 0 && t0 < V_PILOT_T) cfpart[((size_t)ci * bpi + b) * V_PILOT_T + t0] = block_sum(x);
        }
        for (int tid = 0; tid < BLOCK; ++tid) {
            const i64 i = b * BLOCK + tid;
            x[tid] = 0;
            if (i < count) {
                const pilot_out_t lpv = -pv[tid];
                lp[i * NITEMS + item] = (double)lpv;
                x[tid] = (pilot_red_t)lpv;
                if (st[tid].err) dv_note(errinfo, n0 + i, st[tid].err, st[tid].err_cell, item);
            }
        }
        lppart[(size_t)item * bpi + b] = block_sum(x);
        *maxL = std::max(*maxL, Lmax);
    }
    for (int item = 0; item < NITEMS; ++item) {          // 3. dv01_reduce
        double acc = 0.0;
        for (i64 b = 0; b < bpi; ++b) acc = acc + lppart[(size_t)item * bpi + b];
        lptot[item] += acc;
    }
    for (int ci = 0; ci < NC; ++ci)
        for (i64 t = 0; t < V_PILOT_T; ++t) {
            double acc = 0.0;
            for (i64 b = 0; b < bpi; ++b) acc = acc + cfpart[((size_t)ci * bpi + b) * V_PILOT_T + t];
            cftot[ci * V_PILOT_T + t] += acc;
        }
    return NITEMS * bpi;
}

static bool dv_check(const std::string& book, const std::string& out, std::vector<std::string>& lines) {
    int rc = run_capture(py() + " " + sh_quote(META_CHECK_ABS) + " " + book + " " + sh_quote(out) + " " +
                         sh_quote(META_CHECK_INPUTS), lines);
    return rc == 0 && !lines.empty() && lines.back().size() >= 4 &&
           lines.back().compare(lines.back().size() - 4, 4, "PASS") == 0;
}

static std::string dv_precision(const std::string& ref, const std::string& cand) {
    std::vector<std::string> lines;
    run_capture(py() + " " + sh_quote(std::string(META_BACKENDS) + "/precision/precision_check.py") + " " + META_MODEL + " " +
                sh_quote(ref) + " " + sh_quote(cand), lines);
    return join(lines, " / ");
}

static i64 device_bytes_per_policy_x8() {     // x 8 to stay integral: cap, lp, lppart/128, cfpart/128
    return (i64)NC * PILOT_NQ * 8 * 8 + (i64)NITEMS * 8 * 8 + (i64)NITEMS * 8 * 8 / 128 + (i64)NC * V_PILOT_T * 8 * 8 / 128;
}

static std::string mem_json() {
    JOut j;
    j.i("cap_imports", NC * PILOT_NQ * 8).i("liability_pv", NITEMS * 8).d("lp_partials", NITEMS * 8 / 128.0)
     .d("cf_partials", NC * V_PILOT_T * 8 / 128.0).d("total", device_bytes_per_policy_x8() / 8.0);
    return j.str();
}

static std::string gpu_check_cpu() {
    std::vector<Check> checks;
    std::string nvver;
    device_compile_checks(checks, nvver);
    DvBooks bk;
    const std::string base = exe_dir() + "/../gpucheck";
    const bool f64 = std::string(META_PREC) == "f64";
    {   // warp lane use of both kernels on twins1050, index order and horizon order (no-device measure)
        const DvHz h = dv_horizons();
        double pi, ii, ps, is;
        dv_lane_use(h, dv_order(h, 1050, 7, false), 7, pi, ii);
        dv_lane_use(h, dv_order(h, 1050, 7, true), 7, ps, is);
        char d[256];
        std::snprintf(d, sizeof d, "policy kernel %.3f -> %.3f, item kernel %.3f -> %.3f (index order -> horizon order)",
                      pi, ps, ii, is);
        checks.push_back({"warp lane use, twins1050 (share of lane-months doing work)", -1, d});
    }
    for (std::string book : {"shipped", "twins1050"}) {
        i64 N, rowmod;
        dv_book(book, N, rowmod);
        std::vector<double> lp((size_t)N * NITEMS), lptot(NITEMS, 0.0), cf((size_t)NC * V_PILOT_T, 0.0);
        std::vector<i64> errinfo = {0, 0, -1, 0, 0};
        i64 maxL = 0;
        const double t0 = now_s();
        DvBooks bm(N, rowmod);                                  // materialised, as the device holds it (rule 5)
        const i64 nb = dv_shim(bm.B(), bm.VB(), 0, N, lp.data(), lptot.data(), cf.data(), &maxL, errinfo.data());
        const double sec = now_s() - t0;
        std::vector<double> dv(NC * (NK - 1)), cs(NC * (NK - 1));
        for (int g = 0; g < 2; ++g) {
            const std::string tag = g == 0 ? "cpu-dv01" : "gpu-dv01";
            dv_report(bk.VB(), lp.data(), N, g == 0 ? nullptr : lptot.data(), cf.data(), maxL, dv.data(), cs.data());
            const std::string out = base + "/" + book + "/" + tag;
            dv_write(out, lp.data(), N, dv.data(), cs.data());
            if (g == 1) dv_write_device(base + "/" + book + "/cpu-dv01", dv.data());    // dv01_device.bin
            std::vector<std::string> lines;
            bool ok = dv_check(book, out, lines);
            std::vector<std::string> keep;
            for (auto& l : lines) if (l.find(".bin:") != std::string::npos) keep.push_back(l);
            std::string detail = std::to_string(sec).substr(0, 5) + " s; errors " + err_json(errors_of(errinfo.data(), 1, 5)) +
                                 "; " + join(keep, " / ");
            int okv = f64 ? (ok ? 1 : 0) : -1;
            if (g == 1) {
                // the checker's dv01 tolerance (1e-9) is for index-order sums; a reduction tree moves the difference
                // of two book totals by more: judged by the precision test against the f64 index-order result
                okv = -1;
                const std::string ref = exe_dir() + "/../../f64/gpucheck/" + book + "/cpu-dv01";
                if (::access((ref + "/dv01.bin").c_str(), R_OK) == 0)
                    detail += " / precision test vs f64 index order: " + dv_precision(ref, out);
            }
            checks.push_back({"CPU run of the kernels in GPU order, " + book + " (" + std::to_string(N) + " policies, " +
                              std::to_string(nb) + " item blocks of 128); " +
                              (g == 0 ? "dv01 from per-policy liability_pv in index order"
                                      : "dv01 from the device reductions (the GPU result)"), okv, detail});
        }
    }
    if (!f64)
        for (std::string book : {"shipped", "twins1050"}) {
            const std::string ref = exe_dir() + "/../../f64/gpucheck/" + book + "/cpu-dv01";
            if (::access((ref + "/dv01.bin").c_str(), R_OK) == 0) {
                std::string d = dv_precision(ref, base + "/" + book + "/cpu-dv01");
                checks.push_back({std::string("precision test ") + META_PREC + " vs this back end's f64 (GPU order, CPU run, " +
                                  book + ")", d.find(std::string("precision ") + META_MODEL + ": PASS") != std::string::npos ? 1 : 0, d});
            } else checks.push_back({"precision test", -1, "run gpu-check-cpu MODEL f64 first"});
        }
    JOut j;
    j.s("precision", META_PREC).s("double_set", META_DOUBLE_SET).raw("checks", checks_json(checks))
     .raw("device_bytes_per_policy", mem_json()).s("out", abspath(base)).s("route", "cuda-cpp-native")
     .s("note", "No GPU execution was done in the cloud").raw("toolchain", toolchain_json(nvver));
    return j.str();
}

// ---- the GPU run: policy kernel, item kernel (item-major), reductions; the report on the host --------------------
static std::string gpu_run(const std::string& book, const std::string& out) {
    cudadyn::Driver cu;
    cu.check(cu.Init(0), "cuInit");
    int ndev = 0, dev = 0, major = 0, minor = 0, drv = 0;
    cu.check(cu.DeviceGetCount(&ndev), "cuDeviceGetCount");
    if (ndev < 1) throw std::runtime_error("no CUDA device");
    cu.check(cu.DeviceGet(&dev, 0), "cuDeviceGet");
    cu.DeviceGetAttribute(&major, 75, dev);
    cu.DeviceGetAttribute(&minor, 76, dev);
    cu.DriverGetVersion(&drv);
    char name[256] = {0};
    cu.DeviceGetName(name, 255, dev);
    void* ctx = nullptr;
    cu.check(cu.DevicePrimaryCtxRetain(&ctx, dev), "cuDevicePrimaryCtxRetain");
    cu.check(cu.CtxSetCurrent(ctx), "cuCtxSetCurrent");
    double t0 = now_s();
    cudadyn::Nvrtc nv;
    std::string src = read_text(kernel_path()), log;
    std::string cubin = nv.compile(src, nvrtc_opts("sm_" + std::to_string(major) + std::to_string(minor)), true, log);
    void *mod = nullptr, *kpol = nullptr, *kitem = nullptr, *kred = nullptr;
    cu.check(cu.ModuleLoadData(&mod, cubin.data()), "cuModuleLoadData");
    cu.check(cu.ModuleGetFunction(&kpol, mod, "dv01_policy"), "cuModuleGetFunction");
    cu.check(cu.ModuleGetFunction(&kitem, mod, "dv01_item"), "cuModuleGetFunction");
    cu.check(cu.ModuleGetFunction(&kred, mod, "dv01_reduce"), "cuModuleGetFunction");
    const double compile_s = now_s() - t0;
    i64 N, rowmod;
    dv_book(book, N, rowmod);
    DvBooks bk(N, rowmod);                 // materialised: one row per policy (BACKEND-TASK rule 5)
    t0 = now_s();
    auto upload_book = [&](const HostBook& hb) {
        std::vector<uint64_t> w;
        for (auto& a : hb.arrs) w.push_back(cu.upload(a.data(), a.size()));
        w.push_back((uint64_t)hb.nrows);
        return cu.upload(w.data(), w.size() * 8);
    };
    cudadyn::CUdeviceptr dB = upload_book(bk.top), dVB = upload_book(bk.val);
    std::vector<i64> closes(META_CLOSES, META_CLOSES + NC), curves(META_CURVES, META_CURVES + NK);
    cudadyn::CUdeviceptr dcl = cu.upload(closes.data(), NC * 8), dcu = cu.upload(curves.data(), NK * 8);
    cu.sync();
    const double h2d_s = now_s() - t0;
    // chunks (BACKEND-TASK rule 6, DV01): time a first chunk of 1,024 policies, scale to about 0.25 s per launch,
    // clamp to [128, 65,536], a multiple of 128. Buffers are sized for the largest chunk the clamp allows.
    const i64 CMAX = std::min<i64>(65536, (N + BLOCK - 1) / BLOCK * BLOCK);
    const i64 bpi_max = (CMAX + BLOCK - 1) / BLOCK;
    cudadyn::CUdeviceptr dcap = cu.alloc((size_t)CMAX * NC * PILOT_NQ * 8), dlp = cu.alloc((size_t)N * NITEMS * 8),
        dlpp = cu.alloc((size_t)NITEMS * bpi_max * 8), dcfp = cu.alloc((size_t)NC * bpi_max * V_PILOT_T * 8),
        dlpt = cu.alloc(NITEMS * 8), dcft = cu.alloc((size_t)NC * V_PILOT_T * 8), dmax = cu.alloc(8),
        derr = cu.alloc(5 * 8);
    const i64 err0[5] = {0, 0, (i64)1 << 62, 0, 0};
    int launches = 0;
    auto chunk = [&](i64 n0, i64 count) {                 // the three kernels of one chunk
        int cnt = (int)count, C = NC, K = NK;
        int bpi = (cnt + BLOCK - 1) / BLOCK;
        cudadyn::CUdeviceptr lpn = dlp + (size_t)n0 * NITEMS * 8;
        void* a1[] = {&dB, &n0, &cnt, &dcl, &C, &dcap, &derr};
        cu.launch(kpol, bpi, BLOCK, a1);
        void* a2[] = {&dVB, &n0, &cnt, &dcl, &dcu, &C, &K, &dcap, &lpn, &dlpp, &dcfp, &dmax, &derr};
        cu.launch(kitem, (unsigned)(NITEMS * bpi), BLOCK, a2);
        const int nt = NITEMS + NC * V_PILOT_T;
        void* a3[] = {&dlpp, &dcfp, &bpi, &C, &K, &dlpt, &dcft};
        cu.launch(kred, (unsigned)((nt + 255) / 256), 256, a3);
        launches += 3;
    };
    const i64 first = std::min<i64>(N, 1024);
    cu.zero(dlpt, NITEMS * 8);
    cu.zero(dcft, (size_t)NC * V_PILOT_T * 8);
    cu.check(cu.MemcpyHtoD(derr, err0, 40), "cuMemcpyHtoD");
    cu.sync();
    double c0 = now_s();
    chunk(0, first);
    cu.sync();
    const double first_s = std::max(now_s() - c0, 1e-6);
    i64 CH = (i64)(first * 0.25 / first_s);
    if (const char* ce = std::getenv("PILOT_DV01_CHUNK")) CH = std::atoll(ce);     // override, for experiments
    CH = std::min<i64>(std::max<i64>(CH, 128), 65536) / BLOCK * BLOCK;
    CH = std::min<i64>(CH, CMAX);
    auto whole = [&]() {
        cu.zero(dlpt, NITEMS * 8);
        cu.zero(dcft, (size_t)NC * V_PILOT_T * 8);
        cu.zero(dmax, 8);
        cu.check(cu.MemcpyHtoD(derr, err0, 40), "cuMemcpyHtoD");
        cu.sync();
        const double s0 = now_s();
        launches = 0;
        for (i64 n0 = 0; n0 < N; n0 += CH) chunk(n0, std::min<i64>(CH, N - n0));
        cu.sync();
        return now_s() - s0;
    };
    const double warm = whole();
    std::vector<double> runs;
    for (int r = 0; r < reps(); ++r) runs.push_back(whole());
    t0 = now_s();
    std::vector<double> lp((size_t)N * NITEMS), lpt(NITEMS), cf((size_t)NC * V_PILOT_T);
    std::vector<i64> errinfo(5);
    i64 bpe = 0;
    cu.check(cu.MemcpyDtoH(lp.data(), dlp, lp.size() * 8), "cuMemcpyDtoH");
    cu.check(cu.MemcpyDtoH(lpt.data(), dlpt, NITEMS * 8), "cuMemcpyDtoH");
    cu.check(cu.MemcpyDtoH(cf.data(), dcft, cf.size() * 8), "cuMemcpyDtoH");
    cu.check(cu.MemcpyDtoH(&bpe, dmax, 8), "cuMemcpyDtoH");
    cu.check(cu.MemcpyDtoH(errinfo.data(), derr, 40), "cuMemcpyDtoH");
    const double d2h_s = now_s() - t0;
    if (errinfo[2] == (i64)1 << 62) errinfo[2] = -1;
    t0 = now_s();
    std::vector<double> dv(NC * (NK - 1)), cs(NC * (NK - 1));
    dv_report(bk.VB(), lp.data(), N, nullptr, cf.data(), bpe, dv.data(), cs.data());       // CPU dv01: the outputs
    dv_write(out, lp.data(), N, dv.data(), cs.data());
    dv_report(bk.VB(), lp.data(), N, lpt.data(), cf.data(), bpe, dv.data(), cs.data());    // device order, beside
    dv_write_device(out, dv.data());
    const double report_s = now_s() - t0;
    const double best = *std::min_element(runs.begin(), runs.end());
    JOut j;
    j.s("route", "cuda-cpp-native").s("book", book).i("policies", N).i("items", N * NITEMS).s("precision", META_PREC)
     .s("double_set", META_DOUBLE_SET).s("device", name)
     .s("compute_capability", std::to_string(major) + "." + std::to_string(minor)).i("driver_version", drv)
     .d("compile_s", compile_s).d("h2d_s", h2d_s).d("warmup_s", warm).arr("runs_s", runs).d("best_s", best)
     .d("d2h_s", d2h_s).d("transfer_s", h2d_s + d2h_s).d("report_s", report_s)
     .d("peak_device_mb", cu.peak / 1048576.0).i("chunk", CH).i("calibration_chunk", first).d("calibration_s", first_s)
     .s("timing_note", "best_s: kernel execution of one pass (policy, item and reduce kernels of every chunk, "
                       "synchronised); compile_s: NVRTC to the device's cubin and module load; the book materialised")
     .i("launches", launches).d("policies_per_s", N / best).i("book_projection_end", bpe)
     .raw("errors", err_json(errors_of(errinfo.data(), 1, 5))).raw("device_bytes_per_policy", mem_json())
     .s("out", abspath(out)).s("dv01_device", abspath(out + "/dv01_device.bin")).raw("toolchain", toolchain_json(nv.version));
    return j.str();
}
