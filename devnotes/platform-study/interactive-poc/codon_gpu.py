"""Generate native Codon kernels using the same lowered policy function as on CPU."""
from __future__ import annotations

import math
import os
from pathlib import Path
import re
import subprocess
import time

from poc import CODON_BACKEND, JULIA_BACKEND, ROOT, codon_command


def device_library():
    setting = os.environ.get("POC_LIBDEVICE")
    if setting:
        return Path(setting)
    return next((JULIA_BACKEND / ".depot/artifacts").glob("*/nvvm/libdevice/libdevice.10.bc"),
                Path("/usr/local/cuda/nvvm/libdevice/libdevice.10.bc"))


def compile_gpu(source, executable):
    command = [str(codon_command()), "build", "-release", "-exe", "-o", str(executable)]
    library = device_library()
    if library.is_file():
        command.append(f"--libdevice={library}")
    start = time.perf_counter()
    subprocess.run([*command, str(source)], check=True)
    return time.perf_counter() - start


def gpu_source(cpu_source, schedule, precision):
    """Use device pointers for the input book and preallocate typed policy state on device."""
    real = "float32" if precision == "f32" else "float"
    driver = (ROOT / "codon/gpu_driver.codon").read_text()
    driver = "SHIPPED_HORIZONS = " + repr(schedule["shipped_horizons"]) + "\n" + driver
    runtime = (CODON_BACKEND / "rt.codon").read_text()
    # Use the compiler's native floating-point power and the toolkit's libdevice functions.
    runtime = re.sub(r"def _pow_core\(.*?(?=def pow_f\()", "", runtime, flags=re.S)
    runtime = runtime.replace("POW_CORE(iv, iw)", "iv ** iw")
    # Standard expm1/log1p names map to libdevice in Codon's NVPTX pass.
    # Use Codon's intrinsic-backed floor, remainder and rint for both targets.
    runtime = re.sub(r"def _floor\(x\):.*?(?=def raise_)", """
def _floor(x):
    return x.__floor__()

def _fmod(a, b):
    return type(a)(math.fmod(float(a), float(b)))

""", runtime, flags=re.S)
    runtime = runtime.replace("c_rintf(x * p)", "(x * p)._rint()")
    runtime = runtime.replace("c_rintf(x)", "x._rint()")
    runtime = runtime.replace("c_rint(x)", "x._rint()")
    static, state_code = cpu_source.split("\nclass State:\n", 1)
    declarations, bodies = state_code.split("\n    def __init__", 1)
    bodies = bodies[bodies.index("\ndef f_"):]
    storage = {"int": 0, real: 0, "bool": 0}
    slots = {}
    for field in declarations.splitlines():
        field = field.strip()
        if not field:
            continue
        name, dtype = field.split(": ")
        if dtype.startswith("Ptr["):
            dtype = dtype[4:-1]
            size = next(c["ring_size"] for c in schedule["month"]["cells"] if "r_" + c["name"] == name)
        else:
            size = 1
        array = {"int": "ints", real: "reals", "bool": "flags"}[dtype]
        address = storage[dtype]
        slots[name] = f"(st.{array} + {address})" if field.endswith("]") else f"st.{array}[{address}]"
        storage[dtype] += size

    ranges = sorted((name for name in slots), key=len, reverse=True)
    rewrite = re.compile(r"\bst\.(" + "|".join(ranges) + r")\b")
    runtime = rewrite.sub(lambda m: slots[m[1]], runtime)
    bodies = rewrite.sub(lambda m: slots[m[1]], bodies)
    fields = [f for f in schedule["inputs"]["fields"] if f["role"] in ("policy", "table")]
    book = ["@tuple", "class Book:"]
    copies = ["def upload_book():"]
    pointers = []
    for field in fields:
        name = field["name"]
        size = math.prod(field["shape"])
        dtype = real if field["dtype"] == "f64" else "int"
        book.append(f"    {name}: Ptr[{dtype}]")
        copies.append(f"    dev_{name} = gpu.Memory._alloc({size}, {dtype})")
        copies.append(f"    dev_{name}._write(D_{name}, {size})")
        pointers.append(f"Ptr[{dtype}](dev_{name}.ptr)")
    copies.append("    return Book(" + ", ".join(pointers) + ")")
    bodies = re.sub(r"\bD_(\w+)\b", lambda m: "st.book." + m[1], bodies)
    state = f'''
@tuple
class State:
    book: Book
    ints: Ptr[int]
    reals: Ptr[{real}]
    flags: Ptr[bool]

STATE_I = {storage["int"]}
STATE_F = {storage[real]}
STATE_B = {storage["bool"]}
Real = {real}
'''
    driver = rewrite.sub(lambda m: slots[m[1]], driver)
    # Codon resolves the device maths functions when it lowers the NVPTX module.
    return "\n".join(["import gpu", "import sys", runtime, static.replace("from rt import *", ""),
                      *book, state, bodies, *copies, driver])


def check_device_layout(schedule, precision, out, data, generate_codon):
    """Run the device state and pointer layout against the shipped book on CPU."""
    code, _ = generate_codon(schedule, precision, out)
    device_code = gpu_source(code, schedule, precision)
    prefix = device_code[:device_code.index("\ndef upload_book()")].replace("import gpu\n", "")
    fields = [f for f in schedule["inputs"]["fields"] if f["role"] in ("policy", "table")]
    fields = ", ".join("D_" + f["name"] for f in fields)
    main = f"""
load_data(sys.argv[1])
book = Book({fields})
state = State(book, Ptr[int](STATE_I), Ptr[Real](STATE_F), Ptr[bool](STATE_B))
results = [0.0] * (P * NQ * T)
disc = [0] * (P * NDISC * T)
for i in range(P):
    run_policy(state, i, results._ptr + i * NQ * T, disc._ptr + i * NDISC * T)
    if state.ints[1]:
        raise ValueError(f"Device layout model policy {{i}} failed with flags {{state.ints[1]}}")
write_bytes(sys.argv[2] + "/" + SHIPPED_OUT, results._ptr.as_byte(), len(results) * 8)
write_bytes(sys.argv[2] + "/discrete_shipped.bin", disc._ptr.as_byte(), len(disc) * 8)
"""
    source = out / "gpu_layout_check.codon"
    source.write_text(prefix + main)
    executable = out / "gpu-layout-check"
    seconds = compile_gpu(source, executable)
    subprocess.run([str(executable), str(data), str(out)], check=True)
    return dict(route="device_layout_on_cpu", compile_s=seconds)


def build_native_gpu(schedule, precision, out, generate_codon):
    cpu_source, generation_s = generate_codon(schedule, precision, out)
    path = out / "gpu_model.codon"
    path.write_text(gpu_source(cpu_source, schedule, precision))
    binary = out / "gpu-model"
    compile_s = compile_gpu(path, binary)
    return binary, dict(generate_s=generation_s, compile_s=compile_s,
                        artifact_bytes=binary.stat().st_size, route="native")
