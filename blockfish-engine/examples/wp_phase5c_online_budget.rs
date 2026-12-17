//! Phase 5C: Online Receding-Horizon Real-Budget Feasibility Controller (`max_a Pr(∃ <= b_t)`)
//! vs Expected-Cost Legal `BC-4` Baseline on Identical Independent Held-Out Conditional Futures.
//!
//! Directly tests the pivot from Phase 5B:
//!   - Phase 5B showed static offline exact-ObsKey lookup tables fail to generalize (`shared/pol < 4.3%`,
//!     `CAT_te = 15/384` vs `BC4_te = 14/384`), while `430004_r10/r16/r24` have `57.8% / 34.4% / 31.2%`
//!     oracle-feasible conditional futures vs only `18.8% / 1.6% / 1.6%` converted by `BC-4`.
//!   - Phase 5C runs ONLINE receding-horizon real-budget control at EVERY move `t`:
//!     sample `M_online = 16` CRN conditional futures consistent with current `(I_t, bag_mask_t, b_t)`,
//!     run ONE shared multi-root budget-bounded (`<= b_t`) beam per sampled world (exact §2.1 `9/3` +
//!     lossless non-O pruning) to collect the set `S_w` of all legal root actions with a verified
//!     `<= b_t` continuation, and choose `a* = argmax_a |{w : a in S_w}|` (tie-broken by legal BC-4).
//!
//! Strictly legal Next-5 at every step (zero hidden future leakage).
//! CLI: `wp_phase5c_online_budget <pref_id> [m_test=64] [m_online=16] [beam_w=160] [threads=4]`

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
use std::sync::atomic::{AtomicUsize, Ordering};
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
                seed, n: pcs, g: ds_tot, r: rem_g, b, w,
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
/// Returns bitmask/set of root_idx (`0..root_places.len()`) that achieve `rem_g == 0` within `<= b_rem`.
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

    // Depth 1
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

        let next_cur = w_pieces.get(nq_idx as usize).copied();
        let mut avail = nh.map(|h| 1u8 << h).unwrap_or(0);
        for &p in w_pieces.iter().skip(nq_idx as usize).take(6) { avail |= 1u8 << p; }
        let sc = 100 + sm.evaluate_board_with_bag(&b1, rem1, next_cur, avail);
        cur_layer.push((b1, nh, nq_idx, rem1, sc, ri as u8));
    }

    for depth in 2..=b_lim {
        if cur_layer.is_empty() { break; }
        next_layer.clear();
        seen.clear();
        let b_rem = (b_lim - depth) as u16;

        for &(cb, ch, cqi, crem, _, ri) in &cur_layer {
            // If this root is already proven feasible on this world, skip expanding it further!
            if (feas_mask & (1u128 << ri)) != 0 { continue; }
            let qi = cqi as usize;
            let cur = match w_pieces.get(qi).copied() { Some(c) => c, None => continue };
            let eff_h = ch.or_else(|| w_pieces.get(qi + 1).copied());
            places.clear();
            pgen.generate_for_state(fst, &cb, Some(cur), eff_h, &mut places);

            for &fp in &places {
                let mut nb = cb;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (l, ds, _) = nb.place_and_sift(o, fp.norm_i, fp.norm_j);
                if nb.rows >= 20 { continue; }
                let nrem = crem.saturating_sub(ds as u16);
                if nrem == 0 {
                    feas_mask |= 1u128 << ri;
                    break;
                }
                if (b_rem as usize) < (nrem as usize) { continue; }
                if !spawn_jstris_official_holes(&mut nb, nrem, l, ds, unspawned_0, w_holes) { continue; }
                let (nh, nq_idx) = if fp.did_hold {
                    if ch.is_none() { (Some(cur), cqi + 2) } else { (Some(cur), cqi + 1) }
                } else { (ch, cqi + 1) };
                if !world_has_enough_non_o(&w_pieces[nq_idx as usize..], nh, nrem, b_rem) { continue; }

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
                    | (ri as u64);
                if !seen.insert(dh) { continue; }

                let next_cur = w_pieces.get(nq_idx as usize).copied();
                let mut avail = nh.map(|h| 1u8 << h).unwrap_or(0);
                for &p in w_pieces.iter().skip(nq_idx as usize).take(6) { avail |= 1u8 << p; }
                let sc = (depth as i64) * 100 + sm.evaluate_board_with_bag(&nb, nrem, next_cur, avail);
                next_layer.push((nb, nh, nq_idx, nrem, sc, ri));
            }
        }

        // Remove nodes whose root already succeeded
        next_layer.retain(|x| (feas_mask & (1u128 << x.5)) == 0);
        if next_layer.len() > width {
            next_layer.sort_unstable_by_key(|x| x.4);
            let per_root_cap = (width / 5).max(12);
            let mut root_cnt: HashMap<u8, usize> = HashMap::new();
            let mut kept = Vec::with_capacity(width);
            let mut overflow = Vec::new();
            for item in next_layer.drain(..) {
                let c = root_cnt.entry(item.5).or_insert(0);
                if *c < per_root_cap {
                    *c += 1;
                    kept.push(item);
                    if kept.len() >= width { break; }
                } else {
                    overflow.push(item);
                }
            }
            if kept.len() < width {
                for item in overflow {
                    kept.push(item);
                    if kept.len() >= width { break; }
                }
            }
            next_layer = kept;
        }
        std::mem::swap(&mut cur_layer, &mut next_layer);
    }
    feas_mask
}

/// Strictly legal Next-5 expected-cost BC-4 baseline move (same as Phase 5B).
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

    let unspawned_0 = (rem_g as usize).saturating_sub(board.garbage_rows as usize);
    let init_h = bottom_hole(board);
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

    let mut best_fp = scored_roots[0].1;
    let mut best_sc = i64::MAX;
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
            if world_best == 5_000_000 && !layer.is_empty() { world_best = layer[0].4; }
            sum_sc += world_best;
        }
        if sum_sc < best_sc {
            best_sc = sum_sc;
            best_fp = fp0;
        }
    }
    Some(best_fp)
}

/// Strictly legal Next-5 ONLINE Receding-Horizon Real-Budget Feasibility move:
/// maximizes empirical `Pr_ω(∃ verified <= b_rem continuation | I_t, a)` over `m_online` CRN worlds.
fn online_budget_move(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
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

    // Fast immediate 1-move win check
    for &fp in &root_places {
        let mut b1 = *board;
        let o1 = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (_, ds1, _) = b1.place_and_sift(o1, fp.norm_i, fp.norm_j);
        if b1.rows < 20 && rem_g.saturating_sub(ds1 as u16) == 0 {
            return Some(fp);
        }
    }

    // Score roots by 1-ply BC-4 for tie-breaking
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
        return legal_bc4_move(fst, sm, board, hold, legal_q6, bag_mask, rem_g, rng_seed);
    }
    let mut best_ri = 0usize;
    let mut best_key = (0u32, i64::MIN); // maximize count, then minimize tie_score (maximize -tie_score)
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
    pref: &PrefixState,
    w: &CondWorld,
    use_online_budget: bool,
    m_online: usize,
    beam_w: usize,
    world_idx: usize,
) -> (bool, usize) {
    let mut b = pref.board;
    let mut hold = pref.hold;
    let mut qi = 0usize;
    let mut rem_g = pref.r;
    let unspawned_0 = (pref.r as usize).saturating_sub(pref.board.garbage_rows as usize);

    for step in 0..(pref.b as usize) {
        let b_rem = (pref.b as usize - step) as u16;
        if (b_rem as usize) < (rem_g as usize) { return (false, step); }
        let lq6 = &w.pieces[qi..(qi + 6).min(w.pieces.len())];
        let bm = w.bag_after.get(qi).copied().unwrap_or(0x7F);
        let seed_step = (world_idx as u64 + 1).wrapping_mul(1315423911) ^ (step as u64);

        let fp = if use_online_budget {
            match online_budget_move(fst, sm, &b, hold, lq6, bm, rem_g, b_rem, m_online, beam_w, seed_step) {
                Some(p) => p,
                None => return (false, step),
            }
        } else {
            match legal_bc4_move(fst, sm, &b, hold, lq6, bm, rem_g, seed_step) {
                Some(p) => p,
                None => return (false, step),
            }
        };

        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (l, ds, _) = b.place_and_sift(o, fp.norm_i, fp.norm_j);
        if b.rows >= 20 { return (false, step + 1); }
        rem_g = rem_g.saturating_sub(ds as u16);
        if rem_g == 0 {
            return (true, step + 1);
        }
        if !spawn_jstris_official_holes(&mut b, rem_g, l, ds, unspawned_0, &w.holes) {
            return (false, step + 1);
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
    (false, pref.b as usize)
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let pref_id: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(0);
    let m_test: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(64);
    let m_online: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(16);
    let beam_w: usize = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(160);
    let threads: usize = args.get(5).and_then(|s| s.parse().ok()).unwrap_or(4);

    let specs = [
        (430004u64, "research/wp_stage3c_info_decomp/witness_430004_161pcs.csv", 10u16, "430004_r10"),
        (430004u64, "research/wp_stage3c_info_decomp/witness_430004_161pcs.csv", 16u16, "430004_r16"),
        (430004u64, "research/wp_stage3c_info_decomp/witness_430004_161pcs.csv", 24u16, "430004_r24"),
        (500425u64, "research/wp_phase5_compat/witness_500425_160pcs.csv", 10u16, "500425_r10"),
    ];
    let (seed, path, target_r, label) = specs[pref_id];

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let fst = FastShapeTable::jstris_180();

    let t0 = Instant::now();
    let pref = capture_witness_prefix(seed, path, target_r, label);

    // EXACT same independent held-out M_test RNG as Phase 5B!
    let mut rng_te = (seed ^ 0x5A5A_FEDC_BA98_7654u64).wrapping_mul(6364136223846793005) ^ ((target_r as u64) << 16);
    let test_worlds: Vec<CondWorld> = (0..m_test).map(|_| gen_cond_world(&pref, &mut rng_te)).collect();

    let bc4_ok = AtomicUsize::new(0);
    let onl_ok = AtomicUsize::new(0);
    let both_ok = AtomicUsize::new(0);
    let only_onl = AtomicUsize::new(0);
    let only_bc4 = AtomicUsize::new(0);
    let next_i = AtomicUsize::new(0);

    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(m_test) {
            s.spawn(|| {
                loop {
                    let wi = next_i.fetch_add(1, Ordering::Relaxed);
                    if wi >= m_test { break; }
                    let w = &test_worlds[wi];
                    let ok_b = play_world(&fst, &sm, &pref, w, false, m_online, beam_w, 10_000 + wi).0;
                    let ok_o = play_world(&fst, &sm, &pref, w, true, m_online, beam_w, 10_000 + wi).0;
                    if ok_b { bc4_ok.fetch_add(1, Ordering::Relaxed); }
                    if ok_o { onl_ok.fetch_add(1, Ordering::Relaxed); }
                    if ok_b && ok_o { both_ok.fetch_add(1, Ordering::Relaxed); }
                    else if ok_o && !ok_b { only_onl.fetch_add(1, Ordering::Relaxed); }
                    else if ok_b && !ok_o { only_bc4.fetch_add(1, Ordering::Relaxed); }
                }
            });
        }
    });

    println!("TYPE,label,r,b,w,m_test,m_online,beam_w,bc4_ok,online_ok,both_ok,only_online,only_bc4,sec");
    println!(
        "ONLINE,{},{},{},{},{},{},{},{},{},{},{},{},{:.1}",
        pref.label, pref.r, pref.b, pref.w, m_test, m_online, beam_w,
        bc4_ok.load(Ordering::Relaxed),
        onl_ok.load(Ordering::Relaxed),
        both_ok.load(Ordering::Relaxed),
        only_onl.load(Ordering::Relaxed),
        only_bc4.load(Ordering::Relaxed),
        t0.elapsed().as_secs_f64()
    );
}
