target datalayout = "e-i64:64-i128:128-v16:16-v32:32-n16:32:64"
target triple = "nvptx64-nvidia-cuda"
declare double @__nv_pow(double, double)
declare float @__nv_powf(float, float)
declare double @__nv_expm1(double)
declare float @__nv_expm1f(float)
declare double @__nv_log1p(double)
declare float @__nv_log1pf(float)
define double @t_pow(double %a, double %b) {
 %r = call double @__nv_pow(double %a, double %b)
 ret double %r
}
define float @t_powf(float %a, float %b) {
 %r = call float @__nv_powf(float %a, float %b)
 ret float %r
}
define double @t_expm1(double %a) {
 %r = call double @__nv_expm1(double %a)
 ret double %r
}
define float @t_expm1f(float %a) {
 %r = call float @__nv_expm1f(float %a)
 ret float %r
}
define double @t_log1p(double %a) {
 %r = call double @__nv_log1p(double %a)
 ret double %r
}
define float @t_log1pf(float %a) {
 %r = call float @__nv_log1pf(float %a)
 ret float %r
}
