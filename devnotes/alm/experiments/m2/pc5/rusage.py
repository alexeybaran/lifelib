"""Run a command; print its wall time and the largest peak RSS among its waited-for descendants."""
import resource
import subprocess
import sys
import time

t0 = time.perf_counter()
rc = subprocess.run(sys.argv[1:]).returncode
print(f'Elapsed wall {time.perf_counter() - t0:.1f} s; Maximum resident (largest child) '
      f'{resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024:.0f} MB; exit {rc}')
sys.exit(rc)
