#!/bin/sh
# W14 timing campaign: A (and f10's base, F), B and C batches (time_w14.sh), then parallel scaling.
# Each block holds the quiet-run lock; the load at start is printed and recorded per process.
cd "$(dirname "$0")"
MEM=default ./time_w14.sh A 5000 5 A5000_default
./time_w14.sh A 5000 5 A5000_trim
./time_w14.sh A 5000 5 A5000_trim_warm --warm
./time_w14.sh A 100 5 A100_trim
./time_w14.sh F 5000 5 F5000_trim
./time_w14.sh B 5000 5 B5000_trim
./time_w14.sh B 100 5 B100_trim
./time_w14.sh B 5000 3 B5000_trim_warm --warm
./time_w14.sh C 5000 3 C5000_trim
./time_w14.sh C 100 3 C100_trim
./par_campaign.sh
