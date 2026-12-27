#!/usr/bin/env bash
set -euo pipefail
Q=research/shortlists
b=${1:?build}
d=${2:?data}
sed '/^int main(/,$d' "$Q/joint.cpp" > "$b/joint_impl.h"
for exe in joint defer;do
    g++ -std=c++20 -O3 -march=native -Wall -Wextra -iquote "$b" -Iresearch/stop_search "$Q/$exe.cpp" -o "$b/$exe"
    python3 -u "$Q/$exe.py" "$b" "$Q/blind" "$d"
done
