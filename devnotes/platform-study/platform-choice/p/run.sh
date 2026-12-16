#!/usr/bin/env bash
case "$1" in
  annual-[23]|credit-[234]|quarter*-*) exec python "$(dirname "$0")/variants.py" "$@" ;;
esac
exec python "$(dirname "$0")/run.py" "$@"
