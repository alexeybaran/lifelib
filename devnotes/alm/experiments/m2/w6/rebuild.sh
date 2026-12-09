#!/bin/sh
# Kernels (normal and timing build) then the four compiled models.  Under quiet-run.
cd "$(dirname "$0")"
sh build_native.sh && sh build_native.sh timing && sh build_all.sh "$@"
