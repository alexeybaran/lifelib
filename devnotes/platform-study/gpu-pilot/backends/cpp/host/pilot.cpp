// The C/C++ candidate's host program (one binary per model and precision; the model's generated bodies are
// compiled in). Commands (each prints one JSON object on its last stdout line):
//   pilot loop-run BOOK WORKERS OUT     CPU loop form: OpenMP workers, per-worker float64 totals
//   pilot gpu-build                     NVRTC: the kernel source next to this program -> PTX (compute_86)
//   pilot gpu-run BOOK OUT              CUDA driver API: compile for the device, upload, chunked launches, reduce
//   pilot gpu-check-cpu                 no GPU: PTX, sm_86 cubin (nvJitLink), the kernel's code on the CPU in GPU
//                                       order, the pilot's checker and precision test
// BOOK: shipped | timing | N (policy n = shipped row n mod P); nested models (DV01): shipped | twins1050 | N.
#include <algorithm>
#include <map>
#include <memory>
#include <cstdlib>
#include <iostream>
#include <omp.h>

#include "common.h"
#include "model.h"
#include "meta.h"
#include "cudadyn.h"

static const char* WORKERS_KIND = "OpenMP threads (schedule dynamic, chunk 1: a shared task counter)";
static const int BLOCK = 128;

static int reps() {
    const char* e = std::getenv("PILOT_REPS");
    return e ? std::atoi(e) : 3;
}

// The checkers' folder (their scripts and the reference outputs): the pilot's prepared-inputs folder.
static std::string inputs_dir() {
    const char* e = std::getenv("PILOT_INPUTS");
    return e && *e ? e : META_INPUTS;
}

// The model's data: the folder `run.sh data-prep MODEL OUT` writes from the stored model's CSVs (PILOT_DATA;
// run.sh sets it). Without PILOT_DATA, the pilot's prepared-inputs folder, as before.
static std::string data_dir() {
    const char* e = std::getenv("PILOT_DATA");
    return e && *e ? e : inputs_dir();
}

static i64 book_size(const std::string& book) {
    if (book == "shipped") return META_P;
    if (book == "timing") return META_TIMING;
    return std::atoll(book.c_str());
}

static std::string kernel_path() { return exe_dir() + "/kernel.cu"; }

#if !META_NESTED
// ---- loop form ------------------------------------------------------------------------------------------------
static void do_range(const Book* B, i64 P, i64 n0, i64 n1, i64 T, double* tot, double* res, i64* disc, i64* errs) {
    alignas(64) State s;                       // on the worker's own stack
    pilot_out_t o[PILOT_NQ > 0 ? PILOT_NQ : 1];
    for (i64 n = n0; n < n1; ++n) {
        const i64 nd = n % P;
        const i64 L = PolInit(B, nd, &s, T);
        for (i64 t0 = 0; t0 < L + PILOT_DMAX; ++t0) {
#if !defined(PILOT_NO_MONTHG) && defined(PILOT_HAS_MONTHG)
            if (t0 >= s.T0 + PILOT_DMAX && t0 < L) MonthG(B, nd, &s, t0, o);   // every cell in range (gen.py)
            else
#endif
            Month(B, nd, &s, t0, o);
            for (int q = 0; q < PILOT_NQ; ++q) {
                const i64 tq = t0 - QDELAY[q];
                if (tq >= 0 && tq < L) {
                    tot[q * T + tq] += o[q];
                    if (res) res[(n * PILOT_NQ + q) * T + tq] = o[q];
                }
            }
            if (disc) Disc(&s, t0, disc + n * PILOT_NK * T, T);
        }
        if (s.err) {
            errs[0] += 1;
            errs[1] |= s.err;
            if (errs[2] < 0 || n < errs[2]) { errs[2] = n; errs[3] = s.err_cell; }
        }
    }
}

// W workers take tasks of `task` consecutive policies from a shared counter (OpenMP dynamic, chunk 1); each adds
// into its own totals (WorkerBuf: allocated by the worker, cache-line aligned and padded); the totals are added in
// worker order by the caller. W = 1: a plain loop.
static i64 run_book(const Book* B, i64 P, i64 N, i64 T, int W, std::vector<WorkerBuf>& wb, double* res, i64* disc) {
    i64 task = (N + 8 * W - 1) / (8 * W);
    task = std::min<i64>(std::max<i64>(task, 64), 4096);
    const i64 ntasks = (N + task - 1) / task;
    if (W == 1) {
        wb[0].alloc((size_t)PILOT_NQ * T);
        do_range(B, P, 0, N, T, wb[0].tot, res, disc, wb[0].rec);
        return task;
    }
#pragma omp parallel num_threads(W)
    {
        const int w = omp_get_thread_num();
        wb[w].alloc((size_t)PILOT_NQ * T);
#pragma omp for schedule(dynamic, 1)
        for (i64 k = 0; k < ntasks; ++k) {
            const i64 a = k * task, b = std::min(a + task, N);
            do_range(B, P, a, b, T, wb[w].tot, res, disc, wb[w].rec);
        }
    }
    return task;
}

static void write_outputs(const std::string& out, const std::string& book, i64 N, const double* totals,
                          const double* res, const i64* disc) {
    mkdirs(out);
    const i64 T = META_T;
    if (book == "shipped") {
        write_f64(out + "/" + META_SHIPPED_OUT, res, (size_t)N * PILOT_NQ * T);
        write_i64(out + "/discrete_shipped.bin", disc, (size_t)N * PILOT_NK * T);
    } else if (book == "timing") {
        write_f64(out + "/" + META_TIMING_OUT, totals, (size_t)PILOT_NQ * T);
    } else {
        write_f64(out + "/totals_" + std::to_string(N) + ".bin", totals, (size_t)PILOT_NQ * T);
    }
}

static std::string loop_run(const std::string& book, int W, const std::string& out) {
    HostBook hb = load_book(META_FIELDS, META_FIELDS_N, data_dir(), META_P);
    const Book* B = (const Book*)hb.book();
    const i64 P = META_P, T = META_T, N = book_size(book);
    const bool shipped = book == "shipped";
    std::vector<double> res(shipped ? (size_t)N * PILOT_NQ * T : 0);
    std::vector<i64> disc(shipped ? (size_t)N * PILOT_NK * T : 0);
    std::vector<double> totals((size_t)PILOT_NQ * T);
    std::vector<WorkerBuf> wb(W);
    i64 task = 0;
    auto once = [&]() {
        const double t0 = now_s();
        task = run_book(B, P, N, T, W, wb, shipped ? res.data() : nullptr, shipped ? disc.data() : nullptr);
        for (size_t k = 0; k < totals.size(); ++k) totals[k] = wb[0].tot[k];
        for (int w = 1; w < W; ++w)                                   // worker totals added in worker order
            for (size_t k = 0; k < totals.size(); ++k) totals[k] += wb[w].tot[k];
        return now_s() - t0;
    };
    const double warm = once();
    std::vector<double> runs;
    for (int r = 0; r < reps(); ++r) runs.push_back(once());
    write_outputs(out, book, N, totals.data(), res.data(), disc.data());
    const double best = *std::min_element(runs.begin(), runs.end());
    JOut j;
    j.s("book", book).i("policies", N).i("workers", W).s("workers_kind", WORKERS_KIND).i("task_policies", task)
     .s("precision", META_PREC).s("data", abspath(data_dir())).d("warmup_s", warm).arr("runs_s", runs).d("best_s", best)
     .d("policies_per_s", N / best).raw("errors", err_json(errors_of(wb, 4))).s("out", abspath(out))
     .s("worker_buffers", "per worker, allocated by the worker, 64-byte aligned and padded")
     .raw("toolchain", toolchain_json());
    return j.str();
}

// ---- the CPU check of the GPU form: the kernel's per-thread code driven in the device's order ------------------
// Blocks of 128 threads step through the months together; each month each quantity goes through the warp tree
// (lane l += lane l + o, o = 16, 8, 4, 2, 1) and the 4 warps in order into one float64 partial per block, quantity
// and month; the blocks are added in block order. The book is materialised (data row = policy).
static i64 shim_chunk(const Book* B, i64 n0, i64 count, i64 T, double* totals, double* perpol, i64* disc,
                      i64* errinfo) {
    const i64 nblocks = (count + BLOCK - 1) / BLOCK;
    std::vector<State> st(BLOCK);
    std::vector<i64> L(BLOCK);
    std::vector<pilot_out_t> o((size_t)BLOCK * (PILOT_NQ > 0 ? PILOT_NQ : 1));
    std::vector<double> part((size_t)nblocks * PILOT_NQ * T, 0.0);
    pilot_red_t v[32], ws[4];                  // the device's reduction type (5a: binary32 in the f32 build)
    for (i64 b = 0; b < nblocks; ++b) {
        i64 Lmax = 0;
        for (int tid = 0; tid < BLOCK; ++tid) {
            const i64 i = b * BLOCK + tid;
            L[tid] = 0; st[tid].err = 0; st[tid].err_cell = 0;
            if (i < count) L[tid] = PolInit(B, n0 + i, &st[tid], T);
            Lmax = std::max(Lmax, L[tid]);
        }
        for (i64 t0 = 0; t0 < Lmax + PILOT_DMAX; ++t0) {
            for (int tid = 0; tid < BLOCK; ++tid) {
                const i64 i = b * BLOCK + tid;
                if (i < count && t0 < L[tid] + PILOT_DMAX) {
                    Month(B, n0 + i, &st[tid], t0, &o[(size_t)tid * PILOT_NQ]);
                    if (disc) Disc(&st[tid], t0, disc + i * PILOT_NK * T, T);
                }
            }
            for (int q = 0; q < PILOT_NQ; ++q) {
                const i64 tq = t0 - QDELAY[q];
                for (int w = 0; w < 4; ++w) {
                    for (int lane = 0; lane < 32; ++lane) {
                        const int tid = w * 32 + lane;
                        const i64 i = b * BLOCK + tid;
                        if (i < count && t0 < L[tid] + PILOT_DMAX && tq >= 0 && tq < L[tid]) {
                            v[lane] = (pilot_red_t)o[(size_t)tid * PILOT_NQ + q];
                            if (perpol) perpol[(i * PILOT_NQ + q) * T + tq] = (double)v[lane];
                        } else v[lane] = 0;
                    }
                    for (int off = 16; off > 0; off >>= 1)
                        for (int lane = 0; lane < off; ++lane) v[lane] = v[lane] + v[lane + off];
                    ws[w] = v[0];
                }
                if (tq >= 0 && tq < T) {
                    pilot_red_t acc = 0;
                    for (int w = 0; w < 4; ++w) acc = acc + ws[w];
                    part[((size_t)b * PILOT_NQ + q) * T + tq] = (double)acc;
                }
            }
        }
        for (int tid = 0; tid < BLOCK; ++tid) {
            const i64 i = b * BLOCK + tid;
            if (i < count && st[tid].err) {
                errinfo[0] += 1;
                errinfo[1] |= st[tid].err;
                if (errinfo[2] < 0 || n0 + i < errinfo[2]) { errinfo[2] = n0 + i; errinfo[3] = st[tid].err_cell; }
            }
        }
    }
    for (i64 k = 0; k < PILOT_NQ * T; ++k) {
        double acc = 0.0;
        for (i64 b = 0; b < nblocks; ++b) acc = acc + part[(size_t)b * PILOT_NQ * T + k];
        totals[k] += acc;
    }
    return nblocks;
}

static double max_rel_diff(const std::string& dir, const std::string& out, const std::string& book) {
    const i64 Q = PILOT_NQ, T = META_T, P = META_P;
    std::vector<unsigned char> rb, gb;
    if (book == "shipped") { rb = read_bytes(dir + "/results_shipped.bin"); gb = read_bytes(out + "/" + META_SHIPPED_OUT); }
    else { rb = read_bytes(dir + "/expected_timing.bin"); gb = read_bytes(out + "/" + META_TIMING_OUT); }
    const double* r = (const double*)rb.data();
    const double* g = (const double*)gb.data();
    const i64 rows = book == "shipped" ? P : 1;
    double worst = 0.0;
    for (i64 q = 0; q < Q; ++q) {
        double scale = 1e-300;
        for (i64 p = 0; p < rows; ++p)
            for (i64 t = 0; t < T; ++t) scale = std::max(scale, std::fabs(r[(p * Q + q) * T + t]));
        for (i64 p = 0; p < rows; ++p)
            for (i64 t = 0; t < T; ++t) {
                const size_t k = (p * Q + q) * T + t;
                worst = std::max(worst, std::fabs(g[k] - r[k]) / scale);
            }
    }
    return worst;
}
#endif

// ---- the kernel source and the device compile options --------------------------------------------------------
// FMA contraction: NVRTC's default (--fmad=true), allowed by BACKEND-SPEC 6a; no fast-math options.
static std::vector<std::string> nvrtc_opts(const std::string& arch) {
    return {"--gpu-architecture=" + arch, "-std=c++17", "-DPILOT_GPU"};
}

static std::string gpu_build() {
    const double t0 = now_s();
    cudadyn::Nvrtc nv;
    const double t1 = now_s();
    std::string src = read_text(kernel_path()), log;
    const double t2 = now_s();
    std::string ptx = nv.compile(src, nvrtc_opts("compute_86"), false, log);
    const double t3 = now_s();
    std::ofstream(exe_dir() + "/kernel.ptx", std::ios::binary) << ptx;
    JOut j;
    j.s("route", "cuda-cpp-native").s("precision", META_PREC).d("load_nvrtc_s", t1 - t0).d("build_s", t3 - t2)
     .s("build_note", "NVRTC (C API, from C++) to PTX for compute_86, what can be done before the device is "
                      "touched; gpu-run compiles the same source for the device's sm_XX (compile_s)")
     .i("ptx_bytes", (i64)ptx.size()).raw("toolchain", toolchain_json(nv.version));
    return j.str();
}

static std::string cubin_info(const std::string& info) {
    std::vector<std::string> keep;
    std::stringstream ss(info);
    std::string l;
    while (std::getline(ss, l)) {
        if (l.find("registers") != std::string::npos || l.find("stack") != std::string::npos ||
            l.find("Compiling entry") != std::string::npos) {
            size_t a = l.find_first_not_of(" \t");
            keep.push_back(a == std::string::npos ? l : l.substr(a));
        }
    }
    return join(keep, " | ");
}

// ---- float64 instructions in the kernel's PTX, inside and outside the month loop (analysis) ---------------------
// A PTX instruction counts when its opcode names .f64 (arithmetic, conversions to or from f64, f64 loads, stores,
// moves, compares). Per .entry and per .func (non-inlined helpers, listed apart). The month loop's share is the
// count of the kernel as built minus the count with -DPILOT_PTX_NO_MONTH (the same kernel without its month loop).
static std::map<std::string, i64> f64_counts(const std::string& ptx) {
    std::map<std::string, i64> c;
    std::stringstream ss(ptx);
    std::string l, cur;
    int depth = 0;
    while (std::getline(ss, l)) {
        const size_t a = l.find_first_not_of(" \t");
        if (a == std::string::npos) continue;
        std::string t = l.substr(a);
        if (depth == 0 && (t.find(".entry ") != std::string::npos || t.find(".func ") != std::string::npos)) {
            size_t e = t.find(".entry ") != std::string::npos ? t.find(".entry ") + 7 : t.find(".func ") + 6;
            std::string rest = t.substr(e);
            if (!rest.empty() && rest[0] == '(') {               // .func (.reg ...) name(
                size_t q = rest.find(')');
                rest = q == std::string::npos ? rest : rest.substr(q + 1);
                size_t b = rest.find_first_not_of(" ");
                rest = b == std::string::npos ? rest : rest.substr(b);
            }
            cur = (t.find(".entry ") != std::string::npos ? "" : "func ") + rest.substr(0, rest.find_first_of("( "));
        }
        for (char ch : t) { if (ch == '{') ++depth; else if (ch == '}') --depth; }
        if (depth <= 0 || cur.empty()) continue;
        if (t[0] == '.' || t[0] == '/' || t[0] == '$' || t[0] == '{' || t[0] == '}') continue;
        if (t[0] == '@') { size_t sp = t.find(' '); t = sp == std::string::npos ? t : t.substr(sp + 1); }
        const std::string op = t.substr(0, t.find_first_of(" \t"));
        if (op.find(".f64") != std::string::npos) c[cur] += 1;
        c[cur + " (all)"] += 1;
    }
    return c;
}

static std::string ptx_f64() {
    cudadyn::Nvrtc nv;
    const std::string src = read_text(kernel_path());
    std::string log;
    std::vector<std::string> o = nvrtc_opts("compute_86");
    const std::string full = nv.compile(src, o, false, log);
    o.push_back("-DPILOT_PTX_NO_MONTH");
    const std::string nomonth = nv.compile(src, o, false, log);
    auto A = f64_counts(full), Bc = f64_counts(nomonth);
    std::string rows = "[";
    bool first = true;
    for (auto& kv : A) {
        if (kv.first.find(" (all)") != std::string::npos) continue;
        const i64 total = kv.second, out = Bc.count(kv.first) ? Bc[kv.first] : 0;
        JOut j;
        j.s("function", kv.first).i("f64_instructions", total).i("outside_month_loop", out)
         .i("inside_month_loop", total - out).i("all_instructions", A[kv.first + " (all)"]);
        rows += (first ? "" : ", ") + j.str();
        first = false;
    }
    for (auto& kv : A)                                // functions with no f64 instruction, for completeness
        if (kv.first.find(" (all)") != std::string::npos) {
            const std::string f = kv.first.substr(0, kv.first.size() - 6);
            if (A.count(f)) continue;
            JOut j;
            j.s("function", f).i("f64_instructions", 0).i("outside_month_loop", 0).i("inside_month_loop", 0)
             .i("all_instructions", kv.second);
            rows += (first ? "" : ", ") + j.str();
            first = false;
        }
    JOut j;
    j.s("precision", META_PREC).raw("ptx_f64", rows + "]").s("method", "opcode names .f64; inside = as built minus "
        "-DPILOT_PTX_NO_MONTH (the kernel without its month loop)").raw("toolchain", toolchain_json(nv.version));
    return j.str();
}

struct Check { std::string what; int ok; std::string detail; };   // ok: 1 pass, 0 fail, -1 information

static std::string checks_json(const std::vector<Check>& cs) {
    std::string r = "[";
    for (size_t k = 0; k < cs.size(); ++k) {
        JOut j;
        j.s("what", cs[k].what);
        if (cs[k].ok < 0) j.null("ok"); else j.b("ok", cs[k].ok == 1);
        j.s("detail", cs[k].detail);
        r += (k ? ", " : "") + j.str();
    }
    return r + "]";
}

static void device_compile_checks(std::vector<Check>& checks, std::string& nvver) {
    try {
        cudadyn::Nvrtc nv;
        nvver = nv.version;
        std::string src = read_text(kernel_path()), log;
        const double t0 = now_s();
        std::string ptx = nv.compile(src, nvrtc_opts("compute_86"), false, log);
        const double sec = now_s() - t0;
        std::ofstream(exe_dir() + "/kernel.ptx", std::ios::binary) << ptx;
        checks.push_back({"NVRTC " + nv.version + ": kernel source -> PTX, compute_86 (FMA contraction at NVRTC's "
                          "default, --fmad=true)", 1, std::to_string(ptx.size()) + " bytes of PTX in " +
                          std::to_string(sec).substr(0, 5) + " s"});
        try {
            cudadyn::JitLink jl;
            std::string info;
            size_t size = jl.link_ptx(ptx, "sm_86", info);
            checks.push_back({"nvJitLink: PTX -> sm_86 cubin", 1, "cubin " + std::to_string(size) + " bytes; " +
                              cubin_info(info)});
        } catch (std::exception& e) {
            checks.push_back({"nvJitLink: PTX -> sm_86 cubin", 0, e.what()});
        }
    } catch (std::exception& e) {
        checks.push_back({"NVRTC: kernel source -> PTX", 0, e.what()});
    }
}

static std::string checker_cmd(const std::string& kind, const std::string& out, const std::string& dir) {
    return py() + " " + sh_quote(dir + "/" + META_CHECK_SCRIPT) + " " + kind + " " + sh_quote(out) + " " + sh_quote(dir);
}

#if !META_NESTED
// GPU horizon order (owner's correction: summation order free): device row r = policy perm[r], the policies sorted
// by projection horizon, longest first (stable), so a warp's threads run similar month counts. Computed once on the
// host with the CPU PolInit on the shipped rows, outside the timer. PILOT_GPU_UNSORTED=1: the index order.
static bool gpu_sorted() { const char* e = std::getenv("PILOT_GPU_UNSORTED"); return !(e && *e && *e != '0'); }
static std::vector<i64> shipped_horizons() {
    HostBook sb = load_book(META_FIELDS, META_FIELDS_N, data_dir(), META_P);
    std::vector<i64> Lp((size_t)META_P);
    for (i64 p = 0; p < META_P; ++p) {
        std::unique_ptr<State> st(new State());
        Lp[p] = PolInit((const Book*)sb.book(), p, st.get(), META_T);
    }
    return Lp;
}
// share of a warp's lane-months that do work (each warp runs to its longest policy + DMAX): no-device measure
static double warp_lane_use(const std::vector<i64>& perm, const std::vector<i64>& Lp) {
    double used = 0, run = 0;
    for (size_t w = 0; w < perm.size(); w += 32) {
        i64 mx = 0;
        const size_t e = std::min(perm.size(), w + 32);
        for (size_t r = w; r < e; ++r) { const i64 L = Lp[perm[r] % META_P] + PILOT_DMAX; used += L; mx = std::max(mx, L); }
        run += 32.0 * mx;
    }
    return run > 0 ? used / run : 1.0;
}
static std::vector<i64> horizon_order(i64 N) {
    std::vector<i64> perm((size_t)N);
    for (i64 i = 0; i < N; ++i) perm[i] = i;
    if (!gpu_sorted()) return perm;
    const std::vector<i64> Lp = shipped_horizons();
    std::stable_sort(perm.begin(), perm.end(), [&](i64 a, i64 b) { return Lp[a % META_P] > Lp[b % META_P]; });
    return perm;
}
// device-order results back to policy order (per policy blocks of `stride`); the first error's policy index
template <class X> static void unpermute(std::vector<X>& v, const std::vector<i64>& perm, size_t stride) {
    if (v.empty()) return;
    std::vector<X> o(v.size());
    for (size_t r = 0; r < perm.size(); ++r)
        std::memcpy(&o[(size_t)perm[r] * stride], &v[r * stride], stride * sizeof(X));
    v.swap(o);
}

static std::string gpu_check_cpu() {
    std::vector<Check> checks;
    std::string nvver;
    device_compile_checks(checks, nvver);
    const std::string dir = inputs_dir();
    const std::string base = exe_dir() + "/../gpucheck";
    mkdirs(base);
    const i64 T = META_T;
    for (std::string book : {"shipped", "timing"}) {
        const i64 N = book_size(book);
        const std::vector<i64> perm = horizon_order(N);
        HostBook hb = load_book(META_FIELDS, META_FIELDS_N, data_dir(), META_P, N, 0, perm.data());
        std::vector<double> totals((size_t)PILOT_NQ * T, 0.0);
        std::vector<i64> errinfo = {0, 0, -1, 0};
        const bool sh = book == "shipped";
        std::vector<double> perpol(sh ? (size_t)N * PILOT_NQ * T : 0);
        std::vector<i64> disc(sh ? (size_t)N * PILOT_NK * T : 0);
        const double t0 = now_s();
        const i64 nb = shim_chunk((const Book*)hb.book(), 0, N, T, totals.data(), sh ? perpol.data() : nullptr,
                                  sh ? disc.data() : nullptr, errinfo.data());
        const double sec = now_s() - t0;
        unpermute(perpol, perm, (size_t)PILOT_NQ * T);
        unpermute(disc, perm, (size_t)PILOT_NK * T);
        if (errinfo[2] >= 0) errinfo[2] = perm[errinfo[2]];
        write_outputs(base, book, N, totals.data(), perpol.data(), disc.data());
        std::vector<std::string> lines;
        int rc = run_capture(checker_cmd(book, base, dir), lines);
        bool ok = rc == 0 && !lines.empty() && lines.back().size() >= 4 &&
                  lines.back().compare(lines.back().size() - 4, 4, "PASS") == 0;
        const double rel = max_rel_diff(dir, base, book);
        std::vector<i64> idx((size_t)N);
        for (i64 i = 0; i < N; ++i) idx[i] = i;
        const std::vector<i64> Lp = shipped_horizons();
        char head[768];
        std::snprintf(head, sizeof head, "%.2f s; book order %s; warp lane use %.3f (index order %.3f); errors %s; "
                      "largest relative difference %.3e (of each quantity's largest value); ", sec,
                      gpu_sorted() ? "horizon" : "index", warp_lane_use(perm, Lp), warp_lane_use(idx, Lp),
                      err_json(errors_of(errinfo.data(), 1)).c_str(), rel);
        checks.push_back({"CPU run of the kernel code in GPU order, " + book + " book (" + std::to_string(N) +
                          " policies, " + std::to_string(nb) + " blocks of 128) vs the reference (" + book + " checker)",
                          std::string(META_PREC) == "f64" ? (ok ? 1 : 0) : -1,
                          head + join(std::vector<std::string>(lines.end() - std::min<size_t>(3, lines.size()), lines.end()), " / ")});
    }
    if (std::string(META_PREC) != "f64") {
        const std::string ref = exe_dir() + "/../../f64/gpucheck";
        if (::access((ref + "/" + META_SHIPPED_OUT).c_str(), R_OK) == 0) {
            std::vector<std::string> lines;
            int rc = run_capture(py() + " " + sh_quote(std::string(META_BACKENDS) + "/precision/precision_check.py") +
                                 " " + META_MODEL + " " + sh_quote(ref) + " " + sh_quote(base), lines);
            checks.push_back({std::string("precision test ") + META_PREC + " vs this back end's f64 (GPU order, CPU run)",
                              rc == 0 ? 1 : 0, join(lines, " / ")});
        } else checks.push_back({"precision test", -1, "run gpu-check-cpu MODEL f64 first"});
    }
    JOut j;
    j.s("precision", META_PREC).raw("checks", checks_json(checks)).s("out", abspath(base))
     .s("route", "cuda-cpp-native").s("note", "No GPU execution was done in the cloud")
     .raw("toolchain", toolchain_json(nvver));
    return j.str();
}

// ---- GPU run: CUDA driver API ----------------------------------------------------------------------------------
static std::string gpu_run(const std::string& book, const std::string& out) {
    cudadyn::Driver cu;
    cu.check(cu.Init(0), "cuInit");
    int ndev = 0;
    cu.check(cu.DeviceGetCount(&ndev), "cuDeviceGetCount");
    if (ndev < 1) throw std::runtime_error("no CUDA device");
    int dev = 0, major = 0, minor = 0, drv = 0;
    cu.check(cu.DeviceGet(&dev, 0), "cuDeviceGet");
    cu.DeviceGetAttribute(&major, 75, dev);
    cu.DeviceGetAttribute(&minor, 76, dev);
    cu.DriverGetVersion(&drv);
    char name[256] = {0};
    cu.DeviceGetName(name, 255, dev);
    void* ctx = nullptr;
    cu.check(cu.DevicePrimaryCtxRetain(&ctx, dev), "cuDevicePrimaryCtxRetain");
    cu.check(cu.CtxSetCurrent(ctx), "cuCtxSetCurrent");
    // compile_s: NVRTC to the device's own SASS, and the module load (the first-launch cost)
    double t0 = now_s();
    cudadyn::Nvrtc nv;
    std::string src = read_text(kernel_path()), log;
    std::string cubin = nv.compile(src, nvrtc_opts("sm_" + std::to_string(major) + std::to_string(minor)), true, log);
    void* mod = nullptr;
    void *kern = nullptr, *red = nullptr;
    cu.check(cu.ModuleLoadData(&mod, cubin.data()), "cuModuleLoadData");
    cu.check(cu.ModuleGetFunction(&kern, mod, "pilot_kernel"), "cuModuleGetFunction");
    cu.check(cu.ModuleGetFunction(&red, mod, "pilot_reduce"), "cuModuleGetFunction");
    const double compile_s = now_s() - t0;
    // the book, materialised (data row = policy), uploaded; the Book struct of device pointers
    const i64 N = book_size(book), T = META_T, Q = PILOT_NQ, K = PILOT_NK;
    const std::vector<i64> perm = horizon_order(N);
    HostBook hb = load_book(META_FIELDS, META_FIELDS_N, data_dir(), META_P, N, 0, perm.data());
    t0 = now_s();
    std::vector<uint64_t> dwords;
    std::vector<cudadyn::CUdeviceptr> dptrs;
    for (auto& a : hb.arrs) { dptrs.push_back(cu.upload(a.data(), a.size())); dwords.push_back(dptrs.back()); }
    dwords.push_back((uint64_t)hb.nrows);
    cudadyn::CUdeviceptr dB = cu.upload(dwords.data(), dwords.size() * 8);
    cu.sync();
    const double h2d_s = now_s() - t0;
    const bool shipped = book == "shipped";
    cudadyn::CUdeviceptr dper = shipped ? cu.alloc((size_t)N * Q * T * 8) : 0;
    cudadyn::CUdeviceptr ddisc = shipped ? cu.alloc((size_t)N * K * T * 8) : 0;
    if (shipped) { cu.zero(dper, (size_t)N * Q * T * 8); cu.zero(ddisc, (size_t)N * K * T * 8); }
    cudadyn::CUdeviceptr dtot = cu.alloc((size_t)Q * T * 8), derr = cu.alloc(4 * 8);
    const i64 err0[4] = {0, 0, (i64)1 << 62, 0};
    auto launch = [&](i64 n0, int count, cudadyn::CUdeviceptr part) {
        const int nb = (count + BLOCK - 1) / BLOCK;
        int Ti = (int)T;
        cudadyn::CUdeviceptr pp = shipped ? dper + (size_t)n0 * Q * T * 8 : 0;
        cudadyn::CUdeviceptr pd = shipped ? ddisc + (size_t)n0 * K * T * 8 : 0;
        void* a1[] = {&dB, &n0, &count, &Ti, &part, &pp, &pd, &derr};
        cu.launch(kern, nb, BLOCK, a1);
        void* a2[] = {&part, (void*)&nb, &Ti, &dtot};
        cu.launch(red, (unsigned)((Q * T + 255) / 256), 256, a2);
    };
    // chunk size: time a first chunk of 8192, scale to about 0.25 s, clamp, a multiple of 128
    const int first = (int)std::min<i64>(N, 8192);
    cudadyn::CUdeviceptr part = cu.alloc((size_t)((first + BLOCK - 1) / BLOCK) * Q * T * 8);
    cu.zero(dtot, Q * T * 8);
    cu.check(cu.MemcpyHtoD(derr, err0, 32), "cuMemcpyHtoD");
    cu.sync();
    t0 = now_s();
    launch(0, first, part);
    cu.sync();
    const double tf = std::max(now_s() - t0, 1e-6);
    const i64 C = std::min<i64>(std::max<i64>((i64)(first * 0.25 / tf), 1024), 262144) / BLOCK * BLOCK;
    cu.check(cu.MemFree(part), "cuMemFree");
    cu.allocated -= (size_t)((first + BLOCK - 1) / BLOCK) * Q * T * 8;
    part = cu.alloc((size_t)((C + BLOCK - 1) / BLOCK) * Q * T * 8);
    int launches = 0;
    auto whole = [&]() {
        cu.zero(dtot, Q * T * 8);
        cu.check(cu.MemcpyHtoD(derr, err0, 32), "cuMemcpyHtoD");
        cu.sync();
        const double s0 = now_s();
        launches = 0;
        for (i64 n0 = 0; n0 < N; n0 += C) { launch(n0, (int)std::min<i64>(C, N - n0), part); launches += 2; }  // kernel + reduce
        cu.sync();
        return now_s() - s0;
    };
    const double warm = whole();
    std::vector<double> runs;
    for (int r = 0; r < reps(); ++r) runs.push_back(whole());
    t0 = now_s();
    std::vector<double> totals((size_t)Q * T), res(shipped ? (size_t)N * Q * T : 0);
    std::vector<i64> disc(shipped ? (size_t)N * K * T : 0), errinfo(4);
    cu.check(cu.MemcpyDtoH(totals.data(), dtot, totals.size() * 8), "cuMemcpyDtoH");
    if (shipped) {
        cu.check(cu.MemcpyDtoH(res.data(), dper, res.size() * 8), "cuMemcpyDtoH");
        cu.check(cu.MemcpyDtoH(disc.data(), ddisc, disc.size() * 8), "cuMemcpyDtoH");
    }
    cu.check(cu.MemcpyDtoH(errinfo.data(), derr, 32), "cuMemcpyDtoH");
    const double d2h_s = now_s() - t0;
    if (errinfo[2] == (i64)1 << 62) errinfo[2] = -1;
    unpermute(res, perm, (size_t)Q * T);         // device order -> policy order
    unpermute(disc, perm, (size_t)K * T);
    if (errinfo[2] >= 0) errinfo[2] = perm[errinfo[2]];   // the lowest device row with an error, as a policy index
    write_outputs(out, book, N, totals.data(), res.data(), disc.data());
    const double best = *std::min_element(runs.begin(), runs.end());
    JOut j;
    j.s("route", "cuda-cpp-native").s("book", book).i("policies", N).s("precision", META_PREC).s("device", name)
     .s("compute_capability", std::to_string(major) + "." + std::to_string(minor)).i("driver_version", drv)
     .s("book_order", gpu_sorted() ? "horizon (longest first)" : "index")
     .d("compile_s", compile_s).d("h2d_s", h2d_s).d("warmup_s", warm).arr("runs_s", runs).d("best_s", best)
     .d("d2h_s", d2h_s).d("transfer_s", h2d_s + d2h_s).null("report_s")
     .d("peak_device_mb", cu.peak / 1048576.0).i("chunk", C).i("launches", launches)
     .s("timing_note", "best_s: kernel execution of one pass (all chunks and reduce kernels, synchronised); compile_s: "
                       "NVRTC to the device's cubin and module load; report_s null: no host report for this model")
     .d("policies_per_s", N / best).raw("errors", err_json(errors_of(errinfo.data(), 1))).s("out", abspath(out))
     .raw("toolchain", toolchain_json(nv.version));
    return j.str();
}
#else
#include "nested.h"
#endif

int main(int argc, char** argv) {
    std::string cmd = argc > 1 ? argv[1] : "";
    std::string body;
    std::string error;
    try {
        if (cmd == "loop-run" && argc >= 5) body = loop_run(argv[2], std::atoi(argv[3]), argv[4]);
        else if (cmd == "gpu-build") body = gpu_build();
        else if (cmd == "gpu-run" && argc >= 4) body = gpu_run(argv[2], argv[3]);
        else if (cmd == "gpu-check-cpu") body = gpu_check_cpu();
        else if (cmd == "gpu-ptx-f64") body = ptx_f64();
        else throw std::runtime_error("usage: pilot loop-run BOOK WORKERS OUT | gpu-build | gpu-run BOOK OUT | gpu-check-cpu");
    } catch (std::exception& e) {
        error = e.what();
    }
    JOut j;
    j.s("platform", "cpp").s("command", cmd).s("model", META_MODEL).b("ok", error.empty());
    if (error.empty()) j.null("error"); else j.s("error", error);
    std::string s = j.str();
    if (!body.empty() && body.size() > 2) s = s.substr(0, s.size() - 1) + ", " + body.substr(1);
    std::cout << s << std::endl;
    return error.empty() ? 0 : 1;
}
