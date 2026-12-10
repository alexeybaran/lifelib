#include <math.h>
#include <fenv.h>
#include <string.h>
#include <stdint.h>
/* CPU stand-ins for the NVVM intrinsics libdevice's pow/expm1/log1p use (non-FTZ path: __CUDA_FTZ = 0) */
static float ftz(float x){ return (fabsf(x) < 1.17549435e-38f) ? copysignf(0.0f, x) : x; }
int __nvvm_reflect(const char *s){ if (!strcmp(s,"__CUDA_ARCH")) return 860; return 0; }
double nvx_add_rn_d(double a,double b){return a+b;}
float nvx_add_rn_f(float a,float b){return a+b;}
float nvx_add_rn_ftz_f(float a,float b){return ftz(ftz(a)+ftz(b));}
float nvx_add_rz_f(float a,float b){ volatile float r; fesetround(FE_TOWARDZERO); r=a+b; fesetround(FE_TONEAREST); return r;}
float nvx_add_rz_ftz_f(float a,float b){ return ftz(nvx_add_rz_f(ftz(a),ftz(b))); }
int nvx_d2i_hi(double x){ uint64_t u; memcpy(&u,&x,8); return (int)(u>>32);}
int nvx_d2i_lo(double x){ uint64_t u; memcpy(&u,&x,8); return (int)(uint32_t)u;}
double nvx_lohi_i2d(int lo,int hi){ uint64_t u=((uint64_t)(uint32_t)hi<<32)|(uint32_t)lo; double x; memcpy(&x,&u,8); return x;}
int nvx_f2i_rz(float x){ return (int)x; }
int nvx_f2i_rz_ftz(float x){ return (int)ftz(x); }
double nvx_fabs_d(double x){return fabs(x);}
float nvx_fabs_f(float x){return fabsf(x);}
float nvx_fabs_ftz_f(float x){return fabsf(ftz(x));}
float nvx_floor_f(float x){return floorf(x);}
float nvx_floor_ftz_f(float x){return floorf(ftz(x));}
double nvx_fma_rn_d(double a,double b,double c){return fma(a,b,c);}
float nvx_fma_rn_f(float a,float b,float c){return fmaf(a,b,c);}
float nvx_fma_rn_ftz_f(float a,float b,float c){return ftz(fmaf(ftz(a),ftz(b),ftz(c)));}
double nvx_mul_rn_d(double a,double b){return a*b;}
float nvx_mul_rn_f(float a,float b){return a*b;}
float nvx_mul_rn_ftz_f(float a,float b){return ftz(ftz(a)*ftz(b));}
double nvx_rcp_approx_ftz_d(double x){return 1.0/x;}   /* the device's approximation is a seed, refined after */
float nvx_round_f(float x){return rintf(x);}
double nvx_trunc_d(double x){return trunc(x);}
float nvx_trunc_f(float x){return truncf(x);}
float nvx_rcp_approx_ftz_f(float x){return ftz(1.0f/ftz(x));}
