#!/bin/bash
# opening.sh OUT   Games whose first two pieces are S and Z in either order, which the usual start (`reject`) never deals. Shipped V2 Wide 48 Net, one thread a game.
# Build: cargo build --release --locked -p blockfish --features "decision block-stacker convert-study" --bin digkiwi-play
P=target/release/digkiwi-play; A="--strategy wide_v2 --samples 4 --leaf --threads 1 --uniform"
seed() { python3 -c "import hashlib;print(int(hashlib.sha256(b'audit opening $1').hexdigest()[:15],16))"; }
export -f seed; export P A
seq 0 1599 | xargs -P4 -I{} bash -c 's=$(seed {}); $P $A --seed $s --limit 1 --trace | head -1 | grep -qE "\"current\":\"(S\".*\"next\":\[\"Z|Z\".*\"next\":\[\"S)" && echo $s' > $1.seeds
wc -l < $1.seeds
xargs -P4 -I{} bash -c '$P $A --seed {} | tail -1' < $1.seeds > $1
