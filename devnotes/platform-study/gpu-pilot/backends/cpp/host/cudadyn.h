// NVIDIA's own C interfaces, loaded at run time with dlopen: NVRTC (compile CUDA C++), nvJitLink (PTX -> cubin,
// for the no-GPU check) and the CUDA driver API (load, launch, copy). Loading at run time keeps the program free
// of a link-time CUDA dependency: the CPU loop form runs where no CUDA library exists, and the GPU commands say
// which library is missing. Prototypes as in nvrtc.h, nvJitLink.h and cuda.h (no headers needed).
#pragma once
#include <dlfcn.h>
#include <cstdlib>
#include <stdexcept>
#include <string>
#include <vector>

namespace cudadyn {

inline std::vector<std::string> lib_dirs() {
    std::vector<std::string> d;
    if (const char* e = std::getenv("PILOT_CUDA_LIBS")) {
        std::string s(e);
        size_t a = 0;
        while (a <= s.size()) {
            size_t b = s.find(':', a);
            if (b == std::string::npos) b = s.size();
            if (b > a) d.push_back(s.substr(a, b - a));
            a = b + 1;
        }
    }
    return d;
}

inline void* open_lib(const std::vector<std::string>& names, int mode = RTLD_NOW | RTLD_GLOBAL) {
    std::string tried;
    for (auto& dir : lib_dirs())
        for (auto& n : names) {
            void* h = dlopen((dir + "/" + n).c_str(), mode);
            if (h) return h;
            tried += dir + "/" + n + " ";
        }
    for (auto& n : names) {
        void* h = dlopen(n.c_str(), mode);
        if (h) return h;
        tried += n + " ";
    }
    throw std::runtime_error("cannot load " + names[0] + " (tried " + tried + "; set PILOT_CUDA_LIBS or run setup.sh)");
}

template <class T> T sym(void* h, const char* name) {
    void* p = dlsym(h, name);
    if (!p) throw std::runtime_error(std::string("missing symbol ") + name);
    return reinterpret_cast<T>(p);
}

// ---- NVRTC ----------------------------------------------------------------------------------------------------
struct Nvrtc {
    typedef void* Prog;
    int (*CreateProgram)(Prog*, const char*, const char*, int, const char* const*, const char* const*);
    int (*CompileProgram)(Prog, int, const char* const*);
    int (*GetProgramLogSize)(Prog, size_t*);
    int (*GetProgramLog)(Prog, char*);
    int (*GetPTXSize)(Prog, size_t*);
    int (*GetPTX)(Prog, char*);
    int (*GetCUBINSize)(Prog, size_t*);
    int (*GetCUBIN)(Prog, char*);
    int (*DestroyProgram)(Prog*);
    int (*Version)(int*, int*);
    std::string version;
    Nvrtc() {
        // NVRTC opens its builtins library by name: load it first, globally, from the same place
        try { open_lib({"libnvrtc-builtins.so.13.0", "libnvrtc-builtins.so.13", "libnvrtc-builtins.so"}); } catch (...) {}
        void* h = open_lib({"libnvrtc.so.13", "libnvrtc.so.12", "libnvrtc.so"});
        CreateProgram = sym<decltype(CreateProgram)>(h, "nvrtcCreateProgram");
        CompileProgram = sym<decltype(CompileProgram)>(h, "nvrtcCompileProgram");
        GetProgramLogSize = sym<decltype(GetProgramLogSize)>(h, "nvrtcGetProgramLogSize");
        GetProgramLog = sym<decltype(GetProgramLog)>(h, "nvrtcGetProgramLog");
        GetPTXSize = sym<decltype(GetPTXSize)>(h, "nvrtcGetPTXSize");
        GetPTX = sym<decltype(GetPTX)>(h, "nvrtcGetPTX");
        GetCUBINSize = sym<decltype(GetCUBINSize)>(h, "nvrtcGetCUBINSize");
        GetCUBIN = sym<decltype(GetCUBIN)>(h, "nvrtcGetCUBIN");
        DestroyProgram = sym<decltype(DestroyProgram)>(h, "nvrtcDestroyProgram");
        Version = sym<decltype(Version)>(h, "nvrtcVersion");
        int a = 0, b = 0;
        Version(&a, &b);
        version = std::to_string(a) + "." + std::to_string(b);
    }
    // Compile; cubin = true gives SASS for a real sm_XX architecture, false gives PTX.
    std::string compile(const std::string& src, const std::vector<std::string>& opts, bool cubin, std::string& log) {
        Prog p = nullptr;
        if (int rc = CreateProgram(&p, src.c_str(), "kernel.cu", 0, nullptr, nullptr))
            throw std::runtime_error("nvrtcCreateProgram " + std::to_string(rc));
        std::vector<const char*> o;
        for (auto& s : opts) o.push_back(s.c_str());
        int rc = CompileProgram(p, (int)o.size(), o.data());
        size_t n = 0;
        GetProgramLogSize(p, &n);
        log.assign(n, '\0');
        if (n) GetProgramLog(p, &log[0]);
        if (rc) {
            DestroyProgram(&p);
            throw std::runtime_error("NVRTC compile failed (" + std::to_string(rc) + "): " +
                                     log.substr(log.size() > 3000 ? log.size() - 3000 : 0));
        }
        std::string out;
        if (cubin) { GetCUBINSize(p, &n); out.assign(n, '\0'); GetCUBIN(p, &out[0]); }
        else { GetPTXSize(p, &n); out.assign(n, '\0'); GetPTX(p, &out[0]); }
        DestroyProgram(&p);
        while (!out.empty() && out.back() == '\0') out.pop_back();
        return out;
    }
};

// ---- nvJitLink (only for the no-GPU check: registers, stack and spills of the sm_86 cubin) ---------------------
struct JitLink {
    typedef void* H;
    int (*Create)(H*, unsigned, const char**);
    int (*AddData)(H, int, const void*, size_t, const char*);
    int (*Complete)(H);
    int (*GetLinkedCubinSize)(H, size_t*);
    int (*GetErrorLogSize)(H, size_t*);
    int (*GetErrorLog)(H, char*);
    int (*GetInfoLogSize)(H, size_t*);
    int (*GetInfoLog)(H, char*);
    int (*Destroy)(H*);
    JitLink() {
        void* h = open_lib({"libnvJitLink.so.13", "libnvJitLink.so.12", "libnvJitLink.so"});
        Create = sym<decltype(Create)>(h, "nvJitLinkCreate");
        AddData = sym<decltype(AddData)>(h, "nvJitLinkAddData");
        Complete = sym<decltype(Complete)>(h, "nvJitLinkComplete");
        GetLinkedCubinSize = sym<decltype(GetLinkedCubinSize)>(h, "nvJitLinkGetLinkedCubinSize");
        GetErrorLogSize = sym<decltype(GetErrorLogSize)>(h, "nvJitLinkGetErrorLogSize");
        GetErrorLog = sym<decltype(GetErrorLog)>(h, "nvJitLinkGetErrorLog");
        GetInfoLogSize = sym<decltype(GetInfoLogSize)>(h, "nvJitLinkGetInfoLogSize");
        GetInfoLog = sym<decltype(GetInfoLog)>(h, "nvJitLinkGetInfoLog");
        Destroy = sym<decltype(Destroy)>(h, "nvJitLinkDestroy");
    }
    // returns the cubin size; info = ptxas's verbose log
    size_t link_ptx(const std::string& ptx, const std::string& arch, std::string& info) {
        H h = nullptr;
        std::string a = "-arch=" + arch;
        const char* opts[] = {a.c_str(), "-verbose"};
        if (int rc = Create(&h, 2, opts)) throw std::runtime_error("nvJitLinkCreate " + std::to_string(rc));
        int rc = AddData(h, 2 /* NVJITLINK_INPUT_PTX */, ptx.data(), ptx.size(), "kernel.ptx");
        if (!rc) rc = Complete(h);
        size_t n = 0;
        GetInfoLogSize(h, &n);
        info.assign(n + 1, '\0');
        GetInfoLog(h, &info[0]);
        size_t size = 0;
        std::string err;
        if (rc) {
            GetErrorLogSize(h, &n);
            err.assign(n + 1, '\0');
            GetErrorLog(h, &err[0]);
        } else GetLinkedCubinSize(h, &size);
        Destroy(&h);
        if (rc) throw std::runtime_error("nvJitLink failed (" + std::to_string(rc) + "): " + err);
        return size;
    }
};

// ---- CUDA driver API ----------------------------------------------------------------------------------------
typedef unsigned long long CUdeviceptr;
struct Driver {
    int (*Init)(unsigned);
    int (*DeviceGetCount)(int*);
    int (*DeviceGet)(int*, int);
    int (*DeviceGetName)(char*, int, int);
    int (*DeviceGetAttribute)(int*, int, int);
    int (*DevicePrimaryCtxRetain)(void**, int);
    int (*CtxSetCurrent)(void*);
    int (*ModuleLoadData)(void**, const void*);
    int (*ModuleGetFunction)(void**, void*, const char*);
    int (*MemAlloc)(CUdeviceptr*, size_t);
    int (*MemFree)(CUdeviceptr);
    int (*MemcpyHtoD)(CUdeviceptr, const void*, size_t);
    int (*MemcpyDtoH)(void*, CUdeviceptr, size_t);
    int (*MemsetD8)(CUdeviceptr, unsigned char, size_t);
    int (*LaunchKernel)(void*, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, void*, void**, void**);
    int (*CtxSynchronize)();
    int (*GetErrorString)(int, const char**);
    int (*DriverGetVersion)(int*);
    size_t allocated = 0, peak = 0;
    Driver() {
        void* h = open_lib({"libcuda.so.1", "libcuda.so"});
        Init = sym<decltype(Init)>(h, "cuInit");
        DeviceGetCount = sym<decltype(DeviceGetCount)>(h, "cuDeviceGetCount");
        DeviceGet = sym<decltype(DeviceGet)>(h, "cuDeviceGet");
        DeviceGetName = sym<decltype(DeviceGetName)>(h, "cuDeviceGetName");
        DeviceGetAttribute = sym<decltype(DeviceGetAttribute)>(h, "cuDeviceGetAttribute");
        DevicePrimaryCtxRetain = sym<decltype(DevicePrimaryCtxRetain)>(h, "cuDevicePrimaryCtxRetain");
        CtxSetCurrent = sym<decltype(CtxSetCurrent)>(h, "cuCtxSetCurrent");
        ModuleLoadData = sym<decltype(ModuleLoadData)>(h, "cuModuleLoadData");
        ModuleGetFunction = sym<decltype(ModuleGetFunction)>(h, "cuModuleGetFunction");
        MemAlloc = sym<decltype(MemAlloc)>(h, "cuMemAlloc_v2");
        MemFree = sym<decltype(MemFree)>(h, "cuMemFree_v2");
        MemcpyHtoD = sym<decltype(MemcpyHtoD)>(h, "cuMemcpyHtoD_v2");
        MemcpyDtoH = sym<decltype(MemcpyDtoH)>(h, "cuMemcpyDtoH_v2");
        MemsetD8 = sym<decltype(MemsetD8)>(h, "cuMemsetD8_v2");
        LaunchKernel = sym<decltype(LaunchKernel)>(h, "cuLaunchKernel");
        CtxSynchronize = sym<decltype(CtxSynchronize)>(h, "cuCtxSynchronize");
        GetErrorString = sym<decltype(GetErrorString)>(h, "cuGetErrorString");
        DriverGetVersion = sym<decltype(DriverGetVersion)>(h, "cuDriverGetVersion");
    }
    void check(int rc, const char* what) {
        if (!rc) return;
        const char* s = nullptr;
        GetErrorString(rc, &s);
        throw std::runtime_error(std::string(what) + ": CUDA error " + std::to_string(rc) + " " + (s ? s : ""));
    }
    CUdeviceptr alloc(size_t n) {
        CUdeviceptr p = 0;
        check(MemAlloc(&p, n ? n : 8), "cuMemAlloc");
        allocated += n;
        if (allocated > peak) peak = allocated;
        return p;
    }
    CUdeviceptr upload(const void* h, size_t n) {
        CUdeviceptr p = alloc(n);
        check(MemcpyHtoD(p, h, n), "cuMemcpyHtoD");
        return p;
    }
    void zero(CUdeviceptr p, size_t n) { check(MemsetD8(p, 0, n), "cuMemsetD8"); }
    void launch(void* f, unsigned grid, unsigned block, void** args) {
        check(LaunchKernel(f, grid, 1, 1, block, 1, 1, 0, nullptr, args, nullptr), "cuLaunchKernel");
    }
    void sync() { check(CtxSynchronize(), "cuCtxSynchronize"); }
};

}  // namespace cudadyn
