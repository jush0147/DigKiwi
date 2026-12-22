#!/usr/bin/env bash
# same.sh OLD_PLAY NEW_PLAY STRATEGY SEED: every lock must match, with one thread and with three.
set -euo pipefail
moves() { "$1" --seed "$4" --strategy "$3" --trace "${@:5}" | sed -E 's/,"wall_us":[0-9]+//' | md5sum; }
a=$(moves "$1" . "$3" "$4") b=$(moves "$2" . "$3" "$4") c=$(moves "$2" . "$3" "$4" --threads 3)
[ "$a" = "$b" ] && [ "$a" = "$c" ] && echo "same $3 $4" || { echo "DIFFERENT $3 $4"; exit 1; }
