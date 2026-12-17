//! Phase 7B: Real-Budget Action-Value Certificates (`L_a(I,b) <= V_a*(I,b) <= U_a(I,b)`),
//! Candidate-Gate Audit (`fine_roots=10`), and Budget-Sensitivity Diagnostic (`b` vs `b+2` vs `b+4`).
//!
//! Directly addresses GPT-6 Pro Third Review §10.1, §10.3, and §11.2 C:
//!   1. Enumerates ALL legal finesse-reachable root actions `a in A(I)` at a certified real-budget
//!      prefix `(I, b)` (`430004_r10`, `500425_r10`, `430004_r16`), tagging each action with its
//!      production `FastAI_Formal` rank (`0` = chosen `a_FA`, `1..9` = kept in `fine_roots=10`,
//!      `-1` = DROPPED before fine PIMC) and exact sound 7-bag non-O upper bound `U_a(I, b)`.
//!   2. Stage 1: Screens ALL `a in A(I)` with `U_a > 0` on `M_screen` CRN conditional futures using
//!      a fast strictly legal Next-5 continuation (`FastAI_Fast`: `H=6, B=16, W=6, endgame_solver=false`).
//!   3. Stage 2: Certifies a 12-action set `C` (`a_FA` + top-5 other `in_fine10` + top-6 DROPPED)
//!      on `M_cert` COMPLETELY INDEPENDENT held-out conditional futures using FULL production
//!      `FastAI_Formal`, recording paired wins/losses vs `a_FA` at three budgets:
//!      `b` (`<= 161`), `b + 2` (`<= 163`), and `b + 4` (`<= 165`), plus exact CPU core-seconds.
//!
//! Strictly legal Next-5 at every step (zero hidden future leakage).
//! CLI: `wp_phase7b_action_certs <pref_id> [m_screen=32] [m_cert=32] [threads=4]`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, idx_to_color, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
        BagTracker, BeamConfig, FastAI, GameContext, Snapshot, SpatialValueModel,
    },
    BasicMatrix, Input, StackerExt as _,
};
use std::fs::File;
use std::io::{BufRead, BufReader};
use std::sync::atomic::{AtomicUsize, Ordering};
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

fn build_fast_screen_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
    let mut c = build_formal_cfg(sm);
    c.beam_width = 48;
    c.max_per_root = 10;
    c.endgame_solver = false;
    c.root_pimc_roots = 16;
    c.root_pimc_fine_roots = 6;
    c.root_pimc_worlds = 6;
    c.root_pimc_horizon = 6;
    c.root_pimc_width = 16;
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

fn gen_cond_world(pref: &PrefixState, max_b: usize, rng: &mut u64) -> CondWorld {
    let need_p = max_b + 12;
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

/// Execute forced root action `root_fp`, then play strictly legal continuation `ai` up to `max_b` total locks.
/// Returns `Some(total_locks)` if `rem_g == 0` achieved within `<= max_b`, else `None`.
fn eval_root_on_world(
    fst: &FastShapeTable,
    ai: &mut FastAI,
    pref: &PrefixState,
    root_fp: FastPlace,
    w: &CondWorld,
    max_b: usize,
) -> Option<usize> {
    let mut b = pref.board;
    let mut hold = pref.hold;
    let mut qi: usize;
    let mut rem_g = pref.r;
    let unspawned_0 = (pref.r as usize).saturating_sub(pref.board.garbage_rows as usize);

    // Step 0: forced root action
    {
        let o = &fst.shapes[root_fp.color_idx as usize].orients[root_fp.tf.2 as usize];
        let (l, ds, _) = b.place_and_sift(o, root_fp.norm_i, root_fp.norm_j);
        if b.rows >= 20 { return None; }
        rem_g = rem_g.saturating_sub(ds as u16);
        if rem_g == 0 { return Some(1); }
        if !spawn_jstris_official_holes(&mut b, rem_g, l, ds, unspawned_0, &w.holes) {
            return None;
        }
        if root_fp.did_hold {
            if hold.is_none() {
                hold = Some(w.pieces[0]);
                qi = 2;
            } else {
                hold = Some(w.pieces[0]);
                qi = 1;
            }
        } else {
            qi = 1;
        }
    }

    for step in 1..max_b {
        let b_rem = max_b - step;
        if b_rem < (rem_g as usize) { return None; }
        let lq6 = &w.pieces[qi..(qi + 6).min(w.pieces.len())];
        let bm = w.bag_after.get(qi).copied().unwrap_or(0x7F);
        let snap = fast_board_to_snapshot(&b, hold, lq6);
        let ctx = GameContext {
            garbage_rows: Some(b.garbage_rows as u16),
            remaining_garbage: Some(rem_g),
            next_bag_mask: Some(bm),
        };
        let fp = ai.search_with_ctx(&snap, ctx)?.best_place;
        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (l, ds, _) = b.place_and_sift(o, fp.norm_i, fp.norm_j);
        if b.rows >= 20 { return None; }
        rem_g = rem_g.saturating_sub(ds as u16);
        if rem_g == 0 { return Some(step + 1); }
        if !spawn_jstris_official_holes(&mut b, rem_g, l, ds, unspawned_0, &w.holes) {
            return None;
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
    None
}

fn color_char(idx: u8) -> char {
    match idx {
        0 => 'I', 1 => 'O', 2 => 'T', 3 => 'S', 4 => 'Z', 5 => 'J', 6 => 'L', _ => '?',
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let pref_id: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(0);
    let m_screen: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(32);
    let m_cert: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(32);
    let threads: usize = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(4);
    let slot_start: usize = args.get(5).and_then(|s| s.parse().ok()).unwrap_or(0);
    let slot_count: usize = args.get(6).and_then(|s| s.parse().ok()).unwrap_or(12);

    let specs = [
        (430004u64, "research/wp_stage3c_info_decomp/witness_430004_161pcs.csv", 10u16, "430004_r10"),
        (500425u64, "research/wp_phase5_compat/witness_500425_160pcs.csv", 10u16, "500425_r10"),
        (430004u64, "research/wp_stage3c_info_decomp/witness_430004_161pcs.csv", 16u16, "430004_r16"),
    ];
    let (seed, path, target_r, label) = specs[pref_id];

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);
    let fst = FastShapeTable::jstris_180();

    let t0 = Instant::now();
    let pref = capture_witness_prefix(seed, path, target_r, label);
    let max_b = (pref.b as usize) + 4;

    // Step 1: Run production FastAI_Formal ONCE on root to record chosen action & fine_roots=10 gate
    let mut root_ai = FastAI::new(build_formal_cfg(Arc::clone(&sm_arc)));
    let root_snap = fast_board_to_snapshot(&pref.board, pref.hold, &pref.legal_q);
    let root_ctx = GameContext {
        garbage_rows: Some(pref.board.garbage_rows as u16),
        remaining_garbage: Some(pref.r),
        next_bag_mask: Some(pref.bag_mask),
    };
    let fa_res = root_ai.search_with_ctx(&root_snap, root_ctx).expect("root search");
    let fa_best = fa_res.best_place;
    let top_cands: Vec<(char, i16, i16, u8, bool, i64)> = root_ai.last_top_candidates().to_vec();

    // Enumerate ALL finesse-reachable legal root actions
    let mut pgen = FastPlaceGen::new();
    let mut raw_places = Vec::with_capacity(96);
    let cur0 = pref.legal_q[0];
    let eff_h0 = pref.hold.or_else(|| Some(pref.legal_q[1]));
    pgen.generate_for_state(&fst, &pref.board, Some(cur0), eff_h0, &mut raw_places);

    struct RootInfo {
        ri: usize,
        fp: FastPlace,
        fa_rank: i32,
        ds0: u8,
        u_non_o_b: f64,
        u_non_o_b4: f64,
        scr_b: usize,
        scr_b2: usize,
        scr_b4: usize,
    }

    let mut roots: Vec<RootInfo> = Vec::new();
    for fp in raw_places {
        if root_ai.inputs_for_place(&root_snap.matrix, fp).is_none() { continue; }
        let mut b1 = pref.board;
        let o1 = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (_, ds0, _) = b1.place_and_sift(o1, fp.norm_i, fp.norm_j);
        if b1.rows >= 20 { continue; }
        let rem1 = pref.r.saturating_sub(ds0 as u16);
        let (nh1, q_skip) = if fp.did_hold {
            if pref.hold.is_none() { (Some(cur0), 2usize) } else { (Some(cur0), 1usize) }
        } else { (pref.hold, 1usize) };
        let q_rem = &pref.legal_q[q_skip..];
        let b_rem = (pref.b as usize).saturating_sub(1);
        let w_rem_b = (b_rem as i32) - (rem1 as i32);
        let u_b = upper_bound_non_o_7bag(q_rem, nh1, pref.bag_mask, rem1, w_rem_b);
        let u_b4 = upper_bound_non_o_7bag(q_rem, nh1, pref.bag_mask, rem1, w_rem_b + 4);

        let is_fa_best = fp.color_idx == fa_best.color_idx
            && fp.tf == fa_best.tf
            && fp.did_hold == fa_best.did_hold;
        let mut fa_rank: i32 = if is_fa_best { 0 } else { -1 };
        if fa_rank < 0 {
            let pc = color_char(fp.color_idx);
            for (ci, &(c, x, y, rot, dh, _)) in top_cands.iter().enumerate() {
                if c == pc && x == fp.norm_i && y == fp.norm_j && rot == (fp.tf.2 as u8) && dh == fp.did_hold {
                    fa_rank = (ci as i32) + 1;
                    break;
                }
            }
        }
        let ri = roots.len();
        roots.push(RootInfo {
            ri, fp, fa_rank, ds0, u_non_o_b: u_b, u_non_o_b4: u_b4,
            scr_b: 0, scr_b2: 0, scr_b4: 0,
        });
    }

    // Generate Stage-1 screening worlds & Stage-2 independent certification worlds
    let mut rng_scr = (seed ^ 0x1357_9BDF_2468_ACE0u64).wrapping_mul(6364136223846793005) ^ ((target_r as u64) << 12);
    let scr_worlds: Vec<CondWorld> = (0..m_screen).map(|_| gen_cond_world(&pref, max_b, &mut rng_scr)).collect();
    let mut rng_cert = (seed ^ 0x5A5A_FEDC_BA98_7654u64).wrapping_mul(6364136223846793005) ^ ((target_r as u64) << 16);
    let cert_worlds: Vec<CondWorld> = (0..m_cert).map(|_| gen_cond_world(&pref, max_b, &mut rng_cert)).collect();

    // Stage 1: Screen ALL roots with FastAI_Fast across `scr_worlds`
    let scr_res: Arc<Mutex<Vec<(usize, usize, usize, usize)>>> = Arc::new(Mutex::new(Vec::new()));
    let next_r = AtomicUsize::new(0);
    let b_tight = pref.b as usize;
    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(roots.len().max(1)) {
            let sm_ref = Arc::clone(&sm_arc);
            let fst_ref = &fst;
            let pref_ref = &pref;
            let roots_ref = &roots;
            let w_ref = &scr_worlds;
            let res_ref = Arc::clone(&scr_res);
            let nr = &next_r;
            s.spawn(move || {
                let mut ai = FastAI::new(build_fast_screen_cfg(Arc::clone(&sm_ref)));
                loop {
                    let idx = nr.fetch_add(1, Ordering::Relaxed);
                    if idx >= roots_ref.len() { break; }
                    let rinfo = &roots_ref[idx];
                    if rinfo.u_non_o_b4 == 0.0 {
                        res_ref.lock().unwrap().push((idx, 0, 0, 0));
                        continue;
                    }
                    let mut c_b = 0usize;
                    let mut c_b2 = 0usize;
                    let mut c_b4 = 0usize;
                    for w in w_ref {
                        if let Some(locks) = eval_root_on_world(fst_ref, &mut ai, pref_ref, rinfo.fp, w, max_b) {
                            if locks <= b_tight { c_b += 1; }
                            if locks <= b_tight + 2 { c_b2 += 1; }
                            if locks <= b_tight + 4 { c_b4 += 1; }
                        }
                    }
                    res_ref.lock().unwrap().push((idx, c_b, c_b2, c_b4));
                }
            });
        }
    });
    for (idx, c_b, c_b2, c_b4) in scr_res.lock().unwrap().iter().copied() {
        roots[idx].scr_b = c_b;
        roots[idx].scr_b2 = c_b2;
        roots[idx].scr_b4 = c_b4;
    }

    // Select Stage-2 Certification Set C (up to 12 roots: a_FA + top-5 in_fine10 + top-6 DROPPED)
    let mut cert_indices: Vec<usize> = Vec::new();
    if let Some(fa_i) = roots.iter().position(|r| r.fa_rank == 0) {
        cert_indices.push(fa_i);
    }
    let mut fine_others: Vec<usize> = roots.iter()
        .filter(|r| r.fa_rank > 0 && r.fa_rank <= 10)
        .map(|r| r.ri)
        .collect();
    fine_others.sort_by_key(|&i| (std::cmp::Reverse(roots[i].scr_b), std::cmp::Reverse(roots[i].scr_b2), roots[i].fa_rank));
    for i in fine_others.into_iter().take(5) {
        if !cert_indices.contains(&i) { cert_indices.push(i); }
    }
    let mut dropped: Vec<usize> = roots.iter()
        .filter(|r| r.fa_rank < 0 || r.fa_rank > 10)
        .map(|r| r.ri)
        .collect();
    dropped.sort_by_key(|&i| (std::cmp::Reverse(roots[i].scr_b), std::cmp::Reverse(roots[i].scr_b2), std::cmp::Reverse(roots[i].scr_b4)));
    for i in dropped.into_iter().take(6) {
        if !cert_indices.contains(&i) { cert_indices.push(i); }
    }

    // Stage 2: Full Production FastAI_Formal Certification on independent `cert_worlds`
    let slot_end = (slot_start + slot_count).min(cert_indices.len());
    let active_slots: Vec<usize> = (slot_start..slot_end).collect();
    let n_active = active_slots.len();
    let locks_mat: Arc<Mutex<Vec<Vec<Option<usize>>>>> = Arc::new(Mutex::new(vec![vec![None; m_cert]; n_active]));
    let core_us: Arc<Mutex<Vec<u64>>> = Arc::new(Mutex::new(vec![0u64; n_active]));
    let next_job = AtomicUsize::new(0);
    let total_jobs = n_active * m_cert;

    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(total_jobs.max(1)) {
            let sm_ref = Arc::clone(&sm_arc);
            let fst_ref = &fst;
            let pref_ref = &pref;
            let roots_ref = &roots;
            let ci_ref = &cert_indices;
            let as_ref = &active_slots;
            let w_ref = &cert_worlds;
            let mat_ref = Arc::clone(&locks_mat);
            let us_ref = Arc::clone(&core_us);
            let nj = &next_job;
            s.spawn(move || {
                let mut ai = FastAI::new(build_formal_cfg(Arc::clone(&sm_ref)));
                loop {
                    let j = nj.fetch_add(1, Ordering::Relaxed);
                    if j >= total_jobs { break; }
                    let local_s = j / m_cert;
                    let wi = j % m_cert;
                    let fp = roots_ref[ci_ref[as_ref[local_s]]].fp;
                    let ts = Instant::now();
                    let res = eval_root_on_world(fst_ref, &mut ai, pref_ref, fp, &w_ref[wi], max_b);
                    let dt = ts.elapsed().as_micros() as u64;
                    mat_ref.lock().unwrap()[local_s][wi] = res;
                    us_ref.lock().unwrap()[local_s] += dt;
                }
            });
        }
    });

    let mat = locks_mat.lock().unwrap();
    let us_vec = core_us.lock().unwrap();

    println!("TYPE,label,r,b,w,total_roots,slot,ri,piece,x,y,rot,did_hold,fa_rank,in_fine10,ds0,u_non_o_b,scr_b,scr_b2,cert_b,cert_b2,cert_b4,mask_b,mask_b2,mask_b4,core_s");
    for (local_s, &slot) in active_slots.iter().enumerate() {
        let ri = cert_indices[slot];
        let rinfo = &roots[ri];
        let mut cb = 0usize;
        let mut cb2 = 0usize;
        let mut cb4 = 0usize;
        let mut mb: u64 = 0;
        let mut mb2: u64 = 0;
        let mut mb4: u64 = 0;
        for wi in 0..m_cert.min(64) {
            let ok_b = mat[local_s][wi].map_or(false, |l| l <= b_tight);
            let ok_b2 = mat[local_s][wi].map_or(false, |l| l <= b_tight + 2);
            let ok_b4 = mat[local_s][wi].map_or(false, |l| l <= b_tight + 4);
            if ok_b { cb += 1; mb |= 1u64 << wi; }
            if ok_b2 { cb2 += 1; mb2 |= 1u64 << wi; }
            if ok_b4 { cb4 += 1; mb4 |= 1u64 << wi; }
        }
        let in_fine = usize::from(rinfo.fa_rank >= 0 && rinfo.fa_rank <= 10);
        println!(
            "CERT,{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{:.4},{},{},{},{},{},{:x},{:x},{:x},{:.1}",
            pref.label, pref.r, pref.b, pref.w, roots.len(), slot,
            ri, color_char(rinfo.fp.color_idx), rinfo.fp.tf.0, rinfo.fp.tf.1, rinfo.fp.tf.2 as u8,
            usize::from(rinfo.fp.did_hold), rinfo.fa_rank, in_fine, rinfo.ds0, rinfo.u_non_o_b,
            rinfo.scr_b, rinfo.scr_b2, cb, cb2, cb4, mb, mb2, mb4,
            (us_vec[local_s] as f64) / 1e6
        );
    }
    println!("META,{},slot_start={},n_active={},m_screen={},m_cert={},wall_s={:.1}", pref.label, slot_start, n_active, m_screen, m_cert, t0.elapsed().as_secs_f64());
}
