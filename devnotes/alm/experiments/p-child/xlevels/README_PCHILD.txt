Copy of ../../x-levels (2026-12-02) for the P-CHILD reruns. Changes:
  * xlmon.release_child does the real `del space[b]` in every runtime (X-LEVELS emulated it in
    live modelx through private attributes); xlmon.GC follows XL_GC (0 = no gc.collect() per
    sample, to see what reference counting alone frees).
  * xlbuild builds into $XL_BUILD (default /home/user/alm_build/p-child/xlevels); sample/spec for L5.
  * xlmodel adds L5 (PathK over k, child Trial declares collect, Trial.collect(b) per trial) and
    V5 (ValK over dates, Path over k, Trial per trial: collect at each level); run_xl knows them.
  * run_pchild.sh (part A rows, modelx at 65a4bfa), run_pchild_nested.sh (part C and compiled
    rows, modelx at a5884dc), summarize_pchild.py -> results/summary.txt,
    results/answers_check.txt (all rows bit-equal to X-SBA E1).
