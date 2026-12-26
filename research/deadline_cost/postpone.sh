#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
# Suppress access to new previews for the first k whole decisions.
sed -e 's/vector<Mask> blocks\[4\];/vector<Mask> blocks[6]; int delay=1;/' \
    -e '/^            assert(6<=goal/i\            cin>>delay;assert(1<=delay\&\&delay<=6);' \
    -e '/^            setup(pool);/a\            for(int t=0;t<delay;t++)blocks[t]={all};' \
    -e 's/t<4?mask/t<max(delay,4)?mask/;s/if(t>=4){/if(t>=max(delay,4)){/' \
    research/deadline_cost/ten.cpp > "$out/postpone.cpp"
g++ -std=c++20 -march=native -O3 -Iresearch/stop_search -I"$out" "$out/postpone.cpp" -o "$out/postpone"
