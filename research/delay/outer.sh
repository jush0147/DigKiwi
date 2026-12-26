#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
mkdir -p "$out"
# Same independent geometric relaxation on either five or seven locks.
f=research/frontier5/outer.cpp
sed -e 's/need\[5\]/need[7]/g;s/need\[4\]/need[6]/g;s/t==4/t==6/g;s/t<5/t<7/g;s/size()==5/size()==7/g' "$f" > "$out/outer7.cpp"
g++ -std=c++20 -O3 "$out/outer7.cpp" -o "$out/outer7"
g++ -std=c++20 -O3 "$f" -o "$out/outer5"
# A maximum capped at visible holes. Ignore requests that need more.
sed -e 's/(k==K||k==K-1)/(3<=k\&\&k<=K)/;s/if(result>>a\&1)continue;/if(popcount(unsigned(a))>k||result>>a\&1)continue;/' research/frontier5/schedule.cpp > "$out/short.cpp"
g++ -std=c++20 -O3 -Iresearch/stop_search -I"$out" "$out/short.cpp" -o "$out/short"
g++ -std=c++20 -O3 -Iresearch/stop_search -I"$out" research/delay/three.cpp -o "$out/three"
