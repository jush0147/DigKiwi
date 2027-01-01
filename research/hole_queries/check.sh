#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
python3 -c 'import sys; sys.exit(not __debug__)'
mode=${1:-saved}
case "$mode" in saved|full|deep) ;; *) exit 2;; esac
mkdir -p target
compare() { xz -dc "evidence/$1.xz" | cmp - "target/$1"; }
copy() { xz -dc "evidence/$1.xz" > "target/$1"; }
run_tables() {
    python3 measure.py "$1" > "target/$2"
    compare "$1"
    cmp "evidence/$2" "target/$2"
    python3 slots.py "$1"
    compare "slots-$1"
    python3 prune.py "$1" >"target/prune-$3"
    cmp "evidence/prune-$3" "target/prune-$3"
    cmp "evidence/cuts-$1" "target/cuts-$1"
    echo "OK $1"
}
if [[ $mode == deep ]]; then
    sha=f898e2bc54ab4acbfcb910078d1b4598eff51830
    git cat-file -e "$sha^{commit}" 2>/dev/null || git fetch --no-tags origin "$sha"
    cargo build --release --locked --manifest-path ../sixth_preview/Cargo.toml --bin witness --bin verify
    python3 native.py build &
    native=$!
else
    for f in starts found replays traces; do copy "$f"; done
fi
if [[ $mode != saved ]]; then
    run_tables cases pressure c &
    stress=$!
fi
run_tables routes result r
if [[ $mode == deep ]]; then
    wait "$native"
    python3 exhibit.py deep >target/proof
    for f in starts found replays traces; do compare "$f"; done
else
    python3 exhibit.py >target/proof
fi
compare diagrams
cmp evidence/proof target/proof
if [[ $mode != saved ]]; then wait "$stress"; fi
echo "OK $mode"
