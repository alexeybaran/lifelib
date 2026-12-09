#!/bin/sh
# Build forms K, C, K+ (exported and compiled) into /root/alm_build/m2/w6/{K,C,KP}.
# Run under /home/user/alm_build/quiet-run (CPU-heavy).
cd "$(dirname "$0")"
P=/root/.venv-alm/bin/python
for f in ${@:-K C KP CT}; do
  $P build.py $f /root/alm_build/m2/w6/$f 100 5441
done
echo BUILDALL done
