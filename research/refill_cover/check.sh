#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
cargo build --locked --release
for m in screen prepare solve; do
    g++ -O3 -Wall -Wextra -std=c++20 "$m.cpp" -o "target/$m"
done
python3 source.py
target/release/refill-cover place <target/start >target/places
target/screen >target/candidates 2>target/filter
target/prepare <target/candidates >target/query
target/release/refill-cover legal <target/query >target/legal
target/solve <target/candidates >target/high 2>target/hist
python3 analyze.py >target/stats
python3 information.py >target/info
python3 count.py >target/count
python3 replay_all.py >target/played
for i in filter hist stats messages info count played demo demo-bit candidates; do
    cmp "target/$i" "evidence/$i"
done
for i in prefix places legal high third openings replays replays-bit; do
    xz -dc "evidence/$i.xz" | cmp - "target/$i"
done
echo 'Reproduced the classification, policies, counts and replays.'
if [[ ${1:-} == deep ]]; then
    python3 check_upper.py >target/upper &
    upper=$!
    python3 audit.py >target/audit
    python3 audit.py third >target/audit3
    wait "$upper"
    for i in upper audit audit3; do
        cmp "target/$i" "evidence/$i"
    done
    echo 'Confirmed independent geometry, orders and direct Stacker checks.'
fi
