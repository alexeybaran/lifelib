// The pilot's asset task (INPUTS/asset, contract (b) of w6ref.py) in direct style, C++17, standard library only.
//
//     asset_step INPUTS OUT
//
// Rolls the asset book forward 600 months from an opening amount: the five trial amounts, then the 40-step
// bisection solve. Writes asset_months.bin [5][600][NQ], asset_units.bin [5][NINST], asset_solve.json and
// timing_asset.json (a first run, then 25 warm runs in the same process: first_run_s, warm_run_s = the minimum,
// warm_median_s = the 13th of the 25 sorted, warm_runs_s, load_inputs_s; output writing outside the timed runs).
// Every sum keeps w6ref.py's order (one accumulator, index order). A port of the incumbent
// prototype's Cython (pilot/incumbent/asset/asset_step.pyx), line for line.
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <string>
#include <thread>
#include <vector>

#include "../host/json.h"

typedef long long i64;

static double now_s() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}
static std::string read_text(const std::string& p) {
    std::ifstream f(p, std::ios::binary);
    if (!f) throw std::runtime_error("cannot read " + p);
    return std::string((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
}
template <class T> static std::vector<T> read_bin(const std::string& p) {
    std::string s = read_text(p);
    std::vector<T> v(s.size() / sizeof(T));
    std::copy(s.data(), s.data() + v.size() * sizeof(T), reinterpret_cast<char*>(v.data()));
    return v;
}
static inline double ab(double x) { return x >= 0.0 ? x : -x; }

struct AssetStep {
    int C, NS, REP, G, nopen, T, NINST, NQ, cap;
    bool sweep_on;
    double fxc, DPM, tol, min_cash, opc, ratio, liab0, cash0;
    std::vector<double> fxf, acc, pay, ghs, ge_ratio, wopen;
    std::vector<i64> isdec, dec, date, csa_ccy, csa_rate, gcls, glp, gcash, gdc, gnet, gpk_lo, ge_ccy, ge_der, roff,
        cand, cand_lo, rowmap, legmap;
    std::vector<double> tpv, tpvc, tpvd, tlv, tR;      // month-major after loading: [T + 1][rows] (speed round)
    i64 NR = 0, NL = 0;                                  // rows of tpv/tpvc/tpvd, rows of tlv/tR

    AssetStep(const std::string& a) {
        JVal m = json_parse(read_text(a + "/meta.json"));
        const JVal& s = m["scalars"];
        auto I = [&](const char* k) { return (int)s[k].num; };
        auto D = [&](const char* k) { return s[k].num; };
        C = I("C"); NS = I("NS"); REP = I("REP"); G = I("G"); nopen = I("nopen");
        fxc = D("fx_cost"); DPM = D("DPM"); tol = D("tol"); min_cash = D("min_cash"); opc = D("operating_cash");
        sweep_on = s["sweep_on"].kind == JVal::BOOL ? s["sweep_on"].b : s["sweep_on"].num != 0;
        ratio = D("ratio"); liab0 = D("liab0"); cash0 = D("cash0");
        T = (int)m["T"].num;
        NINST = (int)m["reference"]["NINST"].num;
        auto F = [&](const char* n) { return read_bin<double>(a + "/refs/" + n + ".bin"); };
        auto L = [&](const char* n) { return read_bin<i64>(a + "/refs/" + n + ".bin"); };
        fxf = F("fxf"); acc = F("acc"); pay = F("pay"); ghs = F("ghs"); ge_ratio = F("ge_ratio"); wopen = F("wopen");
        isdec = L("isdec"); dec = L("dec"); date = L("date"); csa_ccy = L("csa_ccy"); csa_rate = L("csa_rate");
        gcls = L("gcls"); glp = L("glp"); gcash = L("gcash"); gdc = L("gdc"); gnet = L("gnet"); gpk_lo = L("gpk_lo");
        ge_ccy = L("ge_ccy"); ge_der = L("ge_der"); roff = L("roff"); cand = L("cand"); cand_lo = L("cand_lo");
        rowmap = read_bin<i64>(a + "/rowmap.bin");
        legmap = read_bin<i64>(a + "/legmap.bin");
        tpv = read_bin<double>(a + "/tab_pv.bin"); tpvc = read_bin<double>(a + "/tab_pvc.bin");
        tpvd = read_bin<double>(a + "/tab_pvd.bin"); tlv = read_bin<double>(a + "/tab_lv.bin");
        tR = read_bin<double>(a + "/tab_R.bin");
        // the files are [rows][T + 1]; the step reads one month across many rows: transpose once, at load time
        NR = (i64)tpv.size() / (T + 1); NL = (i64)tR.size() / (T + 1);
        for (auto* v : {&tpv, &tpvc, &tpvd}) *v = month_major(*v, NR);
        for (auto* v : {&tlv, &tR}) *v = month_major(*v, NL);
        NQ = 12 + 5 * C + 4 * NS;
        int ndec = 0;
        for (int t = 0; t < T; ++t) ndec += isdec[t] ? 1 : 0;
        cap = nopen + G * ndec;
    }
    // the per-unit tables (w6ref's t_pv, t_pvc, t_pvd, t_lv, t_R)
    std::vector<double> month_major(const std::vector<double>& a, i64 rows) const {
        std::vector<double> b(a.size());
        for (i64 r = 0; r < rows; ++r)
            for (i64 t = 0; t <= T; ++t) b[t * rows + r] = a[r * (T + 1) + t];
        return b;
    }
    inline double pv(i64 g, int t) const { return tpv[(t + 1) * NR + rowmap[g]]; }
    inline double pvc(i64 g, int t) const { return tpvc[(t + 1) * NR + rowmap[g]]; }
    inline double pvd(i64 g, int t) const { return tpvd[(t + 1) * NR + rowmap[g]]; }
    inline double lv(i64 e, int t) const { return tlv[(t + 1) * NL + legmap[e]]; }
    inline double R(i64 e, int t) const { return tR[(t + 1) * NL + legmap[e]]; }
    inline double fx(int t, int k) const { return fxf[(t + 1) * C + k]; }

    // Roll forward from opening amount b; M [T][NQ], U [NINST]; returns value(T - 1).
    double run(double b, double* M, double* U) const {
        std::vector<i64> ig(cap);
        std::vector<double> u(cap), dq(cap), vv(cap), Epc(cap);
        std::vector<char> hasdq(cap);
        std::vector<int> held(cap), trd(cap), Ei(cap);
        std::vector<double> cash(C), coll(NS), rec(C), mtm(NS), cash_pre(C), coll_pre(NS), vm_pre(NS), cash_call(C),
            tc(C), mtm_post(NS), vm(NS), ps(C), sw(C), w(G), tau(G), H(G), L0(G), hsv(G), hsbar(G), dmin(G), xg(G),
            f(G);
        std::vector<int> at(G), newc(G), buy(G);
        const double target = b > 0 ? b : ratio * liab0;
        int first_w = 1;
        double wpv = 0.0;
        for (int i = 0; i < nopen; ++i) { ig[i] = i; wpv += wopen[i] * pv(i, -1); }
        const double scale = (target - cash0) / wpv;
        for (int i = 0; i < nopen; ++i) u[i] = wopen[i] * scale;
        int nu = nopen;
        for (int n = 0; n < NS; ++n) mtm[n] = 0.0;
        for (int i = 0; i < nopen; ++i) {
            const int n = (int)gnet[i];
            if (n >= 0) mtm[n] += u[i] * pvd(i, -1);
        }
        for (int n = 0; n < NS; ++n) coll[n] = mtm[n] / fxf[csa_ccy[n]];
        for (int k = 0; k < C; ++k) {
            double s = 0.0;
            for (int n = 0; n < NS; ++n) if (csa_ccy[n] == k) s = s + coll[n];
            cash[k] = (k == REP ? cash0 : 0.0) + s;
        }
        double value = 0.0;
        for (int t = 0; t < T; ++t) {
            const i64 dt = date[t + 1];
            int nheld = 0;
            for (int i = 0; i < nu; ++i) if (u[i] != 0.0) held[nheld++] = i;
            for (int k = 0; k < C; ++k) rec[k] = 0.0;
            for (int n = 0; n < NS; ++n) mtm[n] = 0.0;
            double V = 0.0;
            for (int kk = 0; kk < nheld; ++kk) {
                const int i = held[kk];
                const double x = u[i];
                const i64 gg = ig[i];
                V += x * pv(gg, t);
                for (i64 e = gpk_lo[gg]; e < gpk_lo[gg + 1]; ++e) rec[ge_ccy[e]] += (ge_ratio[e] * x) * R(e, t);
                if (gnet[gg] >= 0) mtm[gnet[gg]] += x * pvd(gg, t);
            }
            for (int k = 0; k < C; ++k) cash_pre[k] = cash[k] * acc[t * C + k] + rec[k] - pay[t * C + k];
            for (int n = 0; n < NS; ++n) coll_pre[n] = coll[n] * acc[t * C + csa_rate[n]];
            for (int n = 0; n < NS; ++n) vm_pre[n] = mtm[n] / fx(t, (int)csa_ccy[n]) - coll_pre[n];
            for (int k = 0; k < C; ++k) {
                double s = 0.0;
                for (int n = 0; n < NS; ++n) if (csa_ccy[n] == k) s = s + vm_pre[n];
                cash_call[k] = cash_pre[k] + s;
            }
            double liq = cash_call[REP];
            for (int k = 0; k < C; ++k)
                if (k != REP) {
                    const double x = cash_call[k] * fx(t, k);
                    if (x > 0) liq += x * (1.0 - fxc); else liq += x * (1.0 + fxc);
                }
            double crp = 0.0;
            for (int k = 0; k < C; ++k) crp += cash_pre[k] * fx(t, k);
            double cfp = 0.0;
            for (int n = 0; n < NS; ++n) cfp += coll_pre[n] * fx(t, (int)csa_ccy[n]);
            const double value_pre = (crp - cfp) + V;
            double x = opc * value_pre;
            const double floor_ = x > min_cash ? x : min_cash;
            const double need = floor_ - liq;
            // trades
            std::fill(hasdq.begin(), hasdq.end(), 0);
            double cost = 0.0, fs = 0.0;
            int kind = 0;
            if (isdec[t]) {
                kind = 1;
                const int j = (int)dec[t];
                int ntrd = 0;
                for (int kk = 0; kk < nheld; ++kk) {
                    const int i = held[kk];
                    if (u[i] > 0 && gcash[ig[i]] && glp[ig[i]] > dt) { trd[ntrd] = i; vv[i] = u[i] * pvc(ig[i], t); ++ntrd; }
                }
                if (first_w) {
                    first_w = 0;
                    for (int g = 0; g < G; ++g) { H[g] = 0.0; L0[g] = 0.0; }
                    for (int kk = 0; kk < ntrd; ++kk) {
                        const int i = trd[kk];
                        const int g = (int)gcls[ig[i]];
                        H[g] += vv[i];
                        L0[g] += vv[i] * ((double)(glp[ig[i]] - dt) / DPM);
                    }
                    double S0 = 0.0;
                    for (int g = 0; g < G; ++g) S0 += H[g];
                    for (int g = 0; g < G; ++g) { w[g] = H[g] / S0; tau[g] = H[g] > 0 ? L0[g] / H[g] : 0.0; }
                }
                for (int g = 0; g < G; ++g) { H[g] = 0.0; hsv[g] = 0.0; at[g] = 0; }
                for (int kk = 0; kk < ntrd; ++kk) {
                    const int i = trd[kk];
                    const i64 r = ig[i];
                    const int g = (int)gcls[r];
                    const double v = vv[i];
                    H[g] += v;
                    hsv[g] += v * ghs[r];
                    if (ab((double)(glp[r] - dt) / DPM - tau[g]) <= tol && v > 0) at[g] = 1;
                }
                for (int g = 0; g < G; ++g) { hsbar[g] = H[g] > 0 ? hsv[g] / H[g] : 0.0; newc[g] = -1; dmin[g] = 0.0; }
                for (i64 kk = 0; kk < cand_lo[j + 1] - cand_lo[j]; ++kk) {
                    const i64 r = roff[1 + j] + cand[cand_lo[j] + kk];
                    const int g = (int)gcls[r];
                    const double d = ab((double)(glp[r] - dt) / DPM - tau[g]);
                    if (newc[g] < 0 || d < dmin[g]) { newc[g] = (int)kk; dmin[g] = d; }
                }
                double S = 0.0;
                for (int g = 0; g < G; ++g) S += H[g];
                double X = liq - floor_;
                for (int it = 0; it < 4; ++it) {
                    double y = 0.0;
                    for (int g = 0; g < G; ++g) {
                        const double xi = w[g] * (S + X) - H[g];
                        double hk;
                        if (xi > 0 && !at[g] && newc[g] >= 0) hk = ghs[roff[1 + j] + cand[cand_lo[j] + newc[g]]];
                        else hk = hsbar[g];
                        y += hk * ab(xi);
                    }
                    X = liq - floor_ - y - fxc * ab(X);
                }
                for (int g = 0; g < G; ++g) {
                    double xi = w[g] * (S + X) - H[g];
                    if (xi < -H[g]) xi = -H[g];
                    xg[g] = xi;
                    buy[g] = xi > 0 && !at[g] && newc[g] >= 0;
                    f[g] = (H[g] > 0 && !buy[g]) ? 1.0 + xi / H[g] : 1.0;
                }
                for (int kk = 0; kk < ntrd; ++kk) {
                    const int i = trd[kk];
                    const int g = (int)gcls[ig[i]];
                    dq[i] = u[i] * (f[g] - 1.0);
                    hasdq[i] = 1;
                    cost += ab(vv[i] * (f[g] - 1.0)) * ghs[ig[i]];
                }
                for (int g = 0; g < G; ++g)
                    if (buy[g]) {
                        const i64 row = cand[cand_lo[j] + newc[g]];
                        ig[nu] = roff[1 + j] + row;
                        u[nu] = 0.0;
                        dq[nu] = xg[g] / pvc(ig[nu], t);
                        hasdq[nu] = 1;
                        cost += ab(xg[g]) * ghs[roff[1 + j] + row];
                        ++nu;
                    }
            } else if (need > 0) {
                kind = 3;
                double net = 0.0;
                int nE = 0;
                for (int kk = 0; kk < nheld; ++kk) {
                    const int i = held[kk];
                    if (u[i] > 0 && glp[ig[i]] > dt) {
                        const double pc = pvc(ig[i], t);
                        if (pc > 0) {
                            Ei[nE] = i; Epc[nE] = pc; ++nE;
                            net += (u[i] * pc) * (1.0 - ghs[ig[i]]);
                        }
                    }
                }
                fs = net > 0 ? need * (1.0 + fxc) / net : 0.0;
                if (fs > 0) {
                    kind = 2;
                    const double ks = fs <= 1.0 ? fs : 1.0;
                    for (int kk = 0; kk < nE; ++kk) {
                        const int i = Ei[kk];
                        dq[i] = -ks * u[i];
                        hasdq[i] = 1;
                        cost += (ks * (u[i] * Epc[kk])) * ghs[ig[i]];
                    }
                }
            }
            for (int k = 0; k < C; ++k) tc[k] = 0.0;
            if (kind == 1 || kind == 2) {
                for (int i = 0; i < nu; ++i) {
                    if (!hasdq[i]) continue;
                    const double xq = dq[i];
                    if (xq == 0.0) continue;
                    const i64 r = ig[i];
                    for (i64 e = gpk_lo[r]; e < gpk_lo[r + 1]; ++e) {
                        const double lvv = lv(e, t);
                        if (ge_der[e]) {
                            const int n = (int)ge_ccy[e];
                            const int k = gdc[r] >= 0 ? (int)gdc[r] : n;
                            tc[k] -= xq * ge_ratio[e] * lvv * fx(t, n) / fx(t, k);
                        } else tc[ge_ccy[e]] -= (ge_ratio[e] * xq) * lvv;
                    }
                }
                tc[REP] -= cost;
            }
            // units after month t
            for (int i = 0; i < nu; ++i) {
                const double p0 = u[i];
                double v;
                if (hasdq[i]) {
                    const double xq = dq[i];
                    v = p0 + xq;
                    if (p0 != 0.0 && ((xq < 0 && p0 > 0) || (xq > 0 && p0 < 0)) &&
                        ab(v) <= 1e-9 * (ab(p0) > 1.0 ? ab(p0) : 1.0))
                        v = 0.0;
                } else v = p0;
                if (v != 0.0 && glp[ig[i]] <= dt) v = 0.0;
                u[i] = v;
            }
            for (int n = 0; n < NS; ++n) mtm_post[n] = 0.0;
            double mv = 0.0;
            nheld = 0;
            for (int i = 0; i < nu; ++i)
                if (u[i] != 0.0) {
                    ++nheld;
                    mv += u[i] * pv(ig[i], t);
                    if (gnet[ig[i]] >= 0) mtm_post[gnet[ig[i]]] += u[i] * pvd(ig[i], t);
                }
            for (int n = 0; n < NS; ++n) coll[n] = mtm_post[n] / fx(t, (int)csa_ccy[n]);
            for (int n = 0; n < NS; ++n) vm[n] = coll[n] - coll_pre[n];
            for (int k = 0; k < C; ++k) {
                double s = 0.0;
                for (int n = 0; n < NS; ++n) if (csa_ccy[n] == k) s = s + vm[n];
                ps[k] = cash_pre[k] + tc[k] + s;
            }
            for (int k = 0; k < C; ++k) sw[k] = 0.0;
            if (sweep_on)
                for (int k = 0; k < C; ++k) {
                    if (k == REP) {
                        double s = 0.0;
                        for (int j = 0; j < C; ++j)
                            if (j != REP && ps[j] != 0.0) {
                                const double usd = ps[j] * fx(t, j);
                                s = s + (usd - ab(usd) * fxc);
                            }
                        sw[k] = s;
                    } else if (ps[k] != 0.0) sw[k] = -ps[k];
                }
            for (int k = 0; k < C; ++k) cash[k] = ps[k] + sw[k];
            double cash_rep = 0.0;
            for (int k = 0; k < C; ++k) cash_rep += cash[k] * fx(t, k);
            double collf = 0.0;
            for (int n = 0; n < NS; ++n) collf += coll[n] * fx(t, (int)csa_ccy[n]);
            value = cash_rep + mv - collf;
            // the month's quantities, in meta.json's order
            double* q = M + (size_t)t * NQ;
            q[0] = kind; q[1] = V; q[2] = liq; q[3] = value_pre; q[4] = floor_; q[5] = need;
            q[6] = fs; q[7] = cost; q[8] = mv; q[9] = cash_rep; q[10] = value; q[11] = nheld;
            q += 12;
            for (int k = 0; k < C; ++k) q[k] = rec[k];
            q += C;
            for (int k = 0; k < C; ++k) q[k] = cash_pre[k];
            q += C;
            for (int k = 0; k < C; ++k) q[k] = tc[k];
            q += C;
            for (int k = 0; k < C; ++k) q[k] = cash[k];
            q += C;
            for (int k = 0; k < C; ++k) q[k] = sw[k];
            q += C;
            for (int n = 0; n < NS; ++n) q[n] = mtm[n];
            q += NS;
            for (int n = 0; n < NS; ++n) q[n] = coll_pre[n];
            q += NS;
            for (int n = 0; n < NS; ++n) q[n] = mtm_post[n];
            q += NS;
            for (int n = 0; n < NS; ++n) q[n] = coll[n];
        }
        for (int i = 0; i < NINST; ++i) U[i] = i < nu ? u[i] : 0.0;
        return value;
    }
};

static std::string hexf(double x) {
    char b[64];
    std::snprintf(b, sizeof b, "%a", x);
    return b;
}

int main(int argc, char** argv) {
    if (argc < 3) { std::cerr << "usage: asset_step INPUTS OUT\n"; return 2; }
    const std::string in = argv[1], out = argv[2];
    double load_avg = 0.0;
    { std::ifstream la("/proc/loadavg"); la >> load_avg; }
    double t0 = now_s();
    const std::string a = in + "/asset";
    AssetStep m(a);
    JVal meta = json_parse(read_text(a + "/meta.json"));
    std::vector<double> trials;
    for (auto& h : meta["reference"]["trials_hex"].arr) trials.push_back(std::strtod(h.str.c_str(), nullptr));
    const double load_s = now_s() - t0;
    const int T = m.T, NQ = m.NQ, NI = m.NINST, NT = (int)trials.size();
    std::vector<double> months((size_t)NT * T * NQ), units((size_t)NT * NI), sm((size_t)T * NQ), su(NI);
    auto compute = [&]() {
        for (int n = 0; n < NT; ++n) m.run(trials[n], &months[(size_t)n * T * NQ], &units[(size_t)n * NI]);
        const double b0 = m.ratio * m.liab0;
        double lo = 0.80 * b0, hi = 1.30 * b0;
        for (int k = 0; k < 40; ++k) {
            const double mid = 0.5 * (lo + hi);
            if (m.run(mid, sm.data(), su.data()) < 0) lo = mid; else hi = mid;
        }
        return 0.5 * (lo + hi);
    };
    t0 = now_s();
    const double answer = compute();
    const double first_s = now_s() - t0;
    std::vector<double> warm;                          // 25 warm runs in the same process (harmonised measurement)
    for (int r = 0; r < 25; ++r) {
        std::fill(months.begin(), months.end(), 0.0);
        std::fill(units.begin(), units.end(), 0.0);
        t0 = now_s();
        const double again = compute();
        warm.push_back(now_s() - t0);
        if (again != answer) { std::cerr << "non-deterministic answer\n"; return 1; }
    }
    if (std::system(("mkdir -p '" + out + "'").c_str()) != 0) { std::cerr << "cannot create " << out << "\n"; return 1; }
    { std::ofstream f(out + "/asset_months.bin", std::ios::binary); f.write((const char*)months.data(), months.size() * 8); }
    { std::ofstream f(out + "/asset_units.bin", std::ios::binary); f.write((const char*)units.data(), units.size() * 8); }
    char buf[256];
    std::snprintf(buf, sizeof buf, "{\"answer\": %.17g, \"answer_hex\": \"%s\"}\n", answer, hexf(answer).c_str());
    { std::ofstream f(out + "/asset_solve.json"); f << buf; }
    double rss = 0.0;
    { std::ifstream st("/proc/self/status"); std::string l;
      while (std::getline(st, l)) if (l.rfind("VmHWM", 0) == 0) rss = std::atof(l.c_str() + 6) / 1024.0; }
    std::vector<double> sorted = warm;
    std::sort(sorted.begin(), sorted.end());
    const double best = sorted.front(), median = sorted[12];        // the minimum and the 13th of the 25 sorted
    std::string runs = "[";
    for (size_t k = 0; k < warm.size(); ++k) {
        char b[32];
        std::snprintf(b, sizeof b, "%s%.6f", k ? ", " : "", warm[k]);
        runs += b;
    }
    runs += "]";
    char tj[4096];
    std::snprintf(tj, sizeof tj,
        "{\n \"platform\": \"cpp\",\n \"variant\": \"direct\",\n \"task\": \"asset\",\n \"book\": null,\n \"threads\": 1,\n"
        " \"workers_kind\": \"threads\",\n \"cores\": %u,\n \"load_average_at_start\": %.2f,\n \"process_s\": null,\n"
        " \"load_inputs_s\": %.6f,\n \"first_run_s\": %.6f,\n \"warm_run_s\": %.6f,\n \"warm_median_s\": %.6f,\n"
        " \"warm_runs_s\": %s,\n \"peak_rss_mb\": %.1f\n}\n",
        std::thread::hardware_concurrency(), load_avg, load_s, first_s, best, median, runs.c_str(), rss);
    { std::ofstream f(out + "/timing_asset.json"); f << tj; }
    std::cout << "{\"task\": \"asset\", \"answer_hex\": \"" << hexf(answer) << "\", \"first_run_s\": " << first_s
              << ", \"warm_run_s\": " << best << ", \"warm_median_s\": " << median << ", \"load_inputs_s\": " << load_s
              << "}" << std::endl;
    return 0;
}
