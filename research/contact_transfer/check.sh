#!/usr/bin/env bash
# From a checkout, run bash research/contact_transfer/check.sh
set -euo pipefail
cd "$(dirname "$0")"
cargo build --release --locked
python3 cases.py
target/release/contact-transfer audit <target/input >target/results
target/release/contact-transfer two <target/input >target/two
python3 study.py
python3 native.py
python3 examples.py
python3 stress.py
for name in cases results two native; do
    xz -dc "evidence/$name.xz" | cmp - "target/$name"
done
for name in counts.json examples exceptions stress subsets; do
    cmp "evidence/$name" "target/$name"
done
echo 'All contact and two-hole checks match.'
