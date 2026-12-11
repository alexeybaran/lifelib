#!/usr/bin/env bash
# Item 3 warm-up, second pass: data-prep (once per platform and model, as the runner does) and every step again
F=$(dirname "$(readlink -f "$0")")
cp $F/ct.py $F/change.py ~/ctest/tools/
cd ~/ctest/tools
echo "load: $(cut -d' ' -f1-3 /proc/loadavg)"
for m in myga va; do
  for p in cpp rust codon julia dotnet; do python3 ct.py base2 $m platform $p dp,lb64,lr64,gb32,gb64,gr64,gr32; done
done
