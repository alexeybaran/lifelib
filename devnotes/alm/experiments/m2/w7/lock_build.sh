#!/bin/sh
# Candidate 5 (lock on locked-Space misses): copies of two existing builds, the generated
# _mx_classes.py unchanged (lock) or with every `with self._mx_lock:` replaced by `if True:`
# (nolock: the upper bound of any lock change, single-threaded only), both re-cythonized and
# compiled with identical flags (the builds' own setup.py, Python's CFLAGS: gcc -O3 -g).
#   full_*  the full DV01 SEC build NA/dv01-9599 (compiler 9599e52), 317 lock sites
#   full_zp the full copy with the zero-pages change pasted into its _mx_sys.pxd (candidate 2;
#           every module rebuilt; its baseline is full_lock)
#   lite_*  N3's liability build liab_O3 (lite + horizon; compiler 703af87), 104 lock sites
# Run under quiet-run.  Times in /root/alm_build/m2/w7/lock/build_times.txt
D=/root/alm_build/m2/w7/lock
for v in ${@:-lite_lock lite_nolock full_lock full_nolock full_zp}; do
  case $v in full_*) MX=/root/alm_build/m2/w7/mxcy-9599e52 ;; *) MX=/root/alm_build/m2/w7/mxcy-703af87 ;; esac
  a=$(date +%s)
  (cd $D/$v && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$MX:/home/user/alm_build/m2-modelx /root/.venv-alm/bin/python setup.py build_ext --inplace -j 2 > build.log 2>&1)
  echo "$v exit $? $(( $(date +%s) - a )) s" >> $D/build_times.txt
done
