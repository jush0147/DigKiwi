#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
sed 's/int delay=1;/int delay=1,roof=20;/;s/cin>>delay;/cin>>delay>>roof;/; /w.each(s,p,g,\[\&\](Move m,const Pos\& n,int ng){/a\                if(n.c.n>roof)return false;
    /kernel\[0\].each(s,q\[0\],g,\[\&\](Move m,const Pos\& n,int ng){/a\            if(n.c.n>roof)return false;
' "$out/postpone.cpp" > "$out/height.cpp"
g++ -std=c++20 -march=native -O3 -Iresearch/stop_search -I"$out" "$out/height.cpp" -o "$out/height"
g++ -std=c++20 -march=native -O3 -Iresearch/stop_search -I"$out" research/deadline_cost/third.cpp -o "$out/third"
