//! Phase 5D: Strictly Fair Head-to-Head — Production `FastAI_Formal` (`BC-4 + H=10, B=36 + #13A cvar=+25 + endgame_solver`)
//! vs Online Receding-Horizon Real-Budget Feasibility Controller (`Online_Budget`, `max_a Pr(∃ <= b_t)`)
//! on Identical Independent Held-Out Conditional Futures (`M_test = 64`).
//!
//! Directly addresses GPT-6 Pro §11.2 C & §11.4:
//!   - Phase 5C showed `Online_Budget` beat lightweight 3-ply `legal_bc4_move` by 3.0× (`39/192` vs `13/192`, `28W/2L` on r10+r16).
//!   - Phase 5D replaces lightweight `legal_bc4_move` with the EXACT formal production `FastAI`
//!     (`H=10, B=36, W=16, #13A cvar=+25, endgame_solver=true, bag_det_extend=true, jstris_official_rules=true`),
//!     and ALSO uses `FastAI_Formal` as the fallback when `max_c == 0` in `Online_Budget`.
//!   - Reports exact paired wins/losses AND exact per-arm CPU core-seconds and ms/move (§11.4).
//!
//! Strictly legal Next-5 at every step (zero hidden future leakage).
//! CLI: `wp_phase5d_fair_head2head <pref_id> [m_test=64] [m_online=16] [beam_w=160] [threads=4]`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, idx_to_color, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
        BagTracker, BeamConfig, FastAI, GameContext, Snapshot, SpatialValueModel,
    },
    BasicMatrix, Input, StackerExt as _,
};
use std::collections::HashSet;
use std::fs::File;
use std::io::{BufRead, BufReader};
use std::sync::atomic::{AtomicU64, AtomicUsize, Ordering};
use std::sync::Arc;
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

#[inline]
fn bottom_hole(b: &FastBoard) -> Option<u16> {
    if b.garbage_rows == 0 {
        None
    } else {
        let h = (!b.data[0] & 0x3FF).trailing_zeros() as u16;
        if h < 10 { Some(h) } else { None }
    }
}

fn fast_board_to_snapshot(b: &FastBoard, hold: Option<u8>, legal_q6: &[u8]) -> Snapshot {
    let mut mat = BasicMatrix::with_cols(10);
    for i in 0..(b.rows as usize) {
        let row = b.data[i];
        for j in 0..10u16 {
            if (row & (1u16 << j)) != 0 {
                mat.set((i as u16, j));
            }
        }
    }
    Snapshot {
        matrix: mat,
        hold: hold.map(|h| idx_to_color(h as usize)),
        queue: legal_q6.iter().take(6).map(|&p| idx_to_color(p as usize)).collect(),
    }
}

fn build_formal_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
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
    c.no_hallucinated_goal = true;
    c
}

fn parse_input(tok: &str) -> Input {
    match tok {
        "L" => Input::Left,
        "R" => Input::Right,
        "CW" => Input::CW,
        "CCW" => Input::CCW,
        "180" => Input::Rot180,
        "H" => Input::Hold,
        "SD" => Input::SD,
        "HD" => Input::HD,
        other => panic!("unknown input: {}", other),
    }
}

#[derive(Clone)]
struct PrefixState {
    label: String,
    r: u16,
    b: u16,
    w: i32,
    board: FastBoard,
    hold: Option<u8>,
    legal_q: [u8; 6],
    bag_mask: u8,
    bottom_hole: Option<u16>,
}

fn capture_witness_prefix(seed: u64, csv_path: &str, target_r: u16, label: &str) -> PrefixState {
    let f = File::open(csv_path).unwrap_or_else(|e| panic!("open {}: {}", csv_path, e));
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tracker = BagTracker::new();
    let mut ds_tot = 0usize;
    let mut pcs = 0usize;

    for (li, line) in BufReader::new(f).lines().flatten().enumerate() {
        if li == 0 { continue; }
        let cols: Vec<&str> = line.split(',').collect();
        if cols.len() < 9 { continue; }
        let snap = st.snapshot().unwrap();
        let bag_mask = tracker.observe(snap.hold, &snap.queue);
        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
        if rem_g <= target_r {
            let g_rows = st.garbage_rows() as u16;
            let fb = FastBoard::from_basic_matrix(&snap.matrix, g_rows);
            let mut lq = [0u8; 6];
            for i in 0..6 { lq[i] = color_to_idx(snap.queue[i]) as u8; }
            let h_i = snap.hold.map(|c| color_to_idx(c) as u8);
            let b = 161usize.saturating_sub(pcs) as u16;
            let w = (b as i32) - (rem_g as i32);
            return PrefixState {
                label: label.to_string(),
                r: rem_g, b, w,
                board: fb, hold: h_i, legal_q: lq, bag_mask,
                bottom_hole: bottom_hole(&fb),
            };
        }
        let mut inps: Vec<Input> = cols[3].split_whitespace().map(parse_input).collect();
        assert_eq!(inps.pop(), Some(Input::HD));
        st.run(inps);
        let (_, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
    }
    panic!("prefix target_r={} not reached", target_r);
}

struct CondWorld {
    pieces: Vec<u8>,
    bag_after: Vec<u8>,
    holes: Vec<u16>,
}

fn gen_cond_world(pref: &PrefixState, rng: &mut u64) -> CondWorld {
    let need_p = (pref.b as usize) + 12;
    let mut pieces = Vec::with_capacity(need_p);
    let mut bag_after = Vec::with_capacity(need_p);
    for i in 0..6 { pieces.push(pref.legal_q[i]); }
    let mut bm = pref.bag_mask;
    bag_after.push(bm);
    for _ in 6..need_p {
        let p = draw_from_bag_uniform(&mut bm, rng);
        pieces.push(p);
        bag_after.push(bm);
    }
    let need_h = (pref.r as usize) + 8;
    let mut holes = Vec::with_capacity(need_h);
    let mut prev_h = pref.bottom_hole;
    for _ in 0..need_h {
        let h = FastBoard::sample_jstris_hole(prev_h, rng);
        prev_h = Some(h);
        holes.push(h);
    }
    CondWorld { pieces, bag_after, holes }
}

#[inline]
fn world_has_enough_non_o(pieces: &[u8], hold: Option<u8>, r: u16, b: u16) -> bool {
    let max_q = (b as usize) + usize::from(hold.is_none());
    let mut non_o = usize::from(hold.map_or(false, |h| h != O_IDX));
    for &p in pieces.iter().take(max_q) {
        if p != O_IDX { non_o += 1; }
    }
    non_o >= r as usize
}

/// Shared multi-root budget-bounded (`<= b_rem`) feasibility beam on a single sampled world.
fn feasible_roots_on_sampled_world(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    board0: &FastBoard,
    hold0: Option<u8>,
    root_places: &[FastPlace],
    w_pieces: &[u8],
    w_holes: &[u16],
    r0: u16,
    b0: u16,
    width: usize,
) -> u128 {
    let b_lim = b0 as usize;
    let unspawned_0 = (r0 as usize).saturating_sub(board0.garbage_rows as usize);
    let mut pgen = FastPlaceGen::new();
    let mut places = Vec::with_capacity(96);
    let cur0 = w_pieces[0];

    let mut feas_mask: u128 = 0;
    let mut cur_layer: Vec<(FastBoard, Option<u8>, u8, u16, i64, u8)> = Vec::with_capacity(width);
    let mut next_layer: Vec<(FastBoard, Option<u8>, u8, u16, i64, u8)> = Vec::with_capacity(width * 24);
    let mut seen: HashSet<u64> = HashSet::with_capacity(width * 8);

    for (ri, &fp) in root_places.iter().enumerate() {
        if ri >= 128 { break; }
        let mut b1 = *board0;
        let o1 = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (l1, ds1, _) = b1.place_and_sift(o1, fp.norm_i, fp.norm_j);
        if b1.rows >= 20 { continue; }
        let rem1 = r0.saturating_sub(ds1 as u16);
        if rem1 == 0 {
            feas_mask |= 1u128 << ri;
            continue;
        }
        if b_lim <= 1 { continue; }
        if !spawn_jstris_official_holes(&mut b1, rem1, l1, ds1, unspawned_0, w_holes) { continue; }
        let (nh, nq_idx) = if fp.did_hold {
            if hold0.is_none() { (Some(cur0), 2u8) } else { (Some(cur0), 1u8) }
        } else { (hold0, 1u8) };
        let b_rem1 = (b_lim - 1) as u16;
        if (b_rem1 as usize) < (rem1 as usize) { continue; }
        if !world_has_enough_non_o(&w_pieces[nq_idx as usize..], nh, rem1, b_rem1) { continue; }
        let qi = nq_idx as usize;
        let ih = nh.or_else(|| w_pieces.get(qi).copied());
        let start = if nh.is_some() { qi } else { qi + 1 };
        let mut av = 0u8;
        for &p in w_pieces.iter().skip(start).take(3) { av |= 1u8 << p; }
        if av == 0 { av = 0x7F; }
        let sc = sm.evaluate_board_with_bag(&b1, rem1, ih, av) - (ds1 as i64) * 50;
        cur_layer.push((b1, nh, nq_idx, rem1, sc, ri as u8));
    }

    if cur_layer.len() > width {
        cur_layer.sort_unstable_by_key(|x| x.4);
        cur_layer.truncate(width);
    }

    let max_per_root = (width / 12).max(4);
    for depth in 2..=b_lim {
        if cur_layer.is_empty() { break; }
        next_layer.clear();
        seen.clear();
        let b_rem_after = (b_lim - depth) as u16;

        for &(ref board, hold, q_idx, rem_g, _, root_i) in &cur_layer {
            if (feas_mask & (1u128 << root_i)) != 0 { continue; }
            let qi = q_idx as usize;
            if qi >= w_pieces.len() { continue; }
            let cur = w_pieces[qi];
            let eff_h = hold.or_else(|| w_pieces.get(qi + 1).copied());
            pgen.generate_for_state(fst, board, Some(cur), eff_h, &mut places);

            for &fp in &places {
                let mut nb = *board;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (l, ds, _) = nb.place_and_sift(o, fp.norm_i, fp.norm_j);
                if nb.rows >= 20 { continue; }
                let nrem = rem_g.saturating_sub(ds as u16);
                if nrem == 0 {
                    feas_mask |= 1u128 << root_i;
                    break;
                }
                if (b_rem_after as usize) < (nrem as usize) { continue; }
                if !spawn_jstris_official_holes(&mut nb, nrem, l, ds, unspawned_0, w_holes) { continue; }
                let (nh, nq) = if fp.did_hold {
                    if hold.is_none() { (Some(cur), q_idx + 2) } else { (Some(cur), q_idx + 1) }
                } else { (hold, q_idx + 1) };
                if !world_has_enough_non_o(&w_pieces[nq as usize..], nh, nrem, b_rem_after) { continue; }

                let mut h: u64 = 0xcbf29ce484222325 ^ ((root_i as u64) << 56);
                h ^= ((nrem as u64) << 16) ^ ((nh.unwrap_or(7) as u64) << 8) ^ (nq as u64);
                h = h.wrapping_mul(0x100000001b3);
                for r in 0..(nb.rows as usize) {
                    h ^= nb.data[r] as u64;
                    h = h.wrapping_mul(0x100000001b3);
                }
                if !seen.insert(h) { continue; }

                let nqi = nq as usize;
                let ih = nh.or_else(|| w_pieces.get(nqi).copied());
                let start = if nh.is_some() { nqi } else { nqi + 1 };
                let mut av = 0u8;
                for &p in w_pieces.iter().skip(start).take(3) { av |= 1u8 << p; }
                if av == 0 { av = 0x7F; }
                let sc = sm.evaluate_board_with_bag(&nb, nrem, ih, av) - (ds as i64) * 50;
                next_layer.push((nb, nh, nq, nrem, sc, root_i));
            }
        }

        if next_layer.is_empty() { break; }
        next_layer.sort_unstable_by_key(|x| x.4);
        cur_layer.clear();
        let mut rcnt = [0usize; 128];
        for item in next_layer.drain(..) {
            let ri = item.5 as usize;
            if (feas_mask & (1u128 << ri)) != 0 { continue; }
            if rcnt[ri] < max_per_root {
                rcnt[ri] += 1;
                cur_layer.push(item);
                if cur_layer.len() >= width { break; }
            }
        }
    }
    feas_mask
}

fn formal_fastai_move(
    ai: &mut FastAI,
    board: &FastBoard,
    hold: Option<u8>,
    legal_q6: &[u8],
    bag_mask: u8,
    rem_g: u16,
) -> Option<FastPlace> {
    let snap = fast_board_to_snapshot(board, hold, legal_q6);
    let ctx = GameContext {
        garbage_rows: Some(board.garbage_rows as u16),
        remaining_garbage: Some(rem_g),
        next_bag_mask: Some(bag_mask),
    };
    ai.search_with_ctx(&snap, ctx).map(|r| r.best_place)
}

fn online_budget_move(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    ai_fallback: &mut FastAI,
    board: &FastBoard,
    hold: Option<u8>,
    legal_q6: &[u8],
    bag_mask: u8,
    rem_g: u16,
    b_rem: u16,
    m_online: usize,
    beam_w: usize,
    rng_seed: u64,
) -> Option<FastPlace> {
    let mut pgen = FastPlaceGen::new();
    let mut root_places = Vec::with_capacity(96);
    let cur0 = legal_q6[0];
    let eff_h0 = hold.or_else(|| legal_q6.get(1).copied());
    pgen.generate_for_state(fst, board, Some(cur0), eff_h0, &mut root_places);
    if root_places.is_empty() { return None; }

    for &fp in &root_places {
        let mut b1 = *board;
        let o1 = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (_, ds1, _) = b1.place_and_sift(o1, fp.norm_i, fp.norm_j);
        if b1.rows < 20 && rem_g.saturating_sub(ds1 as u16) == 0 {
            return Some(fp);
        }
    }

    let mut tie_scores = vec![0i64; root_places.len()];
    for (ri, &fp0) in root_places.iter().enumerate() {
        let mut b0 = *board;
        let o0 = &fst.shapes[fp0.color_idx as usize].orients[fp0.tf.2 as usize];
        let (_, ds0, _) = b0.place_and_sift(o0, fp0.norm_i, fp0.norm_j);
        if b0.rows >= 20 {
            tie_scores[ri] = 5_000_000;
            continue;
        }
        let rem0 = rem_g.saturating_sub(ds0 as u16);
        let (nh0, qi0) = if fp0.did_hold {
            if hold.is_none() { (Some(cur0), 2usize) } else { (Some(cur0), 1usize) }
        } else { (hold, 1usize) };
        let ih = nh0.or_else(|| legal_q6.get(qi0).copied());
        let start = if nh0.is_some() { qi0 } else { qi0 + 1 };
        let mut av = 0u8;
        for &p in legal_q6.iter().skip(start).take(3) { av |= 1u8 << p; }
        if av == 0 { av = bag_mask; }
        tie_scores[ri] = sm.evaluate_board_with_bag(&b0, rem0, ih, av);
    }

    let mut counts = vec![0u32; root_places.len().min(128)];
    let mut rng = rng_seed ^ 0x9E37_79B9_7F4A_7C15;
    let init_h = bottom_hole(board);
    let need_p = (b_rem as usize) + 8;
    let need_h = (rem_g as usize) + 4;
    let mut w_pieces = Vec::with_capacity(need_p);
    let mut w_holes = Vec::with_capacity(need_h);

    for _ in 0..m_online {
        w_pieces.clear();
        for &p in legal_q6.iter().take(6) { w_pieces.push(p); }
        let mut bm = bag_mask;
        for _ in 6..need_p { w_pieces.push(draw_from_bag_uniform(&mut bm, &mut rng)); }
        if !world_has_enough_non_o(&w_pieces, hold, rem_g, b_rem) { continue; }
        w_holes.clear();
        let mut ph = init_h;
        for _ in 0..need_h {
            let h = FastBoard::sample_jstris_hole(ph, &mut rng);
            ph = Some(h);
            w_holes.push(h);
        }
        let fmask = feasible_roots_on_sampled_world(
            fst, sm, board, hold, &root_places, &w_pieces, &w_holes, rem_g, b_rem, beam_w,
        );
        let mut m = fmask;
        while m != 0 {
            let ri = m.trailing_zeros() as usize;
            if ri < counts.len() { counts[ri] += 1; }
            m &= m - 1;
        }
    }

    let max_c = counts.iter().copied().max().unwrap_or(0);
    if max_c == 0 {
        return formal_fastai_move(ai_fallback, board, hold, legal_q6, bag_mask, rem_g);
    }
    let mut best_ri = 0usize;
    let mut best_key = (0u32, i64::MIN);
    for ri in 0..counts.len() {
        let key = (counts[ri], -tie_scores[ri]);
        if key > best_key {
            best_key = key;
            best_ri = ri;
        }
    }
    Some(root_places[best_ri])
}

fn play_world(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    ai: &mut FastAI,
    pref: &PrefixState,
    w: &CondWorld,
    use_online_budget: bool,
    m_online: usize,
    beam_w: usize,
    world_idx: usize,
) -> (bool, usize, u64) {
    let t0 = Instant::now();
    let mut b = pref.board;
    let mut hold = pref.hold;
    let mut qi = 0usize;
    let mut rem_g = pref.r;
    let unspawned_0 = (pref.r as usize).saturating_sub(pref.board.garbage_rows as usize);

    for step in 0..(pref.b as usize) {
        let b_rem = (pref.b as usize - step) as u16;
        if (b_rem as usize) < (rem_g as usize) {
            return (false, step, t0.elapsed().as_micros() as u64);
        }
        let lq6 = &w.pieces[qi..(qi + 6).min(w.pieces.len())];
        let bm = w.bag_after.get(qi).copied().unwrap_or(0x7F);
        let seed_step = (world_idx as u64 + 1).wrapping_mul(1315423911) ^ (step as u64);

        let fp = if use_online_budget {
            match online_budget_move(fst, sm, ai, &b, hold, lq6, bm, rem_g, b_rem, m_online, beam_w, seed_step) {
                Some(p) => p,
                None => return (false, step, t0.elapsed().as_micros() as u64),
            }
        } else {
            match formal_fastai_move(ai, &b, hold, lq6, bm, rem_g) {
                Some(p) => p,
                None => return (false, step, t0.elapsed().as_micros() as u64),
            }
        };

        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (l, ds, _) = b.place_and_sift(o, fp.norm_i, fp.norm_j);
        if b.rows >= 20 { return (false, step + 1, t0.elapsed().as_micros() as u64); }
        rem_g = rem_g.saturating_sub(ds as u16);
        if rem_g == 0 {
            return (true, step + 1, t0.elapsed().as_micros() as u64);
        }
        if !spawn_jstris_official_holes(&mut b, rem_g, l, ds, unspawned_0, &w.holes) {
            return (false, step + 1, t0.elapsed().as_micros() as u64);
        }
        if fp.did_hold {
            if hold.is_none() {
                hold = Some(lq6[0]);
                qi += 2;
            } else {
                hold = Some(lq6[0]);
                qi += 1;
            }
        } else {
            qi += 1;
        }
    }
    (false, pref.b as usize, t0.elapsed().as_micros() as u64)
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let pref_id: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(0);
    let m_test: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(64);
    let m_online: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(16);
    let beam_w: usize = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(160);
    let threads: usize = args.get(5).and_then(|s| s.parse().ok()).unwrap_or(4);
    let w_start: usize = args.get(6).and_then(|s| s.parse().ok()).unwrap_or(0);
    let w_count: usize = args.get(7).and_then(|s| s.parse().ok()).unwrap_or(m_test.saturating_sub(w_start));
    let w_end = (w_start + w_count).min(m_test);
    let n_slice = w_end.saturating_sub(w_start);

    let specs = [
        (430004u64, "research/wp_stage3c_info_decomp/witness_430004_161pcs.csv", 10u16, "430004_r10"),
        (430004u64, "research/wp_stage3c_info_decomp/witness_430004_161pcs.csv", 16u16, "430004_r16"),
        (430004u64, "research/wp_stage3c_info_decomp/witness_430004_161pcs.csv", 24u16, "430004_r24"),
        (500425u64, "research/wp_phase5_compat/witness_500425_160pcs.csv", 10u16, "500425_r10"),
    ];
    let (seed, path, target_r, label) = specs[pref_id];

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);
    let fst = FastShapeTable::jstris_180();

    let t0 = Instant::now();
    let pref = capture_witness_prefix(seed, path, target_r, label);

    let mut rng_te = (seed ^ 0x5A5A_FEDC_BA98_7654u64).wrapping_mul(6364136223846793005) ^ ((target_r as u64) << 16);
    let test_worlds: Vec<CondWorld> = (0..m_test).map(|_| gen_cond_world(&pref, &mut rng_te)).collect();

    let fa_ok = AtomicUsize::new(0);
    let onl_ok = AtomicUsize::new(0);
    let both_ok = AtomicUsize::new(0);
    let only_onl = AtomicUsize::new(0);
    let only_fa = AtomicUsize::new(0);
    let fa_us = AtomicU64::new(0);
    let onl_us = AtomicU64::new(0);
    let fa_moves = AtomicUsize::new(0);
    let onl_moves = AtomicUsize::new(0);
    let next_i = AtomicUsize::new(w_start);

    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(n_slice.max(1)) {
            let sm_ref = Arc::clone(&sm_arc);
            let fst_ref = &fst;
            let pref_ref = &pref;
            let worlds_ref = &test_worlds;
            let fa_ok = &fa_ok;
            let onl_ok = &onl_ok;
            let both_ok = &both_ok;
            let only_onl = &only_onl;
            let only_fa = &only_fa;
            let fa_us = &fa_us;
            let onl_us = &onl_us;
            let fa_moves = &fa_moves;
            let onl_moves = &onl_moves;
            let next_i = &next_i;
            s.spawn(move || {
                let mut ai = FastAI::new(build_formal_cfg(Arc::clone(&sm_ref)));
                loop {
                    let wi = next_i.fetch_add(1, Ordering::Relaxed);
                    if wi >= w_end { break; }
                    let w = &worlds_ref[wi];
                    let (ok_f, mv_f, us_f) = play_world(fst_ref, &sm_ref, &mut ai, pref_ref, w, false, m_online, beam_w, 10_000 + wi);
                    let (ok_o, mv_o, us_o) = play_world(fst_ref, &sm_ref, &mut ai, pref_ref, w, true, m_online, beam_w, 10_000 + wi);
                    fa_us.fetch_add(us_f, Ordering::Relaxed);
                    onl_us.fetch_add(us_o, Ordering::Relaxed);
                    fa_moves.fetch_add(mv_f, Ordering::Relaxed);
                    onl_moves.fetch_add(mv_o, Ordering::Relaxed);
                    if ok_f { fa_ok.fetch_add(1, Ordering::Relaxed); }
                    if ok_o { onl_ok.fetch_add(1, Ordering::Relaxed); }
                    if ok_f && ok_o { both_ok.fetch_add(1, Ordering::Relaxed); }
                    else if ok_o && !ok_f { only_onl.fetch_add(1, Ordering::Relaxed); }
                    else if ok_f && !ok_o { only_fa.fetch_add(1, Ordering::Relaxed); }
                }
            });
        }
    });

    let fa_s = (fa_us.load(Ordering::Relaxed) as f64) / 1e6;
    let onl_s = (onl_us.load(Ordering::Relaxed) as f64) / 1e6;
    let fm = fa_moves.load(Ordering::Relaxed);
    let om = onl_moves.load(Ordering::Relaxed);
    println!("TYPE,label,r,b,w,w_start,w_count,m_online,beam_w,fastai_ok,online_ok,both_ok,only_online,only_fastai,fastai_core_s,online_core_s,fastai_moves,online_moves,wall_s");
    println!(
        "FAIR_H2H,{},{},{},{},{},{},{},{},{},{},{},{},{},{:.2},{:.2},{},{},{:.1}",
        pref.label, pref.r, pref.b, pref.w, w_start, n_slice, m_online, beam_w,
        fa_ok.load(Ordering::Relaxed),
        onl_ok.load(Ordering::Relaxed),
        both_ok.load(Ordering::Relaxed),
        only_onl.load(Ordering::Relaxed),
        only_fa.load(Ordering::Relaxed),
        fa_s, onl_s, fm, om,
        t0.elapsed().as_secs_f64()
    );
}
