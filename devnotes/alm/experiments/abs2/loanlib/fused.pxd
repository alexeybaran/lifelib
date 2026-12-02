# Declarations of loanlib.fused for Cython.
cpdef void project_std(long long[::1] kind, double[::1] cpn0, double[::1] margin,
                       long long[::1] rfreq, double[::1] floor_, double[::1] cap,
                       long long[::1] term, long long[::1] age0, long long[::1] io,
                       double[::1] sfee, double[::1] fico, double[::1] ltv,
                       long long[::1] v0s, long long[::1] coh, double[::1] bal0,
                       double[::1] rate0, double[::1] cum0, double[:, ::1] pend0,
                       double[:, ::1] mr, double[:, ::1] idx, double[::1] cp, double[::1] cd,
                       double[::1] cs, int lag, double[:, :, :, ::1] rows,
                       long long[::1] save_v, double[:, :, ::1] est, double[:, ::1] bst,
                       long long[::1] same)
