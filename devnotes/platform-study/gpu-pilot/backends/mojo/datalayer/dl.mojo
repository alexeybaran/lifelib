# Native data layer (task P2): CSV reading and the value builders the models' Data formulas use, in Mojo.
# General code: nothing here is specific to one model.
from std.collections import Dict
from pio import *


struct Csv(Movable):
    """A CSV file as text columns (RFC 4180 quoting; first line = header)."""
    var header: List[String]
    var cols: List[List[String]]
    var n: Int

    def __init__(out self, path: String) raises:
        self.header = List[String]()
        self.cols = List[List[String]]()
        self.n = 0
        var text = open(path, "r").read()
        var rows = List[List[String]]()
        var row = List[String]()
        var field = String("")
        var inq = False
        var b = text.as_bytes()
        var i = 0
        var nb = len(b)
        while i < nb:
            var c = b[i]
            if inq:
                if c == 34:
                    if i + 1 < nb and b[i + 1] == 34:
                        field += '"'
                        i += 1
                    else:
                        inq = False
                else:
                    field += chr(Int(c))
            elif c == 34:
                inq = True
            elif c == 44:
                row.append(field)
                field = String("")
            elif c == 10 or c == 13:
                if c == 13 and i + 1 < nb and b[i + 1] == 10:
                    i += 1
                row.append(field)
                field = String("")
                if len(row) > 1 or len(row[0].as_bytes()) > 0:
                    rows.append(row^)
                row = List[String]()
            else:
                field += chr(Int(c))
            i += 1
        if len(field.as_bytes()) > 0 or len(row) > 0:
            row.append(field)
            rows.append(row^)
        self.header = rows[0].copy()
        for _ in range(len(self.header)):
            self.cols.append(List[String]())
        for r in range(1, len(rows)):
            for k in range(len(self.header)):
                self.cols[k].append(rows[r][k] if k < len(rows[r]) else String(""))
        self.n = len(rows) - 1

    def ci(self, name: String) raises -> Int:
        for k in range(len(self.header)):
            if self.header[k] == name:
                return k
        raise Error("no column " + name)

    def s(self, name: String) raises -> List[String]:
        return self.cols[self.ci(name)].copy()

    def f(self, name: String) raises -> List[Float64]:
        var c = self.cols[self.ci(name)].copy()
        var out = List[Float64]()
        for i in range(len(c)):
            out.append(parse_f64(c[i]))
        return out^

    def i(self, name: String) raises -> List[Int]:
        var x = self.f(name)
        var out = List[Int]()
        for k in range(len(x)):
            out.append(Int(x[k]))
        return out^


def parse_f64(s: String) raises -> Float64:
    var t = s.strip()
    if t == "True" or t == "true":
        return 1.0
    if t == "False" or t == "false":
        return 0.0
    if t == "" or t == "nan" or t == "NaN":
        return nan()
    return Float64(String(t))


def nan() -> Float64:
    var z = Float64(0.0)
    return z / z


def sorted_unique(keys: List[String]) -> List[String]:
    """The distinct keys in sorted order (pandas groupby order for text keys)."""
    var out = List[String]()
    for i in range(len(keys)):
        var seen = False
        for j in range(len(out)):
            if out[j] == keys[i]:
                seen = True
                break
        if not seen:
            out.append(keys[i])
    for i in range(1, len(out)):
        var j = i
        while j > 0 and out[j] < out[j - 1]:
            var tmp = out[j]
            out[j] = out[j - 1]
            out[j - 1] = tmp
            j -= 1
    return out^


def number_of(groups: List[String], key: String) -> Int:
    """1 + the position of key in groups, 0 if absent."""
    for j in range(len(groups)):
        if groups[j] == key:
            return j + 1
    return 0


struct DVal(Copyable, Movable):
    """A prepared Data value: kind 0 int scalar, 1 float scalar, 2 float64 array, 3 int64 array; row-major."""
    var kind: Int
    var shape: List[Int]
    var f: List[Float64]
    var i: List[Int]

    def __init__(out self, kind: Int, shape: List[Int]):
        self.kind = kind
        self.shape = shape.copy()
        var n = 1
        for k in range(len(shape)):
            n *= shape[k]
        self.f = List[Float64](length=n if kind == 2 or kind == 1 else 0, fill=0.0)
        self.i = List[Int](length=n if kind == 3 or kind == 0 else 0, fill=0)


def scalar_i(v: Int) -> DVal:
    var d = DVal(0, List[Int]())
    d.i = List[Int](length=1, fill=v)
    return d^


def scalar_f(v: Float64) -> DVal:
    var d = DVal(1, List[Int]())
    d.f = List[Float64](length=1, fill=v)
    return d^


def arr_f(xs: List[Float64]) -> DVal:
    var d = DVal(2, [len(xs)])
    d.f = xs.copy()
    return d^


def arr_i(xs: List[Int]) -> DVal:
    var d = DVal(3, [len(xs)])
    d.i = xs.copy()
    return d^


def full_f(r: Int, c: Int, v: Float64) -> DVal:
    var d = DVal(2, [r, c])
    for k in range(r * c):
        d.f[k] = v
    return d^


def zeros_i(n: Int) -> DVal:
    return DVal(3, [n])


struct DataWriter(Movable):
    """Writes prepared values as the engine reads them: data/NAME.bin (column-major), data.json, data.kv."""
    var dir: String
    var json: String
    var kv: String
    var first: Bool

    def __init__(out self, dir: String):
        self.dir = dir
        self.json = String("{\n")
        self.kv = String("")
        self.first = True

    def put(mut self, name: String, v: DVal) raises:
        var sep = String("") if self.first else String(",\n")
        self.first = False
        if v.kind == 0:
            self.json += sep + ' "' + name + '": {"kind": "scalar", "value": ' + String(v.i[0]) + '}'
            self.kv += "data_" + name + " " + String(v.i[0]) + "\n"
            return
        if v.kind == 1:
            var t = String(v.f[0])
            if not (t.__contains__(".") or t.__contains__("e") or t.__contains__("n")):
                t += ".0"
            self.json += sep + ' "' + name + '": {"kind": "scalar", "value": ' + t + '}'
            self.kv += "data_" + name + " " + f64_bits_str(v.f[0]) + "\n"
            return
        var shp = String("[")
        for k in range(len(v.shape)):
            shp += (", " if k > 0 else "") + String(v.shape[k])
        shp += "]"
        self.json += sep + ' "' + name + '": {"kind": "array", "dtype": "' + ("float64" if v.kind == 2 else "int64") + '", "shape": ' + shp + '}'
        # row-major -> column-major (first index fastest)
        var n = len(v.f) if v.kind == 2 else len(v.i)
        var strides = List[Int](length=len(v.shape), fill=1)
        for k in range(len(v.shape) - 2, -1, -1):
            strides[k] = strides[k + 1] * v.shape[k + 1]
        var outf = List[Float64]()
        var outi = List[Int]()
        var idx = List[Int](length=len(v.shape), fill=0)
        for _ in range(n):
            var off = 0
            for k in range(len(v.shape)):
                off += idx[k] * strides[k]
            if v.kind == 2:
                outf.append(v.f[off])
            else:
                outi.append(v.i[off])
            var k = 0
            while k < len(v.shape):
                idx[k] += 1
                if idx[k] < v.shape[k]:
                    break
                idx[k] = 0
                k += 1
        if v.kind == 2:
            write_f64(self.dir + "/data/" + name + ".bin", outf)
        else:
            var asf = List[Float64](length=len(outi), fill=0.0)
            var b = List[UInt8](length=len(outi) * 8, fill=0)
            memcpy(dest=b.unsafe_ptr(), src=outi.unsafe_ptr().unsafe_bitcast[UInt8](), count=len(outi) * 8)
            var fh = open(self.dir + "/data/" + name + ".bin", "w")
            fh.write_bytes(b)
            fh.close()
            _ = asf^

    def close(mut self) raises:
        write_text(self.dir + "/data.json", self.json + "\n}\n")
        write_text(self.dir + "/data.kv", self.kv)


def flag_eq(xs: List[String], v: String) -> DVal:
    var d = DVal(3, [len(xs)])
    for k in range(len(xs)):
        d.i[k] = 1 if xs[k] == v else 0
    return d^


# ---- table helpers for the shapes the Data formulas build (general, not model-specific)

def group_numbers(groups: List[String], keys: List[String]) -> DVal:
    """Per row: 1 + the position of its key among the sorted groups, 0 if absent (pandas groupby numbering)."""
    var d = DVal(3, [len(keys)])
    for k in range(len(keys)):
        d.i[k] = number_of(groups, keys[k])
    return d^


def imax(xs: List[Int]) -> Int:
    var m = xs[0]
    for k in range(len(xs)):
        if xs[k] > m:
            m = xs[k]
    return m


def imin(xs: List[Int]) -> Int:
    var m = xs[0]
    for k in range(len(xs)):
        if xs[k] < m:
            m = xs[k]
    return m


def group_min_max(keys: List[String], vals: List[Int], groups: List[String], want_max: Bool, clip0: Bool) -> DVal:
    """[1 + groups] int64: element s = min (or max) of vals over the rows of group s; element 0 = 0."""
    var d = DVal(3, [len(groups) + 1])
    for s in range(len(groups)):
        var first = True
        var m = 0
        for k in range(len(keys)):
            if keys[k] == groups[s]:
                if first or (want_max and vals[k] > m) or (not want_max and vals[k] < m):
                    m = vals[k]
                    first = False
        d.i[s + 1] = (m if m > 0 else 0) if clip0 else m
    return d^


def step_array(keys: List[String], t: List[Int], v: List[Float64], groups: List[String], last: Int) -> DVal:
    """[1 + groups, last + 1] float64, NaN default: each group's levels held from their month to the next one's."""
    var d = full_f(len(groups) + 1, last + 1, nan())
    for s in range(len(groups)):
        var ts = List[Int]()
        var vs = List[Float64]()
        for k in range(len(keys)):
            if keys[k] == groups[s]:
                ts.append(t[k])
                vs.append(v[k])
        for i in range(1, len(ts)):            # sort by month (stable insertion sort)
            var j = i
            while j > 0 and ts[j] < ts[j - 1]:
                var a = ts[j]; ts[j] = ts[j - 1]; ts[j - 1] = a
                var b = vs[j]; vs[j] = vs[j - 1]; vs[j - 1] = b
                j -= 1
        for j in range(len(ts)):
            var start = ts[j] if ts[j] > 0 else 0
            var end = (ts[j + 1] if j + 1 < len(ts) else last + 1)
            end = end if end > 0 else 0
            for c in range(start, end):
                if c <= last:
                    d.f[(s + 1) * (last + 1) + c] = vs[j]
    return d^


def scatter_rows(keys: List[String], col: List[Int], v: List[Float64], groups: List[String], ncols: Int, fill: Float64,
                 row0: Float64) -> DVal:
    """[1 + groups, ncols] float64 filled with `fill` (row 0 with row0): out[s, col] = v for the rows of group s."""
    var d = full_f(len(groups) + 1, ncols, fill)
    for c in range(ncols):
        d.f[c] = row0
    for k in range(len(keys)):
        var s = number_of(groups, keys[k])
        if s > 0 and col[k] >= 0 and col[k] < ncols:
            d.f[s * ncols + col[k]] = v[k]
    return d^


def scatter_1d(idx: List[Int], v: List[Float64], n: Int) -> DVal:
    """[n] float64, NaN default: out[idx] = v."""
    var d = DVal(2, [n])
    for k in range(n):
        d.f[k] = nan()
    for k in range(len(idx)):
        d.f[idx[k]] = v[k]
    return d^


def truthy(xs: List[String]) -> DVal:
    """bool() of each value as pandas reads it (True/False, numbers), as int64 0/1."""
    var d = DVal(3, [len(xs)])
    for k in range(len(xs)):
        var t = xs[k].strip()
        d.i[k] = 0 if (t == "False" or t == "false" or t == "0" or t == "0.0" or t == "") else 1
    return d^


def lookup_f(tkeys: List[String], tvals: List[Float64], keys: List[String]) -> DVal:
    """Per row: the table value of its key (Series.map / dict lookup), NaN if absent."""
    var d = DVal(2, [len(keys)])
    for k in range(len(keys)):
        d.f[k] = nan()
        for j in range(len(tkeys)):
            if tkeys[j] == keys[k]:
                d.f[k] = tvals[j]
                break
    return d^


def ints_fill(xs: List[String], fill: Int) raises -> DVal:
    """pd.to_numeric(col).fillna(fill) as int64."""
    var d = DVal(3, [len(xs)])
    for k in range(len(xs)):
        var t = xs[k].strip()
        d.i[k] = fill if (t == "" or t == "nan" or t == "NaN") else Int(parse_f64(String(t)))
    return d^


def notna(xs: List[String]) -> DVal:
    var d = DVal(3, [len(xs)])
    for k in range(len(xs)):
        var t = xs[k].strip()
        d.i[k] = 0 if (t == "" or t == "nan" or t == "NaN") else 1
    return d^


def str_true(xs: List[String]) -> DVal:
    """astype(str).str.lower() == 'true'."""
    var d = DVal(3, [len(xs)])
    for k in range(len(xs)):
        d.i[k] = 1 if xs[k].strip().lower() == "true" else 0
    return d^


def pair_keys(a: List[String], b: List[String]) -> List[String]:
    """Composite keys of two columns that sort as the tuple (a, b) does."""
    var out = List[String]()
    for k in range(len(a)):
        out.append(a[k] + "\x01" + b[k])
    return out^


def appearance_unique(keys: List[String]) -> List[String]:
    """The distinct keys in order of first appearance (dict.fromkeys)."""
    var out = List[String]()
    for i in range(len(keys)):
        if number_of(out, keys[i]) == 0:
            out.append(keys[i])
    return out^


def sort_perm(keys: List[String], a: List[Int], b: List[Int]) -> List[Int]:
    """Row order of sort_index() on (key, a[, b]) (pass an empty b for two levels); stable."""
    var p = List[Int]()
    for i in range(len(keys)):
        p.append(i)
    for i in range(1, len(p)):
        var j = i
        while j > 0:
            var x = p[j]
            var y = p[j - 1]
            var less = False
            if keys[x] != keys[y]:
                less = keys[x] < keys[y]
            elif a[x] != a[y]:
                less = a[x] < a[y]
            elif len(b) > 0:
                less = b[x] < b[y]
            if not less:
                break
            p[j] = y
            p[j - 1] = x
            j -= 1
    return p^


def take_s(xs: List[String], p: List[Int]) -> List[String]:
    var out = List[String]()
    for k in range(len(p)):
        out.append(xs[p[k]])
    return out^


def take_i(xs: List[Int], p: List[Int]) -> List[Int]:
    var out = List[Int]()
    for k in range(len(p)):
        out.append(xs[p[k]])
    return out^


def take_f(xs: List[Float64], p: List[Int]) -> List[Float64]:
    var out = List[Float64]()
    for k in range(len(p)):
        out.append(xs[p[k]])
    return out^


def hold_rows(keys: List[String], start: List[Int], v: List[Float64], groups: List[String], last: Int,
              fill: Float64, row0: Float64) -> DVal:
    """Rows already sorted by (key, start): [1 + groups, last + 1], each value held from its start to the next
    start of the same key (or to last); the rest `fill`, row 0 `row0`."""
    var w = last + 1
    var d = full_f(len(groups) + 1, w, fill)
    for c in range(w):
        d.f[c] = row0
    for j in range(len(keys)):
        var n = number_of(groups, keys[j])
        var end = w
        if j + 1 < len(keys) and keys[j + 1] == keys[j]:
            end = start[j + 1] if start[j + 1] < w else w
        if start[j] <= last:
            for c in range(start[j] if start[j] > 0 else 0, end):
                d.f[n * w + c] = v[j]
    return d^
