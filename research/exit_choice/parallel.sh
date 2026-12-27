#!/usr/bin/env bash
set -eu
id=${1:-input}
split -n l/4 -d target/$id target/$id.
p=()
for i in 00 01 02 03; do
    target/release/exit-choice < target/$id.$i > target/$id.result.$i &
    p+=("$!")
done
for j in "${p[@]}";do wait "$j";done
cat target/$id.result.{00,01,02,03} >target/$id.result
