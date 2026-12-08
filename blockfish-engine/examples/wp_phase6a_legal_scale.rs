//! Phase 6A: Strict Legal Next-5 Upstream Search-Architecture Scaling Diagnostic
//!
//! Motivation (from Stage 3C + Phase 5D):
//!   - Phase 5D proved production `FastAI_Formal` ALREADY converts certified `r<=16` prefixes at
//!     23.4% (`430004_r16`) and 34.4% (`430004_r10`) under strict legal Next-5.
//!   - The real bottleneck is UPSTREAM (`r = 100 -> 16`), where `FastAI_Formal` (`H=10, B=36`)
//!     averages `183.4–184.5` pcs and hits `U_nonO == 0` around `g = 66.5` (`r = 33.5`).
//!   - Under 100% full info (Stage 3C), replacing Stage-0-pruned `H=10, B=36` (`F_both = 180.84`)
//!     with unpruned shared-root `H=16, B=256` (`A2_oracle_16 = 171.50`) saved `-9.34` pieces
//!     using the EXACT SAME `BC-4` model!
//!   - Phase 6A directly measures how much of that `-9.34`-piece search-architecture gap is
//!     genuinely recoverable under STRICT LEGAL NEXT-5 on full uninterrupted 100L Official 180°
//!     games (`430001..=430016`), at comparable or lower CPU cost than `FastAI_Formal` (~800 s/game).
//!
//! Strictly legal Next-5 at every step (ZERO access to hidden future pieces or holes).
//! CLI: `wp_phase6a_legal_scale <arm_name> <seed_start> <n_games> <horizon> <width> <worlds> <threads>`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
        BagTracker, BeamConfig, FastAI, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use std::collections::HashSet;
use std::sync::{Arc, Mutex};
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";
const O_IDX: u8 = 1;

#[inline]
fn next_u64(s: &mut u64) -> u64 {
    *s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
    *s
}

#[inline]
fn draw_from_bag_uniform(bag: &mut u8, rng: &mut u64) -> u8 {
    if *bag == 0 { *bag = 0x7F; }
    let cnt = bag.count_ones() as u64;
    let pick = ((next_u64(rng) >> 32) % cnt) as usize;
    let mut m = *bag;
    for _ in 0..pick { m &= m - 1; }
    let idx = m.trailing_zeros() as u8;
    *bag &= !(1u8 << idx);
    if *bag == 0 { *bag = 0x7F; }
    idx
}

#[inline]
fn bottom_hole(b: &FastBoard) -> Option<u16> {
    if b.garbage_rows == 0 {
        None
    } else {
        let h = (!b.data[0] & 0x3FF).trailing_zeros() as u16;
        if h < 10 { Some(h) } else { None }
    }
}

#[inline]
fn spawn_jstris_official_holes(
    b: &mut FastBoard,
    rem_g: u16,
    lines_cleared: u8,
    ds_cleared: u8,
    unspawned_0: usize,
    holes: &[u16],
) -> bool {
    let g = b.garbage_rows as usize;
    let unspawned = (rem_g as usize).saturating_sub(g);
    let num = if lines_cleared == 0 {
        9usize.saturating_sub(g).min(unspawned)
    } else if ds_cleared == 0 {
        0
    } else if g < 3 && unspawned > 0 {
        1
    } else {
        0
    };
    if num == 0 { return true; }
    let old_rows = b.rows as usize;
    if old_rows + num >= 20 { return false; }
    let spawned_offset = unspawned_0.saturating_sub(unspawned);
    if spawned_offset + num > holes.len() { return false; }
    for r in (0..old_rows).rev() { b.data[r + num] = b.data[r]; }
    for k in 0..num {
        let hole = holes[spawned_offset + k];
        b.data[num - 1 - k] = 0xFC00 | (0x3FF & !(1u16 << hole));
    }
    b.rows = (old_rows + num) as u8;
    b.garbage_rows = (g + num) as u8;
    true
}

fn upper_bound_non_o_7bag(queue: &[u8], hold: Option<u8>, bag_mask: u8, r: u16, w: i32) -> f64 {
    if r == 0 { return 1.0; }
    if w < 0 { return 0.0; }
    let b = (r as usize) + (w as usize);
    let max_q_used = b + usize::from(hold.is_none());
    let mut known_non_o = usize::from(hold.map_or(false, |h| h != O_IDX));
    for &p in queue.iter().take(max_q_used) {
        if p != O_IDX { known_non_o += 1; }
    }
    if known_non_o >= r as usize { return 1.0; }
    let unknown_draws = max_q_used.saturating_sub(queue.len());
    if unknown_draws == 0 { return 0.0; }
    let m = if bag_mask == 0 { 0x7Fu8 } else { bag_mask };
    let cur_bag_rem = m.count_ones() as usize;
    let o_in_cur = usize::from((m & (1u8 << O_IDX)) != 0);
    let (max_unk_non_o, p_lose_one) = if unknown_draws <= cur_bag_rem {
        if o_in_cur == 0 { (unknown_draws, 0.0) }
        else if unknown_draws == cur_bag_rem { (unknown_draws - 1, 0.0) }
        else { (unknown_draws, (unknown_draws as f64) / (cur_bag_rem as f64)) }
    } else {
        let cur_non_o = cur_bag_rem - o_in_cur;
        let rem = unknown_draws - cur_bag_rem;
        let full_bags = rem / 7;
        let tail = rem % 7;
        let det_non_o = cur_non_o + full_bags * 6;
        if tail == 0 { (det_non_o, 0.0) }
        else { (det_non_o + tail, (tail as f64) / 7.0) }
    };
    let best_tot = known_non_o + max_unk_non_o;
    let worst_tot = if p_lose_one > 0.0 { best_tot.saturating_sub(1) } else { best_tot };
    if worst_tot >= r as usize { 1.0 }
    else if best_tot >= r as usize { 1.0 - p_lose_one }
    else { 0.0 }
}

#[derive(Clone, Copy)]
struct SharedNode {
    board: FastBoard,
    hold: Option<u8>,
    q_idx: u8,
    rem_g: u16,
    root_idx: u16,
    score: i64,
}

#[inline]
fn hash_state(b: &FastBoard, hold: Option<u8>, q_idx: u8, rem_g: u16, root_idx: u16) -> u64 {
    let mut h: u64 = 0xcbf29ce484222325 ^ ((root_idx as u64) << 48);
    for r in 0..(b.rows as usize) {
        h ^= b.data[r] as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    h ^= ((b.rows as u64) << 40)
        | ((b.garbage_rows as u64) << 32)
        | ((hold.map(|x| x + 1).unwrap_or(0) as u64) << 24)
        | ((q_idx as u64) << 16)
        | (rem_g as u64);
    h = h.wrapping_mul(0x100000001b3);
    h
}

/// Evaluate all legal root actions simultaneously on ONE sampled conditional future using
/// an unpruned shared-root beam of depth `horizon` and width `width` (`max_per_root = width / 8`).
/// Fills `root_scores[ri]` with the best score achieved by root `ri` in this world (censored at
/// `worst_surviving + 50` if pruned out).
fn eval_world_shared_beam(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    root_board: &FastBoard,
    hold0: Option<u8>,
    root_places: &[FastPlace],
    w_pieces: &[u8],
    w_holes: &[u16],
    rem_g0: u16,
    horizon: usize,
    width: usize,
    root_scores: &mut [i64],
) {
    let n_roots = root_places.len();
    for s in root_scores.iter_mut() { *s = i64::MAX; }
    let unspawned_0 = (rem_g0 as usize).saturating_sub(root_board.garbage_rows as usize);
    let mut pgen = FastPlaceGen::new();
    let mut places = Vec::with_capacity(96);
    let cur0 = w_pieces[0];

    let mut cur_beam: Vec<SharedNode> = Vec::with_capacity(width.max(n_roots));
    let mut next_beam: Vec<SharedNode> = Vec::with_capacity(width * 24);
    let mut seen: HashSet<u64> = HashSet::with_capacity(width * 8);

    // Depth 1: expand ALL legal root moves
    for (ri, &fp) in root_places.iter().enumerate() {
        let mut b1 = *root_board;
        let o1 = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (l1, ds1, _) = b1.place_and_sift(o1, fp.norm_i, fp.norm_j);
        if b1.rows >= 20 { continue; }
        let rem1 = rem_g0.saturating_sub(ds1 as u16);
        if rem1 == 0 {
            let sc = 100 + (b1.rows as i64) * 2;
            if sc < root_scores[ri] { root_scores[ri] = sc; }
            continue;
        }
        if !spawn_jstris_official_holes(&mut b1, rem1, l1, ds1, unspawned_0, w_holes) { continue; }
        let (nh, nq_idx) = if fp.did_hold {
            if hold0.is_none() { (Some(cur0), 2u8) } else { (Some(cur0), 1u8) }
        } else { (hold0, 1u8) };
        let qi = nq_idx as usize;
        let ih = nh.or_else(|| w_pieces.get(qi).copied());
        let start = if nh.is_some() { qi } else { qi + 1 };
        let mut av = 0u8;
        for &p in w_pieces.iter().skip(start).take(3) { av |= 1u8 << p; }
        if av == 0 { av = 0x7F; }
        let sc = 100 + sm.evaluate_board_with_bag(&b1, rem1, ih, av);
        cur_beam.push(SharedNode {
            board: b1, hold: nh, q_idx: nq_idx, rem_g: rem1, root_idx: ri as u16, score: sc,
        });
    }

    if cur_beam.len() > width {
        cur_beam.sort_unstable_by_key(|n| n.score);
        cur_beam.truncate(width);
    }

    let max_per_root = (width / 8).max(8);
    let mut rcnt = vec![0usize; n_roots];

    for depth in 2..=horizon {
        if cur_beam.is_empty() { break; }
        next_beam.clear();
        seen.clear();

        for node in &cur_beam {
            let qi = node.q_idx as usize;
            let cur = match w_pieces.get(qi).copied() {
                Some(c) => c,
                None => continue,
            };
            let eff_h = node.hold.or_else(|| w_pieces.get(qi + 1).copied());
            places.clear();
            pgen.generate_for_state(fst, &node.board, Some(cur), eff_h, &mut places);

            for &fp in &places {
                let mut nb = node.board;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (l, ds, _) = nb.place_and_sift(o, fp.norm_i, fp.norm_j);
                if nb.rows >= 20 { continue; }
                let nrem = node.rem_g.saturating_sub(ds as u16);
                if nrem == 0 {
                    let sc = (depth as i64) * 100 + (nb.rows as i64) * 2;
                    let ri = node.root_idx as usize;
                    if sc < root_scores[ri] { root_scores[ri] = sc; }
                    continue;
                }
                if !spawn_jstris_official_holes(&mut nb, nrem, l, ds, unspawned_0, w_holes) { continue; }
                let (nh, nq_idx) = if fp.did_hold {
                    if node.hold.is_none() { (Some(cur), node.q_idx + 2) } else { (Some(cur), node.q_idx + 1) }
                } else { (node.hold, node.q_idx + 1) };
                let key = hash_state(&nb, nh, nq_idx, nrem, node.root_idx);
                if !seen.insert(key) { continue; }

                let nqi = nq_idx as usize;
                let ih = nh.or_else(|| w_pieces.get(nqi).copied());
                let start = if nh.is_some() { nqi } else { nqi + 1 };
                let mut av = 0u8;
                for &p in w_pieces.iter().skip(start).take(3) { av |= 1u8 << p; }
                if av == 0 { av = 0x7F; }
                let sc = (depth as i64) * 100 + sm.evaluate_board_with_bag(&nb, nrem, ih, av);
                next_beam.push(SharedNode {
                    board: nb, hold: nh, q_idx: nq_idx, rem_g: nrem, root_idx: node.root_idx, score: sc,
                });
            }
        }

        if next_beam.is_empty() { break; }
        next_beam.sort_unstable_by_key(|n| n.score);
        cur_beam.clear();
        for c in rcnt.iter_mut() { *c = 0; }
        for node in next_beam.drain(..) {
            let ri = node.root_idx as usize;
            if rcnt[ri] < max_per_root {
                rcnt[ri] += 1;
                cur_beam.push(node);
                if cur_beam.len() >= width { break; }
            }
        }
    }

    let mut worst_surv = i64::MIN;
    for node in &cur_beam {
        let ri = node.root_idx as usize;
        if node.score < root_scores[ri] {
            root_scores[ri] = node.score;
        }
        if node.score > worst_surv {
            worst_surv = node.score;
        }
    }
    let censor = if worst_surv == i64::MIN {
        5_000_000
    } else {
        worst_surv.saturating_add(50)
    };
    for s in root_scores.iter_mut() {
        if *s == i64::MAX { *s = censor; }
    }
}

/// Strictly legal Next-5 Shared-Root CRN-PIMC move selection (`#13A cvar=+25%` across `worlds` CRN futures).
fn shared_pimc_ranked_roots(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    board: &FastBoard,
    hold: Option<u8>,
    legal_q6: &[u8],
    bag_mask: u8,
    rem_g: u16,
    horizon: usize,
    width: usize,
    worlds: usize,
    rng_seed: u64,
) -> Vec<FastPlace> {
    let mut pgen = FastPlaceGen::new();
    let mut root_places = Vec::with_capacity(96);
    let cur0 = legal_q6[0];
    let eff_h0 = hold.or_else(|| legal_q6.get(1).copied());
    pgen.generate_for_state(fst, board, Some(cur0), eff_h0, &mut root_places);
    if root_places.is_empty() { return vec![]; }

    let n_roots = root_places.len();
    let mut per_root_worlds: Vec<Vec<i64>> = vec![Vec::with_capacity(worlds); n_roots];
    let mut w_scores = vec![0i64; n_roots];

    // Legal 7-bag deterministic extension when 1 piece remains in bag
    let mut q_known: Vec<u8> = legal_q6.iter().take(6).copied().collect();
    let mut eff_bm = if bag_mask == 0 { 0x7F } else { bag_mask };
    if eff_bm.count_ones() == 1 {
        q_known.push(eff_bm.trailing_zeros() as u8);
        eff_bm = 0x7F;
    }

    let need_p = horizon + 4;
    let need_h = horizon + 4;
    let mut w_pieces = Vec::with_capacity(need_p);
    let mut w_holes = Vec::with_capacity(need_h);
    let init_h = bottom_hole(board);
    let mut rng = rng_seed ^ 0x9E37_79B9_7F4A_7C15;

    for _ in 0..worlds {
        w_pieces.clear();
        w_pieces.extend_from_slice(&q_known);
        let mut bm = eff_bm;
        while w_pieces.len() < need_p {
            w_pieces.push(draw_from_bag_uniform(&mut bm, &mut rng));
        }
        w_holes.clear();
        let mut ph = init_h;
        for _ in 0..need_h {
            let h = FastBoard::sample_jstris_hole(ph, &mut rng);
            ph = Some(h);
            w_holes.push(h);
        }

        eval_world_shared_beam(
            fst, sm, board, hold, &root_places, &w_pieces, &w_holes,
            rem_g, horizon, width, &mut w_scores,
        );
        for ri in 0..n_roots {
            per_root_worlds[ri].push(w_scores[ri]);
        }
    }

    // Aggregate across worlds using exact beam.rs #13A formula (`cvar_pct = +25`):
    // 75% * mean(all W worlds) + 25% * mean(worst quartile = highest-cost ceil(W/4) worlds).
    let w_cnt = worlds.max(1);
    let cvar_pct: i64 = 25;
    let tail_k = (w_cnt + 3) / 4;
    let mut ranked: Vec<(i64, usize)> = Vec::with_capacity(n_roots);
    for ri in 0..n_roots {
        let v = &mut per_root_worlds[ri];
        let sum_w: i64 = v.iter().sum();
        let mean_sc = sum_w / (w_cnt as i64);
        let agg_sc = if w_cnt >= 4 {
            v.sort_unstable_by(|a, b| b.cmp(a)); // descending: worst (highest-cost) first
            let tail_sum: i64 = v[..tail_k].iter().sum();
            let tail_sc = tail_sum / (tail_k as i64);
            ((100 - cvar_pct) * mean_sc + cvar_pct * tail_sc) / 100
        } else {
            mean_sc
        };
        ranked.push((agg_sc, ri));
    }
    ranked.sort_unstable_by_key(|&(sc, ri)| (sc, ri));
    ranked.into_iter().map(|(_, ri)| root_places[ri]).collect()
}

/// Derive CRN planner RNG seed purely from strictly observable legal state
/// (board bitmap, hold, visible Next-5 queue, bag_mask, rem_g, pcs) — decoupled from hidden game seed.
#[inline]
fn legal_obs_crn_seed(
    b: &FastBoard,
    hold: Option<u8>,
    legal_q6: &[u8],
    bag_mask: u8,
    rem_g: u16,
    pcs: usize,
) -> u64 {
    let mut h: u64 = 0xcbf29ce484222325;
    for r in 0..(b.rows as usize) {
        h ^= b.data[r] as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    for &p in legal_q6.iter().take(6) {
        h ^= (p as u64) + 1;
        h = h.wrapping_mul(0x100000001b3);
    }
    h ^= ((b.rows as u64) << 40)
        | ((b.garbage_rows as u64) << 32)
        | ((hold.map(|x| x + 1).unwrap_or(0) as u64) << 24)
        | ((bag_mask as u64) << 16)
        | (rem_g as u64);
    h = h.wrapping_mul(0x100000001b3);
    h ^= (pcs as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15);
    h
}

fn run_game(
    arm_name: &str,
    seed: u64,
    fst: &FastShapeTable,
    sm: Arc<SpatialValueModel>,
    horizon: usize,
    width: usize,
    worlds: usize,
) -> String {
    let t0 = Instant::now();
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tracker = BagTracker::new();
    let mut cfg = BeamConfig::default();
    cfg.jstris_official_rules = true;
    let mut finesse_ai = FastAI::new(cfg);

    let mut ds_tot = 0usize;
    let mut pcs = 0usize;
    let mut o_locks = 0usize;
    let mut non_o_z = 0usize;
    let mut nds_clears = 0usize;
    let mut rot180 = 0usize;
    let mut max_h = 0usize;
    let mut dead_lock: i32 = -1;
    let mut dead_g: i32 = -1;
    let mut dead_w: i32 = -999;

    while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 260 {
        let snap = match st.snapshot() { Some(s) => s, None => break };
        let mask = tracker.observe(snap.hold, &snap.queue);
        let g_rows = st.garbage_rows() as u16;
        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
        let w = 61i32 - (pcs as i32 - ds_tot as i32);

        let q_i: Vec<u8> = snap.queue.iter().take(6).map(|&c| color_to_idx(c) as u8).collect();
        let h_i = snap.hold.map(|c| color_to_idx(c) as u8);

        if dead_lock < 0 && upper_bound_non_o_7bag(&q_i, h_i, mask, rem_g, w) == 0.0 {
            dead_lock = pcs as i32;
            dead_g = ds_tot as i32;
            dead_w = w;
        }

        let fb = FastBoard::from_basic_matrix(&snap.matrix, g_rows);
        let step_seed = legal_obs_crn_seed(&fb, h_i, &q_i, mask, rem_g, pcs);
        let ranked = shared_pimc_ranked_roots(
            fst, &sm, &fb, h_i, &q_i, mask, rem_g, horizon, width, worlds, step_seed,
        );

        let mut chosen_inps: Option<Vec<Input>> = None;
        for fp in ranked {
            if let Some(inps) = finesse_ai.inputs_for_place(&snap.matrix, fp) {
                chosen_inps = Some(inps);
                break;
            }
        }
        let mut mv = match chosen_inps {
            Some(v) => v,
            None => break,
        };
        if mv.pop() != Some(Input::HD) { break; }

        let did_hold = mv.first() == Some(&Input::Hold);
        let locked_color = if did_hold {
            snap.hold.unwrap_or_else(|| snap.queue[1])
        } else {
            snap.queue[0]
        };
        let is_o = color_to_idx(locked_color) as u8 == O_IDX;
        let used_180 = mv.iter().any(|&x| x == Input::Rot180);

        st.run(mv);
        let (lines, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
        if is_o { o_locks += 1; } else if ds == 0 { non_o_z += 1; }
        if lines > ds { nds_clears += lines - ds; }
        if used_180 { rot180 += 1; }
        let h_now = st.matrix().map(|((r, _), _)| (r as usize) + 1).max().unwrap_or(0);
        if h_now > max_h { max_h = h_now; }
    }

    let completed = usize::from(ds_tot >= 100);
    let ms = t0.elapsed().as_millis();
    format!(
        "GAME,{},{},{},{},{},{},{},{},{},{},{},{},{}",
        arm_name, seed, completed, pcs, o_locks, non_o_z, nds_clears, rot180, max_h,
        dead_lock, dead_g, dead_w, ms
    )
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let arm_name = args.get(1).map(|s| s.as_str()).unwrap_or("S1_H12_B160_W12");
    let seed_start: u64 = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(430001);
    let n_games: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(4);
    let horizon: usize = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(12);
    let width: usize = args.get(5).and_then(|s| s.parse().ok()).unwrap_or(160);
    let worlds: usize = args.get(6).and_then(|s| s.parse().ok()).unwrap_or(12);
    let threads: usize = args.get(7).and_then(|s| s.parse().ok()).unwrap_or(4);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);
    let fst = FastShapeTable::jstris_180();

    let seeds: Vec<u64> = (0..n_games).map(|i| seed_start + i as u64).collect();
    let results: Arc<Mutex<Vec<String>>> = Arc::new(Mutex::new(Vec::with_capacity(n_games)));
    let next_i = std::sync::atomic::AtomicUsize::new(0);

    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(n_games.max(1)) {
            let sm_ref = Arc::clone(&sm_arc);
            let fst_ref = &fst;
            let seeds_ref = &seeds;
            let res_ref = Arc::clone(&results);
            let ni = &next_i;
            s.spawn(move || {
                loop {
                    let i = ni.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    if i >= seeds_ref.len() { break; }
                    let line = run_game(arm_name, seeds_ref[i], fst_ref, Arc::clone(&sm_ref), horizon, width, worlds);
                    res_ref.lock().unwrap().push(line);
                }
            });
        }
    });

    println!("TYPE,arm,seed,completed,pieces,o_locks,non_o_z,nds_clears,rot180,max_h,dead_lock,dead_g,dead_w,ms");
    let mut lines = results.lock().unwrap();
    lines.sort();
    for l in lines.iter() {
        println!("{}", l);
    }
}
