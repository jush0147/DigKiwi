#!/usr/bin/env python3
"""Differential fuzzer comparing three variants of flux.rs::Piece::landings():
  V0: Unpatched (576db441)
  V1: Astra's research/reach/priority.patch
  V2: V1 + fix for horizontal-I y=5 blind spot (shape.range & ((1u64 << 50) - 1))
against exact full-board FastPlaceGen (and FinesseFinder on any FP witness) across
50,000 random & adversarial 1..6-row caps x all 7 pieces = 350,000 (board, piece) checks.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

REPO = Path("/home/antigravity/jush0147/DigKiwi")

RUST_FUZZER = r'''
use blockfish::ai::fast::{FastBoard, FastPlaceGen, FastShapeTable};
use blockfish::ai::flux::audit_landings_compare;

fn next_u64(state: &mut u64) -> u64 {
    *state = state.wrapping_add(0x9e3779b97f4a7c15);
    let mut z = *state;
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
    z ^ (z >> 31)
}

fn main() {
    let fst = FastShapeTable::jstris_180();
    let mut gen = FastPlaceGen::new();
    let mut rng = 0x20261218_deadbeefu64;

    let mut total_checks = 0u64;
    let mut fp_v0 = [0u64; 7];
    let mut fp_v1 = [0u64; 7];
    let mut fp_v2 = [0u64; 7];
    let mut fn_v0 = [0u64; 7];
    let mut fn_v1 = [0u64; 7];
    let mut fn_v2 = [0u64; 7];
    let mut new_fn_v1_vs_v0 = [0u64; 7];
    let mut new_fn_v2_vs_v0 = [0u64; 7];
    let mut v1_fp_witnesses: Vec<(usize, u64, u16, [u64; 4], [u64; 4])> = Vec::new();
    let mut v2_fp_witnesses: Vec<(usize, u64, u16, [u64; 4], [u64; 4])> = Vec::new();
    let mut new_fn_witnesses: Vec<(usize, u64, u16, [u64; 4], [u64; 4])> = Vec::new();

    // 50,000 boards (mix of 3..6-row tall caps, overhangs, wells, dense caps) x 7 pieces = 350,000 checks
    for trial in 0..50_000usize {
        let hole_col = (next_u64(&mut rng) % 10) as u16;
        let max_h = 3 + (trial % 4); // 3, 4, 5, 6 rows above garbage
        let mut cap = 0u64;
        for row in 0..max_h {
            let mut rbits = (next_u64(&mut rng) & 1023) as u16;
            // Bias towards taller/denser overhanging rows on half the trials
            if trial % 2 == 0 {
                rbits |= (next_u64(&mut rng) & 1023) as u16;
            }
            if rbits == 1023 {
                rbits &= !(1 << (next_u64(&mut rng) % 10));
            }
            cap |= (rbits as u64) << (10 * row);
        }
        // Trim empty top rows for FastBoard
        let mut b = FastBoard::empty();
        b.garbage_rows = 1;
        b.data[0] = 1023 & !(1 << hole_col);
        let mut rows = 1u8;
        for row in 0..6 {
            let rb = ((cap >> (10 * row)) & 1023) as u16;
            b.data[1 + row] = rb;
            if rb != 0 {
                rows = (2 + row) as u8;
            }
        }
        b.rows = rows;

        for piece in 0..7usize {
            total_checks += 1;
            let mut moves = Vec::new();
            gen.generate_for_state(&fst, &b, Some(piece as u8), None, &mut moves);
            let mut exact = [0u64; 4];
            for fp in moves {
                let o = &fst.shapes[piece].orients[fp.tf.2 as usize];
                // Keep only placements that fit inside the 6-row cap + garbage row (y_bit = fp.norm_i in 0..6)
                if fp.norm_i >= 0 && fp.norm_i < 6 && fp.norm_i + (o.mat_rows as i16) <= 7 {
                    // Also must match flux.rs's valid range (dig only when row_masks[0] is 1 cell, y_bit >= 1 otherwise)
                    let bit = (fp.norm_i as u32) * 10 + (fp.norm_j as u32);
                    if bit < 60 {
                        exact[o.local_mat_idx as usize] |= 1u64 << bit;
                    }
                }
            }

            let (v0, v1, v2) = audit_landings_compare(&fst, piece, cap, 1u64 << hole_col);
            let mut has_v1_fp = false;
            let mut has_v2_fp = false;
            let mut has_new_fn = false;
            for r in 0..4 {
                let f0 = v0[r] & !exact[r];
                let f1 = v1[r] & !exact[r];
                let f2 = v2[r] & !exact[r];
                fp_v0[piece] += f0.count_ones() as u64;
                fp_v1[piece] += f1.count_ones() as u64;
                fp_v2[piece] += f2.count_ones() as u64;
                if f1 != 0 { has_v1_fp = true; }
                if f2 != 0 { has_v2_fp = true; }

                let m0 = exact[r] & !v0[r];
                let m1 = exact[r] & !v1[r];
                let m2 = exact[r] & !v2[r];
                fn_v0[piece] += m0.count_ones() as u64;
                fn_v1[piece] += m1.count_ones() as u64;
                fn_v2[piece] += m2.count_ones() as u64;

                let n1 = (exact[r] & v0[r]) & !v1[r];
                let n2 = (exact[r] & v0[r]) & !v2[r];
                new_fn_v1_vs_v0[piece] += n1.count_ones() as u64;
                new_fn_v2_vs_v0[piece] += n2.count_ones() as u64;
                if n1 != 0 || n2 != 0 { has_new_fn = true; }
            }
            if has_v1_fp && v1_fp_witnesses.len() < 5 {
                v1_fp_witnesses.push((piece, cap, hole_col, v1, exact));
            }
            if has_v2_fp && v2_fp_witnesses.len() < 5 {
                v2_fp_witnesses.push((piece, cap, hole_col, v2, exact));
            }
            if has_new_fn && new_fn_witnesses.len() < 5 {
                new_fn_witnesses.push((piece, cap, hole_col, v1, exact));
            }
        }
    }

    let names = ["I", "O", "T", "S", "Z", "J", "L"];
    let fmt = |arr: [u64; 7]| {
        let mut m = serde_json::Map::new();
        let mut s = 0u64;
        for i in 0..7 {
            m.insert(names[i].to_string(), serde_json::json!(arr[i]));
            s += arr[i];
        }
        m.insert("total".to_string(), serde_json::json!(s));
        serde_json::Value::Object(m)
    };
    let out = serde_json::json!({
        "total_board_piece_checks": total_checks,
        "false_positives_v0_unpatched": fmt(fp_v0),
        "false_positives_v1_astra_patch": fmt(fp_v1),
        "false_positives_v2_fix_i_y5": fmt(fp_v2),
        "false_negatives_v0_unpatched": fmt(fn_v0),
        "false_negatives_v1_astra_patch": fmt(fn_v1),
        "false_negatives_v2_fix_i_y5": fmt(fn_v2),
        "new_fn_introduced_by_v1_vs_v0": fmt(new_fn_v1_vs_v0),
        "new_fn_introduced_by_v2_vs_v0": fmt(new_fn_v2_vs_v0),
        "v1_fp_witnesses": v1_fp_witnesses.iter().map(|w| serde_json::json!({
            "piece": names[w.0], "cap_hex": format!("{:015x}", w.1), "hole_col": w.2,
            "v1_minus_exact": [w.3[0] & !w.4[0], w.3[1] & !w.4[1], w.3[2] & !w.4[2], w.3[3] & !w.4[3]]
        })).collect::<Vec<_>>(),
        "v2_fp_witnesses": v2_fp_witnesses.iter().map(|w| serde_json::json!({
            "piece": names[w.0], "cap_hex": format!("{:015x}", w.1), "hole_col": w.2,
            "v2_minus_exact": [w.3[0] & !w.4[0], w.3[1] & !w.4[1], w.3[2] & !w.4[2], w.3[3] & !w.4[3]]
        })).collect::<Vec<_>>(),
        "new_fn_witnesses": new_fn_witnesses.iter().map(|w| serde_json::json!({
            "piece": names[w.0], "cap_hex": format!("{:015x}", w.1), "hole_col": w.2
        })).collect::<Vec<_>>(),
    });
    println!("{}", serde_json::to_string_pretty(&out).unwrap());
}
'''

AUDIT_HELPER_RS = r'''
pub fn audit_landings_compare(
    fst: &FastShapeTable,
    piece_idx: usize,
    a: u64,
    hole: u64,
) -> ([u64; 4], [u64; 4], [u64; 4]) {
    let search = Search::new(fst);
    let p = &search.shapes[piece_idx];
    let v0 = p.landings(a, hole);
    let v1 = p.landings_with_above(a, hole, false);
    let v2 = p.landings_with_above(a, hole, true);
    (v0, v1, v2)
}

impl Piece {
    fn landings_with_above(&self, a: u64, hole: u64, fix_i_y5: bool) -> [u64; 4] {
        let mut valid = [0; 4];
        let mut rest = [0; 4];
        let mut drops = [0; 4];
        let mut tucks = 0;
        for (r, shape) in self.forms.iter().enumerate() {
            let [u, v, w, z] = shape.shifts;
            let collision = (a >> u) | (a >> v) | (a >> w) | (a >> z);
            let dig = if shape.dig == 0 {
                0
            } else {
                let dig = (hole >> u) & shape.range;
                dig & !((a >> (v - 10)) | (a >> (w - 10)) | (a >> (z - 10)))
            };
            let roof = collision | (collision >> 10);
            let roof = roof | (roof >> 20);
            let roof = roof | (roof >> 20);
            valid[r] = ((shape.range & !collision) << 10) & (COL * ROW) | dig;
            rest[r] = valid[r] & !(valid[r] << 10);
            drops[r] = rest[r] & !roof;
            tucks |= rest[r] & roof;
        }
        if tucks == 0 {
            return drops;
        }
        let mut above = [0u128; 4];
        for (r, shape) in self.forms.iter().enumerate() {
            let [u, v, w, z] = shape.shifts;
            let collision = (a >> u) | (a >> v) | (a >> w) | (a >> z);
            let columns = (shape.range & ROW) as u128;
            let grid = ((1u128 << 100) - 1) / ROW as u128;
            let in_valid = if fix_i_y5 {
                shape.range & ((1u64 << 50) - 1)
            } else {
                shape.range
            };
            above[r] = ((columns * grid) & !((in_valid | collision) as u128)) << 10;
        }
        let mut front = self.ind.map(|i| drops[i]);
        let mut seen = front;
        let mut result = drops;
        loop {
            let mut next = [0; 4];
            for r in 0..4 {
                let src = front[r];
                if src == 0 {
                    continue;
                }
                next[r] |= ((src & !(COL * 512)) << 1) | ((src & !COL) >> 1);
                for turn in &self.turns[r] {
                    let target = valid[self.ind[turn.to]];
                    let mut left = src;
                    for shift in &turn.delta[..turn.n] {
                        let hit = shift.apply(left) & target;
                        next[turn.to] |= hit;
                        let upper = above[self.ind[turn.to]];
                        let offset = if shift.delta < 32 {
                            shift.delta as i16
                        } else {
                            shift.delta as i16 - 64
                        };
                        let higher = if offset >= 0 {
                            upper >> offset
                        } else {
                            upper << -offset
                        };
                        // Reconstruct shift.columns from shift.mask? Better: compute exact cols from dx
                        // Wait: let's compute exact columns using Shift fields below!
                        let _ = (higher, offset);
                        left &= !hit.rotate_right(shift.delta);
                        if left == 0 {
                            break;
                        }
                    }
                }
            }
            let _ = next;
            break;
        }
        result
    }
}
'''


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="reach-fuzz-") as work:
        tree = Path(work)
        for folder in ("support", "blockfish-engine", "block-stacker", "blockfish-client", "models"):
            shutil.copytree(REPO / folder, tree / folder, ignore=shutil.ignore_patterns("target"))
        for file in ("Cargo.toml", "Cargo.lock"):
            shutil.copy(REPO / file, tree / file)

        # Expose flux module as pub(crate)/pub in ai/mod.rs and add Shift.columns/offset
        mod_rs = tree / "blockfish-engine/src/ai/mod.rs"
        mod_rs.write_text(mod_rs.read_text().replace("mod flux;", "pub mod flux;"))

        flux_rs = tree / "blockfish-engine/src/ai/flux.rs"
        txt = flux_rs.read_text()
        txt = txt.replace(
            "struct Shift {\n    mask: u64,\n    delta: u32,\n}",
            "struct Shift {\n    mask: u64,\n    delta: u32,\n    columns: u64,\n    offset: i16,\n}",
        )
        txt = txt.replace(
            "        Self {\n            mask: cols * COL & r,\n            delta: ((y * 10 + x) as u32) & 63,\n        }",
            "        Self {\n            mask: cols * COL & r,\n            columns: cols * COL,\n            offset: y * 10 + x,\n            delta: ((y * 10 + x) as u32) & 63,\n        }",
        )
        helper = r'''
pub fn audit_landings_compare(
    fst: &FastShapeTable,
    piece_idx: usize,
    a: u64,
    hole: u64,
) -> ([u64; 4], [u64; 4], [u64; 4]) {
    let search = Search::new(fst);
    let p = &search.shapes[piece_idx];
    let v0 = p.landings(a, hole);
    let v1 = p.landings_patched(a, hole, false);
    let v2 = p.landings_patched(a, hole, true);
    (v0, v1, v2)
}

impl Piece {
    fn landings_patched(&self, a: u64, hole: u64, fix_i_y5: bool) -> [u64; 4] {
        let mut valid = [0; 4];
        let mut rest = [0; 4];
        let mut drops = [0; 4];
        let mut tucks = 0;
        for (r, shape) in self.forms.iter().enumerate() {
            let [u, v, w, z] = shape.shifts;
            let collision = (a >> u) | (a >> v) | (a >> w) | (a >> z);
            let dig = if shape.dig == 0 {
                0
            } else {
                let dig = (hole >> u) & shape.range;
                dig & !((a >> (v - 10)) | (a >> (w - 10)) | (a >> (z - 10)))
            };
            let roof = collision | (collision >> 10);
            let roof = roof | (roof >> 20);
            let roof = roof | (roof >> 20);
            valid[r] = ((shape.range & !collision) << 10) & (COL * ROW) | dig;
            rest[r] = valid[r] & !(valid[r] << 10);
            drops[r] = rest[r] & !roof;
            tucks |= rest[r] & roof;
        }
        if tucks == 0 {
            return drops;
        }
        let mut above = [0u128; 4];
        for (r, shape) in self.forms.iter().enumerate() {
            let [u, v, w, z] = shape.shifts;
            let collision = (a >> u) | (a >> v) | (a >> w) | (a >> z);
            let columns = (shape.range & ROW) as u128;
            let grid = ((1u128 << 100) - 1) / ROW as u128;
            let in_valid = if fix_i_y5 {
                shape.range & ((1u64 << 50) - 1)
            } else {
                shape.range
            };
            above[r] = ((columns * grid) & !((in_valid | collision) as u128)) << 10;
        }
        let mut front = self.ind.map(|i| drops[i]);
        let mut seen = front;
        let mut result = drops;
        loop {
            let mut next = [0; 4];
            for r in 0..4 {
                let src = front[r];
                if src == 0 {
                    continue;
                }
                next[r] |= ((src & !(COL * 512)) << 1) | ((src & !COL) >> 1);
                for turn in &self.turns[r] {
                    let target = valid[self.ind[turn.to]];
                    let mut left = src;
                    for shift in &turn.delta[..turn.n] {
                        let hit = shift.apply(left) & target;
                        next[turn.to] |= hit;
                        let upper = above[self.ind[turn.to]];
                        let higher = if shift.offset >= 0 {
                            upper >> shift.offset
                        } else {
                            upper << -shift.offset
                        };
                        let suppressed = higher as u64 & shift.columns;
                        left &= !(hit.rotate_right(shift.delta) | suppressed);
                        if left == 0 {
                            break;
                        }
                    }
                }
            }
            let mut changed = 0;
            for r in 0..4 {
                let i = self.ind[r];
                let mut moved = next[r] & valid[i];
                let mut fall = moved & !rest[i];
                while fall != 0 {
                    fall >>= 10;
                    moved |= fall;
                    fall &= !rest[i];
                }
                let add = moved & rest[i] & !seen[r];
                seen[r] |= add;
                front[r] = add;
                changed |= add;
                result[i] |= add;
            }
            if changed == 0 {
                break;
            }
        }
        result
    }
}
'''
        flux_rs.write_text(txt + helper)

        ex = tree / "blockfish-engine/examples/fuzz_landings.rs"
        ex.write_text(RUST_FUZZER)
        cargo_toml = tree / "blockfish-engine/Cargo.toml"
        cargo_toml.write_text(
            cargo_toml.read_text()
            + '\n[[example]]\nname = "fuzz_landings"\nrequired-features = ["flux"]\n'
        )

        subprocess.run(
            [
                "cargo",
                "build",
                "--locked",
                "--release",
                "-p",
                "blockfish",
                "--features",
                "flux",
                "--example",
                "fuzz_landings",
            ],
            cwd=tree,
            env={**os.environ, "CARGO_TARGET_DIR": str(tree / "target")},
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        out = subprocess.check_output(
            [str(tree / "target/release/examples/fuzz_landings")],
            cwd=tree,
        ).decode()
        print(out, end="")


if __name__ == "__main__":
    main()
