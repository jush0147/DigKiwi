#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
python3 -c 'import sys; sys.exit(not __debug__)'
mkdir -p target
mode=${1:-saved}
case "$mode" in
    saved) census=saved ;;
    deep) census=full ;;
    *) echo "usage: bash check.sh [saved|deep]" >&2; exit 2 ;;
esac
if [[ "$mode" == deep ]]; then
    cargo build --release --locked
    (cd ../sixth_preview && cargo build --bin sixth-preview --release --locked)
else
    for f in evidence/{fast,serial,census,*-traces,*-moves}.xz; do
        k=${f#evidence/}
        xz -dc "$f" >"target/${k%.xz}"
    done
fi
python3 cases.py "$mode" >target/counts
python3 engine.py "$mode" >target/native-out
python3 cert.py >target/cert
python3 gaps.py >target/gaps
python3 sweep.py "$census" >target/summary
for f in evidence/*.xz; do
    k=${f#evidence/}
    xz -dc "$f" | cmp - "target/${k%.xz}"
done
for k in counts native-out cert gaps summary; do
    cmp "target/$k" "evidence/$k"
    cat "target/$k"
done
