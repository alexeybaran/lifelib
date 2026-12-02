# Declarations of loanlib.behaviour for Cython (cimported by fused).
cdef double monthly(double annual) noexcept nogil
cdef double std_cpr(long long a, double inc, double bfac, double turnover, double ramp,
                    double refi_max, double refi_mid, double refi_slope,
                    double cpr_cap) noexcept nogil
cdef double std_hazard(double fico, double ltv, double cdr_base, double fico_ref,
                       double fico_scale, double ltv_ref) noexcept nogil
cdef double std_cdr(long long a, double hazard, long long io, double age_peak,
                    double age_decline, double age_span, double age_floor, double io_shock,
                    double io_shock_m, double cdr_cap) noexcept nogil
cdef double std_sev(double ltv, double sev_a, double sev_b, double sev_pivot, double sev_min,
                    double sev_max) noexcept nogil
cpdef void fill_prepay(long long[::1] kind, double[::1] cpn0, double[::1] margin,
                       long long[::1] rfreq, double[::1] floor_, double[::1] cap,
                       long long[::1] term, long long[::1] age0, long long[::1] v0s,
                       double[::1] rate0, double[::1] cum0, double[:, ::1] mr,
                       double[:, ::1] idx, double[::1] cp, int lag, double[:, :, ::1] out,
                       long long[::1] save_v, double[:, ::1] bst)
cpdef void fill_default(double[::1] fico, double[::1] ltv, long long[::1] io,
                        long long[::1] term, long long[::1] age0, long long[::1] v0s,
                        double[::1] cd, double[:, ::1] out)
cpdef void fill_severity(double[::1] ltv, double[::1] cs, double[::1] out)
cpdef void cum_path(long long[::1] kind, double[::1] cpn0, double[::1] margin,
                    long long[::1] rfreq, double[::1] floor_, double[::1] cap,
                    long long[::1] term, long long[::1] age0, long long[::1] v0s,
                    double[::1] rate0, double[::1] cum0, double[::1] mr, double[::1] idx,
                    double[:, ::1] out)
