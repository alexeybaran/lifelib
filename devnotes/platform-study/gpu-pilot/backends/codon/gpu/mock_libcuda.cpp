// Codon back end, a CPU stand-in for libcuda.so.1 (hand-written; for gpu-check-cpu only, never installed).
// It implements the driver-API calls that gpu.codon makes, on host memory, and runs a launch of pilot_kernel or
// pilot_reduce by unpacking cuLaunchKernel's parameter array into the CPU shim's functions (MOCK_SHIM = shim.so).
// So the Codon host's GPU path (dlopen of the driver, context, module load, allocation, copies, memset, launch
// parameter packing, chunking, synchronisation, copy-back) runs end to end without a GPU. It checks the launch
// geometry (block 128 for the kernel; grid * block covering the chunk and the Q*T totals) and fails loudly otherwise.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
typedef long long i64;
typedef int CUresult;
typedef unsigned long long CUdeviceptr;
#define EXPORT extern "C" __attribute__((visibility("default")))

static void* shim = nullptr;
typedef int (*kfn)(const void*, i64, int, int, double*, double*, i64*, i64*, const i64*, i64*);
typedef int (*rfn)(const double*, int, int, double*);
typedef int (*nqfn)();
static kfn K; static rfn R; static nqfn NQ;
static int launches = 0;

static void die(const char* m) { fprintf(stderr, "mock libcuda: %s\n", m); exit(3); }

EXPORT CUresult cuInit(unsigned) { return 0; }
EXPORT CUresult cuDeviceGet(int* d, int ord) { *d = ord; return 0; }
EXPORT CUresult cuDeviceGetName(char* n, int len, int) { snprintf(n, len, "mock-libcuda (CPU shim)"); return 0; }
EXPORT CUresult cuDevicePrimaryCtxRetain(void** c, int) { *c = (void*)0x1; return 0; }
EXPORT CUresult cuCtxSetCurrent(void*) { return 0; }
EXPORT CUresult cuModuleLoadData(void** m, const void* image) {
    if (!image || (strstr((const char*)image, ".entry pilot_kernel") == nullptr &&
                   strstr((const char*)image, ".entry dv01_items") == nullptr)) die("module image is not the pilot PTX");
    const char* p = getenv("MOCK_SHIM");
    if (!p) die("MOCK_SHIM not set");
    shim = dlopen(p, RTLD_NOW);
    if (!shim) die(dlerror());
    K = (kfn)dlsym(shim, "shim_kernel"); R = (rfn)dlsym(shim, "shim_reduce"); NQ = (nqfn)dlsym(shim, "shim_nq");
    if (!K && !dlsym(shim, "shim_dv01_items")) die("MOCK_SHIM has no kernels");
    *m = (void*)0x2;
    return 0;
}
typedef int (*gfn)(void**, unsigned, unsigned);
EXPORT CUresult cuModuleGetFunction(void** f, void*, const char* name) {
    if (!strcmp(name, "pilot_kernel")) *f = (void*)0x10;
    else if (!strcmp(name, "pilot_reduce")) *f = (void*)0x20;
    else {   // other kernels (DV01): the shim's entry point shim_<name>(args, grid, block)
        char b[256]; snprintf(b, sizeof b, "shim_%s", name);
        void* g = dlsym(shim, b);
        if (!g) return 500;   // CUDA_ERROR_NOT_FOUND
        *f = g;
    }
    return 0;
}
EXPORT CUresult cuMemAlloc_v2(CUdeviceptr* p, size_t n) { void* x = calloc(1, n + 16); *p = (CUdeviceptr)x; return x ? 0 : 2; }
EXPORT CUresult cuMemFree_v2(CUdeviceptr p) { free((void*)p); return 0; }
EXPORT CUresult cuMemcpyHtoD_v2(CUdeviceptr d, const void* s, size_t n) { memcpy((void*)d, s, n); return 0; }
EXPORT CUresult cuMemcpyDtoH_v2(void* d, CUdeviceptr s, size_t n) { memcpy(d, (void*)s, n); return 0; }
EXPORT CUresult cuMemsetD8_v2(CUdeviceptr d, unsigned char v, size_t n) { memset((void*)d, v, n); return 0; }
EXPORT CUresult cuCtxSynchronize() { return 0; }
EXPORT CUresult cuLaunchKernel(void* f, unsigned gx, unsigned gy, unsigned gz, unsigned bx, unsigned by, unsigned bz,
                               unsigned smem, void* stream, void** args, void** extra) {
    ++launches;
    if (gy != 1 || gz != 1 || by != 1 || bz != 1 || extra) die("unexpected launch shape");
    if (f == (void*)0x10) {
        const void* B = *(void**)args[0];
        i64 n0 = *(i64*)args[1];
        int count = *(int*)args[2], T = *(int*)args[3];
        double* partials = *(double**)args[4];
        double* perpol = *(double**)args[5];
        i64* disc = *(i64**)args[6];
        i64* errinfo = *(i64**)args[7];
        const i64* perm = *(i64**)args[8];
        i64* lens = *(i64**)args[9];
        if (bx != 128) die("pilot_kernel block is not 128");
        if ((i64)gx * 128 < count || (i64)(gx - 1) * 128 >= count) die("pilot_kernel grid does not match the chunk");
        return K(B, n0, count, T, partials, perpol, disc, errinfo, perm, lens);
    }
    if (f == (void*)0x20) {
        const double* partials = *(double**)args[0];
        int nblocks = *(int*)args[1], T = *(int*)args[2];
        double* totals = *(double**)args[3];
        if ((i64)gx * bx < (i64)NQ() * T) die("pilot_reduce grid does not cover Q*T");
        return R(partials, nblocks, T, totals);
    }
    if (f == (void*)0x20 || f == (void*)0x10) die("unreachable");
    if (bx == 0 || gx == 0) die("empty launch");
    return ((gfn)f)(args, gx, bx);
}
