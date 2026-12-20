#!/bin/sh
# Offline instrumentation only. Keep the frozen player, runner and source intact.
set -eu
out=$1
: "${CARGO_TARGET_DIR:?supply an absolute build directory}"
tmp=$(mktemp -d)
cp -R blockfish.proto Cargo.toml Cargo.lock blockfish-engine blockfish-client block-stacker support models "$tmp/"
ln -s "$PWD/research" "$tmp/research"
cd "$tmp"
python3 - <<'PY'
from pathlib import Path
p=Path("blockfish-engine/src/ai/flux/kite/strata.rs")
s=p.read_text()
i=s.index('        for d in [2, 8] {',s.index('fn bag_review('))
j=s.index('        Some(())',i)
p.write_text(s[:i]+"""
        let k = fr.mask.count_ones() as usize;
        assert!((2..=4).contains(&k));
        let cycle = (1..=k).product::<usize>();
        for d in [2, 8, 20] {
            let mut matrix = vec![];
            for i in 0..24 {
                let mut w = fr.world(i);
                let mut row = vec![];
                for code in 0..cycle {
                    balance(&mut w.pieces[7..], fr.mask, code, fr.cap ^ fr.rem as u64);
                    let mut values = vec![];
                    for c in pool {
                        values.push(self.sample_value(&mut buf, fr, &w, c.mv, d)?);
                    }
                    row.push((w.pieces[7..7+k].to_vec(),values));
                }
                matrix.push(row);
            }
            self.strata_log.push(serde_json::json!([d,matrix]));
        }
""" +s[j:])
PY
cargo build --locked --release -p blockfish --features strata-bag-audit --example strata_probe
cp "$CARGO_TARGET_DIR/release/examples/strata_probe" "$out"
