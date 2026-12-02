"""In-model probe for the memory experiments (passed to the model as a module Reference).

``wrap(f)`` returns ``f`` unchanged unless ``ON`` is set; then every call of the wrapped trial
function appends (seconds since start, RSS bytes, tracked kernel arrays alive, their bytes) to
``LOG``.  It is how the experiment sees memory *inside* a path's solve, while the path's item is
still alive, in live, exported and compiled models alike (a Python call from the model).
"""
import gc
import os
import time

ON = False
GC = os.environ.get('XL_GC', '1') == '1'          # gc.collect() before each sample (live modelx frees items through cycles)
LOG = []
T0 = [time.perf_counter()]
EVENTS = []


def rss_now():
    with open('/proc/self/statm') as f:
        return int(f.read().split()[1]) * os.sysconf('SC_PAGE_SIZE')


def sample(tag=None):
    import sbakernels as kern
    if GC:
        gc.collect()
    n, b = kern.alive()
    LOG.append((tag, time.perf_counter() - T0[0], rss_now(), n, b))


RELEASE = False     # EMULATION switch: release each finished trial item (see release_child)


def wrap(f, space=None):
    """``f`` itself unless monitoring or the release emulation is on.  With ``RELEASE`` and a
    child Space ``space`` given, the trial item ``space[x]`` is released after ``f(x)``."""
    if not ON and not (RELEASE and space is not None):
        return f

    def g(x):
        v = f(x)
        if RELEASE and space is not None:
            release_child(space, x)
        if ON:
            sample('trial')
        return v
    return g


def note(tag):
    """Called from a formula (returns 0.0 so it can be added to a number)."""
    if ON:
        sample(tag)
    return 0.0


def release_child(space, b):
    """Release the finished child item ``space[b]`` of a temporary collect item from the
    parent's formula: the real ``del space[b]`` in every runtime (P-CHILD rerun; X-LEVELS
    emulated it in live modelx through private attributes).  Returns 0.0."""
    del space[b]
    return 0.0


def after(value, space, key):
    """Return ``value``; with ``RELEASE`` first release the child item ``space[key]``
    (EMULATION, used for the Path items of a Val item in the three-level layout)."""
    if RELEASE:
        release_child(space, key)
    return value
