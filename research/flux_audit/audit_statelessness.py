#!/usr/bin/env python3
"""Adversarial statelessness & zero-future-channel audit for Flux.

Builds a standalone Rust test harness in a temporary directory against the
frozen blockfish-engine (without modifying any repository files) and verifies:
1. Every single turn (0..158) of seed 15818451016100473251 produces the EXACT
   same inputs, placement, rating, and node count when evaluated by a brand-new
   FastAI given ONLY the visible Snapshot + GameContext (no Stacker, no seed,
   no PRNG, no future pieces, no future holes).
2. Reusing a single FastAI across all 159 turns in REVERSE order (158 -> 0)
   produces the exact same decisions, proving zero cross-turn state leakage.
3. Also verifies whether FastShapeTable::jstris_180() inherits the I >2 kick #5
   typo from support/guideline.json.
"""
from __future__ import annotations

import gzip
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

REPO = Path("/home/antigravity/jush0147/DigKiwi")
TRACE = REPO / "research/flux/evidence/15818451016100473251.jsonl.gz"

RUST_HARNESS = r'''
use blockfish::ai::{
    fast::{idx_to_color, FastShapeTable},
    panel::Panel,
    BeamConfig, FastAI, GameContext, LandingCache, Snapshot, SpatialValueModel,
};
use blockfish::{BasicMatrix, Color, Input};
use serde_json::Value;
use std::io::{self, BufRead};
use std::sync::Arc;

fn char_to_color(c: char) -> Color {
    let idx = match c {
        'I' => 0,
        'O' => 1,
        'T' => 2,
        'S' => 3,
        'Z' => 4,
        'J' => 5,
        'L' => 6,
        _ => panic!("bad color {}", c),
    };
    idx_to_color(idx)
}

fn make_ai(model: &Arc<SpatialValueModel>) -> FastAI {
    let mut cfg = BeamConfig::default();
    cfg.rollout_top_k = 0;
    cfg.beam_width = 80;
    cfg.max_per_root = 16;
    cfg.bag_det_extend = true;
    cfg.simulate_cheese_spawn = true;
    cfg.jstris_official_rules = true;
    cfg.root_pimc_prescreen_worlds = 0;
    cfg.root_pimc_roots = 32;
    cfg.root_pimc_fine_roots = 10;
    cfg.root_pimc_worlds = 16;
    cfg.root_pimc_horizon = 10;
    cfg.root_pimc_width = 36;
    cfg.root_pimc_margin = 500;
    cfg.root_pimc_weight_pct = 100;
    cfg.root_pimc_cvar_pct = 25;
    cfg.exact_mlp_bound = true;
    cfg.no_hallucinated_goal = true;
    cfg.endgame_solver = true;
    cfg.spatial_model = Some(Arc::clone(model));
    let mut ai = FastAI::new(cfg);
    ai.set_landing_cache(LandingCache::On);
    ai.set_panel(Some(Panel::Margin));
    ai
}

fn parse_turn(v: &Value) -> (usize, Snapshot, GameContext, String, usize, i64) {
    let turn = v["turn"].as_u64().unwrap() as usize;
    let g = v["g"].as_u64().unwrap() as u16;
    let rem = v["remaining"].as_u64().unwrap() as u16;
    let mask = v["mask"].as_u64().unwrap() as u8;
    let rows = v["rows"].as_array().unwrap();
    let mut matrix = BasicMatrix::with_cols(10);
    for (i, r) in rows.iter().enumerate() {
        let bits = r.as_u64().unwrap();
        for j in 0..10 {
            if (bits >> j) & 1 != 0 {
                matrix.set((i as u16, j as u16));
            }
        }
    }
    let hold = v["hold"].as_str().map(|s| char_to_color(s.chars().next().unwrap()));
    let cur = char_to_color(v["cur"].as_str().unwrap().chars().next().unwrap());
    let mut queue = vec![cur];
    for q in v["q"].as_array().unwrap() {
        queue.push(char_to_color(q.as_str().unwrap().chars().next().unwrap()));
    }
    let snap = Snapshot { matrix, hold, queue };
    let ctx = GameContext {
        garbage_rows: Some(g),
        remaining_garbage: Some(rem),
        next_bag_mask: Some(mask),
    };
    let path = v["path"].as_str().unwrap().to_string();
    let nodes = v["nodes"].as_u64().unwrap() as usize;
    let rating = v["selected"][5].as_i64().unwrap();
    (turn, snap, ctx, path, nodes, rating)
}

fn main() {
    let fst = FastShapeTable::jstris_180();
    let i_cw_1_to_2 = &fst.shapes[0].orients[1].kicks_cw[..fst.shapes[0].orients[1].n_kicks_cw as usize];
    println!("FST_I_CW_1_TO_2={:?}", i_cw_1_to_2);

    let mut net = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
    net.prepare_fast();
    let model = Arc::new(net);

    let mut turns = Vec::new();
    for line in io::stdin().lock().lines() {
        let v: Value = serde_json::from_str(&line.unwrap()).unwrap();
        if v.get("turn").is_some() {
            turns.push(parse_turn(&v));
        }
    }
    assert_eq!(turns.len(), 159);

    // Test 1: Brand-new FastAI per turn, visible state only
    for (turn, snap, ctx, expected_path, expected_nodes, expected_rating) in &turns {
        let mut ai = make_ai(&model);
        let mv = ai.search_with_ctx(snap, *ctx).expect("no move");
        let mut keys = mv.inputs;
        assert_eq!(keys.pop(), Some(Input::HD));
        assert_eq!(format!("{:?}", keys), *expected_path, "fresh path mismatch at turn {}", turn);
        assert_eq!(mv.nodes_evaluated, *expected_nodes, "fresh nodes mismatch at turn {}", turn);
        assert_eq!(mv.rating, *expected_rating, "fresh rating mismatch at turn {}", turn);
    }
    println!("FRESH_AI_ALL_159_TURNS_EXACT_MATCH=true");

    // Test 2: Single reused FastAI in REVERSE order (158 -> 0)
    let mut shared_ai = make_ai(&model);
    for (turn, snap, ctx, expected_path, expected_nodes, expected_rating) in turns.iter().rev() {
        let mv = shared_ai.search_with_ctx(snap, *ctx).expect("no move");
        let mut keys = mv.inputs;
        assert_eq!(keys.pop(), Some(Input::HD));
        assert_eq!(format!("{:?}", keys), *expected_path, "reverse path mismatch at turn {}", turn);
        assert_eq!(mv.nodes_evaluated, *expected_nodes, "reverse nodes mismatch at turn {}", turn);
        assert_eq!(mv.rating, *expected_rating, "reverse rating mismatch at turn {}", turn);
    }
    println!("REVERSE_ORDER_REUSED_AI_ALL_159_TURNS_EXACT_MATCH=true");
}
'''


def main() -> None:
    trace_bytes = gzip.decompress(TRACE.read_bytes())
    with tempfile.TemporaryDirectory(prefix="flux-stateless-") as work:
        tree = Path(work)
        for folder in ("support", "blockfish-engine", "block-stacker", "blockfish-client", "models"):
            shutil.copytree(REPO / folder, tree / folder, ignore=shutil.ignore_patterns("target"))
        for file in ("Cargo.toml", "Cargo.lock"):
            shutil.copy(REPO / file, tree / file)
        ex = tree / "blockfish-engine/examples/stateless_audit.rs"
        ex.write_text(RUST_HARNESS)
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
                "stateless_audit",
            ],
            cwd=tree,
            env={**os.environ, "CARGO_TARGET_DIR": str(tree / "target")},
            check=True,
        )
        out = subprocess.check_output(
            [str(tree / "target/release/examples/stateless_audit")],
            input=trace_bytes,
            cwd=tree,
        ).decode()
        print(out, end="")


if __name__ == "__main__":
    main()
