#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
python3 -c 'import sys; sys.exit(not __debug__)'
mkdir -p target
mode=${1:-saved}
case "$mode" in
    saved|census)
        for name in paths serial traces moves double-fast double-slow; do
            xz -dc "evidence/$name.xz" >"target/$name"
        done ;;
    deep)
        cargo build --release --locked
        cargo build --release --locked --manifest-path ../refill_reset/Cargo.toml --target-dir "$PWD/target"
        cargo build --bin sixth-preview --release --locked --manifest-path ../sixth_preview/Cargo.toml
        python3 scout.py >target/scout
        cmp target/scout evidence/scout
        python3 start.py >target/discovery
        g++ -std=c++17 -O3 probe.cpp -o target/probe
        g++ -std=c++17 -O3 opening.cpp -o target/opening
        target/probe <target/start >target/multi 2>>target/discovery
        xz -dc evidence/multi.xz | cmp - target/multi
        cmp target/discovery evidence/discovery
        target/opening >target/opening-list
        grep -Fx '1025 0 12300 J6 12412 S8 143868 L9 930812 Z0 910 T5 1022 I0 1025' target/opening-list
        python3 bridge.py >target/bridges
        grep -Fx '[[1, 1], "ITSLJZ", [8, 2, 7], [121, 1], [1017, 1], [3]]' target/bridges
        ;;
    *) echo 'usage: bash check.sh [saved|census|deep]' >&2;exit 2 ;;
esac
python3 native.py "$mode" >target/native-out
python3 witness.py >target/witness
python3 control.py >target/control
python3 tiny.py >target/tiny
cmp target/tiny evidence/tiny
python3 double.py "$mode" >target/double
if [[ "$mode" != saved ]]; then
    python3 safety.py second first routes cases >target/census
    cmp target/census evidence/census
    for name in second first routes cases; do test ! -s "target/$name-gaps"; done
fi
for name in paths serial traces moves input double-fast double-slow; do
    xz -dc "evidence/$name.xz" | cmp - "target/$name"
done
for name in native-out witness flow reset control control-gaps double; do
    cmp "target/$name" "evidence/$name"
done
test ! -s target/double-gaps
cat target/native-out target/witness target/control target/double
