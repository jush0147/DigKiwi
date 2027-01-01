#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
python3 -c 'import sys; sys.exit(not __debug__)'
mode=${1:-saved}
case "$mode" in saved|deep|scan) ;; *) exit 2;; esac
mkdir -p target
compare() { xz -dc "evidence/$1.xz" | cmp - "target/$1"; }
copy() { xz -dc "evidence/$1.xz" > "target/$1"; }
if [[ $mode != saved ]]; then
    cargo build --locked --release --manifest-path ../sixth_preview/Cargo.toml
fi
if [[ $mode == scan ]]; then
    python3 scan.py verbose >target/log-scan
    grep -E '^(HIT|almost)' target/log-scan | LC_ALL=C sort >target/candidates
    cmp target/candidates evidence/candidates
    python3 alternatives.py >target/options
    cmp target/options evidence/options
    echo 'OK scan'
    exit 0
fi
if [[ $mode == deep ]]; then
    sha=f898e2bc54ab4acbfcb910078d1b4598eff51830
    git cat-file -e "$sha^{commit}" 2>/dev/null || git fetch --no-tags origin "$sha"
    for key in base alt rival; do python3 generate.py "$key"; done
    for tag in '' alt-; do
        ../sixth_preview/target/release/sixth-preview slow <"target/${tag}request" >"target/${tag}scalar"
    done
    cmp target/alt-compact target/rival-compact
    python3 compare.py >target/comparison
    cmp target/comparison evidence/comparison
else
    for f in compact alt-compact; do copy "$f"; done
    cp target/alt-compact target/rival-compact
fi
for f in compact alt-compact; do compare "$f"; done
python3 certificate.py >target/result
python3 uniform.py >target/uniform
python3 weights.py >target/weights
for f in result uniform weights; do cmp "target/$f" "evidence/$f"; done
for f in solutions table uniform-table uniform-plans lines; do compare "$f"; done
for tag in '' alt- rival-; do
    if [[ $mode == saved ]]; then
        for f in start native replays traces; do copy "$tag$f"; done
    fi
    python3 replay.py "$mode" "$tag" >"target/${tag}verified"
    cmp "target/${tag}verified" "evidence/${tag}verified"
    for f in start native replays traces; do compare "$tag$f"; done
    echo "OK ${tag}verified"
done
echo "OK $mode"
