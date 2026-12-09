#!/bin/sh
# usage (under the lock): quiet-run sh gcc_levers.sh BUILD OUT VARIANT ...
# Compiles BUILD/model_cy/_mx_classes.c alone with the command setuptools used (Python's CFLAGS,
# then -ffp-contract=off) plus each VARIANT's flags, links it, and assembles OUT/VARIANT: a
# hard-linked copy of BUILD whose _mx_classes extension is the new one. Appends
# "VARIANT cc_seconds link_seconds" to OUT/gcc_levers.txt.
#   py9599: -g -Wall kept (the flags of the 9599e52 build: debug info and warnings on)
#   O3, O2, O1, O0: -g0 -w and that optimisation level (the 52ed2a8 defaults are O3)
#   clangO3, clangO1, clangO0: the same with clang 18 in place of gcc 13
B=$(cd "$1" && pwd); OUT=$2; shift 2
mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
BASE="-pthread -fno-strict-overflow -Wsign-compare -Wunreachable-code -DNDEBUG -g -O3 -Wall -O3 -fstack-protector -fstack-clash-protection -U_FORTIFY_SOURCE -D_FORTIFY_SOURCE=2 -fno-omit-frame-pointer -mno-omit-leaf-frame-pointer -fPIC -fPIC -I/root/.venv-alm/include -I/usr/local/include/python3.13"
LINK="-pthread -shared -Wl,-z,noexecstack -Wl,-z,relro -Wl,-z,now -Wl,--build-id=sha1 -Wl,--exclude-libs,ALL"
SO=$(cd "$B/model_cy" && ls _mx_classes.cpython-*.so)
echo "# $(date -u +%FT%TZ) $B" >> "$OUT/gcc_levers.txt"
for v in "$@"; do
  case $v in
    py9599) extra="" ;;
    O3) extra="-g0 -w" ;;
    O2) extra="-g0 -w -O2" ;;
    O1) extra="-g0 -w -O1" ;;
    O0) extra="-g0 -w -O0" ;;
    clangO3) extra="-g0 -w" ;;
    clangO1) extra="-g0 -w -O1" ;;
    clangO0) extra="-g0 -w -O0" ;;
    *) echo "unknown $v"; continue ;;
  esac
  rm -rf "$OUT/$v"; cp -al "$B" "$OUT/$v"
  cd "$B"
  s=$(date +%s.%N)
  case $v in clang*) CCX=clang ;; *) CCX=gcc ;; esac
  $CCX $BASE -c model_cy/_mx_classes.c -o "$OUT/$v.o" -ffp-contract=off $extra
  m=$(date +%s.%N)
  $CCX $LINK "$OUT/$v.o" -L/usr/local/lib -o "$OUT/$v.so"
  e=$(date +%s.%N)
  rm -f "$OUT/$v/model_cy/$SO"; cp "$OUT/$v.so" "$OUT/$v/model_cy/$SO"
  echo "$v $(echo "$m - $s" | bc) $(echo "$e - $m" | bc) $(stat -c %s "$OUT/$v.so")" >> "$OUT/gcc_levers.txt"
done
