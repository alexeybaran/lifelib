# Small I/O helpers shared by the Mojo drivers (raw little-endian float64/int64 files, key/value text).
from std.ffi import external_call


@always_inline
def memcpy[T: AnyType, U: AnyType](dest: UnsafePointer[T, _], src: UnsafePointer[U, _], count: Int):
    """libc memcpy of count bytes."""
    _ = external_call["memcpy", UnsafePointer[T, dest.origin]](dest, src, count)


def read_f64(path: String) raises -> List[Float64]:
    var f = open(path, "r")
    var b = f.read_bytes()
    f.close()
    var n = len(b) // 8
    var out = List[Float64](length=n, fill=0.0)
    memcpy(dest=out.unsafe_ptr().unsafe_bitcast[UInt8](), src=b.unsafe_ptr(), count=n * 8)
    return out^


def read_i64(path: String) raises -> List[Int]:
    var f = open(path, "r")
    var b = f.read_bytes()
    f.close()
    var n = len(b) // 8
    var out = List[Int](length=n, fill=0)
    memcpy(dest=out.unsafe_ptr().unsafe_bitcast[UInt8](), src=b.unsafe_ptr(), count=n * 8)
    return out^


def read_u8(path: String) raises -> List[Int]:
    var f = open(path, "r")
    var b = f.read_bytes()
    f.close()
    var out = List[Int](length=len(b), fill=0)
    for i in range(len(b)):
        out[i] = Int(b[i])
    return out^


def write_f64(path: String, data: List[Float64]) raises:
    var n = len(data)
    var bytes = List[UInt8](length=n * 8, fill=0)
    memcpy(dest=bytes.unsafe_ptr(), src=data.unsafe_ptr().unsafe_bitcast[UInt8](), count=n * 8)
    var f = open(path, "w")
    f.write_bytes(bytes)
    f.close()


def write_text(path: String, s: String) raises:
    var f = open(path, "w")
    f.write(s)
    f.close()


def f64_from_bits(s: String) raises -> Float64:
    """A float64 passed as the decimal text of its int64 bit pattern (exact)."""
    var v = Int64(Int(s))
    var out = List[Float64](length=1, fill=0.0)
    var src = List[Int64](length=1, fill=v)
    memcpy(dest=out.unsafe_ptr().unsafe_bitcast[UInt8](), src=src.unsafe_ptr().unsafe_bitcast[UInt8](), count=8)
    return out[0]


def f64_bits_str(x: Float64) -> String:
    var src = List[Float64](length=1, fill=x)
    var out = List[Int64](length=1, fill=0)
    memcpy(dest=out.unsafe_ptr().unsafe_bitcast[UInt8](), src=src.unsafe_ptr().unsafe_bitcast[UInt8](), count=8)
    return String(out[0])


def now_s() -> Float64:
    from std.time import perf_counter_ns
    return Float64(perf_counter_ns()) * 1e-9


def maxrss_kb(who: Int32) -> Int:
    """getrusage(who).ru_maxrss in kB (who: 0 self, -1 waited-for children)."""
    var buf = List[Int](length=18, fill=0)
    _ = external_call["getrusage", Int32](who, buf.unsafe_ptr())
    return buf[4]


def peak_rss_mb() -> Float64:
    return Float64(maxrss_kb(0)) / 1024.0


struct KV(Movable):
    """key -> value text, from a file of `key value` lines written by tools/prep.py."""
    var keys: List[String]
    var vals: List[String]

    def __init__(out self, path: String) raises:
        self.keys = List[String]()
        self.vals = List[String]()
        var s = open(path, "r").read()
        for line in s.splitlines():
            var parts = line.split(" ")
            if len(parts) >= 2:
                self.keys.append(String(parts[0]))
                self.vals.append(String(parts[1]))

    def get(self, k: String) raises -> String:
        for i in range(len(self.keys)):
            if self.keys[i] == k:
                return self.vals[i]
        raise Error("missing key " + k)

    def has(self, k: String) -> Bool:
        for i in range(len(self.keys)):
            if self.keys[i] == k:
                return True
        return False

    def i(self, k: String) raises -> Int:
        return Int(self.get(k))

    def ints(self, k: String) raises -> List[Int]:
        var out = List[Int]()
        var s = self.get(k)
        if s.byte_length() == 0:
            return out^
        for part in s.split(","):
            out.append(Int(part))
        return out^

    def f(self, k: String) raises -> Float64:
        return f64_from_bits(self.get(k))


def shared_buf(n: Int) -> UnsafePointer[Float64, MutAnyOrigin]:
    """n float64 in memory shared with forked worker processes (mmap MAP_SHARED | MAP_ANONYMOUS), zeroed."""
    var p = external_call["mmap", UnsafePointer[Float64, MutAnyOrigin]](0, n * 8 + 8, Int32(3), Int32(0x21), Int32(-1), 0)
    for k in range(n):
        (p + k)[] = 0.0
    return p


@always_inline
def to_f64(x: Float64) -> Float64:
    return x


@always_inline
def to_f64(x: Int) -> Float64:
    return Float64(x)


@always_inline
def to_f64(x: Bool) -> Float64:
    return 1.0 if x else 0.0


def list_has(xs: List[Int], x: Int) -> Bool:
    for i in range(len(xs)):
        if xs[i] == x:
            return True
    return False
