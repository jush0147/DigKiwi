#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p target
python3 -c 'import sys; sys.exit(not __debug__)'
opus=5d6b98ac7df16b438c9f2d8a0070e40ec486aa6d
astra=f898e2bc54ab4acbfcb910078d1b4598eff51830
for sha in "$opus" "$astra"; do
    git cat-file -e "$sha^{commit}" 2>/dev/null || git fetch --no-tags origin "$sha"
done
for file in order_boards order_parts; do
    git show "$opus:research/ties/$file.txt.gz" | gzip -dc >"target/$file"
done
python3 audit/traces.py >target/obs
cmp target/obs audit/obs
cargo build --release --locked --bin audit_opus
target/release/audit_opus <target/op >target/audit-out
target/release/audit_opus <target/refills >target/returns
python3 audit/compare.py >target/cross
cmp target/cross audit/cross
for file in pairs back; do xz -dc "audit/$file.xz" | cmp - "target/$file"; done
echo "verified #379 and #352 at the two-hole horizon"
