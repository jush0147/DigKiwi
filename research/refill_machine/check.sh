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
tables() {
    local t="$1"
    python3 families.py "$t" >"target/$t-search"
    compare "$t"
    python3 machine.py "$t" >"target/$t-results"
    for file in gaps-"$t" "$t"-results; do cmp "target/$file" "evidence/$file"; done
    python3 compile_book.py "$t" >"target/$t-book"
    cmp "target/$t-book" "evidence/$t-book"
    xz -dc "target/book-$t.xz" | cmp - <(xz -dc "evidence/book-$t.xz")
    echo "OK $t"
}
if [[ $mode == deep ]]; then
    sha=f898e2bc54ab4acbfcb910078d1b4598eff51830
    git cat-file -e "$sha^{commit}" 2>/dev/null || git fetch --no-tags origin "$sha"
    cargo build --release --locked --manifest-path ../sixth_preview/Cargo.toml --bin witness --bin verify
    python3 witnesses.py &
    native=$!
else
    for f in starts found replays traces; do copy "$f"; done
fi
if [[ $mode != saved ]]; then
    tables cases &
    stress=$!
    tables routes
else
    for t in routes cases; do cp "evidence/book-$t.xz" target/; done
fi
if [[ $mode == deep ]]; then
    wait "$native"
    python3 proof.py deep >target/proof
    for f in starts found replays traces; do compare "$f"; done
else
    python3 proof.py >target/proof
fi
cmp evidence/proof target/proof
compare policies
if [[ $mode != saved ]]; then wait "$stress"; fi
python3 bound.py routes cases >target/bounds
cmp evidence/bounds target/bounds
echo "OK $mode"
