# Host-side helpers of the drivers: raw files, process-shared memory, the monotonic clock.
from std.ffi import external_call


def memcpy_bytes[T: AnyType, U: AnyType](dest: UnsafePointer[T, _], src: UnsafePointer[U, _], count: Int):
    _ = external_call["memcpy", UnsafePointer[T, dest.origin]](dest, src, count)


def shared_bytes(nbytes: Int) -> UnsafePointer[UInt8, MutUntrackedOrigin]:
    """Zeroed memory shared with forked worker processes (mmap MAP_SHARED | MAP_ANONYMOUS)."""
    return external_call["mmap", UnsafePointer[UInt8, MutUntrackedOrigin]](0, nbytes + 64, Int32(3), Int32(0x21), Int32(-1), 0)


def shared_f64(n: Int) -> UnsafePointer[Float64, MutUntrackedOrigin]:
    return shared_bytes(n * 8).bitcast[Float64]()


def shared_i64(n: Int) -> UnsafePointer[Int64, MutUntrackedOrigin]:
    return shared_bytes(n * 8).bitcast[Int64]()


def shared_f32(n: Int) -> UnsafePointer[Float32, MutUntrackedOrigin]:
    return shared_bytes(n * 4).bitcast[Float32]()


def shared_t[dt: DType](n: Int) -> UnsafePointer[Scalar[dt], MutUntrackedOrigin]:
    return shared_bytes(n * 8).bitcast[Scalar[dt]]()


def read_file(path: String) raises -> List[UInt8]:
    var f = open(path, "r")
    var b = f.read_bytes()
    f.close()
    return b^


def write_file(path: String, p: UnsafePointer[UInt8, _], nbytes: Int) raises:
    var bytes = List[UInt8](length=nbytes, fill=0)
    memcpy_bytes(dest=bytes.unsafe_ptr(), src=p, count=nbytes)
    var f = open(path, "w")
    f.write_bytes(bytes)
    f.close()


def now_s() -> Float64:
    from std.time import perf_counter_ns
    return Float64(perf_counter_ns()) * 1e-9


def fork() -> Int32:
    return external_call["fork", Int32]()


def exit_child():
    external_call["_exit", NoneType](Int32(0))


def core_cpu(w: Int, W: Int) -> Int:
    """The logical CPU worker w is pinned to: entry w of PILOT_CPUS (run.sh: the first logical CPU of each physical
    core, from /sys topology), when there are at least W entries; else -1 (no pinning)."""
    from std.os import getenv
    var s = getenv("PILOT_CPUS")
    if s.byte_length() == 0:
        return -1
    var parts = s.split(",")
    if len(parts) < W:
        return -1
    try:
        return Int(String(parts[w]))
    except:
        return -1


def pin_to(cpu: Int):
    """sched_setaffinity(0, 128 bytes, {cpu}); a failure (a CPU outside the allowed set) leaves the worker unpinned."""
    if cpu < 0 or cpu >= 1024:
        return
    var mask = List[UInt8](length=128, fill=0)
    mask[cpu // 8] = UInt8(1) << UInt8(cpu % 8)
    _ = external_call["sched_setaffinity", Int32](Int32(0), 128, mask.unsafe_ptr())


def pin_note(W: Int) -> String:
    """For the RESULT line: where the workers run."""
    if W > 1 and core_cpu(0, W) >= 0:
        var t = String("one per physical core, CPUs")
        for w in range(W):
            t += " " + String(core_cpu(w, W))
        return t
    return "left to the scheduler"


def wait_pid(pid: Int32) -> Int32:
    var st = List[Int32](length=1, fill=0)
    _ = external_call["waitpid", Int32](pid, st.unsafe_ptr(), Int32(0))
    return st[0]


def fstr(x: Float64) -> String:
    return String(x)


def result_fields(runs: List[Float64], N: Int, cnt: Int64, flags: Int64, first: Int64, cell: Int64) -> String:
    """The run's JSON fields (BACKEND-TASK section 4): warm-up, timed runs, best, policies per second, errors."""
    var best = runs[1] if len(runs) > 1 else runs[0]
    var js = String("\"warmup_s\": ") + fstr(runs[0]) + ", \"runs_s\": ["
    for r in range(1, len(runs)):
        js += (", " if r > 1 else "") + fstr(runs[r])
        best = runs[r] if runs[r] < best else best
    js += "], \"best_s\": " + fstr(best) + ", \"policies_per_s\": " + fstr(Float64(N) / best)
    js += ", \"errors\": {\"policies\": " + String(cnt) + ", \"flags\": " + String(flags) + ", \"first_policy\": "
    js += (String(first) if first >= 0 else "null") + ", \"first_cell_id\": " + (String(cell) if cell != 0 else "null")
    return js + "}"


def _file_values(path: String, n: Int) raises -> List[UInt8]:
    var b = read_file(path)
    if len(b) != n * 8:
        raise Error(path + ": " + String(len(b)) + " bytes, expected " + String(n * 8))
    return b^


def load_bin_d(path: String, dst: UnsafePointer[Float64, MutUntrackedOrigin], n: Int, is_int: Bool) raises:
    """n values of a prepared field file (float64 or int64, little-endian) into float64."""
    var b = _file_values(path, n)
    var p = b.unsafe_ptr()
    for k in range(n):
        dst[k] = Float64(p.bitcast[Int64]()[k]) if is_int else p.bitcast[Float64]()[k]


def load_bin_s(path: String, dst: UnsafePointer[Float32, MutUntrackedOrigin], n: Int, is_int: Bool) raises:
    """n values into float32, each rounded once from float64."""
    var b = _file_values(path, n)
    var p = b.unsafe_ptr()
    for k in range(n):
        dst[k] = Float32(Float64(p.bitcast[Int64]()[k]) if is_int else p.bitcast[Float64]()[k])


def load_bin_i(path: String, dst: UnsafePointer[Int64, MutUntrackedOrigin], n: Int, is_int: Bool) raises:
    var b = _file_values(path, n)
    var p = b.unsafe_ptr()
    for k in range(n):
        dst[k] = p.bitcast[Int64]()[k] if is_int else Int64(p.bitcast[Float64]()[k])
