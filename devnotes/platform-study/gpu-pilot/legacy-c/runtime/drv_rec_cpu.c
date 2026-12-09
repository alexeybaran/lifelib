/* recursive driver (hand-written, model independent): for each policy, a new cache generation, then every
 * result quantity requested month by month (t = 0, 1, ...), each request recursing on demand through the
 * generated memoised Cell functions. */
/*@INCLUDE drv_cpu_head.h@*/
/*@INCLUDE pyrt.h@*/
/*@GENERATED recursive.h@*/

PILOT_EXPORT int pilot_nq(void) { return PILOT_NQ; }
PILOT_EXPORT int pilot_book_bytes(void) { return (int)sizeof(Book); }
PILOT_EXPORT long long pilot_ctx_bytes(i64 T) { return (long long)ctx_bytes(T); }

PILOT_EXPORT int pilot_run(const Book* B, i64 n0, i64 n1, i64 T, double* totals, double* perpol, i64* errinfo) {
    Ctx c;
    size_t nb = ctx_bytes(T);
    char* mem = (char*)calloc(1, nb);
    if (!mem) return -1;
    ctx_bind(&c, mem, T);
    c.B = B; c.gen = 0;
    double out[PILOT_NQ];
    for (i64 n = n0; n < n1; ++n) {
        c.gen += 1; c.n = n; c.err = 0; c.err_cell = 0;
        i64 L = c.err ? 0 : rec_horizon(&c);
        if (c.err) L = 0;
        if (L > T) { c.err |= ERR_HORIZON; L = T; }
        double* pp = perpol ? perpol + (n - n0) * PILOT_NQ * T : 0;
        for (i64 t = 0; t < L; ++t) {
            rec_month(&c, t, out);
            for (int q = 0; q < PILOT_NQ; ++q) totals[q * T + t] += out[q];
            if (pp) for (int q = 0; q < PILOT_NQ; ++q) pp[q * T + t] = out[q];
        }
        if (c.err) {
            errinfo[0] += 1; errinfo[1] |= c.err;
            if (errinfo[2] < 0) { errinfo[2] = n; errinfo[3] = c.err_cell; }
        }
    }
    free(mem);
    return 0;
}
