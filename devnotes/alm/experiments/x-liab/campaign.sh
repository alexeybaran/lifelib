#!/bin/sh
# X-LIAB timing campaign (the numbers of record): fresh process per repeat, taskset -c 0 for
# one thread, 7 repeats unless noted.  Builds in /home/user/alm_build/x-liab (build.py).
set -e
cd "$(dirname "$0")"
P13=/home/user/.venv-alm/bin/python
PFT=/home/user/.venv-alm-ft/bin/python
X=/home/user/alm_build/x-liab
O=results/timing.json
TW=$X/books/twins1050
HE=$X/books/hetero2000
R=${REPEATS:-7}
# 1. library spec (t = 1,322), 3.13, twins book (X-SKEL's 1,050 policies), 42 closes, path 1
$P13 bench.py --py $P13 --build $X/b313k2 --book $TW --tag lib313-twins1050 --repeats $R --out $O \
  --config "--mode pershock --shocks S12" --config "--mode pershock --shocks S5" \
  --config "--mode pershock --shocks BASE" --config "--mode pershock --shocks PAR" \
  --config "--mode k --group 0 --restart 0" --config "--mode k --group 0 --restart 1"
# 2. heterogeneous book
$P13 bench.py --py $P13 --build $X/b313k2 --book $HE --tag lib313-hetero2000 --repeats $R --out $O \
  --config "--mode pershock --shocks S5" --config "--mode pershock --shocks BASE" \
  --config "--mode k --group 0 --restart 1"
$P13 bench.py --py $P13 --build $X/b313k2 --book $HE --tag lib313-hetero2000 --repeats 3 --out $O \
  --config "--mode pershock --shocks S12" --config "--mode k --group 0 --restart 0"
# 3. caches sized to the book (t = 760)
$P13 bench.py --py $P13 --build $X/b313k2t --book $TW --tag tight313-twins1050 --repeats 3 --out $O \
  --config "--mode pershock --shocks S5" --config "--mode k --group 0 --restart 1"
$P13 bench.py --py $P13 --build $X/b313k2t --book $HE --tag tight313-hetero2000 --repeats 3 --out $O \
  --config "--mode pershock --shocks S5"
# 4. free-threaded 3.14t: 1, 2, 4 workers (not pinned), per-shock items, five keys
for w in 1 2 4; do
  $PFT bench.py --py $PFT --build $X/b314k2 --book $HE --tag lib314t-hetero2000 --repeats $R \
    --workers $w --out $O --config "--mode pershock --shocks S5"
done
