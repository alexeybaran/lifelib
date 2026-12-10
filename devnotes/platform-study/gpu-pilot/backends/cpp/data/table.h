// General data layer of the C/C++ candidate (no model knowledge): CSV tables, typed columns, sorted group keys,
// arrays in column-major order, and the prepared-inputs writer (data.json + data/NAME.bin, the layout the host
// program reads). C++17, standard library only.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <limits>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <sys/stat.h>
#include <vector>

namespace dl {

typedef long long i64;
static const double NaN = std::numeric_limits<double>::quiet_NaN();

// ---- CSV -------------------------------------------------------------------------------------------------------
struct Table {
    std::string name;
    std::vector<std::string> cols;
    std::vector<std::vector<std::string>> rows;
    size_t size() const { return rows.size(); }
    int col(const std::string& c) const {
        for (size_t k = 0; k < cols.size(); ++k) if (cols[k] == c) return (int)k;
        throw std::runtime_error(name + " has no " + c + " column");
    }
    bool has(const std::string& c) const { return std::find(cols.begin(), cols.end(), c) != cols.end(); }
    const std::string& at(size_t r, const std::string& c) const { return rows[r][col(c)]; }
    std::vector<std::string> str(const std::string& c) const {
        const int k = col(c);
        std::vector<std::string> v;
        for (auto& r : rows) v.push_back(r[k]);
        return v;
    }
    std::vector<double> num(const std::string& c) const;
    std::vector<i64> int64(const std::string& c) const;
};

// RFC 4180: comma-separated, double-quoted fields may hold commas, quotes ("") and newlines.
inline Table read_csv(const std::string& path) {
    std::ifstream f(path, std::ios::binary);
    if (!f) throw std::runtime_error("cannot read " + path);
    std::string s((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
    if (s.size() >= 3 && (unsigned char)s[0] == 0xEF && (unsigned char)s[1] == 0xBB) s = s.substr(3);  // BOM
    Table t;
    t.name = path.substr(path.rfind('/') + 1);
    std::vector<std::vector<std::string>> all;
    std::vector<std::string> row;
    std::string cell;
    bool q = false, any = false;
    for (size_t i = 0; i < s.size(); ++i) {
        const char c = s[i];
        if (q) {
            if (c == '"') { if (i + 1 < s.size() && s[i + 1] == '"') { cell += '"'; ++i; } else q = false; }
            else cell += c;
        } else if (c == '"') { q = true; any = true; }
        else if (c == ',') { row.push_back(cell); cell.clear(); any = true; }
        else if (c == '\n' || c == '\r') {
            if (c == '\r' && i + 1 < s.size() && s[i + 1] == '\n') ++i;
            if (any || !cell.empty()) { row.push_back(cell); all.push_back(row); }
            row.clear(); cell.clear(); any = false;
        } else { cell += c; any = true; }
    }
    if (any || !cell.empty()) { row.push_back(cell); all.push_back(row); }
    if (all.empty()) throw std::runtime_error(path + ": empty");
    t.cols = all[0];
    for (size_t r = 1; r < all.size(); ++r) {
        all[r].resize(t.cols.size());
        t.rows.push_back(all[r]);
    }
    return t;
}

inline std::string trim(const std::string& x) {
    size_t a = x.find_first_not_of(" \t"), b = x.find_last_not_of(" \t");
    return a == std::string::npos ? "" : x.substr(a, b - a + 1);
}

// a number as pandas reads one: blank or not a number -> NaN (pd.to_numeric(errors='coerce')); True/False -> 1/0
inline bool parse_num(const std::string& x0, double& v) {
    const std::string x = trim(x0);
    if (x.empty()) { v = NaN; return false; }
    if (x == "True" || x == "TRUE" || x == "true") { v = 1.0; return true; }
    if (x == "False" || x == "FALSE" || x == "false") { v = 0.0; return true; }
    char* e = nullptr;
    v = std::strtod(x.c_str(), &e);
    if (e == x.c_str() || *e != '\0') { v = NaN; return false; }
    return true;
}

inline std::vector<double> Table::num(const std::string& c) const {
    const int k = col(c);
    std::vector<double> v(rows.size());
    for (size_t r = 0; r < rows.size(); ++r) parse_num(rows[r][k], v[r]);
    return v;
}

inline std::vector<i64> Table::int64(const std::string& c) const {
    std::vector<double> d = num(c);
    std::vector<i64> v(d.size());
    for (size_t r = 0; r < d.size(); ++r) {
        if (!(d[r] == std::floor(d[r])) || std::fabs(d[r]) >= 9007199254740992.0)
            throw std::runtime_error(name + ": " + c + " must be a whole number below 2**53; row " + std::to_string(r + 2));
        v[r] = (i64)d[r];
    }
    return v;
}

// pandas' truth of a cell (bool() of what read_csv gives): True/False as such, blank (NaN) and other text True,
// a number non-zero
inline i64 truth(const std::string& x0) {
    const std::string x = trim(x0);
    if (x == "False" || x == "FALSE" || x == "false") return 0;
    double v;
    if (parse_num(x, v)) return v != 0.0;
    return 1;
}

// ---- keys --------------------------------------------------------------------------------------------------------
// A column's distinct keys in pandas' groupby order: numeric when every value is a number, else text (byte order).
struct Key {
    bool numeric = false;
    double n = 0;
    std::string s;
    bool operator<(const Key& o) const { return numeric ? n < o.n : s < o.s; }
    bool operator==(const Key& o) const { return numeric ? n == o.n : s == o.s; }
};

inline std::vector<Key> keys_of(const std::vector<std::string>& v) {
    bool numeric = true;
    double d;
    for (auto& x : v) if (!parse_num(x, d) || trim(x) == "True" || trim(x) == "False") numeric = false;
    std::vector<Key> k;
    for (auto& x : v) { Key y; y.numeric = numeric; if (numeric) parse_num(x, y.n); else y.s = x; k.push_back(y); }
    return k;
}

// the sorted distinct keys and, for each row, its group number from 1
struct Groups {
    std::vector<Key> keys;          // sorted, distinct
    std::vector<int> of_row;        // 1-based group of each row
    int count() const { return (int)keys.size(); }
    int number(const Key& k) const {
        auto it = std::lower_bound(keys.begin(), keys.end(), k);
        return (it != keys.end() && *it == k) ? (int)(it - keys.begin()) + 1 : 0;
    }
    int number(const std::string& x) const {
        Key k; k.numeric = !keys.empty() && keys[0].numeric;
        if (k.numeric) { if (!parse_num(x, k.n)) return 0; } else k.s = x;
        return number(k);
    }
};

inline Groups group_by(const std::vector<std::string>& v) {
    Groups g;
    std::vector<Key> k = keys_of(v);
    g.keys = k;
    std::sort(g.keys.begin(), g.keys.end());
    g.keys.erase(std::unique(g.keys.begin(), g.keys.end()), g.keys.end());
    for (auto& x : k) g.of_row.push_back(g.number(x));
    return g;
}

// ---- arrays (column-major, as the prepared inputs hold them) ----------------------------------------------------
template <class T> struct Arr {
    std::vector<i64> shape;
    std::vector<T> v;
    Arr() = default;
    Arr(std::vector<i64> sh, T fill) : shape(sh) {
        i64 n = 1;
        for (i64 d : sh) n *= d;
        v.assign((size_t)n, fill);
    }
    T& operator()(i64 i) { return v[(size_t)i]; }
    T& operator()(i64 i, i64 j) { return v[(size_t)(i + shape[0] * j)]; }
    T& operator()(i64 i, i64 j, i64 k) { return v[(size_t)(i + shape[0] * (j + shape[1] * k))]; }
};
typedef Arr<double> F64;
typedef Arr<i64> I64;

inline F64 vec(const std::vector<double>& x) { F64 a({(i64)x.size()}, 0.0); a.v = x; return a; }
inline I64 vec(const std::vector<i64>& x) { I64 a({(i64)x.size()}, 0); a.v = x; return a; }

// ---- the prepared-inputs writer -------------------------------------------------------------------------------
class Prepared {
    std::string dir;
    bool skip(const std::string& name) const { return !only.empty() && !std::count(only.begin(), only.end(), name); }
    std::vector<std::pair<std::string, std::string>> meta;     // name -> JSON object text, in insertion order
    static std::string shape_json(const std::vector<i64>& s) {
        std::string r = "[";
        for (size_t k = 0; k < s.size(); ++k) r += (k ? ", " : "") + std::to_string(s[k]);
        return r + "]";
    }
    void bin(const std::string& name, const void* p, size_t bytes) {
        FILE* f = std::fopen((dir + "/data/" + name + ".bin").c_str(), "wb");
        if (!f) throw std::runtime_error("cannot write " + dir + "/data/" + name + ".bin");
        std::fwrite(p, 1, bytes, f);
        std::fclose(f);
    }
public:
    std::vector<std::string> only;     // when set, only these fields are written (a model taking another's layer)
    explicit Prepared(const std::string& d) : dir(d) {
        std::string cur;
        for (size_t i = 0; i <= dir.size(); ++i)           // mkdir -p
            if (i == dir.size() || dir[i] == '/') { cur = dir.substr(0, i); if (!cur.empty()) ::mkdir(cur.c_str(), 0755); }
        ::mkdir((dir + "/data").c_str(), 0755);
    }
    void put(const std::string& name, const F64& a) {
        if (skip(name)) return;
        bin(name, a.v.data(), a.v.size() * 8);
        meta.push_back({name, "{\"kind\": \"array\", \"dtype\": \"float64\", \"shape\": " + shape_json(a.shape) + "}"});
    }
    void put(const std::string& name, const I64& a) {
        if (skip(name)) return;
        bin(name, a.v.data(), a.v.size() * 8);
        meta.push_back({name, "{\"kind\": \"array\", \"dtype\": \"int64\", \"shape\": " + shape_json(a.shape) + "}"});
    }
    void scalar(const std::string& name, i64 v) {
        if (skip(name)) return;
        meta.push_back({name, "{\"kind\": \"scalar\", \"value\": " + std::to_string(v) + "}"});
    }
    void scalar(const std::string& name, double v) {
        if (skip(name)) return;
        char b[64];
        std::snprintf(b, sizeof b, "%.17g", v);
        meta.push_back({name, std::string("{\"kind\": \"scalar\", \"value\": ") + b + "}"});
    }
    size_t count() const { return meta.size(); }
    // a shipped field, copied as it is: its bytes and its data.json entry (array dtype and shape)
    void copy_array(const std::string& name, const std::string& src_bin, const std::string& dtype, const std::vector<i64>& shape) {
        std::ifstream f(src_bin, std::ios::binary);
        if (!f) throw std::runtime_error("cannot read " + src_bin);
        std::string b((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
        bin(name, b.data(), b.size());
        meta.push_back({name, "{\"kind\": \"array\", \"dtype\": \"" + dtype + "\", \"shape\": " + shape_json(shape) + "}"});
    }
    void finish() {
        std::ofstream f(dir + "/data.json");
        f << "{\n";
        for (size_t k = 0; k < meta.size(); ++k)
            f << " \"" << meta[k].first << "\": " << meta[k].second << (k + 1 < meta.size() ? ",\n" : "\n");
        f << "}\n";
    }
};

// step-fill: rows (t, value) of one group, sorted by t, held from each t to the next (or to last + 1)
inline void step_fill(F64& out, i64 s, std::vector<std::pair<i64, double>> pairs, i64 last) {
    std::sort(pairs.begin(), pairs.end());
    for (size_t j = 0; j < pairs.size(); ++j) {
        const i64 start = std::max<i64>(pairs[j].first, 0);
        const i64 end = std::max<i64>(j + 1 < pairs.size() ? pairs[j + 1].first : last + 1, 0);
        for (i64 t = start; t < end && t <= last; ++t) out(s, t) = pairs[j].second;
    }
}

}  // namespace dl
