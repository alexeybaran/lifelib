// Host support shared by the loop driver, the GPU host and the CPU check: books, outputs, errors, JSON output,
// running the pilot's checkers. Standard library only.
#pragma once
#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <sys/stat.h>
#include <unistd.h>
#include <vector>

#include "json.h"

typedef long long i64;

inline double now_s() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

inline std::string read_text(const std::string& path) {
    std::ifstream f(path, std::ios::binary);
    if (!f) throw std::runtime_error("cannot read " + path);
    std::stringstream ss;
    ss << f.rdbuf();
    return ss.str();
}

inline std::vector<unsigned char> read_bytes(const std::string& path) {
    std::ifstream f(path, std::ios::binary);
    if (!f) throw std::runtime_error("cannot read " + path);
    return std::vector<unsigned char>((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
}

inline void mkdirs(const std::string& p) {
    std::string cur;
    std::stringstream ss(p);
    std::string part;
    if (!p.empty() && p[0] == '/') cur = "/";
    while (std::getline(ss, part, '/')) {
        if (part.empty()) continue;
        cur += part + "/";
        ::mkdir(cur.c_str(), 0755);
    }
}

inline void write_f64(const std::string& path, const double* a, size_t n) {
    FILE* f = std::fopen(path.c_str(), "wb");
    if (!f) throw std::runtime_error("cannot write " + path);
    std::fwrite(a, sizeof(double), n, f);
    std::fclose(f);
}

inline void write_i64(const std::string& path, const i64* a, size_t n) {
    FILE* f = std::fopen(path.c_str(), "wb");
    if (!f) throw std::runtime_error("cannot write " + path);
    std::fwrite(a, sizeof(i64), n, f);
    std::fclose(f);
}

inline std::string abspath(const std::string& p) {
    char buf[4096];
    if (::realpath(p.c_str(), buf)) return buf;
    return p;
}

inline std::string exe_dir() {
    char buf[4096];
    ssize_t n = ::readlink("/proc/self/exe", buf, sizeof(buf) - 1);
    if (n <= 0) return ".";
    buf[n] = 0;
    std::string s(buf);
    return s.substr(0, s.rfind('/'));
}

// ---- the Book: one pointer per field (schedule order), then nrows -------------------------------------------
struct HostBook {
    std::vector<std::vector<unsigned char>> arrs;   // the field arrays, each in its element type
    std::vector<uint64_t> words;                     // the Book struct: pointers, then nrows
    i64 nrows = 0;
    const void* book() const { return words.data(); }
    size_t bytes() const {
        size_t b = 0;
        for (auto& a : arrs) b += a.size();
        return b;
    }
};

struct FieldDef { const char* name; int is_int; int is_single; int per_policy; };

// N < 0: the shipped rows (nrows = P). N >= 0: the book materialised, row n = shipped row n mod rowmod (nrows = N).
template <class F>
HostBook load_book(const F* fields, int nf, const std::string& dir, i64 P, i64 N = -1, i64 rowmod = 0,
                   const i64* perm = nullptr) {   // perm: device row r holds policy perm[r] (GPU horizon order)
    JVal meta = json_parse(read_text(dir + "/data.json"));
    HostBook hb;
    hb.nrows = N < 0 ? P : N;
    if (rowmod <= 0) rowmod = P;
    for (int k = 0; k < nf; ++k) {
        const F& f = fields[k];
        const JVal& m = meta[f.name];
        std::vector<double> d;      // float fields as float64 first
        std::vector<i64> iv;        // integer fields
        if (m.has("kind") && m["kind"].str == "scalar") {
            const JVal& v = m["value"];
            if (f.is_int) iv.push_back(v.is_int ? v.inum : (i64)v.num);
            else d.push_back(v.num);
        } else {
            auto raw = read_bytes(dir + "/data/" + f.name + ".bin");
            size_t n = raw.size() / 8;
            if (f.is_int) { iv.resize(n); std::memcpy(iv.data(), raw.data(), n * 8); }
            else { d.resize(n); std::memcpy(d.data(), raw.data(), n * 8); }
            if (N >= 0 && f.per_policy) {         // column-major [P, ...]: element (row, j) at row + P * j
                size_t outer = n / (size_t)P;
                if (f.is_int) {
                    std::vector<i64> o((size_t)N * outer);
                    for (size_t j = 0; j < outer; ++j)
                        for (i64 r = 0; r < N; ++r) o[r + N * j] = iv[((perm ? perm[r] : r) % rowmod) + P * j];
                    iv.swap(o);
                } else {
                    std::vector<double> o((size_t)N * outer);
                    for (size_t j = 0; j < outer; ++j)
                        for (i64 r = 0; r < N; ++r) o[r + N * j] = d[((perm ? perm[r] : r) % rowmod) + P * j];
                    d.swap(o);
                }
            }
        }
        std::vector<unsigned char> a;
        if (f.is_int) {
            a.resize(iv.size() * 8);
            std::memcpy(a.data(), iv.data(), a.size());
        } else if (f.is_single) {
            a.resize(d.size() * 4);
            float* p = reinterpret_cast<float*>(a.data());
            for (size_t j = 0; j < d.size(); ++j) p[j] = (float)d[j];
        } else {
            a.resize(d.size() * 8);
            std::memcpy(a.data(), d.data(), a.size());
        }
        if (a.empty()) a.resize(8);
        hb.arrs.push_back(std::move(a));
    }
    for (auto& a : hb.arrs) hb.words.push_back((uint64_t)(uintptr_t)a.data());
    hb.words.push_back((uint64_t)hb.nrows);
    return hb;
}

// ---- a worker's own buffers: cache-line aligned and padded, allocated (and first touched) by the worker --------
// tot: the worker's float64 totals; rec: its error record (count, flags, first policy, its cell, item) and, for a
// nested model, its largest horizon (rec[5]). The struct is 64-byte aligned and a multiple of 64 bytes, so no two
// workers' records share a cache line; tot is a separate 64-byte-aligned allocation padded to whole lines.
struct alignas(64) WorkerBuf {
    double* tot = nullptr;
    size_t ntot = 0;
    alignas(64) i64 rec[8] = {0, 0, -1, 0, 0, 0, 0, 0};
    void alloc(size_t n) {
        std::free(tot);
        const size_t bytes = std::max<size_t>(64, (n * sizeof(double) + 63) / 64 * 64);
        tot = static_cast<double*>(std::aligned_alloc(64, bytes));
        std::memset(tot, 0, bytes);
        ntot = n;
        for (int k = 0; k < 8; ++k) rec[k] = 0;
        rec[2] = -1;
    }
    WorkerBuf() = default;
    WorkerBuf(const WorkerBuf&) = delete;
    WorkerBuf& operator=(const WorkerBuf&) = delete;
    ~WorkerBuf() { std::free(tot); }
};
static_assert(sizeof(WorkerBuf) % 64 == 0, "WorkerBuf padded to cache lines");

// ---- errors: [count, flags, first policy, its cell] per worker ----------------------------------------------
struct ErrSum { i64 policies = 0, flags = 0, first = -1, cell = 0, item = -2; };

inline ErrSum errors_of(const i64* e, int rows, int width = 4) {
    ErrSum s;
    for (int r = 0; r < rows; ++r) {
        const i64* x = e + (size_t)r * width;
        s.policies += x[0];
        s.flags |= x[1];
        if (x[2] >= 0 && (s.first < 0 || x[2] < s.first)) {
            s.first = x[2];
            s.cell = x[3];
            if (width > 4) s.item = x[4];
        }
    }
    return s;
}

// ---- JSON output ----------------------------------------------------------------------------------------------
struct JOut {
    std::ostringstream o;
    bool first = true;
    JOut() { o << "{"; }
    void key(const std::string& k) { o << (first ? "" : ", ") << "\"" << k << "\": "; first = false; }
    static std::string q(const std::string& s) {
        std::string r = "\"";
        for (char c : s) {
            if (c == '"' || c == '\\') { r += '\\'; r += c; }
            else if (c == '\n') r += "\\n";
            else if ((unsigned char)c < 0x20) r += ' ';
            else r += c;
        }
        return r + "\"";
    }
    static std::string num(double v) {
        if (std::isnan(v) || std::isinf(v)) return "null";
        char b[64];
        std::snprintf(b, sizeof b, "%.17g", v);
        return b;
    }
    JOut& s(const std::string& k, const std::string& v) { key(k); o << q(v); return *this; }
    JOut& d(const std::string& k, double v) { key(k); o << num(v); return *this; }
    JOut& i(const std::string& k, i64 v) { key(k); o << v; return *this; }
    JOut& b(const std::string& k, bool v) { key(k); o << (v ? "true" : "false"); return *this; }
    JOut& null(const std::string& k) { key(k); o << "null"; return *this; }
    JOut& raw(const std::string& k, const std::string& v) { key(k); o << v; return *this; }
    JOut& arr(const std::string& k, const std::vector<double>& v) {
        key(k); o << "[";
        for (size_t j = 0; j < v.size(); ++j) o << (j ? ", " : "") << num(v[j]);
        o << "]";
        return *this;
    }
    std::string str() const { return o.str() + "}"; }
};

inline ErrSum errors_of(const std::vector<WorkerBuf>& wb, int width) {
    std::vector<i64> e;
    for (auto& w : wb) e.insert(e.end(), w.rec, w.rec + width);
    return errors_of(e.data(), (int)wb.size(), width);
}

inline std::string err_json(const ErrSum& e) {
    JOut j;
    j.i("policies", e.policies).i("flags", e.flags);
    if (e.first >= 0) j.i("first_policy", e.first).i("first_cell_id", e.cell);
    else j.null("first_policy").null("first_cell_id");
    if (e.item != -2) { if (e.first >= 0) j.i("first_item", e.item); else j.null("first_item"); }
    return j.str();
}

// ---- external tools: the pilot's checkers (Python scripts of the pilot, not part of this back end) -----------
inline int run_capture(const std::string& cmd, std::vector<std::string>& lines) {
    FILE* p = ::popen((cmd + " 2>&1").c_str(), "r");
    if (!p) return -1;
    char buf[8192];
    while (std::fgets(buf, sizeof buf, p)) {
        std::string l(buf);
        while (!l.empty() && (l.back() == '\n' || l.back() == '\r')) l.pop_back();
        lines.push_back(l);
    }
    int rc = ::pclose(p);
    return WIFEXITED(rc) ? WEXITSTATUS(rc) : -1;
}

inline std::string py() {
    const char* e = std::getenv("PILOT_PYTHON");
    return e && *e ? e : "python3";
}

inline std::string sh_quote(const std::string& s) { return "'" + s + "'"; }

inline std::string join(const std::vector<std::string>& v, const std::string& sep, size_t from = 0) {
    std::string r;
    for (size_t k = from; k < v.size(); ++k) r += (k > from ? sep : "") + v[k];
    return r;
}

inline std::string cflags() {
#ifdef PILOT_CFLAGS
    return PILOT_CFLAGS;
#else
    return "";
#endif
}

inline std::string toolchain_json(const std::string& nvrtc = "") {
    JOut j;
    j.s("cxx", std::string("g++ ") + __VERSION__).s("cflags", cflags()).i("cplusplus", __cplusplus);
#ifdef _OPENMP
    j.i("openmp", _OPENMP);
#endif
    if (!nvrtc.empty()) j.s("nvrtc", nvrtc);
    return j.str();
}
