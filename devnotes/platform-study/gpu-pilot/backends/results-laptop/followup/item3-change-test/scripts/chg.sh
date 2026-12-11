#!/usr/bin/env bash
# chg.sh X: change X (A: MYGA, B: VA, C: MYGA on top of A) through the converter, the interpreter and the five back
# ends, in the scratch tree; LOOK: the converter only.
F=$(dirname "$(readlink -f "$0")")
cp $F/ct.py $F/change.py ~/ctest/tools/
cd ~/ctest/tools
X=$1; case $X in A|C|LOOK) m=myga ;; B) m=va ;; esac
echo "load: $(cut -d' ' -f1-3 /proc/loadavg)"
python3 change.py $X | tail -40
python3 ct.py $X $m convert
[ $X = LOOK ] && exit 0
python3 ct.py $X $m interp
# cpp: gpu-build reuses an existing binary without a staleness check, so its f32 binary is rebuilt first by
# loop-build f32 (found in change A; a manual step)
python3 ct.py $X $m platform cpp lb64,lr64,lb32,gb32,gb64,gr64,gr32
for p in rust codon julia dotnet; do python3 ct.py $X $m platform $p lb64,lr64,gb32,gb64,gr64,gr32; done
