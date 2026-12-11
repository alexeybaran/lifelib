// Micro-benchmark (laptop .NET diagnostic, step 2), the C++ side: the same 100 million calls, built with the C/C++
// back end's flags (backends/cpp/run.sh CXXFLAGS) and calling the maths as its binary does (pyrt.h): pow through
// __pow_finite@GLIBC_2.15 (dlvsym), expm1 and log1p directly; plain pow too. Best of 5; the sums must equal .NET's.
#include <cmath>
#include <chrono>
#include <cstdio>
#include <vector>
#include <dlfcn.h>
static const long N = 100000000; static const int MASK = 4095;
static std::vector<double> load(const char* d, const char* f) {
    char p[4096]; snprintf(p, sizeof p, "%s/%s", d, f);
    FILE* fp = fopen(p, "rb"); std::vector<double> a; double v;
    while (fread(&v, 8, 1, fp) == 1) a.push_back(v);
    fclose(fp);
    std::vector<double> r(MASK + 1); for (int i = 0; i <= MASK; i++) r[i] = a[i % a.size()];
    return r;
}
typedef double (*pow_fn)(double, double);
template <class F> static void timeit(const char* name, F f) {
    f(); double best = 1e9, s = 0;
    for (int r = 0; r < 5; r++) {
        auto t0 = std::chrono::steady_clock::now(); s = f();
        best = std::min(best, std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());
    }
    printf("%s\t%.4f\t%.2f\t%.17g\n", name, best, best / N * 1e9, s);
}
int main(int argc, char** argv) {
    auto px = load(argv[1], "pow_x.bin"), py = load(argv[1], "pow_y.bin"), ex = load(argv[1], "expm1.bin"), lx = load(argv[1], "log1p.bin");
    pow_fn pf = (pow_fn)dlvsym(RTLD_DEFAULT, "__pow_finite", "GLIBC_2.15");
    volatile pow_fn pv = pf ? pf : (pow_fn)&pow;   // the back end's pilot_pow_core: a pointer resolved at start-up
    pow_fn pc = pv;
    printf("# g++ %s; flags: %s\n", __VERSION__, CXXF);
    printf("form\tbest_s\tns_per_call\tsum\n");
    timeit("loop only (no call)\t", [&] { double s = 0; for (long i = 0; i < N; i++) s += ex[i & MASK]; return s; });
    timeit("pow\tC++ __pow_finite@GLIBC_2.15 pointer (the back end's route)", [&] { double s = 0; for (long i = 0; i < N; i++) s += pc(px[i & MASK], py[i & MASK]); return s; });
    timeit("pow\tC++ pow (pow@@GLIBC_2.29)", [&] { double s = 0; for (long i = 0; i < N; i++) s += pow(px[i & MASK], py[i & MASK]); return s; });
    timeit("expm1\tC++ expm1", [&] { double s = 0; for (long i = 0; i < N; i++) s += expm1(ex[i & MASK]); return s; });
    timeit("log1p\tC++ log1p", [&] { double s = 0; for (long i = 0; i < N; i++) s += log1p(lx[i & MASK]); return s; });
    return 0;
}
