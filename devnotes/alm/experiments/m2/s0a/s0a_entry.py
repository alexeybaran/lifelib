"""The compiler entry of dv01_sec/compiled.py (_ENTRY), with phase marks appended to $S0A_PHASES.

Marks: entry_start, trace_start/trace_end (around modelx_cython.cli.run_sample),
compile_start/compile_end (around modelx_cython.cli.compile_main: cythonize + C compiler),
entry_end. The compiler itself is not changed; its two functions are wrapped by name.
"""
import json
import os
import sys
import threading
import time

sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)

LOG = os.environ['S0A_PHASES']


def mark(event):
    with open(LOG, 'a') as f:
        f.write(json.dumps({'ev': event, 't': time.time(), 'pid': os.getpid()}) + '\n')


from modelx_cython import cli  # noqa: E402

_run_sample, _compile_main = cli.run_sample, cli.compile_main


def run_sample(*a, **k):
    mark('trace_start')
    try:
        return _run_sample(*a, **k)
    finally:
        mark('trace_end')


def compile_main(*a, **k):
    mark('compile_start')
    try:
        return _compile_main(*a, **k)
    finally:
        mark('compile_end')


cli.run_sample, cli.compile_main = run_sample, compile_main
sys.argv[0] = 'modelx_cython'
mark('entry_start')
try:
    cli.entry_point_main()
finally:
    mark('entry_end')
