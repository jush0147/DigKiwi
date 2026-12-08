//! Phase 5B: Multi-Path Non-Anticipative Compatibility & Legal Policy Synthesis
//! (GPT-6 Pro Third Independent Review §9 & §11.2 B).
//!
//! For a given real-budget legal prefix `(I_0, b = 161 - n)` replayed uninterrupted from move 1:
//!   1. Samples `M_train = 64` training conditional futures and `M_test = 64` independent
//!      held-out conditional futures consistent with exact `(I_0, bag_mask, bottom_hole)`.
//!   2. For each training world `ω`, runs a budget-bounded (`<= b`) exact-§2.1-9/3 multi-solution
//!      beam with lossless `U_nonO_7bag == 0` pruning to build a diverse verified `<= 161` path
//!      catalog `P_ω` (up to `K = 16` distinct paths per world; worlds with `non_o_pool >= r`
//!      and 0 found paths are explicitly labeled `UNKNOWN`, never infeasible).
//!   3. Solves the EXACT §9.2 non-anticipative policy synthesis problem via bottom-up tree DP
//!      over strict legal observation histories (zero scenario ID / hidden future leakage)
//!      for `K = 1`, `K = 4`, and `K = 16`, measuring:
//!        - `oracle_feas`, `dead_nono`, `unknown`
//!        - `cov_k1`, `cov_k4`, `cov_k16` (exact §9.2 optimal legal coverage on `M_train`)
//!        - `policy_nodes`, `shared_nodes` (nodes shared by >= 2 covered worlds)
//!   4. Evaluates the synthesized legal policy (`π_cat` + legal `BC-4` fallback) vs pure legal
//!      `BC-4` baseline on BOTH `M_train` and independent `M_test` conditional futures.
//!
//! CLI: `wp_phase5b_path_compat <prefix_id_0_to_5> [m_train=64] [m_test=64]`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
        BagTracker, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use std::collections::{HashMap, HashSet};
use std::fs::File;
use std::io::{BufRead, BufReader};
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
    if *bag == 0 {
        *bag = 0x7F;
    }
    let cnt = bag.count_ones() as u64;
    let pick = ((next_u64(rng) >> 32) % cnt) as usize;
    let mut m = *bag;
    for _ in 0..pick {
        m &= m - 1;
    }
    let idx = m.trailing_zeros() as u8;
    *bag &= !(1u8 << idx);
    if *bag == 0 {
        *bag = 0x7F;
    }
    idx
}

fn upper_bound_non_o_7bag(queue: &[u8], hold: Option<u8>, bag_mask: u8, r: u16, w: i32) -> f64 {
    if r == 0 {
        return 1.0;
    }
    if w < 0 {
        return 0.0;
    }
    let b = (r as usize) + (w as usize);
    let max_q_used = b + usize::from(hold.is_none());
    let mut known_non_o = 0usize;
    if let Some(h) = hold {
        if h != O_IDX {
            known_non_o += 1;
        }
    }
    for &p in queue.iter().take(max_q_used) {
        if p != O_IDX {
            known_non_o += 1;
        }
    }
    if known_non_o >= r as usize {
        return 1.0;
    }
    let unknown_draws = max_q_used.saturating_sub(queue.len());
    if unknown_draws == 0 {
        return 0.0;
    }
    let m = if bag_mask == 0 { 0x7Fu8 } else { bag_mask };
    let cur_bag_rem = m.count_ones() as usize;
    let o_in_cur = usize::from((m & (1u8 << O_IDX)) != 0);
    let (max_unk_non_o, p_lose_one) = if unknown_draws <= cur_bag_rem {
        if o_in_cur == 0 {
            (unknown_draws, 0.0)
        } else if unknown_draws == cur_bag_rem {
            (unknown_draws - 1, 0.0)
        } else {
            (unknown_draws, (unknown_draws as f64) / (cur_bag_rem as f64))
        }
    } else {
        let cur_non_o = cur_bag_rem - o_in_cur;
        let rem = unknown_draws - cur_bag_rem;
        let full_bags = rem / 7;
        let tail = rem % 7;
        let det_non_o = cur_non_o + full_bags * 6;
        if tail == 0 {
            (det_non_o, 0.0)
        } else {
            (det_non_o + tail, (tail as f64) / 7.0)
        }
    };
    let best_tot = known_non_o + max_unk_non_o;
    let worst_tot = if p_lose_one > 0.0 { best_tot.saturating_sub(1) } else { best_tot };
    if worst_tot >= r as usize {
        1.0
    } else if best_tot >= r as usize {
        1.0 - p_lose_one
    } else {
        0.0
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
    if num == 0 {
        return true;
    }
    let old_rows = b.rows as usize;
    if old_rows + num >= 20 {
        return false;
    }
    let spawned_offset = unspawned_0.saturating_sub(unspawned);
    if spawned_offset + num > holes.len() {
        return false;
    }
    for r in (0..old_rows).rev() {
        b.data[r + num] = b.data[r];
    }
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
    seed: u64,
    n: usize,
    g: usize,
    r: u16,
    b: u16,
    w: i32,
    board: FastBoard,
    hold: Option<u8>,
    legal_q: [u8; 6],
    bag_mask: u8,
    bottom_hole: Option<u16>,
    u_nono: f64,
}

/// Replay a certified witness CSV uninterrupted from move 1 to capture exact prefix at `rem_g <= target_r`.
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
            for i in 0..6 {
                lq[i] = color_to_idx(snap.queue[i]) as u8;
            }
            let h_i = snap.hold.map(|c| color_to_idx(c) as u8);
            let b = 161usize.saturating_sub(pcs) as u16;
            let w = (b as i32) - (rem_g as i32);
            let u = upper_bound_non_o_7bag(&lq, h_i, bag_mask, rem_g, w);
            return PrefixState {
                label: label.to_string(),
                seed,
                n: pcs,
                g: ds_tot,
                r: rem_g,
                b,
                w,
                board: fb,
                hold: h_i,
                legal_q: lq,
                bag_mask,
                bottom_hole: bottom_hole(&fb),
                u_nono: u,
            };
        }
        let mut inps: Vec<Input> = cols[3].split_whitespace().map(parse_input).collect();
        assert_eq!(inps.pop(), Some(Input::HD));
        st.run(inps);
        let (_, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
    }
    panic!("prefix target_r={} not reached in {}", target_r, csv_path);
}

struct CondWorld {
    pieces: Vec<u8>,     // pieces[0..6] == prefix.legal_q, pieces[6..] drawn uniformly from bag_mask
    bag_after: Vec<u8>,  // exact bag_mask after observing pieces[0..i+6]
    holes: Vec<u16>,     // exact §2.2 JstrisRounded draws from prefix.bottom_hole
}

fn gen_cond_world(pref: &PrefixState, rng: &mut u64) -> CondWorld {
    let need_p = (pref.b as usize) + 12;
    let mut pieces = Vec::with_capacity(need_p);
    let mut bag_after = Vec::with_capacity(need_p);
    for i in 0..6 {
        pieces.push(pref.legal_q[i]);
    }
    let mut bm = pref.bag_mask;
    bag_after.push(bm); // bag_after[0] = bag_mask when q_idx == 0 (pieces[0..6] visible)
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

/// Exact legal action identifier (zero hidden info).
#[derive(Clone, Copy, Eq, PartialEq, Hash, Debug)]
struct ActKey {
    color_idx: u8,
    norm_i: i16,
    norm_j: i16,
    rot: u8,
    did_hold: bool,
}

impl ActKey {
    #[inline]
    fn from_fp(fp: FastPlace) -> Self {
        Self {
            color_idx: fp.color_idx,
            norm_i: fp.norm_i,
            norm_j: fp.norm_j,
            rot: fp.tf.2 as u8,
            did_hold: fp.did_hold,
        }
    }
}

/// Exact legal observation hash (strictly legal Next-5 + Hold + bag_mask + board + rem_g + b_rem).
/// ZERO scenario ID, ZERO hidden piece beyond Next-5, ZERO unspawned hole.
#[inline]
fn legal_obs_hash(
    b: &FastBoard,
    hold: Option<u8>,
    legal_q6: &[u8],
    bag_mask: u8,
    rem_g: u16,
    b_rem: u16,
) -> u64 {
    let mut h: u64 = 0xcbf29ce484222325;
    for r in 0..(b.rows as usize) {
        h ^= b.data[r] as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    h ^= ((b.rows as u64) << 48)
        | ((b.garbage_rows as u64) << 40)
        | ((hold.map(|x| x + 1).unwrap_or(0) as u64) << 32)
        | ((bag_mask as u64) << 24)
        | ((rem_g as u64) << 12)
        | (b_rem as u64);
    h = h.wrapping_mul(0x100000001b3);
    for &p in legal_q6.iter().take(6) {
        h ^= p as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    h
}

#[derive(Clone)]
struct VerifiedPath {
    steps: Vec<(u64, ActKey)>, // (legal_obs_hash before action, action)
}

#[derive(Clone)]
struct SearchNode {
    board: FastBoard,
    hold: Option<u8>,
    q_idx: u8,
    rem_g: u16,
    score: i64,
    root_act: ActKey,
    parent: u32,
    obs_before: u64,
    act_taken: ActKey,
}

#[inline]
fn world_has_enough_non_o(w: &CondWorld, hold0: Option<u8>, r0: u16, b0: u16) -> bool {
    let max_q = (b0 as usize) + usize::from(hold0.is_none());
    let mut non_o = usize::from(hold0.map_or(false, |h| h != O_IDX));
    for &p in w.pieces.iter().take(max_q) {
        if p != O_IDX { non_o += 1; }
    }
    non_o >= r0 as usize
}

/// Budget-bounded (`<= b0`) multi-solution beam search on a single conditional world `w`.
/// Returns up to `k_max` diverse verified `<= b0` successful paths (prioritizing distinct root moves).
fn find_diverse_success_paths(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    pref: &PrefixState,
    w: &CondWorld,
    width: usize,
    k_max: usize,
) -> Vec<VerifiedPath> {
    let b0 = pref.b as usize;
    let unspawned_0 = (pref.r as usize).saturating_sub(pref.board.garbage_rows as usize);
    let mut pgen = FastPlaceGen::new();
    let mut places = Vec::with_capacity(96);

    let root_obs = legal_obs_hash(&pref.board, pref.hold, &w.pieces[0..6], w.bag_after[0], pref.r, pref.b);
    let cur0 = w.pieces[0];
    let eff_h0 = pref.hold.or(Some(w.pieces[1]));
    pgen.generate_for_state(fst, &pref.board, Some(cur0), eff_h0, &mut places);
    if places.is_empty() {
        return Vec::new();
    }

    // Arena of all nodes across plies for exact path reconstruction
    let mut arena: Vec<SearchNode> = Vec::with_capacity(width * b0.min(32));
    let mut cur_layer: Vec<u32> = Vec::with_capacity(width);
    let mut next_layer: Vec<u32> = Vec::with_capacity(width * 24);
    let mut goal_nodes: Vec<(usize, ActKey, u32)> = Vec::new(); // (depth, root_act, node_idx)
    let mut seen: HashSet<u64> = HashSet::with_capacity(width * 8);

    // Depth 1
    for &fp in &places {
        let mut b1 = pref.board;
        let o1 = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (l1, ds1, _) = b1.place_and_sift(o1, fp.norm_i, fp.norm_j);
        if b1.rows >= 20 { continue; }
        let rem1 = pref.r.saturating_sub(ds1 as u16);
        let ak = ActKey::from_fp(fp);
        if rem1 == 0 {
            let idx = arena.len() as u32;
            arena.push(SearchNode {
                board: b1, hold: None, q_idx: 1, rem_g: 0, score: 100,
                root_act: ak, parent: u32::MAX, obs_before: root_obs, act_taken: ak,
            });
            goal_nodes.push((1, ak, idx));
            continue;
        }
        if b0 <= 1 { continue; }
        if !spawn_jstris_official_holes(&mut b1, rem1, l1, ds1, unspawned_0, &w.holes) { continue; }
        let (nh, nq_idx) = if fp.did_hold {
            if pref.hold.is_none() { (Some(cur0), 2u8) } else { (Some(cur0), 1u8) }
        } else { (pref.hold, 1u8) };
        let b_rem1 = (b0 - 1) as u16;
        // Exact lossless non-O pruning on world w
        if (b_rem1 as usize) < (rem1 as usize) { continue; }
        let max_q_rem = (b_rem1 as usize) + usize::from(nh.is_none());
        let mut non_o_rem = usize::from(nh.map_or(false, |h| h != O_IDX));
        for &p in w.pieces.iter().skip(nq_idx as usize).take(max_q_rem) {
            if p != O_IDX { non_o_rem += 1; }
        }
        if non_o_rem < rem1 as usize { continue; }

        let next_cur = w.pieces.get(nq_idx as usize).copied();
        let mut avail = nh.map(|h| 1u8 << h).unwrap_or(0);
        for &p in w.pieces.iter().skip(nq_idx as usize).take(6) { avail |= 1u8 << p; }
        let sc = 100 + sm.evaluate_board_with_bag(&b1, rem1, next_cur, avail);
        let idx = arena.len() as u32;
        arena.push(SearchNode {
            board: b1, hold: nh, q_idx: nq_idx, rem_g: rem1, score: sc,
            root_act: ak, parent: u32::MAX, obs_before: root_obs, act_taken: ak,
        });
        cur_layer.push(idx);
    }

    // Depth 2..=b0
    for depth in 2..=b0 {
        if cur_layer.is_empty() { break; }
        next_layer.clear();
        seen.clear();
        let b_rem = (b0 - depth) as u16;

        for &nidx in &cur_layer {
            let (nb_cur, n_hold, n_qi, n_rem, n_root) = {
                let nd = &arena[nidx as usize];
                (nd.board, nd.hold, nd.q_idx, nd.rem_g, nd.root_act)
            };
            let qi = n_qi as usize;
            let cur = match w.pieces.get(qi).copied() { Some(c) => c, None => continue };
            let bm_now = w.bag_after.get(qi).copied().unwrap_or(0x7F);
            let obs_now = legal_obs_hash(&nb_cur, n_hold, &w.pieces[qi..(qi + 6).min(w.pieces.len())], bm_now, n_rem, (b0 - depth + 1) as u16);

            let eff_h = n_hold.or_else(|| w.pieces.get(qi + 1).copied());
            places.clear();
            pgen.generate_for_state(fst, &nb_cur, Some(cur), eff_h, &mut places);

            for &fp in &places {
                let mut nb = nb_cur;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (l, ds, _) = nb.place_and_sift(o, fp.norm_i, fp.norm_j);
                if nb.rows >= 20 { continue; }
                let nrem = n_rem.saturating_sub(ds as u16);
                let ak = ActKey::from_fp(fp);
                if nrem == 0 {
                    let idx = arena.len() as u32;
                    arena.push(SearchNode {
                        board: nb, hold: None, q_idx: n_qi + 1, rem_g: 0, score: (depth as i64) * 100,
                        root_act: n_root, parent: nidx, obs_before: obs_now, act_taken: ak,
                    });
                    goal_nodes.push((depth, n_root, idx));
                    continue;
                }
                if (b_rem as usize) < (nrem as usize) { continue; }
                if !spawn_jstris_official_holes(&mut nb, nrem, l, ds, unspawned_0, &w.holes) { continue; }
                let (nh, nq_idx) = if fp.did_hold {
                    if n_hold.is_none() { (Some(cur), n_qi + 2) } else { (Some(cur), n_qi + 1) }
                } else { (n_hold, n_qi + 1) };

                // Exact lossless non-O pruning
                let max_q_rem = (b_rem as usize) + usize::from(nh.is_none());
                let mut non_o_rem = usize::from(nh.map_or(false, |h| h != O_IDX));
                for &p in w.pieces.iter().skip(nq_idx as usize).take(max_q_rem) {
                    if p != O_IDX { non_o_rem += 1; }
                }
                if non_o_rem < nrem as usize { continue; }

                // Dedup key includes root_act so diverse root moves survive side by side!
                let mut dh: u64 = 0xcbf29ce484222325;
                for r in 0..(nb.rows as usize) {
                    dh ^= nb.data[r] as u64;
                    dh = dh.wrapping_mul(0x100000001b3);
                }
                dh ^= ((nb.rows as u64) << 48)
                    | ((nb.garbage_rows as u64) << 40)
                    | ((nh.map(|x| x + 1).unwrap_or(0) as u64) << 32)
                    | ((nq_idx as u64) << 24)
                    | ((nrem as u64) << 12)
                    | ((n_root.color_idx as u64) << 8)
                    | ((n_root.norm_j as u64 & 0xF) << 4)
                    | ((n_root.rot as u64) << 1)
                    | u64::from(n_root.did_hold);
                if !seen.insert(dh) { continue; }

                let next_cur = w.pieces.get(nq_idx as usize).copied();
                let mut avail = nh.map(|h| 1u8 << h).unwrap_or(0);
                for &p in w.pieces.iter().skip(nq_idx as usize).take(6) { avail |= 1u8 << p; }
                let sc = (depth as i64) * 100 + sm.evaluate_board_with_bag(&nb, nrem, next_cur, avail);
                let idx = arena.len() as u32;
                arena.push(SearchNode {
                    board: nb, hold: nh, q_idx: nq_idx, rem_g: nrem, score: sc,
                    root_act: n_root, parent: nidx, obs_before: obs_now, act_taken: ak,
                });
                next_layer.push(idx);
            }
        }

        if next_layer.len() > width {
            // Keep diverse root moves: cap per-root to width/4 if multiple roots exist
            next_layer.sort_unstable_by_key(|&i| arena[i as usize].score);
            let per_root_cap = (width / 4).max(16);
            let mut root_cnt: HashMap<ActKey, usize> = HashMap::new();
            let mut kept = Vec::with_capacity(width);
            let mut overflow = Vec::new();
            for &i in &next_layer {
                let ra = arena[i as usize].root_act;
                let c = root_cnt.entry(ra).or_insert(0);
                if *c < per_root_cap {
                    *c += 1;
                    kept.push(i);
                    if kept.len() >= width { break; }
                } else {
                    overflow.push(i);
                }
            }
            if kept.len() < width {
                for i in overflow {
                    kept.push(i);
                    if kept.len() >= width { break; }
                }
            }
            next_layer = kept;
        }
        std::mem::swap(&mut cur_layer, &mut next_layer);
    }

    if goal_nodes.is_empty() {
        return Vec::new();
    }

    // Reconstruct up to k_max diverse verified paths (1 shortest per distinct root_act first, then extras)
    goal_nodes.sort_unstable_by_key(|&(d, _, idx)| (d, idx));
    let mut chosen: Vec<u32> = Vec::with_capacity(k_max);
    let mut used_roots: HashSet<ActKey> = HashSet::new();
    let mut extras: Vec<u32> = Vec::new();
    for &(_, ra, idx) in &goal_nodes {
        if used_roots.insert(ra) {
            chosen.push(idx);
            if chosen.len() >= k_max { break; }
        } else {
            extras.push(idx);
        }
    }
    if chosen.len() < k_max {
        for idx in extras {
            chosen.push(idx);
            if chosen.len() >= k_max { break; }
        }
    }

    let mut paths = Vec::with_capacity(chosen.len());
    for gidx in chosen {
        let mut rev = Vec::new();
        let mut cur = gidx;
        while cur != u32::MAX {
            let nd = &arena[cur as usize];
            rev.push((nd.obs_before, nd.act_taken));
            cur = nd.parent;
        }
        rev.reverse();
        assert!(rev.len() <= b0);
        paths.push(VerifiedPath { steps: rev });
    }
    paths
}

// --- Exact §9.2 Non-Anticipative Policy Synthesis via Bottom-Up Tree DP ---
struct TreeNode {
    terminal_worlds: Vec<usize>,
    // action -> (child_obs_hash -> child_node_id)
    children: HashMap<ActKey, HashMap<u64, usize>>,
}

impl TreeNode {
    fn new() -> Self {
        Self { terminal_worlds: Vec::new(), children: HashMap::new() }
    }
}

struct SynthResult {
    covered_worlds: usize,
    policy_map: HashMap<u64, ActKey>,
    policy_nodes: usize,
    shared_nodes: usize,
}

fn synthesize_exact_policy(catalog: &[Vec<VerifiedPath>], k_limit: usize) -> SynthResult {
    let mut nodes: Vec<TreeNode> = vec![TreeNode::new()];

    for (wi, paths) in catalog.iter().enumerate() {
        for p in paths.iter().take(k_limit) {
            let mut nid = 0usize;
            for (si, &(_obs, act)) in p.steps.iter().enumerate() {
                let next_obs = if si + 1 < p.steps.len() {
                    p.steps[si + 1].0
                } else {
                    0u64 // terminal sentinel
                };
                let existing = nodes[nid]
                    .children
                    .get(&act)
                    .and_then(|m| m.get(&next_obs))
                    .copied();
                let cid = if let Some(id) = existing {
                    id
                } else {
                    let id = nodes.len();
                    nodes.push(TreeNode::new());
                    nodes[nid].children.entry(act).or_default().insert(next_obs, id);
                    id
                };
                nid = cid;
            }
            if !nodes[nid].terminal_worlds.contains(&wi) {
                nodes[nid].terminal_worlds.push(wi);
            }
        }
    }

    // Exact bottom-up tree DP: because distinct child_obs are disjoint subtrees of worlds,
    // F(nid) = max_a sum_{child_obs} F(child) (exact optimum of §9.2 MIP!).
    let mut dp_val: Vec<usize> = vec![0; nodes.len()];
    let mut best_act: Vec<Option<ActKey>> = vec![None; nodes.len()];

    for nid in (0..nodes.len()).rev() {
        if nodes[nid].children.is_empty() {
            dp_val[nid] = nodes[nid].terminal_worlds.len();
            continue;
        }
        let mut best_v = nodes[nid].terminal_worlds.len();
        let mut best_a: Option<ActKey> = None;
        for (&act, obs_map) in &nodes[nid].children {
            let mut s = 0usize;
            for &cid in obs_map.values() {
                s += dp_val[cid];
            }
            if s > best_v {
                best_v = s;
                best_a = Some(act);
            }
        }
        dp_val[nid] = best_v;
        best_act[nid] = best_a;
    }

    // Extract active policy nodes & count shared nodes (visited by >= 2 covered worlds)
    let mut policy_map: HashMap<u64, ActKey> = HashMap::new();
    let mut policy_nodes = 0usize;
    let mut shared_nodes = 0usize;

    fn dfs_extract(
        nid: usize,
        obs_here: u64,
        nodes: &[TreeNode],
        dp_val: &[usize],
        best_act: &[Option<ActKey>],
        policy_map: &mut HashMap<u64, ActKey>,
        policy_nodes: &mut usize,
        shared_nodes: &mut usize,
    ) {
        if dp_val[nid] == 0 { return; }
        if let Some(act) = best_act[nid] {
            *policy_nodes += 1;
            if dp_val[nid] >= 2 { *shared_nodes += 1; }
            policy_map.entry(obs_here).or_insert(act);
            if let Some(obs_map) = nodes[nid].children.get(&act) {
                for (&next_obs, &cid) in obs_map {
                    if next_obs != 0 {
                        dfs_extract(cid, next_obs, nodes, dp_val, best_act, policy_map, policy_nodes, shared_nodes);
                    }
                }
            }
        }
    }

    // Root observation hash is recorded at first step of any non-empty path
    let root_obs = catalog.iter().flat_map(|v| v.iter()).next().map(|p| p.steps[0].0).unwrap_or(0);
    if root_obs != 0 {
        dfs_extract(0, root_obs, &nodes, &dp_val, &best_act, &mut policy_map, &mut policy_nodes, &mut shared_nodes);
    }

    SynthResult {
        covered_worlds: dp_val[0],
        policy_map,
        policy_nodes,
        shared_nodes,
    }
}

/// Fast strictly-legal Next-5 BC-4 beam fallback (depth 6, width 32, exact §2.1 9/3, zero future leakage).
fn legal_bc4_move(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    board: &FastBoard,
    hold: Option<u8>,
    legal_q6: &[u8],
    bag_mask: u8,
    rem_g: u16,
    rng_seed: u64,
) -> Option<FastPlace> {
    let mut pgen = FastPlaceGen::new();
    let mut root_places = Vec::with_capacity(96);
    let cur0 = legal_q6[0];
    let eff_h0 = hold.or_else(|| legal_q6.get(1).copied());
    pgen.generate_for_state(fst, board, Some(cur0), eff_h0, &mut root_places);
    if root_places.is_empty() { return None; }

    // Evaluate each legal root move over 4 CRN legal Next-5 sampled futures (H=6, B=16)
    let unspawned_0 = (rem_g as usize).saturating_sub(board.garbage_rows as usize);
    let init_h = bottom_hole(board);
    let mut best_fp = root_places[0];
    let mut best_sc = i64::MAX;

    let mut w_holes = [[0u16; 12]; 4];
    let mut w_qs = [[0u8; 8]; 4];
    let mut rng = rng_seed;
    for wi in 0..4 {
        for i in 0..6 { w_qs[wi][i] = legal_q6[i]; }
        let mut bm = bag_mask;
        for i in 6..8 { w_qs[wi][i] = draw_from_bag_uniform(&mut bm, &mut rng); }
        let mut ph = init_h;
        for k in 0..12 {
            let h = FastBoard::sample_jstris_hole(ph, &mut rng);
            ph = Some(h);
            w_holes[wi][k] = h;
        }
    }

    // Fast 1-ply BC-4 pre-screen to top-12 legal root moves (strictly legal Next-5)
    let mut scored_roots: Vec<(i64, FastPlace)> = Vec::with_capacity(root_places.len());
    for &fp0 in &root_places {
        let mut b0 = *board;
        let o0 = &fst.shapes[fp0.color_idx as usize].orients[fp0.tf.2 as usize];
        let (_, ds0, _) = b0.place_and_sift(o0, fp0.norm_i, fp0.norm_j);
        if b0.rows >= 20 { continue; }
        let rem0 = rem_g.saturating_sub(ds0 as u16);
        if rem0 == 0 { return Some(fp0); }
        let (nh0, qi0) = if fp0.did_hold {
            if hold.is_none() { (Some(cur0), 2usize) } else { (Some(cur0), 1usize) }
        } else { (hold, 1usize) };
        let ih = nh0.or_else(|| legal_q6.get(qi0).copied());
        let start = if nh0.is_some() { qi0 } else { qi0 + 1 };
        let mut av = 0u8;
        for &p in legal_q6.iter().skip(start).take(3) { av |= 1u8 << p; }
        if av == 0 { av = bag_mask; }
        let sc = sm.evaluate_board_with_bag(&b0, rem0, ih, av);
        scored_roots.push((sc, fp0));
    }
    if scored_roots.is_empty() { return Some(root_places[0]); }
    scored_roots.sort_unstable_by_key(|x| x.0);
    scored_roots.truncate(12);

    let mut places = Vec::with_capacity(96);
    for &(_, fp0) in &scored_roots {
        let mut b0 = *board;
        let o0 = &fst.shapes[fp0.color_idx as usize].orients[fp0.tf.2 as usize];
        let (l0, ds0, _) = b0.place_and_sift(o0, fp0.norm_i, fp0.norm_j);
        if b0.rows >= 20 { continue; }
        let rem0 = rem_g.saturating_sub(ds0 as u16);
        if rem0 == 0 { return Some(fp0); }
        let (nh0, qi0) = if fp0.did_hold {
            if hold.is_none() { (Some(cur0), 2usize) } else { (Some(cur0), 1usize) }
        } else { (hold, 1usize) };

        let mut sum_sc = 0i64;
        for wi in 0..4 {
            let mut bw = b0;
            if !spawn_jstris_official_holes(&mut bw, rem0, l0, ds0, unspawned_0, &w_holes[wi]) {
                sum_sc += 5_000_000;
                continue;
            }
            let mut layer = vec![(bw, nh0, qi0, rem0, 100i64)];
            let mut next_l = Vec::new();
            let mut world_best = 5_000_000i64;
            for d in 2..=3usize {
                next_l.clear();
                for &(cb, ch, cqi, crem, _) in &layer {
                    let cur = w_qs[wi][cqi];
                    let eh = ch.or(Some(w_qs[wi][cqi + 1]));
                    places.clear();
                    pgen.generate_for_state(fst, &cb, Some(cur), eh, &mut places);
                    for &fp in &places {
                        let mut nb = cb;
                        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                        let (l, ds, _) = nb.place_and_sift(o, fp.norm_i, fp.norm_j);
                        if nb.rows >= 20 { continue; }
                        let nrem = crem.saturating_sub(ds as u16);
                        if nrem == 0 {
                            world_best = world_best.min(-100_000 + (d as i64) * 100);
                            continue;
                        }
                        if !spawn_jstris_official_holes(&mut nb, nrem, l, ds, unspawned_0, &w_holes[wi]) { continue; }
                        let (nh, nqi) = if fp.did_hold {
                            if ch.is_none() { (Some(cur), cqi + 2) } else { (Some(cur), cqi + 1) }
                        } else { (ch, cqi + 1) };
                        let ih = nh.or(Some(w_qs[wi][nqi]));
                        let start = if nh.is_some() { nqi } else { nqi + 1 };
                        let mut av = 0u8;
                        for &p in w_qs[wi].iter().skip(start).take(3) { av |= 1u8 << p; }
                        if av == 0 { av = bag_mask; }
                        let sc = (d as i64) * 100 + sm.evaluate_board_with_bag(&nb, nrem, ih, av);
                        next_l.push((nb, nh, nqi, nrem, sc));
                    }
                }
                if next_l.is_empty() { break; }
                next_l.sort_unstable_by_key(|x| x.4);
                next_l.truncate(10);
                std::mem::swap(&mut layer, &mut next_l);
            }
            if world_best == 5_000_000 && !layer.is_empty() {
                world_best = layer[0].4;
            }
            sum_sc += world_best;
        }
        if sum_sc < best_sc {
            best_sc = sum_sc;
            best_fp = fp0;
        }
    }
    Some(best_fp)
}

/// Execute a strictly legal Next-5 policy (`policy_map` + `BC-4` fallback) on world `w` within budget `<= pref.b`.
/// Returns `(succeeded_within_b, catalog_hits, non_root_hits)`.
fn eval_legal_policy_on_world(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    pref: &PrefixState,
    w: &CondWorld,
    policy_map: Option<&HashMap<u64, ActKey>>,
    world_idx: usize,
) -> (bool, usize, usize) {
    let mut b = pref.board;
    let mut hold = pref.hold;
    let mut qi = 0usize;
    let mut rem_g = pref.r;
    let unspawned_0 = (pref.r as usize).saturating_sub(pref.board.garbage_rows as usize);
    let mut pgen = FastPlaceGen::new();
    let mut places = Vec::with_capacity(96);
    let mut hits = 0usize;
    let mut non_root_hits = 0usize;

    for step in 0..(pref.b as usize) {
        let b_rem = (pref.b as usize - step) as u16;
        if (b_rem as usize) < (rem_g as usize) { return (false, hits, non_root_hits); }
        let lq6 = &w.pieces[qi..(qi + 6).min(w.pieces.len())];
        let bm = w.bag_after.get(qi).copied().unwrap_or(0x7F);
        let obs = legal_obs_hash(&b, hold, lq6, bm, rem_g, b_rem);

        let cur = lq6[0];
        let eff_h = hold.or_else(|| lq6.get(1).copied());
        places.clear();
        pgen.generate_for_state(fst, &b, Some(cur), eff_h, &mut places);
        if places.is_empty() { return (false, hits, non_root_hits); }

        let fp = if let Some(pm) = policy_map {
            if let Some(&ak) = pm.get(&obs) {
                if let Some(&matched) = places.iter().find(|&&p| ActKey::from_fp(p) == ak) {
                    hits += 1;
                    if step > 0 { non_root_hits += 1; }
                    matched
                } else {
                    match legal_bc4_move(fst, sm, &b, hold, lq6, bm, rem_g, (world_idx as u64 + 1) * 131 + step as u64) {
                        Some(p) => p,
                        None => return (false, hits, non_root_hits),
                    }
                }
            } else {
                match legal_bc4_move(fst, sm, &b, hold, lq6, bm, rem_g, (world_idx as u64 + 1) * 131 + step as u64) {
                    Some(p) => p,
                    None => return (false, hits, non_root_hits),
                }
            }
        } else {
            match legal_bc4_move(fst, sm, &b, hold, lq6, bm, rem_g, (world_idx as u64 + 1) * 131 + step as u64) {
                Some(p) => p,
                None => return (false, hits, non_root_hits),
            }
        };

        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (l, ds, _) = b.place_and_sift(o, fp.norm_i, fp.norm_j);
        if b.rows >= 20 { return (false, hits, non_root_hits); }
        rem_g = rem_g.saturating_sub(ds as u16);
        if rem_g == 0 {
            return (true, hits, non_root_hits);
        }
        if !spawn_jstris_official_holes(&mut b, rem_g, l, ds, unspawned_0, &w.holes) {
            return (false, hits, non_root_hits);
        }
        if fp.did_hold {
            if hold.is_none() {
                hold = Some(cur);
                qi += 2;
            } else {
                hold = Some(cur);
                qi += 1;
            }
        } else {
            qi += 1;
        }
    }
    (false, hits, non_root_hits)
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let pref_id: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(0);
    let m_train: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(64);
    let m_test: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(64);
    let threads: usize = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(4);

    let specs = [
        (430004u64, "research/wp_stage3c_info_decomp/witness_430004_161pcs.csv", 10u16, "430004_r10"),
        (430004u64, "research/wp_stage3c_info_decomp/witness_430004_161pcs.csv", 16u16, "430004_r16"),
        (430004u64, "research/wp_stage3c_info_decomp/witness_430004_161pcs.csv", 24u16, "430004_r24"),
        (500425u64, "research/wp_phase5_compat/witness_500425_160pcs.csv", 10u16, "500425_r10"),
        (500425u64, "research/wp_phase5_compat/witness_500425_160pcs.csv", 16u16, "500425_r16"),
        (500425u64, "research/wp_phase5_compat/witness_500425_160pcs.csv", 24u16, "500425_r24"),
    ];
    let (seed, path, target_r, label) = specs[pref_id];

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let fst = FastShapeTable::jstris_180();

    let t0 = Instant::now();
    let pref = capture_witness_prefix(seed, path, target_r, label);

    let mut rng_tr = (seed ^ 0xA5A5_1234_5678_9ABCu64).wrapping_mul(6364136223846793005) ^ (target_r as u64);
    let mut rng_te = (seed ^ 0x5A5A_FEDC_BA98_7654u64).wrapping_mul(6364136223846793005) ^ ((target_r as u64) << 16);
    let train_worlds: Vec<CondWorld> = (0..m_train).map(|_| gen_cond_world(&pref, &mut rng_tr)).collect();
    let test_worlds: Vec<CondWorld> = (0..m_test).map(|_| gen_cond_world(&pref, &mut rng_te)).collect();

    let beam_w = if pref.r <= 12 { 192 } else { 256 };
    let n_thr = threads.max(1).min(m_train.max(1));

    // Parallel catalog construction across `n_thr` threads
    let mut catalog: Vec<Vec<VerifiedPath>> = vec![Vec::new(); m_train];
    let mut dead_flags = vec![false; m_train];
    let next_i = std::sync::atomic::AtomicUsize::new(0);
    let cat_mu = std::sync::Mutex::new((&mut catalog, &mut dead_flags));

    std::thread::scope(|s| {
        for _ in 0..n_thr {
            s.spawn(|| {
                loop {
                    let wi = next_i.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    if wi >= m_train { break; }
                    let w = &train_worlds[wi];
                    if !world_has_enough_non_o(w, pref.hold, pref.r, pref.b) {
                        let mut g = cat_mu.lock().unwrap();
                        g.1[wi] = true;
                        continue;
                    }
                    let ps = find_diverse_success_paths(&fst, &sm, &pref, w, beam_w, 16);
                    let mut g = cat_mu.lock().unwrap();
                    g.0[wi] = ps;
                }
            });
        }
    });

    let mut dead_nono = 0usize;
    let mut unknown = 0usize;
    let mut oracle_feas = 0usize;
    let mut total_paths = 0usize;
    for wi in 0..m_train {
        if dead_flags[wi] {
            dead_nono += 1;
        } else if catalog[wi].is_empty() {
            unknown += 1;
        } else {
            oracle_feas += 1;
            total_paths += catalog[wi].len();
        }
    }

    let syn1 = synthesize_exact_policy(&catalog, 1);
    let syn4 = synthesize_exact_policy(&catalog, 4);
    let syn16 = synthesize_exact_policy(&catalog, 16);

    // Parallel strictly-legal evaluation on M_train and independent M_test
    let bc4_tr_a = std::sync::atomic::AtomicUsize::new(0);
    let cat_tr_a = std::sync::atomic::AtomicUsize::new(0);
    let bc4_te_a = std::sync::atomic::AtomicUsize::new(0);
    let cat_te_a = std::sync::atomic::AtomicUsize::new(0);
    let te_nrh_a = std::sync::atomic::AtomicUsize::new(0);
    let te_dead_a = std::sync::atomic::AtomicUsize::new(0);
    let next_ev = std::sync::atomic::AtomicUsize::new(0);
    let total_ev = m_train + m_test;

    std::thread::scope(|s| {
        for _ in 0..n_thr {
            s.spawn(|| {
                loop {
                    let idx = next_ev.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    if idx >= total_ev { break; }
                    if idx < m_train {
                        let wi = idx;
                        let w = &train_worlds[wi];
                        if eval_legal_policy_on_world(&fst, &sm, &pref, w, None, wi).0 {
                            bc4_tr_a.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                        }
                        if eval_legal_policy_on_world(&fst, &sm, &pref, w, Some(&syn16.policy_map), wi).0 {
                            cat_tr_a.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                        }
                    } else {
                        let wi = idx - m_train;
                        let w = &test_worlds[wi];
                        if !world_has_enough_non_o(w, pref.hold, pref.r, pref.b) {
                            te_dead_a.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                        }
                        if eval_legal_policy_on_world(&fst, &sm, &pref, w, None, 10_000 + wi).0 {
                            bc4_te_a.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                        }
                        let (ok, _hits, nrh) = eval_legal_policy_on_world(&fst, &sm, &pref, w, Some(&syn16.policy_map), 10_000 + wi);
                        if ok { cat_te_a.fetch_add(1, std::sync::atomic::Ordering::Relaxed); }
                        if nrh > 0 { te_nrh_a.fetch_add(1, std::sync::atomic::Ordering::Relaxed); }
                    }
                }
            });
        }
    });

    println!("TYPE,label,seed,n,g,r,b,w,u_nono,m_train,dead_nono,unknown,oracle_feas,avg_paths,cov_k1,cov_k4,cov_k16,pol_nodes,shared_nodes,bc4_tr,cat_tr,m_test,te_dead_nono,bc4_te,cat_te,te_nonroot_hits,sec");
    println!(
        "COMPAT,{},{},{},{},{},{},{},{:.4},{},{},{},{},{:.2},{},{},{},{},{},{},{},{},{},{},{},{},{:.1}",
        pref.label, pref.seed, pref.n, pref.g, pref.r, pref.b, pref.w, pref.u_nono,
        m_train, dead_nono, unknown, oracle_feas,
        if oracle_feas > 0 { total_paths as f64 / oracle_feas as f64 } else { 0.0 },
        syn1.covered_worlds, syn4.covered_worlds, syn16.covered_worlds,
        syn16.policy_nodes, syn16.shared_nodes,
        bc4_tr_a.load(std::sync::atomic::Ordering::Relaxed),
        cat_tr_a.load(std::sync::atomic::Ordering::Relaxed),
        m_test,
        te_dead_a.load(std::sync::atomic::Ordering::Relaxed),
        bc4_te_a.load(std::sync::atomic::Ordering::Relaxed),
        cat_te_a.load(std::sync::atomic::Ordering::Relaxed),
        te_nrh_a.load(std::sync::atomic::Ordering::Relaxed),
        t0.elapsed().as_secs_f64()
    );
}
