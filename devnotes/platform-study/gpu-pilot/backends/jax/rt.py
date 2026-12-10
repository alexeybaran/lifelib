"""Run-time helpers for the generated JAX models (backends/jax/gen.py writes the models).

Every value is either a scalar (uniform over the policies of a chunk: months, literals, data scalars) or an array
[B] over the chunk's policies. Shapes are resolved when JAX traces the program, so uniform month arithmetic stays
scalar and costs nothing per policy.

Branch-free evaluation: both sides of every `if` / `select` / `and` / `or` are computed and merged with `where`.
Flags are not raised by the helpers: each helper returns the condition, and the generated code records it as an
event (condition, flag bit, cell id) that is applied under the path mask of the call site, so that the flags of an
untaken branch are discarded (BACKEND-SPEC section 7, BACKENDS-NOTES item 8).
"""
import numpy as np
import jax
import jax.numpy as jnp
from jax import lax

F64, F32, I64, BOOL = jnp.float64, jnp.float32, jnp.int64, jnp.bool_
INDEX, DIV0, POW, RAISE, HIST, HORIZON, ROUND = 1, 2, 4, 8, 16, 32, 64

where = jnp.where
def block_sum(v, block=128):
    """GPU form (BACKEND-TASK section 3 rule 3): one month's values summed over the chunk in blocks of 128 policies,
    each block in the value's own precision (float32 in an f32 build; integers exactly in int64), one float64
    conversion per block, the block sums added in float64."""
    if not (v.dtype == jnp.float32 or v.dtype == jnp.float64):
        v = v.astype(jnp.int64)
    n = v.shape[0]
    if n % block:
        return jnp.sum(v.astype(jnp.float64))
    return jnp.sum(jnp.sum(v.reshape(n // block, block, *v.shape[1:]), axis=1).astype(jnp.float64), axis=0)


def f64_sum(v):
    """CPU loop form (BACKEND-TASK section 2): each policy's value added in float64."""
    return jnp.sum(v.astype(jnp.float64), axis=0)


# PILOT_JAX_MEMO_ALL=1: memoise every function call at trace time (an option, off by default: R3); by default only
# the schedule's month-cached pure functions are evaluated once per month
MEMO_ALL = __import__("os").environ.get("PILOT_JAX_MEMO_ALL") == "1"


# measurement only (never for results): PILOT_JAX_NOFLAGS=1 drops the error flags, to measure what they cost
import os as _os
NOFLAGS = _os.environ.get("PILOT_JAX_NOFLAGS") == "1"


def cvt(x, dt):
    return lax.convert_element_type(x, dt)


def f2i(x):
    """f64 -> i64: truncation toward zero."""
    return lax.convert_element_type(jnp.trunc(x), I64)


def land(a, b):
    if a is None: return b
    if b is None: return a
    return a & b


def lor(a, b):
    if a is None or b is None: return None          # None = unconditional
    return a | b


def group(evs):
    """Events with the same flag bit (other than RAISE, whose cell id and order matter) merged into one: the OR
    of their conditions. Fewer mask operations at every call site that applies them."""
    out, acc, seen = [], {}, []
    for c, b, k in evs:
        if b == RAISE:
            out.append((c, b, k))
        elif b in acc:
            acc[b] = lor(acc[b], c)
        else:
            acc[b] = c
            seen.append(b)
    return [(acc[b], b, 0) for b in seen] + out


def under(pc, evs):
    """The events of a callee, seen from a call site whose path mask is pc."""
    if pc is None:
        return evs
    return [(land(pc, c), b, k) for (c, b, k) in evs]


# ---------------------------------------------------------------------------------------------- arithmetic
def div_checked(a, b, zero):
    z = b == 0
    return where(z, zero, a / where(z, jnp.ones_like(b), b)), z


def floordiv(a, b, zero):
    z = b == 0
    one = np.ones((), dtype=np.result_type(b))
    return where(z, zero, jnp.floor_divide(a, where(z, one, b))), z


def mod(a, b, zero):
    z = b == 0
    one = np.ones((), dtype=np.result_type(b))
    return where(z, zero, jnp.remainder(a, where(z, one, b))), z


def powf(x, y):
    """Python's float ** float: CPython's float_pow special cases, then the platform's pow (XLA's)."""
    dt = jnp.result_type(x, y)
    one = jnp.ones((), dt)
    zero = jnp.zeros((), dt)
    c0 = y == 0
    xn = jnp.isnan(x)
    yn = jnp.isnan(y)
    c1 = ~c0 & xn
    c2 = ~c0 & ~xn & yn
    rest = ~(c0 | c1 | c2)
    badz = rest & (x == 0) & (y < 0)
    negx = rest & (x < 0)
    badneg = negx & (y != jnp.floor(y))
    bad = badz | badneg
    ax = jnp.abs(x)
    neg = negx & (jnp.fmod(jnp.abs(y), jnp.asarray(2, dt)) == 1)
    core = where(ax == 1, one, jnp.power(where(ax == 1, one, ax), y))
    r = where(neg, -core, core)
    out = where(c0, one, where(c1, x, where(c2, where(x == 1, one, y), where(bad, zero, r))))
    return out, bad


def ipow(a, b):
    """i64 ** i64 by repeated squaring, wrapping; b < 0 is an error (value 0)."""
    bad = b < 0
    r = jnp.ones_like(a * b)
    aa = a * jnp.ones_like(b)
    bb = jnp.where(bad, 0, b)
    for _ in range(64):
        r = jnp.where((bb & 1) == 1, r * aa, r)
        aa = aa * aa
        bb = bb >> 1
    return jnp.where(bad, 0, r), bad


_P10 = np.array([10.0 ** k for k in range(0, 309)], dtype=np.float64)


def round_n(x, n):
    """round(x, n) in binary64 with XLA's round-half-to-even of x * 10**n (the owner's rule: no exact decimal
    rounding emulation). NaN/inf and n > 323 give x; n < 0 is an error (value x)."""
    p10 = jnp.asarray(_P10.astype(jnp.result_type(x)))[jnp.clip(n, 0, 308)]   # in x's precision
    y = jnp.round(x * p10) / p10
    fin = jnp.isfinite(x)
    bad = fin & (n < 0)
    keep = ~fin | (n > 308) | (n < 0)
    return where(keep, x, y), bad


def round_i(x):
    bad = ~jnp.isfinite(x)
    return where(bad, jnp.zeros((), I64), f2i(jnp.round(where(bad, jnp.zeros((), x.dtype), x)))), bad


def ix(i, s):
    """A table index with Python's negative-index rule, checked: (index, bad)."""
    i2 = where(i < 0, i + s, i)
    bad = (i2 < 0) | (i2 >= s)
    return where(bad, 0, i2), bad


# ---------------------------------------------------------------------------------------------- memory
# Every gather offset is in range by construction: table offsets are sums of indices clamped by ix() times their
# strides, ring slots are masked to the ring size. So the gathers may promise in-bounds indices to XLA (no clamp).
GATHER_MODE = _os.environ.get("PILOT_JAX_GATHER_MODE", "clip")


def gather(tab, off):
    """A shared table (flat, column-major) at offset off (scalar or [B])."""
    return jnp.take(tab, off, mode=GATHER_MODE)


def gather_pp(tab, off):
    """A per-policy table [rest, B] at the rest offset off (scalar or [B])."""
    if jnp.ndim(off) == 0:
        return lax.dynamic_index_in_dim(tab, off, 0, keepdims=False)
    return jnp.take_along_axis(tab, off[None, :], axis=0, mode=GATHER_MODE)[0]


def ring_read(ring, slot):
    if jnp.ndim(slot) == 0:
        return lax.dynamic_index_in_dim(ring, slot, 0, keepdims=False)
    return jnp.take_along_axis(ring, slot[None, :], axis=0, mode=GATHER_MODE)[0]


def ring_write(ring, slot, valid, v):
    old = lax.dynamic_index_in_dim(ring, slot, 0, keepdims=False)
    new = where(valid, v, old).astype(ring.dtype)
    return lax.dynamic_update_index_in_dim(ring, new, slot, 0)


# ---------------------------------------------------------------------------------------------- context
class Ctx:
    """The state of a chunk of policies while JAX traces it: data D, constants K, current cells CUR, rings R,
    flags err / ecell [B], and a trace-time memo of function calls (same function, month and arguments)."""

    def __init__(self, D, B):
        self.D, self.B = D, B
        self.K, self.CUR, self.R = {}, {}, {}
        self.memo = {}
        self.acc, self.raises, self.group, self.mask, self.anyev = {}, [], None, None, False
        self.err = jnp.zeros((B,), I64)
        self.ecell = jnp.zeros((B,), I64)

    def call(self, fn, t, args, cached=False):
        """A body evaluated at month t. Memoised (same function, month and arguments) only for the schedule's
        month-cached pure functions, or for every call with PILOT_JAX_MEMO_ALL=1."""
        memo = cached or MEMO_ALL
        key = (fn.__name__, id(t)) + tuple(id(a) for a in args)
        if memo:
            hit = self.memo.get(key)
            if hit is not None:
                return hit[0], hit[1]
        v, ev = fn(self, t, *args)
        ev = group(ev)
        if memo:
            self.memo[key] = (v, ev, t, args)      # keeps t and args alive, so their ids stay unique
        return v, ev

    def events(self, mask, evs, group=None):
        """Apply a body's events under mask (a cell's validity, or the live policies for constants), for cells
        that share the mask (one delay group). Flag bits are accumulated per bit as the OR of the conditions and
        masked once at flush. RAISE events are kept in order; at flush the first raising cell of the run of events
        is chosen by a select chain, so err_cell stays the first raising cell in evaluation order."""
        if NOFLAGS:
            return
        if self.acc and self.group != group:
            self.flush()
        self.group, self.mask = group, mask
        for c, bit, k in evs:
            if bit == RAISE:
                self.raises.append((c, k))
                bit_key = RAISE
            else:
                bit_key = bit
            if bit_key not in self.acc:
                self.acc[bit_key] = c
            else:
                self.acc[bit_key] = lor(self.acc[bit_key], c)
            if c is None:
                self.acc[bit_key] = None
            self.anyev = True

    def flush(self):
        if not getattr(self, "anyev", False):
            self.acc, self.raises = {}, []
            return
        mask = self.mask
        for bit, c in self.acc.items():
            m = land(mask, c)
            if m is None:
                m = jnp.ones((self.B,), BOOL)
            self.err = self.err | where(m, bit, 0)
        if self.raises:
            v = jnp.zeros((), I64)
            for c, k in reversed(self.raises):
                v = np.int64(k) if c is None else where(c, np.int64(k), v)
            m = self.ecell == 0
            if mask is not None:
                m = m & mask
            self.ecell = where(m, v, self.ecell)
        self.acc, self.raises, self.anyev = {}, [], False
