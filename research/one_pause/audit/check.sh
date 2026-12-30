#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p target
ref=00d256dfd4cc6990eb21b33cf7311c6cd65ca839
blob=99c1e6b758a0ebbf6edd95bb60238301f92f3654
if [[ ! -f target/twins || $(git hash-object target/twins) != "$blob" ]]; then
    git cat-file -e "$ref^{commit}" 2>/dev/null || git fetch --no-tags origin "$ref"
    git show "$ref:research/last_chance/results/twins.json" >target/twins
fi
test "$(git hash-object target/twins)" = "$blob"
cargo build --release --locked --bin twins --bin closure
for mode in twins closure; do
    target/release/"$mode" <target/twins >target/"$mode".out
    cmp "audit/$mode.out" "target/$mode.out"
done
echo 'OK #387 twins and deletion'
