//! BC-5 Self-Play Data Collector (Multi-Threaded per Shard)
//!
//! Plays official 100L Cheese Race (`block-stacker` Guideline SRS, `p=5`) using the
//! verified stronger teacher (`H=10, B=36, W=16, cvar=25, exact_mlp_bound=true`).
//!
//! Records for every completed 100L game (`ds == 100`):
//!   1. `VAL` lines: exact turn-start state `(board, rem_g, g_rows, in_hand, avail_mask)`
//!      + exact realized `L_rem = total_pcs - step` (unbiased ground truth)
//!      + `H=10, B=36` PIMC search value `pimc_cp`.
//!   2. `PAIR` lines: `H=10, B=36` Top-1 vs Top-2/Top-3 afterstates whenever
//!      `10 <= margin_cp <= 400` (distills `H=10` preference into leaf value function).
//!
//! CLI: `bc5_collect <seed_start> <count> <threads> <out_tsv>`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlaceGen, FastShapeTable, EMPTY_ROW},
        BagTracker, BeamConfig, FastAI, GameContext, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use std::convert::TryInto;
use std::fs::File;
use std::io::{BufWriter, Write};
use std::sync::{Arc, Mutex};
use std::time::Instant;

const PINNED_MODEL_PATH: &str = "models/spatial_bc4.txt";

fn garbage_rows(stacker: &Stacker) -> u16 {
    let mut max_g = 0u16;
    let mut any_g = false;
    for ((r, _), cc) in stacker.matrix() {
        if cc == 'G' {
            any_g = true;
            max_g = max_g.max(r + 1);
        }
    }
    if any_g { max_g } else { 0 }
}

fn snapshot_to_fast_board(st: &Stacker, g_rows: u16) -> FastBoard {
    let mut b = FastBoard::empty();
    let mut max_r = 0usize;
    for ((r, c), _cc) in st.matrix() {
        let ru = r as usize;
        let cu = c as usize;
        if ru < 32 && cu < 10 {
            if b.data[ru] == EMPTY_ROW {
                b.data[ru] = EMPTY_ROW;
            }
            b.data[ru] |= 1u16 << cu;
            max_r = max_r.max(ru + 1);
        }
    }
    b.rows = max_r.max(g_rows as usize) as u8;
    b.garbage_rows = g_rows as u8;
    b
}

fn encode_board_hex(b: &FastBoard) -> String {
    let n = b.rows as usize;
    if n == 0 {
        return "-".to_string();
    }
    let mut s = String::with_capacity(n * 4);
    for r in 0..n {
        if r > 0 {
            s.push(':');
        }
        use std::fmt::Write as _;
        let _ = write!(&mut s, "{:x}", b.data[r] & 0x3FF);
    }
    s
}

fn avail_mask_from_q(held: Option<u8>, q_cursor: usize, q: &[u8], bag_mask: u8) -> u8 {
    let start = if held.is_some() { q_cursor } else { q_cursor + 1 };
    if start >= q.len() {
        return bag_mask;
    }
    let end = q.len().min(start + 3);
    let mut m = 0u8;
    for &p in &q[start..end] {
        m |= 1u8 << p;
    }
    m
}

fn hand_piece(held: Option<u8>, q_cursor: usize, q: &[u8]) -> Option<u8> {
    if held.is_some() {
        held
    } else {
        q.get(q_cursor).copied()
    }
}

fn build_teacher_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
    let mut c = BeamConfig::default();
    c.spatial_model = Some(sm);
    c.rollout_top_k = 0;
    c.beam_width = 80;
    c.max_per_root = 16;
    c.bag_det_extend = true;
    c.endgame_solver = true;
    c.simulate_cheese_spawn = true;
    c.spatial_rerank_only = false;
    c.spatial_no_pe_internal = false;
    c.root_pimc_prescreen_worlds = 0;
    c.root_pimc_roots = 32;
    c.root_pimc_fine_roots = 10;
    c.root_pimc_worlds = 16;
    c.root_pimc_horizon = 10;
    c.root_pimc_width = 36;
    c.root_pimc_margin = 500;
    c.root_pimc_weight_pct = 100;
    c.root_pimc_steady_g4 = false;
    c.root_pimc_cvar_pct = 25;
    c.exact_mlp_bound = true;
    c
}

struct ValRow {
    step: usize,
    rem_g: u16,
    g_rows: u8,
    in_hand: i8,
    avail_mask: u8,
    pimc_cp: i64,
    rows_hex: String,
}

fn play_and_collect(seed: u64, sm: Arc<SpatialValueModel>) -> (usize, usize, f64, Vec<String>) {
    let rules = Ruleset::guideline();
    let mut gcfg = BSConfig::default();
    gcfg.garbage.total_lines = Some(100);
    gcfg.prng_seed = Some(seed);
    let mut st = Stacker::new(rules.into(), gcfg);
    let mut ai = FastAI::new(build_teacher_cfg(sm));
    let mut bt = BagTracker::new();
    let fst = FastShapeTable::srs();
    let mut pgen = FastPlaceGen::new();
    let mut places = Vec::with_capacity(128);

    let t0 = Instant::now();
    let mut ds_total = 0usize;
    let mut pieces = 0usize;
    let mut val_rows: Vec<ValRow> = Vec::with_capacity(200);
    let mut pair_lines: Vec<String> = Vec::with_capacity(256);

    while ds_total < 100 && st.current_piece_type().is_some() && pieces < 400 {
        let snap = match st.snapshot() {
            Some(s) => s,
            None => break,
        };
        let g_rows = garbage_rows(&st);
        let rem_g = 100usize.saturating_sub(ds_total) as u16;
        let bag_mask = bt.observe(snap.hold, &snap.queue);
        let ctx = GameContext {
            garbage_rows: Some(g_rows),
            remaining_garbage: Some(rem_g),
            next_bag_mask: Some(bag_mask),
        };
        let res = match ai.search_with_ctx(&snap, ctx) {
            Some(r) => r,
            None => break,
        };

        let root_b = snapshot_to_fast_board(&st, g_rows);
        let hold0 = snap.hold.map(|c| color_to_idx(c) as u8);
        let q_idx: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
        let ih0 = hand_piece(hold0, 0, &q_idx).map(|x| x as i8).unwrap_or(-1);
        let av0 = avail_mask_from_q(hold0, 0, &q_idx, bag_mask);

        val_rows.push(ValRow {
            step: pieces,
            rem_g,
            g_rows: root_b.garbage_rows,
            in_hand: ih0,
            avail_mask: av0,
            pimc_cp: res.rating,
            rows_hex: encode_board_hex(&root_b),
        });

        // Collect Top-1 vs Top-2/Top-3 preference pairs (only for non-terminal midgame states)
        let top = ai.last_top_candidates();
        if rem_g >= 5 && top.len() >= 2 && res.rating > -1_000_000 && res.rating < 1_000_000 {
            let cur0 = q_idx.first().copied();
            let c_h0 = if hold0.is_some() { hold0 } else { q_idx.get(1).copied() };
            pgen.generate_for_state(&fst, &root_b, cur0, c_h0, &mut places);

            let resolve_after = |cand: (char, i16, i16, u8, bool, i64)| -> Option<(u16, u8, i8, u8, String)> {
                let (ch, ni, nj, rot, dh, _) = cand;
                let c_idx = color_to_idx(ch.try_into().ok()?) as u8;
                let fp = places.iter().find(|p| {
                    p.did_hold == dh && p.color_idx == c_idx && p.norm_i == ni && p.norm_j == nj && p.tf.2 as u8 == rot
                })?;
                let mut b2 = root_b;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (_, ds2, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                let rg2 = rem_g.saturating_sub(ds2 as u16);
                let (nh2, qc2) = if fp.did_hold {
                    if hold0.is_some() { (cur0, 1usize) } else { (cur0, 2usize) }
                } else {
                    (hold0, 1usize)
                };
                let ih2 = hand_piece(nh2, qc2, &q_idx).map(|x| x as i8).unwrap_or(-1);
                let av2 = avail_mask_from_q(nh2, qc2, &q_idx, bag_mask);
                Some((rg2, b2.garbage_rows, ih2, av2, encode_board_hex(&b2)))
            };

            let best_sc = top[0].5;
            if let Some(a0) = resolve_after(top[0]) {
                for &alt in top.iter().skip(1).take(2) {
                    let margin = alt.5 - best_sc;
                    if margin >= 10 && margin <= 400 {
                        if let Some(a1) = resolve_after(alt) {
                            if a0.4 != a1.4 || a0.0 != a1.0 {
                                pair_lines.push(format!(
                                    "PAIR\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                                    seed, pieces, margin,
                                    a0.0, a0.1, a0.2, a0.3, a0.4,
                                    a1.0, a1.1, a1.2, a1.3, a1.4
                                ));
                            }
                        }
                    }
                }
            }
        }

        let mut inps = res.inputs;
        if inps.pop() != Some(Input::HD) {
            break;
        }
        st.run(inps);
        let (_l, ds) = st.hard_drop();
        pieces += 1;
        ds_total += ds;
    }

    let dt = t0.elapsed().as_secs_f64();
    let mut lines = Vec::with_capacity(val_rows.len() + pair_lines.len());
    if ds_total == 100 {
        for r in val_rows {
            let l_rem = pieces - r.step;
            lines.push(format!(
                "VAL\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                seed, r.step, pieces, l_rem, r.rem_g, r.g_rows, r.in_hand, r.avail_mask, r.pimc_cp, r.rows_hex
            ));
        }
        lines.extend(pair_lines);
    }
    (pieces, ds_total, dt, lines)
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let seed_start: u64 = args.get(0).and_then(|s| s.parse().ok()).unwrap_or(400001);
    let count: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(16);
    let threads: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(4).max(1);
    let out_path = args.get(3).map(|s| s.as_str()).unwrap_or("out/bc5_data.tsv");

    let mut sm = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).expect("load spatial_bc4.txt");
    sm.prepare_fast();
    let sm = Arc::new(sm);

    if let Some(parent) = std::path::Path::new(out_path).parent() {
        let _ = std::fs::create_dir_all(parent);
    }
    let writer = Arc::new(Mutex::new(BufWriter::new(File::create(out_path).expect("create out_path"))));
    let next_idx = Arc::new(Mutex::new(0usize));
    let stats = Arc::new(Mutex::new((0usize, 0usize, 0usize))); // (done, sum_pcs, total_lines)

    let t0 = Instant::now();
    println!(
        "=== BC-5 H10/B36 Data Collection: seeds {}..={} (count={}, threads={}, out={}) ===",
        seed_start, seed_start + count as u64 - 1, count, threads, out_path
    );
    let _ = std::io::stdout().flush();

    std::thread::scope(|s| {
        for _ in 0..threads {
            let sm = sm.clone();
            let writer = writer.clone();
            let next_idx = next_idx.clone();
            let stats = stats.clone();
            s.spawn(move || loop {
                let idx = {
                    let mut g = next_idx.lock().unwrap();
                    if *g >= count { break; }
                    let v = *g;
                    *g += 1;
                    v
                };
                let seed = seed_start + idx as u64;
                let (pcs, ds, dt, lines) = play_and_collect(seed, sm.clone());
                let n_lines = lines.len();
                {
                    let mut w = writer.lock().unwrap();
                    for line in &lines {
                        let _ = writeln!(w, "{}", line);
                    }
                    let _ = w.flush();
                }
                {
                    let mut st = stats.lock().unwrap();
                    if ds == 100 {
                        st.0 += 1;
                        st.1 += pcs;
                        st.2 += n_lines;
                    }
                }
                println!("  DONE seed={} pcs={} ds={} lines={} ({:.1}s)", seed, pcs, ds, n_lines, dt);
                let _ = std::io::stdout().flush();
            });
        }
    });

    let (done, sum_pcs, total_lines) = *stats.lock().unwrap();
    let mean = if done > 0 { sum_pcs as f64 / done as f64 } else { 0.0 };
    println!(
        "=== Collection Complete: done={}/{} | mean_pcs={:.2} | total_records={} | wall={:.1}s ===",
        done, count, mean, total_lines, t0.elapsed().as_secs_f64()
    );
}
