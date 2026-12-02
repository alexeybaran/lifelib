#!/bin/sh
# Remainder of campaign.sh after a container restart (same configurations, each saved on completion).
set -e
cd "$(dirname "$0")"
P13=/home/user/.venv-alm/bin/python
PFT=/home/user/.venv-alm-ft/bin/python
X=/home/user/alm_build/x-liab
O=results/timing.json
HE=$X/books/hetero2000
for w in 4 2 1; do
  $PFT bench.py --py $PFT --build $X/b314k2 --book $HE --tag lib314t-hetero2000 --repeats 7 \
    --workers $w --out $O --config "--mode pershock --shocks S5"
done
$P13 bench.py --py $P13 --build $X/b313k2t --book $HE --tag tight313-hetero2000 --repeats 3 --out $O \
  --config "--mode pershock --shocks S5"
