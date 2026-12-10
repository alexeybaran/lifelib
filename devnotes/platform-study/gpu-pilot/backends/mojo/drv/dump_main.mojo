# Debugging aid: one policy's constants and every month cell's value per iteration, as float64.
#   dump_main PACK_DIR ROW OUT_FILE      OUT = [NK constants] then [(L + DMAX) x NC] cell values
from std.sys import argv
from rt import *
from model import *
from io import *


def main() raises:
    var a = argv()
    var dir = String(a[1])
    var dat = load_fields(dir)
    var st = St()
    var res = Array[Float64, NQ](fill=0.0)
    var L = init_policy(st, dat, Int(String(a[2])))
    var n = NK + (Int(L) + DMAX) * NC
    var o = shared_f64(n + 1)
    dump_consts(st, o)
    for t0 in range(Int(L) + DMAX):
        month_step(st, dat, Int64(t0), res, i, False)
        dump_cells(st, o + NK + t0 * NC)
    write_file(String(a[3]), o.bitcast[UInt8](), n * 8)
