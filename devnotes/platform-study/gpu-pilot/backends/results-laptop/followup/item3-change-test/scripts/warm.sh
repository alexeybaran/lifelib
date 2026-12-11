#!/usr/bin/env bash
# Item 3 warm-up: the unchanged models through every platform in the scratch tree (clean builds; information only)
cd ~/ctest/tools
echo "load: $(cut -d' ' -f1-3 /proc/loadavg)"
for m in myga va; do
  python3 ct.py base $m interp
  for p in cpp rust codon julia dotnet; do python3 ct.py base $m platform $p; done
done
