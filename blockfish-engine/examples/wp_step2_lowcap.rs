//! Report §12 Step 2 Feasibility Experiment:
//! Low-Cap Geometric Transition Compilation & Composable Fragment Coverage
//!
//! Independently measures the four empirical questions of `cheese_first_principles_zh_TW.md` §7 & §12 Step 2:
//!   Part A: Empirical `cap_h` distribution & interface reuse on:
//!           (1) External WR-Bot Official Replays (`out_1` 162 pcs + `out_2` 167 pcs = 329 turns)
//!           (2) Provisional Official Jstris Baseline (`BC-4 + H=10, B=36 + #13A + jstris_official_rules`,
//!               3 full 100L games on `Ruleset::jstris_180()` + `BSConfig::jstris_100l`)
//!   Part B: Exact reachable state-space & branching factor of the single-hole-bottom geometric
//!           transition graph (`jstris_180()`) for `cap_h <= 2` (20-bit) and `cap_h <= 3` (30-bit)
//!   Part C: Random Official Jstris input coverage (`z=0` 1-piece `ds=1`, `z<=1` 2-piece `ds=1`)
//!           and implied setup rate for compact interface libraries `S_K` (`K = 1, 16, 64, 256, 1024`)

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{FastBoard, FastPlaceGen, FastShapeTable, EMPTY_ROW},
        BeamConfig, FastAI, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use serde::Deserialize;
use std::collections::{HashMap, HashSet, VecDeque};
use std::fs::{self, File};
use std::io::{BufReader, Write};
use std::sync::Arc;

#[derive(Deserialize)]
struct ObsStart {
    board_ascii: Vec<String>,
    garbage_height: u16,
}

#[derive(Deserialize)]
struct ExpertPlacement {
    observable_at_turn_start: ObsStart,
}

#[inline]
fn mirror_row10(row: u16) -> u16 {
    let mut out = 0u16;
    for c in 0..10 {
        if (row & (1 << c)) != 0 {
            out |= 1 << (9 - c);
        }
    }
    out
}

#[inline]
fn mirror_cap3(cap: u32) -> u32 {
    let r0 = mirror_row10((cap & 0x3FF) as u16) as u32;
    let r1 = mirror_row10(((cap >> 10) & 0x3FF) as u16) as u32;
    let r2 = mirror_row10(((cap >> 20) & 0x3FF) as u16) as u32;
    r0 | (r1 << 10) | (r2 << 20)
}

#[inline]
fn canon_cap(cap: u32) -> u32 {
    cap.min(mirror_cap3(cap))
}

/// Build a canonical single-hole-bottom FastBoard with `cap` (up to 3 rows) sitting above 3 garbage rows.
/// Top garbage row (row 2) has hole `hole`; row 1 has `(hole+1)%10`; row 0 has `hole`.
#[inline]
fn board_from_cap_hole(cap: u32, hole: u8) -> FastBoard {
    let mut b = FastBoard::empty();
    let h0 = hole as u16;
    let h1 = ((hole + 1) % 10) as u16;
    b.data[0] = EMPTY_ROW | (0x3FF & !(1u16 << h0));
    b.data[1] = EMPTY_ROW | (0x3FF & !(1u16 << h1));
    b.data[2] = EMPTY_ROW | (0x3FF & !(1u16 << h0));
    b.garbage_rows = 3;
    let r0 = (cap & 0x3FF) as u16;
    let r1 = ((cap >> 10) & 0x3FF) as u16;
    let r2 = ((cap >> 20) & 0x3FF) as u16;
    let mut rows = 3u8;
    if r0 != 0 || r1 != 0 || r2 != 0 {
        b.data[3] = EMPTY_ROW | r0;
        rows = 4;
    }
    if r1 != 0 || r2 != 0 {
        b.data[4] = EMPTY_ROW | r1;
        rows = 5;
    }
    if r2 != 0 {
        b.data[5] = EMPTY_ROW | r2;
        rows = 6;
    }
    b.rows = rows;
    b
}

/// Extract cap bitmap (rows above `b.garbage_rows`) if `cap_h <= max_h`.
#[inline]
fn extract_cap(b: &FastBoard, max_h: usize) -> Option<u32> {
    let g = b.garbage_rows as usize;
    let r = b.rows as usize;
    let ch = r.saturating_sub(g);
    if ch > max_h {
        return None;
    }
    let mut cap = 0u32;
    for i in 0..ch {
        cap |= ((b.data[g + i] & 0x3FF) as u32) << (10 * i);
    }
    Some(cap)
}

fn summarize_cap_obs(label: &str, obs: &[(usize, usize, Option<u32>)]) -> String {
    let n = obs.len() as f64;
    let mut h_cnt = [0usize; 6]; // 0, 1, 2, 3, 4, >=5
    let mut sum_cells = 0usize;
    let mut h2_freq: HashMap<u32, usize> = HashMap::new();
    let mut h3_freq: HashMap<u32, usize> = HashMap::new();
    for &(ch, cells, cap_opt) in obs {
        h_cnt[ch.min(5)] += 1;
        sum_cells += cells;
        if let Some(c) = cap_opt {
            let cc = canon_cap(c);
            if ch <= 2 {
                *h2_freq.entry(cc).or_insert(0) += 1;
            }
            if ch <= 3 {
                *h3_freq.entry(cc).or_insert(0) += 1;
            }
        }
    }
    let le1 = h_cnt[0] + h_cnt[1];
    let le2 = le1 + h_cnt[2];
    let le3 = le2 + h_cnt[3];
    let ge4 = h_cnt[4] + h_cnt[5];

    let mut h2_vals: Vec<usize> = h2_freq.values().copied().collect();
    h2_vals.sort_unstable_by(|a, b| b.cmp(a));
    let top10_h2: usize = h2_vals.iter().take(10).sum();
    let top50_h2: usize = h2_vals.iter().take(50).sum();
    let mut h3_vals: Vec<usize> = h3_freq.values().copied().collect();
    h3_vals.sort_unstable_by(|a, b| b.cmp(a));
    let top50_h3: usize = h3_vals.iter().take(50).sum();

    println!(
        "[Part A] {:30} | N={:4} | cap=0: {:5.1}% | <=1: {:5.1}% | <=2: {:5.1}% | <=3: {:5.1}% | >=4: {:5.1}% | avg_cells={:4.1}",
        label,
        obs.len(),
        100.0 * h_cnt[0] as f64 / n,
        100.0 * le1 as f64 / n,
        100.0 * le2 as f64 / n,
        100.0 * le3 as f64 / n,
        100.0 * ge4 as f64 / n,
        sum_cells as f64 / n,
    );
    println!(
        "         h<=2 distinct(mirror)={:4} (reuse: top10={:5.1}%, top50={:5.1}% of h<=2) | h<=3 distinct(mirror)={:4} (top50={:5.1}% of h<=3)",
        h2_freq.len(),
        if le2 > 0 { 100.0 * top10_h2 as f64 / le2 as f64 } else { 0.0 },
        if le2 > 0 { 100.0 * top50_h2 as f64 / le2 as f64 } else { 0.0 },
        h3_freq.len(),
        if le3 > 0 { 100.0 * top50_h3 as f64 / le3 as f64 } else { 0.0 },
    );

    format!(
        "{},{},{},{},{},{},{},{},{:.2},{},{},{:.2},{:.2},{},{:.2}\n",
        label,
        obs.len(),
        h_cnt[0],
        h_cnt[1],
        h_cnt[2],
        h_cnt[3],
        h_cnt[4],
        h_cnt[5],
        sum_cells as f64 / n,
        h2_freq.len(),
        le2,
        if le2 > 0 { 100.0 * top10_h2 as f64 / le2 as f64 } else { 0.0 },
        if le2 > 0 { 100.0 * top50_h2 as f64 / le2 as f64 } else { 0.0 },
        h3_freq.len(),
        if le3 > 0 { 100.0 * top50_h3 as f64 / le3 as f64 } else { 0.0 },
    )
}

fn collect_replay_caps() -> Vec<(usize, usize, Option<u32>)> {
    let mut out = Vec::new();
    for path in ["/tmp/out_1/placements.json", "/tmp/out_2/placements.json"] {
        let f = File::open(path).expect("open official replay");
        let ps: Vec<ExpertPlacement> = serde_json::from_reader(BufReader::new(f)).expect("parse");
        for p in ps {
            let g = p.observable_at_turn_start.garbage_height as usize;
            let mut row_masks = [0u16; 20];
            let mut top_row = 0usize;
            for (top_idx, line) in p.observable_at_turn_start.board_ascii.iter().enumerate() {
                let r = 19 - top_idx;
                let mut m = 0u16;
                for (c, ch) in line.chars().enumerate() {
                    if ch != '.' {
                        m |= 1 << c;
                    }
                }
                row_masks[r] = m;
                if m != 0 {
                    top_row = top_row.max(r + 1);
                }
            }
            let ch = top_row.saturating_sub(g);
            let mut cells = 0usize;
            for r in g..top_row {
                cells += row_masks[r].count_ones() as usize;
            }
            let cap_opt = if ch <= 3 {
                let mut cap = 0u32;
                for i in 0..ch {
                    cap |= (row_masks[g + i] as u32) << (10 * i);
                }
                Some(cap)
            } else {
                None
            };
            out.push((ch, cells, cap_opt));
        }
    }
    out
}

fn build_provisional_baseline_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
    let mut c = BeamConfig::default();
    c.spatial_model = Some(sm);
    c.rollout_top_k = 0;
    c.beam_width = 80;
    c.max_per_root = 16;
    c.bag_det_extend = true;
    c.endgame_solver = true;
    c.simulate_cheese_spawn = true;
    c.jstris_official_rules = true;
    c.root_pimc_prescreen_worlds = 0;
    c.root_pimc_roots = 32;
    c.root_pimc_fine_roots = 10;
    c.root_pimc_worlds = 16;
    c.root_pimc_horizon = 10;
    c.root_pimc_width = 36;
    c.root_pimc_margin = 500;
    c.root_pimc_weight_pct = 100;
    c.root_pimc_cvar_pct = 25;
    c.exact_mlp_bound = true;
    c
}

fn collect_baseline_caps(seeds: &[u64]) -> Vec<(usize, usize, Option<u32>)> {
    let mut sm = SpatialValueModel::load_from_file("models/spatial_bc4.txt").expect("load bc4");
    sm.prepare_fast();
    let sm = Arc::new(sm);

    let results: Vec<(u64, usize, Vec<(usize, usize, Option<u32>)>)> = std::thread::scope(|s| {
        let handles: Vec<_> = seeds
            .iter()
            .map(|&seed| {
                let sm = sm.clone();
                s.spawn(move || {
                    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
                    let mut ai = FastAI::new(build_provisional_baseline_cfg(sm));
                    let mut obs = Vec::new();
                    let mut ds_tot = 0usize;
                    let mut pcs = 0usize;
                    while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 400 {
                        let snap = st.snapshot().unwrap();
                        let g = st.garbage_rows();
                        let fb = FastBoard::from_basic_matrix(&snap.matrix, g as u16);
                        let ch = (fb.rows as usize).saturating_sub(g);
                        let mut cells = 0usize;
                        for r in g..(fb.rows as usize) {
                            cells += (fb.data[r] & 0x3FF).count_ones() as usize;
                        }
                        obs.push((ch, cells, extract_cap(&fb, 3)));

                        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
                        let res = ai.best_move(&snap, Some(g as u16), Some(rem_g)).unwrap();
                        let mut inps = res.inputs;
                        assert_eq!(inps.pop(), Some(Input::HD));
                        st.run(inps);
                        let (_l, ds) = st.hard_drop();
                        pcs += 1;
                        ds_tot += ds;
                    }
                    (seed, pcs, obs)
                })
            })
            .collect();
        handles.into_iter().map(|h| h.join().unwrap()).collect()
    });

    let mut all = Vec::new();
    for (seed, pcs, obs) in results {
        println!("  Baseline Jstris-180 game seed={} finished in {} pcs ({} turns)", seed, pcs, obs.len());
        all.extend(obs);
    }
    all
}

/// Part B: Enumerate reachable cap bitmaps (mirror-canonical) up to depth `max_depth` and cap budget `max_caps`.
fn explore_cap_graph(
    fst: &FastShapeTable,
    max_h: usize,
    max_depth: usize,
    max_caps: usize,
) -> (Vec<u32>, Vec<(usize, usize, usize, f64, f64)>) {
    let mut pgen = FastPlaceGen::new();
    let mut fplaces = Vec::with_capacity(64);
    let mut seen: HashSet<u32> = HashSet::new();
    let mut order: Vec<u32> = Vec::new();
    let mut frontier: VecDeque<(u32, usize)> = VecDeque::new();
    seen.insert(0);
    order.push(0);
    frontier.push_back((0, 0));

    let mut depth_stats = Vec::new();
    let mut cur_depth = 0usize;
    let mut depth_expanded = 0usize;
    let mut depth_edges = 0usize;
    let mut depth_triples = 0usize;
    let mut depth_ds1_triples = 0usize;

    while let Some((cap, d)) = frontier.pop_front() {
        if d > cur_depth {
            depth_stats.push((
                cur_depth,
                depth_expanded,
                seen.len(),
                if depth_triples > 0 { depth_edges as f64 / depth_triples as f64 } else { 0.0 },
                if depth_triples > 0 { 100.0 * depth_ds1_triples as f64 / depth_triples as f64 } else { 0.0 },
            ));
            cur_depth = d;
            depth_expanded = 0;
            depth_edges = 0;
            depth_triples = 0;
            depth_ds1_triples = 0;
        }
        if d >= max_depth {
            break;
        }
        depth_expanded += 1;
        // Expand all 10 hole columns (since cap is canonical, holes 0..10 cover both sides)
        for hole in 0..10u8 {
            let board = board_from_cap_hole(cap, hole);
            for p in 0..7u8 {
                pgen.generate_for_state(fst, &board, Some(p), None, &mut fplaces);
                depth_triples += 1;
                let mut any_ds1 = false;
                for &fp in &fplaces {
                    let mut b2 = board;
                    let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                    let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                    if let Some(ncap) = extract_cap(&b2, max_h) {
                        depth_edges += 1;
                        if ds > 0 {
                            any_ds1 = true;
                        }
                        let c_ncap = canon_cap(ncap);
                        if seen.len() < max_caps && seen.insert(c_ncap) {
                            order.push(c_ncap);
                            frontier.push_back((c_ncap, d + 1));
                        }
                    }
                }
                if any_ds1 {
                    depth_ds1_triples += 1;
                }
            }
        }
    }
    if depth_expanded > 0 {
        depth_stats.push((
            cur_depth,
            depth_expanded,
            seen.len(),
            if depth_triples > 0 { depth_edges as f64 / depth_triples as f64 } else { 0.0 },
            if depth_triples > 0 { 100.0 * depth_ds1_triples as f64 / depth_triples as f64 } else { 0.0 },
        ));
    }
    (order, depth_stats)
}

/// Part C: Compile exact transitions on top-K low-cap interfaces (h <= 2) and measure random Official Jstris
/// `(hole, cur, hold, next1)` 0-setup (`z=0`) and <=1-setup (`z<=1`) fragment coverage!
fn eval_composable_fragments(
    fst: &FastShapeTable,
    candidate_caps: &[u32],
    ks: &[usize],
) -> String {
    let mut pgen = FastPlaceGen::new();
    let mut fplaces = Vec::with_capacity(64);
    let max_k = (*ks.iter().max().unwrap()).min(candidate_caps.len());
    let pool = &candidate_caps[..max_k];

    // Map canonical cap -> index in pool
    let mut cap_to_idx: HashMap<u32, usize> = HashMap::with_capacity(pool.len() * 2);
    for (i, &c) in pool.iter().enumerate() {
        cap_to_idx.insert(c, i);
    }

    // Precompute transitions for each (idx, hole, piece): list of (target_idx, ds > 0)
    let mut trans: Vec<Vec<(u16, bool)>> = vec![Vec::new(); pool.len() * 10 * 7];
    for (ci, &cap) in pool.iter().enumerate() {
        for hole in 0..10u8 {
            let board = board_from_cap_hole(cap, hole);
            for p in 0..7u8 {
                pgen.generate_for_state(fst, &board, Some(p), None, &mut fplaces);
                let slot = &mut trans[(ci * 10 + hole as usize) * 7 + p as usize];
                for &fp in &fplaces {
                    let mut b2 = board;
                    let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                    let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                    if let Some(ncap) = extract_cap(&b2, 2) {
                        if let Some(&ti) = cap_to_idx.get(&canon_cap(ncap)) {
                            let entry = (ti as u16, ds > 0);
                            if !slot.contains(&entry) {
                                slot.push(entry);
                            }
                        }
                    }
                }
            }
        }
    }

    // Generate 5,000 random Official Jstris (hole, cur, hold, next1) queries
    let mut rng = 0x5EED_2026_161u64;
    let n_queries = 5_000usize;
    let mut queries = Vec::with_capacity(n_queries);
    let mut prev_hole: Option<u16> = None;
    for _ in 0..n_queries {
        let h = FastBoard::sample_jstris_hole(prev_hole, &mut rng) as u8;
        prev_hole = Some(h as u16);
        rng = rng.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let p0 = ((rng >> 32) % 7) as u8;
        rng = rng.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let p1 = ((rng >> 32) % 7) as u8;
        rng = rng.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let p2 = ((rng >> 32) % 7) as u8;
        queries.push((h, p0, p1, p2));
    }

    let mut csv = String::from("K,start_cap,p_z0_pct,p_z1_pct,escape_pct,implied_pcs_per_ds_if_covered\n");
    for &k_req in ks {
        let k = k_req.min(pool.len());
        // Evaluate from empty cap (idx 0) AND averaged over first min(k, 32) interfaces
        for (mode_label, n_starts) in [("empty_cap", 1usize), ("avg_top_interfaces", k.min(32))] {
            let mut z0_hits = 0usize;
            let mut z1_hits = 0usize;
            let mut tot = 0usize;
            for si in 0..n_starts {
                for &(h, p0, p1, p2) in &queries {
                    tot += 1;
                    // Choice 0: play p0 (hold stays p1) or play p1 (hold becomes p0)
                    let mut hit_z0 = false;
                    for &pa in &[p0, p1] {
                        let edges = &trans[(si * 10 + h as usize) * 7 + pa as usize];
                        if edges.iter().any(|&(ti, ds1)| ds1 && (ti as usize) < k) {
                            hit_z0 = true;
                            break;
                        }
                    }
                    if hit_z0 {
                        z0_hits += 1;
                        z1_hits += 1;
                        continue;
                    }
                    // z=1: 1 setup piece (ds=0) landing in S_K, then 2nd piece (remaining hand or next1=p2) clears ds=1 landing in S_K
                    let mut hit_z1 = false;
                    'outer: for &(pa, rem_hand) in &[(p0, p1), (p1, p0)] {
                        let edges1 = &trans[(si * 10 + h as usize) * 7 + pa as usize];
                        for &(mid_idx, ds1) in edges1 {
                            if ds1 || (mid_idx as usize) >= k {
                                continue;
                            }
                            for &pb in &[rem_hand, p2] {
                                let edges2 = &trans[(mid_idx as usize * 10 + h as usize) * 7 + pb as usize];
                                if edges2.iter().any(|&(ti, ds2)| ds2 && (ti as usize) < k) {
                                    hit_z1 = true;
                                    break 'outer;
                                }
                            }
                        }
                    }
                    if hit_z1 {
                        z1_hits += 1;
                    }
                }
            }
            let p_z0 = 100.0 * z0_hits as f64 / tot as f64;
            let p_z1 = 100.0 * z1_hits as f64 / tot as f64;
            let esc = 100.0 - p_z1;
            let z1_only = z1_hits - z0_hits;
            let implied = if z1_hits > 0 {
                (z0_hits as f64 * 1.0 + z1_only as f64 * 2.0) / z1_hits as f64
            } else {
                0.0
            };
            println!(
                "[Part C] K={:4} ({:18}) | z=0 (1-pc ds=1): {:5.1}% | z<=1 (<=2-pc ds=1): {:5.1}% | escape: {:5.1}% | E[pcs/ds | covered]={:.3}",
                k, mode_label, p_z0, p_z1, esc, implied
            );
            csv.push_str(&format!(
                "{},{},{:.2},{:.2},{:.2},{:.3}\n",
                k, mode_label, p_z0, p_z1, esc, implied
            ));
        }
    }
    csv
}

fn collect_digkiwi_pb_caps() -> Vec<(usize, usize, Option<u32>)> {
    #[derive(Deserialize)]
    struct PbMove {
        inputs: Vec<String>,
    }
    #[derive(Deserialize)]
    struct PbRecord {
        seed: u64,
    }
    #[derive(Deserialize)]
    struct PbReplay {
        record: PbRecord,
        moves: Vec<PbMove>,
    }
    let f = File::open("benchmarks/bc4_m5005/seed_102015_pcs_168.replay.json").expect("open PB");
    let rep: PbReplay = serde_json::from_reader(BufReader::new(f)).expect("parse PB");
    let mut cfg = BSConfig::default();
    cfg.prng_seed = Some(rep.record.seed);
    cfg.garbage.total_lines = Some(100);
    let mut st = Stacker::new(Ruleset::guideline().into(), cfg);
    let mut out = Vec::with_capacity(rep.moves.len());
    for mv in &rep.moves {
        let snap = st.snapshot().unwrap();
        let g = st.garbage_rows();
        let fb = FastBoard::from_basic_matrix(&snap.matrix, g as u16);
        let ch = (fb.rows as usize).saturating_sub(g);
        let mut cells = 0usize;
        for r in g..(fb.rows as usize) {
            cells += (fb.data[r] & 0x3FF).count_ones() as usize;
        }
        out.push((ch, cells, extract_cap(&fb, 3)));
        let mut inps: Vec<Input> = mv
            .inputs
            .iter()
            .map(|s| match s.as_str() {
                "Left" => Input::Left,
                "Right" => Input::Right,
                "CW" => Input::CW,
                "CCW" => Input::CCW,
                "Rot180" => Input::Rot180,
                "SD" => Input::SD,
                "HD" => Input::HD,
                "Hold" => Input::Hold,
                other => panic!("unknown input {}", other),
            })
            .collect();
        assert_eq!(inps.pop(), Some(Input::HD));
        st.run(inps);
        st.hard_drop();
    }
    out
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let skip_baseline = args.first().map(|s| s.as_str()) == Some("--no-baseline");
    let seed_start: u64 = args.get(0).and_then(|s| s.parse().ok()).unwrap_or(310101);
    let seed_count: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(1);

    fs::create_dir_all("research/wp_step2_lowcap").expect("mkdir");
    println!("=== Report §12 Step 2: Low-Cap Geometric Compilation & Composable Fragment Feasibility ===\n");
    let _ = std::io::stdout().flush();

    // Part A: Real trajectory cap height distribution
    println!("--- Part A: Empirical Cap Height Distribution & Interface Reuse ---");
    let wr_obs = collect_replay_caps();
    let pb_obs = collect_digkiwi_pb_caps();
    let mut csv_a = String::from(
        "source,turns,h0,h1,h2,h3,h4,h5plus,avg_cells,h2_distinct,h2_turns,h2_top10_pct,h2_top50_pct,h3_distinct,h3_top50_pct\n",
    );
    csv_a.push_str(&summarize_cap_obs("External_WR_Bot_out1_out2", &wr_obs));
    csv_a.push_str(&summarize_cap_obs("DigKiwi_BC4_PB168_seed102015", &pb_obs));
    if !skip_baseline {
        let seeds: Vec<u64> = (seed_start..seed_start + seed_count as u64).collect();
        let base_obs = collect_baseline_caps(&seeds);
        csv_a.push_str(&summarize_cap_obs("Baseline_BC4_H10_Jstris180", &base_obs));
    }
    fs::write("research/wp_step2_lowcap/cap_distribution.csv", &csv_a).expect("write csv_a");
    let _ = std::io::stdout().flush();

    // Part B: Exact reachable state space for h <= 2 and h <= 3
    println!("\n--- Part B: Reachable Cap State-Space & Branching (jstris_180()) ---");
    let fst = FastShapeTable::jstris_180();
    let (h2_caps, h2_stats) = explore_cap_graph(&fst, 2, 3, 200_000);
    let mut csv_b = String::from("max_h,depth,expanded,cum_distinct_canon_caps,avg_branch_per_chp,ds1_triple_pct\n");
    for (d, exp, cum, br, ds1p) in &h2_stats {
        println!(
            "[Part B] h<=2 depth={} | expanded={:6} | cum_canon_caps={:7} | avg_branch/chp={:5.2} | ds1_triples={:5.1}%",
            d, exp, cum, br, ds1p
        );
        csv_b.push_str(&format!("2,{},{},{},{:.2},{:.2}\n", d, exp, cum, br, ds1p));
    }
    let (_h3_caps, h3_stats) = explore_cap_graph(&fst, 3, 2, 200_000);
    for (d, exp, cum, br, ds1p) in &h3_stats {
        println!(
            "[Part B] h<=3 depth={} | expanded={:6} | cum_canon_caps={:7} | avg_branch/chp={:5.2} | ds1_triples={:5.1}%",
            d, exp, cum, br, ds1p
        );
        csv_b.push_str(&format!("3,{},{},{},{:.2},{:.2}\n", d, exp, cum, br, ds1p));
    }
    fs::write("research/wp_step2_lowcap/cap_graph_stats.csv", &csv_b).expect("write csv_b");
    let _ = std::io::stdout().flush();

    // Part C: Composable fragment coverage under random Official Jstris inputs (using h<=2 caps ordered by BFS)
    println!("\n--- Part C: Random Official Jstris Input Fragment Coverage (h<=2, N=5,000 queries) ---");
    let csv_c = eval_composable_fragments(&fst, &h2_caps, &[1, 16, 64, 256, 1024, 4096]);
    fs::write("research/wp_step2_lowcap/fragment_coverage.csv", &csv_c).expect("write csv_c");

    println!("\n=== Done! Raw CSVs saved to research/wp_step2_lowcap/ ===");
    let _ = std::io::stdout().flush();
}
