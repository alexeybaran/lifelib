"""Measure an invocation with process-local child resource counters on Linux."""

import json
from pathlib import Path
import resource
import subprocess
import sys
import time

path, *command = sys.argv[1:]
start = time.perf_counter()
process = subprocess.run(command)
usage = resource.getrusage(resource.RUSAGE_CHILDREN)
Path(path).write_text(json.dumps(dict(wall_s=time.perf_counter() - start, user_s=usage.ru_utime,
                                      system_s=usage.ru_stime, peak_kib=usage.ru_maxrss)) + "\n")
sys.exit(process.returncode if process.returncode >= 0 else 128 - process.returncode)
