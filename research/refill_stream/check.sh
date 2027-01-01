#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
if [[ -n ${PYTHONOPTIMIZE:-} ]]; then echo "Use Python assertions" >&2; exit 1; fi
mkdir -p target
case ${1:-saved} in
    saved) mode=saved ;;
    deep|full) mode=deep ;;
    *) echo "Usage: bash check.sh [saved|deep|full]" >&2; exit 2 ;;
esac
for f in evidence/*.xz; do
    file=${f#evidence/}
    xz -dc "$f" >"target/${file%.xz}"
done
if [[ "$mode" == deep ]]; then
    cargo build --release --locked
    python3 worlds.py >target/native-log
    cmp target/native-log evidence/native-log
fi
python3 profiles.py >target/profiles
cmp target/profiles evidence/profiles
python3 causal.py "$mode" >target/proof
cmp target/proof evidence/proof
if [[ ${1:-saved} == full ]]; then
    for batch in first second routes cases; do
        python3 stream.py "$batch"
    done
fi
python3 reset.py >target/reset
cmp target/reset evidence/reset
for f in evidence/*.xz; do
    file=${f#evidence/}
    xz -dc "$f" | cmp - "target/${file%.xz}"
done
cat target/profiles target/proof target/reset
