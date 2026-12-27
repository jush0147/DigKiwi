#!/usr/bin/env bash
set -euo pipefail
b=${1:?directory with base.h}
# At handback we can have five preparation locks, still within six sources.
sed 's/assert(slack<=2\&\&t<6)/assert(slack<=5\&\&t<6)/' research/shortlists/joint.cpp > "$b/rescue.cpp"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -iquote "$b" -Iresearch/stop_search "$b/rescue.cpp" -o "$b/rescue"
python3 research/continuation_cost/rescue.py "$b" "${2:?output directory}"
