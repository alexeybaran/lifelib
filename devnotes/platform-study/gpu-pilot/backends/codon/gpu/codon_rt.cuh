// Codon back end additions to py.cuh (hand-written): round(x, n) with the platform's own arithmetic, as the
// Codon loop form computes it (owner's rule: no exact decimal emulation, no FMA): x * 10^n rounded to the
// nearest integer, ties to even, divided by 10^n, in binary64.
#ifndef CODON_RT_CUH
#define CODON_RT_CUH
PILOT_DEV double RoundNdc(double x, i64 n, int& err) {
    if (x != x || x - x != 0.0) return x;
    if (n < 0) { err |= Py::ERR_ROUND; return x; }
    if (n > 22) return x;
    double P = 1.0;
    for (i64 k = 0; k < n; ++k) P *= 10.0;
    double p = x * P;
    double f = floor(p), d = p - f;
    if (d > 0.5 || (d == 0.5 && fmod(f, 2.0) != 0.0)) f += 1.0;
    return f / P;
}
#endif
