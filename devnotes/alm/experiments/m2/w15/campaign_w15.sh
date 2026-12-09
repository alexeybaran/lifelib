#!/bin/sh
# W15 timing campaign: W14 (before) and W15 (after) on the three workloads at 5,000 and 100
# (time_w15.sh, 5 runs; 3 for C), the warm start (W15, option), then parallel scaling.
# Each block holds the quiet-run lock; the load at start is printed and recorded per process.
cd "$(dirname "$0")"
for W in w14 w15; do
  WHICH=$W ./time_w15.sh A 5000 5 A5000
  WHICH=$W ./time_w15.sh A 100 5 A100
  WHICH=$W ./time_w15.sh B 5000 5 B5000
  WHICH=$W ./time_w15.sh B 100 5 B100
  WHICH=$W ./time_w15.sh C 5000 3 C5000
  WHICH=$W ./time_w15.sh C 100 3 C100
done
WHICH=w15 ./time_w15.sh A 5000 5 A5000_warm --warm
WHICH=w15 ./time_w15.sh B 5000 3 B5000_warm --warm
WHICH=w15 ./time_w15.sh A 5000 5 A5000_nth4 --nth 4
WHICH=w15 W15_REUSE=0 ./time_w15.sh A 5000 3 A5000_noreuse
W15_SCEN=w14 WHICH=w15 ./time_w15.sh A 5000 3 A5000_w14scen
./par_campaign_w15.sh
