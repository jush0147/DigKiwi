#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
# Example only. Fix locks one and two. For locks three through k,
# distinguish only whether source seven is I or J.
sed '/for(int t=0;t<delay;t++)blocks\[t\]={all};/a\            Mask split;for(int j=0;j<int(words.size());j++)if(words[j][0]==\x27I\x27||words[j][0]==\x27J\x27)split.set(j);\n            for(int t=2;t<delay;t++)blocks[t]={split,all^split};' "$out/height.cpp" > "$out/bit.cpp"
g++ -std=c++20 -march=native -O3 -Iresearch/stop_search -iquote "$out" "$out/bit.cpp" -o "$out/preview-bit"
# A less frequent exception based on the two newly disclosed sources.
sed 's/if(words\[j\]\[0\].*)split.set(j);/if(words[j].substr(0,2)=="SL"||words[j].substr(0,2)=="LS")split.set(j);/' "$out/bit.cpp" > "$out/rare.cpp"
grep -q 'substr(0,2)=="LS"' "$out/rare.cpp"
g++ -std=c++20 -march=native -O3 -Iresearch/stop_search -iquote "$out" "$out/rare.cpp" -o "$out/rare"
