#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
mode=${1:-saved}
case "$mode" in saved|deep) ;; *) exit 2;; esac
mkdir -p target
python3 order.py target/orders >target/order-result
cmp evidence/order-result target/order-result
xz -dc evidence/orders.xz | cmp - target/orders
if [[ $mode == deep ]]; then
    sha=f898e2bc54ab4acbfcb910078d1b4598eff51830
    git cat-file -e "$sha^{commit}" 2>/dev/null || git fetch --no-tags origin "$sha"
    cargo build --release --locked --bin witness --bin verify
    python3 pair.py deep >target/pair-result
    for item in pair-out pair-keys pair-traces; do
        xz -dc "evidence/$item.xz" | cmp - "target/$item"
    done
else
    python3 pair.py >target/pair-result
fi
cmp evidence/pair-result target/pair-result
echo "OK order $mode"
