"""Small binding to the Codon v0.20.8 public C JIT interface."""
import ctypes
import json
import os
import time
import sysconfig
from pathlib import Path


class Result(ctypes.Structure):
    _fields_ = [("result", ctypes.c_void_p), ("error", ctypes.c_char_p)]


class JIT:
    def __init__(self, compiler, filename, *, debug=False):
        libdir = compiler.parent.parent / "lib/codon"
        self.filename = os.fsencode(filename)
        os.environ.setdefault("CODON_PATH", str(libdir / "stdlib"))
        libpython = Path(sysconfig.get_config_var("LIBDIR")) / sysconfig.get_config_var("INSTSONAME")
        os.environ.setdefault("CODON_PYTHON", str(libpython))
        # Keep the GIL when invoking a compiled wrapper that converts Python arguments.
        self.library = ctypes.PyDLL(str(libdir / "libcodonc.so"), mode=ctypes.RTLD_GLOBAL)
        self.library.jit_execute_python.argtypes = [
            ctypes.c_void_p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_char_p), ctypes.c_size_t,
            ctypes.c_char_p, ctypes.POINTER(ctypes.c_char_p), ctypes.c_size_t, ctypes.py_object, ctypes.c_uint8,
        ]
        self.library.jit_execute_python.restype = Result
        self.library.jit_init_with_options.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        self.library.jit_init_with_options.restype = Result
        self.library.jit_exit.argtypes = [ctypes.c_void_p]
        self.library.jit_exit.restype = None
        self.library.jit_execute_safe.argtypes = [
            ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int32, ctypes.c_uint8,
        ]
        self.library.jit_execute_safe.restype = Result
        settings = json.dumps({"debug": debug}).encode()
        result = self.library.jit_init_with_options(b"lifelib-actuarial", settings)
        self.handle = result.result
        if not self.handle:
            message = result.error.decode(errors="replace") if result.error else "Cannot initialize Codon JIT"
            raise RuntimeError(message)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.library.jit_exit(self.handle)
        self.handle = None

    def execute(self, source: str) -> float:
        start = time.perf_counter()
        result = self.library.jit_execute_safe(self.handle, source.encode(), self.filename, 1, 0)
        if result.error:
            raise RuntimeError(result.error.decode(errors="replace"))
        return time.perf_counter() - start


    def call(self, name, types, *args):
        if len(types) != len(args):
            raise ValueError(f"{name} expects {len(types)} arguments")
        signature = (ctypes.c_char_p * len(types))(*(t.encode() for t in types))
        result = self.library.jit_execute_python(
            self.handle, name.encode(), signature, len(types), b"", None, 0, args, 0,
        )
        if result.error:
            raise RuntimeError(result.error.decode(errors="replace"))
        if not result.result:
            raise RuntimeError(f"No result from {name}")
        answer = ctypes.cast(result.result, ctypes.py_object).value
        ctypes.pythonapi.Py_DecRef(ctypes.py_object(answer))
        return answer
