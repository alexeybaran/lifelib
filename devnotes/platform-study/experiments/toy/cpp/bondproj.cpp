// Toy kernel "bondproj" in C++17 with OpenMP. Same contract as ref.py.
// Usage: bondproj N S T THREADS [out.bin]
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <omp.h>

static const int TENORS[5] = {24, 60, 120, 240, 360};
static const double SPR[4] = {0.002, 0.006, 0.012, 0.025};
static const int KMAX = 360;

struct Lcg {
    uint64_t x;
    double u() {
        x = x * 6364136223846793005ULL + 1442695040888963407ULL;
        return (double)(x >> 11) * (1.0 / 9007199254740992.0);
    }
};

struct Inputs {
    std::vector<int> tenor, m0, bucket;
    std::vector<double> c0, liab, shape;
    std::vector<std::vector<double>> rates;
    double w;
};

static Inputs make_inputs(int n, int s, int t) {
    Inputs in;
    Lcg g{12345};
    in.tenor.resize(n); in.m0.resize(n); in.bucket.resize(n); in.c0.resize(n);
    for (int i = 0; i < n; i++) {
        in.tenor[i] = TENORS[i % 5];
        in.m0[i] = 1 + (int)(g.u() * in.tenor[i]);
        in.c0[i] = 0.02 + 0.04 * g.u();
        in.bucket[i] = (i / 5) % 4;
    }
    in.w = 1.0 / n;
    const double sq3 = std::sqrt(3.0), sq12 = std::sqrt(1.0 / 12.0);
    in.rates.assign(s, std::vector<double>(t + 1));
    for (int p = 0; p < s; p++) {
        double r = 0.03;
        in.rates[p][0] = r;
        for (int k = 1; k <= t; k++) {
            double u1 = g.u(), u2 = g.u(), u3 = g.u(), u4 = g.u();
            double z = (u1 + u2 + u3 + u4 - 2.0) * sq3;
            r = r + 0.05 * (0.03 - r) / 12.0 + 0.01 * sq12 * z;
            in.rates[p][k] = r;
        }
    }
    const double l0 = 0.006 * n * 1000.0;
    for (int k = 0; k <= t; k++) in.liab.push_back(l0 / (1.0 + k / 120.0));
    for (int k = 0; k <= KMAX; k++) in.shape.push_back(0.01 * k / (k + 60.0));
    return in;
}

static void run_scenario(const Inputs& in, const std::vector<double>& rate, int T,
                         double* out_mv, double* out_cash) {
    const int n = (int)in.m0.size();
    std::vector<int> m(in.m0);
    std::vector<double> c(in.c0), units(n, 1000.0), v(n, 0.0);
    double cash = 0.0;
    std::vector<double> dfbuf(4 * (KMAX + 1));
    for (int t = 1; t <= T; t++) {
        const double r = rate[t];
        for (int b = 0; b < 4; b++)
            for (int k = 0; k <= KMAX; k++)
                dfbuf[b * (KMAX + 1) + k] = std::exp(-(r + in.shape[k] + SPR[b]) * (k / 12.0));
        for (int i = 0; i < n; i++) {
            m[i] -= 1;
            const int mi = m[i];
            if (mi % 6 == 0) cash += units[i] * c[i] * 0.5;
            if (mi == 0) {
                cash += units[i];
                units[i] = 0.0;
                const int ten = in.tenor[i];
                const double* d = &dfbuf[in.bucket[i] * (KMAX + 1)];
                double a = 0.0;
                for (int k = 6; k <= ten; k += 6) a += d[k];
                c[i] = 2.0 * (1.0 - d[ten]) / a;
                m[i] = ten;
            }
        }
        cash -= in.liab[t];
        double mv = 0.0;
        for (int i = 0; i < n; i++) {
            const double* d = &dfbuf[in.bucket[i] * (KMAX + 1)];
            const int mi = m[i];
            double a = 0.0;
            for (int k = mi; k > 0; k -= 6) a += d[k];
            v[i] = c[i] * 0.5 * a + d[mi];
            mv += units[i] * v[i];
        }
        const double excess = cash - 0.02 * (mv + cash);
        if (excess > 0.0) {
            for (int i = 0; i < n; i++) units[i] += excess * in.w / v[i];
            cash -= excess;
            mv += excess;
        } else if (excess < 0.0 && mv > 0.0) {
            const double f = std::fmin(1.0, -excess / mv);
            for (int i = 0; i < n; i++) units[i] *= 1.0 - f;
            cash += f * mv;
            mv -= f * mv;
        }
        out_mv[t - 1] = mv;
        out_cash[t - 1] = cash;
    }
}

int main(int argc, char** argv) {
    const int n = atoi(argv[1]), s = atoi(argv[2]), T = atoi(argv[3]), threads = atoi(argv[4]);
    Inputs in = make_inputs(n, s, T);
    std::vector<double> mv((size_t)s * T), cash((size_t)s * T);
    omp_set_num_threads(threads);
    auto t0 = std::chrono::steady_clock::now();
    #pragma omp parallel for schedule(dynamic)
    for (int p = 0; p < s; p++)
        run_scenario(in, in.rates[p], T, &mv[(size_t)p * T], &cash[(size_t)p * T]);
    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    double chk = 0.0;
    for (size_t i = 0; i < (size_t)s * T; i++) chk += mv[i] + cash[i];
    printf("cpp N=%d S=%d T=%d threads=%d compute_s=%.4f checksum=%.17g\n", n, s, T, threads, dt, chk);
    if (argc > 5) {
        FILE* fh = fopen(argv[5], "wb");
        fwrite(mv.data(), 8, mv.size(), fh);
        fwrite(cash.data(), 8, cash.size(), fh);
        fclose(fh);
    }
    return 0;
}
