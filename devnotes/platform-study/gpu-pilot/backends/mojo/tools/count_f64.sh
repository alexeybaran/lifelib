#!/usr/bin/env bash
# Float64 instructions in a PTX file: total lines with a .f64 operand type, by opcode.
f=$1
tot=$(grep -v '^\s*//' "$f" | grep -cE '\.f64\b')
by=$(grep -v '^\s*//' "$f" | grep -oE '^\s*(@%p[0-9]+ )?[a-z]+(\.[a-z0-9]+)*\.f64' | sed -E 's/^\s*(@%p[0-9]+ )?//' | sort | uniq -c | sort -rn | awk '{printf "%s %s; ", $2, $1}')
echo "$tot | $by"
