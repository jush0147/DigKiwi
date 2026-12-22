#!/bin/bash
set -euo pipefail
cargo build --locked --release --bin three
mkdir -p target/triples
cd target/triples
for n in 3 4 5 6; do
  ../release/three TIOSTZJ "$n" >"$n.txt"
done
mapfile -t hard < <(awk '$2=="impossible"{print $1}' 6.txt)
test "${#hard[@]}" -eq 11
../release/three TIOSTZJO 7 "${hard[@]}" >7.txt
../release/three TIOSTZJOZ 8 989 >8.txt
../release/three TIOSTZJZO 8 989 >zo.txt
for i in 6 5 4 3 2; do ../release/three late "$i"; done >late.txt
