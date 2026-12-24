#!/bin/sh
# Offline simulator only. Offline.sh [STRATEGY] [--opening | --bound TARGET]
cd "$(dirname "$0")" || exit 1
strategy=${1:-wide_v2_48_net}
[ $# -gt 0 ] && shift
exec node demo.mjs --strategy "$strategy" --pps 2 "$@"
