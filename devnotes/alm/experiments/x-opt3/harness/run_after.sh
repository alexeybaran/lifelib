#!/bin/bash
cd "$(dirname "$0")"
uptime >> ../results/raw/grid.uptime
./run_rest.sh > ../results/raw/rest.log 2>&1
./run_fix.sh >> ../results/raw/rest.log 2>&1
uptime >> ../results/raw/grid.uptime
