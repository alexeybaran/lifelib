# Declarations of loanlib.engine for Cython (cimported by behaviour and fused).
cdef double note_rate(long long kind, double cpn0, double margin, long long rfreq,
                      double floor_, double cap, long long a_prev, double idx_prev,
                      double prev) noexcept nogil
cdef double sched_frac(double rate, long long n_rem, long long a, long long io) noexcept nogil
cdef long long last_month(long long v0, long long term, long long age0, long long lag,
                          long long nw) noexcept nogil
cpdef void amortise(long long[::1] kind, double[::1] cpn0, double[::1] margin,
                    long long[::1] rfreq, double[::1] floor_, double[::1] cap,
                    long long[::1] term, long long[::1] age0, long long[::1] io,
                    double[::1] sfee, long long[::1] v0s, long long[::1] coh,
                    double[::1] bal0, double[::1] rate0, double[:, ::1] pend0,
                    double[:, :, ::1] smm, long long[::1] gp, long long[::1] offp,
                    double[:, :, ::1] mdr, long long[::1] gd, long long[::1] offd,
                    double[::1] sev, int lag, double[:, ::1] idx,
                    double[:, :, :, ::1] rows, long long[::1] save_v,
                    double[:, :, ::1] est, double[:, ::1] ftab, long long[::1] fg)
cpdef void rate_path(long long[::1] kind, double[::1] cpn0, double[::1] margin,
                     long long[::1] rfreq, double[::1] floor_, double[::1] cap,
                     long long[::1] term, long long[::1] age0, long long[::1] v0s,
                     double[::1] rate0, int lag, double[::1] idx, double[:, ::1] out)
cpdef void frac_table(double[::1] rates, double[:, ::1] out)
