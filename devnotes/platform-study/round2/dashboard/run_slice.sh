#!/bin/bash
# Round 2 dashboard slice: start the server with each engine, load-test it over HTTP, and drive the page in headless Chrome.
# Usage: run_slice.sh julia|incumbent
E=$1; HERE=$(cd "$(dirname "$0")" && pwd); PORT=$([ $E = julia ] && echo 8765 || echo 8766)
if [ $E = julia ]; then
  export PYTHON_JULIAPKG_EXE=/root/alm_build/platform-review/julia/julia-1.13.4/bin/julia JULIA_DEPOT_PATH=/root/alm_build/platform-review/julia/depot PYTHON_JULIACALL_THREADS=1
  PY=/root/alm_build/platform-review/venv/bin/python
else PY=/root/.venv-alm/bin/python; fi
echo "load average $(cut -d' ' -f1-3 /proc/loadavg)"
PYTHONDONTWRITEBYTECODE=1 $PY $HERE/server.py --engine $E --port $PORT > /tmp/claude-0/dash_$E.log 2>&1 &
SP=$!
for i in $(seq 1 240); do grep -q "ready" /tmp/claude-0/dash_$E.log 2>/dev/null && break; sleep 0.5; done
cat /tmp/claude-0/dash_$E.log | tail -2
python3 $HERE/client.py $PORT
timeout 30 google-chrome --headless=new --no-sandbox --disable-gpu --remote-debugging-port=0 --user-data-dir=/tmp/claude-0/chrome_$E "http://127.0.0.1:$PORT/?autotest=1" > /dev/null 2>&1 &
for i in $(seq 1 50); do grep -q "^PAGE" /tmp/claude-0/dash_$E.log && break; sleep 0.5; done
grep "^PAGE" /tmp/claude-0/dash_$E.log | sed 's/^PAGE/  headless Chrome driving the page (real time):/'
pkill -f "user-data-dir=/tmp/claude-0/chrome_$E" 2>/dev/null
grep VmHWM /proc/$SP/status | sed 's/^/  server process peak memory: /'
kill $SP
