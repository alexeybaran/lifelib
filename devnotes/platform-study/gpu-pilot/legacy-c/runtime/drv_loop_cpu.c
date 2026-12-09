/* loop_cpu driver (hand-written, model independent): one policy at a time, a loop over its months calling the
 * generated pol_month; totals are added per month in policy order. Threads are run by the caller, each on its
 * own range of policies and its own totals. */
/*@INCLUDE drv_cpu_head.h@*/
/*@INCLUDE pyrt.h@*/
/*@GENERATED kernel_body.h@*/

PILOT_EXPORT int pilot_nq(void) { return PILOT_NQ; }
PILOT_EXPORT int pilot_book_bytes(void) { return (int)sizeof(Book); }
PILOT_EXPORT int pilot_state_bytes(void) { return (int)sizeof(State); }

/* the horizon (projection length) of each policy, -1 when its constants raise */
PILOT_EXPORT int pilot_horizons(const Book* B, i64 n0, i64 n1, i64* out) {
    State s;
    for (i64 n = n0; n < n1; ++n) { i64 L = pol_init(B, n, &s); out[n - n0] = s.err ? -1 : L; }
    return 0;
}

/* errinfo: [0] policies with an error, [1] OR of error bits, [2] first such policy, [3] its first raising Cell */
PILOT_EXPORT int pilot_run(const Book* B, i64 n0, i64 n1, i64 T, double* totals, double* perpol, i64* errinfo) {
    State s;
    double out[PILOT_NQ];
    for (i64 n = n0; n < n1; ++n) {
        i64 L = pol_init(B, n, &s);
        if (L > T) { s.err |= ERR_HORIZON; L = T; }
        double* pp = perpol ? perpol + (n - n0) * PILOT_NQ * T : 0;
        for (i64 t = 0; t < L; ++t) {
            pol_month(B, n, &s, t, out);
            for (int q = 0; q < PILOT_NQ; ++q) totals[q * T + t] += out[q];
            if (pp) for (int q = 0; q < PILOT_NQ; ++q) pp[q * T + t] = out[q];
        }
        if (s.err) {
            errinfo[0] += 1; errinfo[1] |= s.err;
            if (errinfo[2] < 0) { errinfo[2] = n; errinfo[3] = s.err_cell; }
        }
    }
    return 0;
}
