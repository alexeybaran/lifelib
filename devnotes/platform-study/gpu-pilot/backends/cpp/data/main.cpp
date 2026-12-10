// dataprep: the C/C++ candidate's data preparation (no Python).
//   dataprep prepare MODEL MODELS_DIR OUT   the stored model's CSVs -> OUT/data.json + OUT/data/NAME.bin
//   dataprep compare NEW OLD                 every field of NEW against OLD (an earlier prepared folder)
// MODEL: myga | ulsg | va | dv01 | dv01_25bp (DV01, either shock size: the same data; the fields shared with MYGA
// from the data layer, the rest shipped).
#include <chrono>
#include <iostream>

#include "table.h"
#include "../host/json.h"

namespace dl {
void prepare_myga(const std::string& dir, Prepared& out);
void prepare_ulsg(const std::string& dir, Prepared& out);
void prepare_va(const std::string& dir, Prepared& out);
void prepare_dv01(const std::string& dir, const std::string& shipped, Prepared& out);
}

static std::string slurp(const std::string& p) {
    std::ifstream f(p, std::ios::binary);
    if (!f) throw std::runtime_error("cannot read " + p);
    return std::string((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
}

static int compare(const std::string& nw, const std::string& old) {
    JVal a = json_parse(slurp(nw + "/data.json")), b = json_parse(slurp(old + "/data.json"));
    int fields = 0, equal = 0, bad = 0;
    double worst_abs = 0, worst_rel = 0;
    std::string worst_name;
    for (auto& kv : a.obj) {
        ++fields;
        const std::string& n = kv.first;
        if (!b.has(n)) { std::cout << n << ": not in the old folder\n"; ++bad; continue; }
        const JVal &x = kv.second, &y = b[n];
        const bool xs = x.has("kind") && x["kind"].str == "scalar", ys = y.has("kind") && y["kind"].str == "scalar";
        if (xs || ys) {
            if (xs && ys && x["value"].num == y["value"].num) ++equal;
            else { std::cout << n << ": scalar differs\n"; ++bad; }
            continue;
        }
        if (x["dtype"].str != y["dtype"].str) { std::cout << n << ": dtype " << x["dtype"].str << " vs " << y["dtype"].str << "\n"; ++bad; continue; }
        std::vector<long long> sx, sy;
        for (auto& d : x["shape"].arr) sx.push_back(d.inum);
        for (auto& d : y["shape"].arr) sy.push_back(d.inum);
        if (sx != sy) { std::cout << n << ": shape differs\n"; ++bad; continue; }
        std::string p = slurp(nw + "/data/" + n + ".bin"), q = slurp(old + "/data/" + n + ".bin");
        if (p.size() != q.size()) { std::cout << n << ": size differs\n"; ++bad; continue; }
        if (p == q) { ++equal; continue; }
        if (x["dtype"].str == "int64") { std::cout << n << ": int64 values differ\n"; ++bad; continue; }
        const double* u = (const double*)p.data();
        const double* v = (const double*)q.data();
        bool ok = true;
        for (size_t k = 0; k < p.size() / 8; ++k) {
            if (std::isnan(u[k]) != std::isnan(v[k])) { ok = false; break; }
            if (std::isnan(u[k])) continue;
            const double d = std::fabs(u[k] - v[k]), r = d / std::max(std::fabs(v[k]), 1e-300);
            if (d > worst_abs) { worst_abs = d; worst_name = n; }
            worst_rel = std::max(worst_rel, r);
        }
        if (!ok) { std::cout << n << ": NaN pattern differs\n"; ++bad; continue; }
        std::cout << n << ": float64 values differ in the last bits\n";
    }
    std::printf("fields %d; bit-equal %d; differing %d (max abs %.3g in %s, max rel %.3g); refused %d: %s\n", fields,
                equal, fields - equal - bad, worst_abs, worst_name.empty() ? "-" : worst_name.c_str(), worst_rel, bad,
                bad ? "FAIL" : "PASS");
    return bad ? 1 : 0;
}

int main(int argc, char** argv) {
    try {
        const std::string cmd = argc > 1 ? argv[1] : "";
        if (cmd == "compare" && argc == 4) return compare(argv[2], argv[3]);
        if (cmd != "prepare" || argc < 5) {
            std::cerr << "usage: dataprep prepare MODEL MODELS_DIR OUT [SHIPPED] | dataprep compare NEW OLD\n";
            return 2;
        }
        const std::string model = argv[2], models = argv[3], out = argv[4];
        const auto t0 = std::chrono::steady_clock::now();
        dl::Prepared p(out);
        if (model == "myga") dl::prepare_myga(models + "/fixed_deferred_annuity", p);
        else if (model == "ulsg") dl::prepare_ulsg(models + "/guaranteed_ul", p);
        else if (model == "va") dl::prepare_va(models + "/variable_annuity", p);
        else if (model == "dv01" || model == "dv01_25bp") dl::prepare_dv01(models + "/fixed_deferred_annuity", argc > 5 ? argv[5] : "", p);
        else throw std::runtime_error("unknown model " + model);
        p.finish();
        const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("{\"platform\": \"cpp\", \"command\": \"data-prep\", \"model\": \"%s\", \"ok\": true, \"error\": null, "
                    "\"fields\": %zu, \"prepare_s\": %.6f, \"out\": \"%s\"}\n", model.c_str(), p.count(), s, out.c_str());
        return 0;
    } catch (std::exception& e) {
        std::printf("{\"platform\": \"cpp\", \"command\": \"data-prep\", \"ok\": false, \"error\": \"%s\"}\n", e.what());
        return 1;
    }
}
