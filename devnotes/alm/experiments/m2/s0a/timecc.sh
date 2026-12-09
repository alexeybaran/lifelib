#!/bin/sh
# C compiler wrapper: runs gcc (or $S0A_REALCC) with the same arguments and appends "start end rc what" to
# $S0A_CCLOG, where what is the -c source (a compile) or the -o output (a link).
s=$(date +%s.%N)
${S0A_REALCC:-gcc} "$@"
rc=$?
e=$(date +%s.%N)
what=""; prev=""
for a in "$@"; do
  [ "$prev" = "-c" ] && what="cc $a"
  [ "$prev" = "-o" ] && [ -z "$what" ] && what="link $a"
  prev="$a"
done
[ -n "$S0A_CCLOG" ] && echo "$s $e $rc $what" >> "$S0A_CCLOG"
exit $rc
