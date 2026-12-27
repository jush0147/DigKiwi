#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
mode=${1:-curve}
split -n l/4 -d target/roots target/in
p=()
for i in 00 01 02 03;do
    target/release/handoff "$mode" <target/in$i >target/$mode.$i &
    p+=("$!")
done
for id in "${p[@]}";do wait "$id";done
cat target/$mode.{00,01,02,03} >target/$mode
