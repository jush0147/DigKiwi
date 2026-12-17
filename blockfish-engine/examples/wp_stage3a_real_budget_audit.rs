//! Stage 3A: Real-Budget (`b = 161 - n`, `U_nonO > 0`) Official Jstris 100L (180°)
//! Value Calibration & Midgame Candidate-Ranking Audit.
//!
//! Strictly avoids local proxy metrics:
//! 1. Entry states are collected by the ACTUAL formal Official 180° baseline
//!    (`BC-4 + H=10, B=36 + #13A + jstris_official_rules + no_hallucinated_goal`),
//!    NOT `root_pimc_worlds=0`.
//! 2. Every state records exact `(seed, n, g, r, w = 61 - (n - g), b = 161 - n, U_nonO_7bag)`,
//!    sampled ONLY while `U_nonO_7bag > 0.0` (provably feasible for `<= 161`) at two real-budget
//!    transition points: `w <= 12` and `w <= 6`.
//! 3. Every world draws pieces uniformly from `bag_mask` (zero modulo/index bias) and holes from
//!    the §2.2 `JstrisRounded` kernel, and plays a strictly legal Next-5 Official 180° beam
//!    continuation (`B=24, simulate_cheese_spawn=true, jstris_official_rules=true, noHG=true`)
//!    ALL THE WAY TO `rem_g == 0` (full 100L completion, zero horizon truncation!).
//! 4. Measures true `P_161 = Pr(N_total <= 161)`, `P_surv10 = Pr(U_nonO > 0 after +10 garbage)`,
//!    `E[N_rem]`, `P10[N_tot]`, and `BC-4` raw value calibration across `ds=0/1`, `180°`, and `G`.
//! 5. Any candidate beating `a_BC4` on `M_sel = 24` is verified on `M_fresh = 32` COMPLETELY
//!    INDEPENDENT CRN worlds using the EXACT SAME continuation policy (zero selection bias).
//!
//! CLI: `wp_stage3a_real_budget_audit <seed_start> <n_games> <threads>`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastShapeTable},
        BagTracker, BeamConfig, FastAI, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use std::io::Write;
use std::sync::{Arc, Mutex};

const BC4_PATH: &str = "models/spatial_bc4.txt";
const O_IDX: u8 = 1;

#[inline]
fn next_u64(s: &mut u64) -> u64 {
    *s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
    *s
}

/// Uniform unbiased draw from `bag_mask` (no modulo-order bias).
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

/// Exact O(1) 7-bag non-O upper bound (verified against brute-force DP in Stage 1).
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

/// Strictly legal Next-5 Official 180° continuation beam (fast, full-to-100L).
fn build_cont_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
    let mut c = BeamConfig::default();
    c.spatial_model = Some(sm);
    c.rollout_top_k = 0;
    c.beam_width = 24;
    c.max_per_root = 8;
    c.bag_det_extend = true;
    c.endgame_solver = false;
    c.simulate_cheese_spawn = true;
    c.jstris_official_rules = true;
    c.exact_mlp_bound = true;
    c.no_hallucinated_goal = true;
    c.root_pimc_worlds = 0;
    c
}

#[inline]
fn jstris_refill_count(g_after: u8, rem_g_after: u16, lines: u8, ds: u8) -> u8 {
    if rem_g_after == 0 {
        return 0;
    }
    let target = if lines > 0 && ds > 0 { 4u16 } else { 9u16 };
    let cap = target.min(rem_g_after);
    cap.saturating_sub(g_after as u16) as u8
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

struct WorldStream {
    pieces: Vec<u8>,
    holes: Vec<u16>,
}

fn gen_world_stream(bag_mask: u8, init_hole: Option<u16>, rng: &mut u64) -> WorldStream {
    let mut tb = if bag_mask == 0 { 0x7F } else { bag_mask };
    let mut th = init_hole;
    let mut pieces = Vec::with_capacity(140);
    let mut holes = Vec::with_capacity(100);
    for _ in 0..140 {
        pieces.push(draw_from_bag_uniform(&mut tb, rng));
    }
    for _ in 0..100 {
        let nh = FastBoard::sample_jstris_hole(th, rng);
        th = Some(nh);
        holes.push(nh);
    }
    WorldStream { pieces, holes }
}

fn push_one_fb(b: &mut FastBoard, hole_col: u16) -> bool {
    if b.rows >= 20 {
        return false;
    }
    let mut r = b.rows as usize;
    while r > 0 {
        b.data[r] = b.data[r - 1];
        r -= 1;
    }
    b.data[0] = (0x3FFu16 & !(1u16 << hole_col)) | 0xFC00u16;
    b.rows += 1;
    b.garbage_rows += 1;
    true
}

/// Run a strictly legal Next-5 Official 180° continuation from `(fb_root, snap_root)`
/// after applying root move `fp_a1: FastPlace` on `world` ALL THE WAY TO `rem_g == 0`.
/// Returns `(total_locks_from_start_of_game, survived_u_after_10g, completed)`.
fn rollout_full_to_100l(
    fst: &FastShapeTable,
    fb_root: &FastBoard,
    snap_root: &blockfish::ai::Snapshot,
    n_root: usize,
    g_root: usize,
    fp_a1: FastPlace,
    world: &WorldStream,
    cont_ai: &mut FastAI,
) -> (usize, bool, bool) {
    // 1. Apply root move a_1 directly on FastBoard
    let mut b1 = *fb_root;
    let o1 = &fst.shapes[fp_a1.color_idx as usize].orients[fp_a1.tf.2 as usize];
    let (l1, ds1, _) = b1.place_and_sift(o1, fp_a1.norm_i, fp_a1.norm_j);
    let mut pcs = n_root + 1;
    let mut ds_tot = g_root + (ds1 as usize);
    if b1.rows >= 20 {
        return (500, false, false);
    }
    if ds_tot >= 100 {
        return (pcs, pcs <= 161, true);
    }
    let rem1 = 100usize.saturating_sub(ds_tot) as u16;
    let n_ref1 = jstris_refill_count(b1.garbage_rows, rem1, l1, ds1);
    let mut h_idx = 0usize;
    for _ in 0..n_ref1 {
        if h_idx < world.holes.len() {
            if !push_one_fb(&mut b1, world.holes[h_idx]) {
                return (500, false, false);
            }
            h_idx += 1;
        }
    }

    // 2. Construct exact Stacker at post-a_1 state with world.pieces tail
    let mut occ = Vec::new();
    for row in 0..b1.rows {
        for col in 0..10u16 {
            if (b1.data[row as usize] & (1 << col)) != 0 {
                let ch = if row < b1.garbage_rows { 'G' } else { 'T' };
                occ.push(((row as u16, col), ch));
            }
        }
    }
    const PCHARS: [char; 7] = ['I', 'O', 'T', 'S', 'Z', 'J', 'L'];
    let hold1_ch = if fp_a1.did_hold {
        Some(snap_root.queue[0].as_char())
    } else {
        snap_root.hold.map(|x| x.as_char())
    };
    let cur1_ch = snap_root.queue[1].as_char();
    let mut full_prev: Vec<char> = snap_root.queue[2..].iter().map(|x| x.as_char()).collect();
    for &p in &world.pieces {
        full_prev.push(PCHARS[p as usize]);
    }
    let mut st = Stacker::from_jstris_state(
        Ruleset::jstris_180().into(),
        &occ,
        &[],
        cur1_ch,
        hold1_ch,
        &full_prev,
    );

    cont_ai.reset_bag();
    let mut tracker = BagTracker::new();
    let target_g_surv = (g_root + 10).min(100);
    let mut checked_surv = false;
    let mut surv_u10 = false;

    while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 260 {
        let mut snap = match st.snapshot() {
            Some(s) => s,
            None => return (500, surv_u10, false),
        };
        // Enforce strict legal Next-5 visibility (current + 5 previews = 6 pieces max)
        snap.queue.truncate(6);
        assert!(snap.queue.len() <= 6);
        let mask = tracker.observe(snap.hold, &snap.queue);
        let g_rows = st.garbage_rows() as u16;
        let rem_g = 100usize.saturating_sub(ds_tot) as u16;

        if !checked_surv && ds_tot >= target_g_surv {
            checked_surv = true;
            let w_now = 61i32 - (pcs as i32 - ds_tot as i32);
            let q_i: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
            let h_i = snap.hold.map(|c| color_to_idx(c) as u8);
            surv_u10 = upper_bound_non_o_7bag(&q_i, h_i, mask, rem_g, w_now) > 0.0;
        }

        let res = match cont_ai.best_move(&snap, Some(g_rows), Some(rem_g)) {
            Some(r) => r,
            None => return (500, surv_u10, false),
        };
        let mut mv = res.inputs;
        if mv.pop() != Some(Input::HD) {
            return (500, surv_u10, false);
        }
        st.run(mv);
        let (lines, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
        let rem_after = 100usize.saturating_sub(ds_tot) as u16;
        let n_ref = jstris_refill_count(st.garbage_rows() as u8, rem_after, lines as u8, ds as u8);
        for _ in 0..n_ref {
            if h_idx < world.holes.len() {
                st.push_garbage_line(world.holes[h_idx]);
                h_idx += 1;
            }
        }
    }
    if !checked_surv && ds_tot >= 100 {
        surv_u10 = pcs <= 161;
    }
    (pcs, surv_u10, ds_tot >= 100)
}

fn eval_cand_on_worlds(
    fst: &FastShapeTable,
    fb_root: &FastBoard,
    snap_root: &blockfish::ai::Snapshot,
    n_root: usize,
    g_root: usize,
    fp_a1: FastPlace,
    worlds: &[WorldStream],
    cont_ai: &mut FastAI,
) -> (f64, f64, f64, f64, usize) {
    let mut totals = Vec::with_capacity(worlds.len());
    let mut hits_161 = 0usize;
    let mut hits_surv10 = 0usize;
    for w in worlds {
        let (tot_pcs, surv10, ok) = rollout_full_to_100l(
            fst, fb_root, snap_root, n_root, g_root, fp_a1, w, cont_ai,
        );
        let p = if ok { tot_pcs } else { 260 };
        totals.push(p);
        if ok && p <= 161 {
            hits_161 += 1;
        }
        if surv10 {
            hits_surv10 += 1;
        }
    }
    totals.sort_unstable();
    let m = totals.len() as f64;
    let mean_tot = totals.iter().sum::<usize>() as f64 / m;
    let p10_idx = ((totals.len() as f64) * 0.10).floor() as usize;
    let p10_tot = totals[p10_idx.min(totals.len() - 1)] as f64;
    let min_tot = totals[0];
    (
        hits_161 as f64 / m,
        hits_surv10 as f64 / m,
        mean_tot,
        p10_tot,
        min_tot,
    )
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let seed_start: u64 = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(410_001);
    let n_games: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(4);
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(4);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm = Arc::new(sm);

    println!("TYPE,seed,cp_tag,n,g,r,w,u_nono,rank,bc4_rating,bc4_raw_v,ds1,nds1,rot2,cap_h_after,g_after,sel_p161,sel_surv10,sel_mean_tot,sel_p10_tot,sel_min_tot");
    println!("FRESH_HDR,seed,cp_tag,n,g,r,w,u_nono,alt_rank_mean,alt_ds1,alt_rot2,base_f_p161,alt_f_p161,base_f_surv10,alt_f_surv10,base_f_mean,alt_f_mean,base_f_p10,alt_f_p10");
    let _ = std::io::stdout().flush();

    let next_g = Arc::new(Mutex::new(0usize));
    let out_lock = Arc::new(Mutex::new(()));
    let mut handles = Vec::new();

    for _ in 0..threads.min(n_games).max(1) {
        let sm_c = sm.clone();
        let next_c = next_g.clone();
        let out_c = out_lock.clone();
        handles.push(std::thread::spawn(move || {
            let fst = FastShapeTable::jstris_180();
            let mut cont_ai = FastAI::new(build_cont_cfg(sm_c.clone()));

            loop {
                let gi = {
                    let mut g = next_c.lock().unwrap();
                    let cur = *g;
                    if cur >= n_games { break; }
                    *g += 1;
                    cur
                };
                let seed = seed_start + gi as u64;
                let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
                let mut formal_ai = FastAI::new(build_formal_cfg(sm_c.clone()));
                let mut tracker = BagTracker::new();

                let mut ds_tot = 0usize;
                let mut pcs = 0usize;
                let mut hit_w12 = false;
                let mut hit_w6 = false;

                while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 200 {
                    let snap = match st.snapshot() { Some(s) => s, None => break };
                    let mask = tracker.observe(snap.hold, &snap.queue);
                    let g_rows = st.garbage_rows() as u16;
                    let rem_g = 100usize.saturating_sub(ds_tot) as u16;
                    let w = 61i32 - (pcs as i32 - ds_tot as i32);
                    let q_i: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
                    let h_i = snap.hold.map(|c| color_to_idx(c) as u8);
                    let u_nono = upper_bound_non_o_7bag(&q_i, h_i, mask, rem_g, w);

                    if u_nono == 0.0 || (hit_w12 && hit_w6) {
                        break;
                    }

                    let res = match formal_ai.best_move(&snap, Some(g_rows), Some(rem_g)) {
                        Some(r) => r,
                        None => break,
                    };

                    let cp_tag: Option<&str> = if snap.hold.is_some() && rem_g >= 15 {
                        if !hit_w12 && w <= 12 {
                            hit_w12 = true;
                            Some("w12")
                        } else if !hit_w6 && w <= 6 {
                            hit_w6 = true;
                            Some("w6")
                        } else {
                            None
                        }
                    } else {
                        None
                    };

                    if let Some(tag) = cp_tag {
                        let fb = FastBoard::from_basic_matrix(&snap.matrix, g_rows);
                        let top_cands = formal_ai.last_top_candidates().to_vec();
                        let mut cands: Vec<(usize, i64, i64, u8, u8, bool, usize, u8, FastPlace)> = Vec::new();
                        let mut pgen = blockfish::ai::fast::FastPlaceGen::new();
                        let mut places = Vec::with_capacity(96);
                        pgen.generate_for_state(&fst, &fb, Some(q_i[0]), h_i, &mut places);

                        for (rk, &(ch, ni, nj, rot, did_h, rating)) in top_cands.iter().take(6).enumerate() {
                            let fp_opt = places.iter().copied().find(|fp| {
                                let c = match fp.color_idx {
                                    0 => 'I', 1 => 'O', 2 => 'T', 3 => 'S', 4 => 'Z', 5 => 'J', _ => 'L',
                                };
                                c == ch && fp.norm_i == ni && fp.norm_j == nj && (fp.tf.2 as u8) == rot && fp.did_hold == did_h
                            });
                            let fp: FastPlace = match fp_opt {
                                Some(f) => f,
                                None => continue,
                            };
                            let is_rot2 = (fp.tf.2 as u8) == 2;
                            let mut b2 = fb;
                            let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                            let (l1, ds1, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                            let nds1 = l1.saturating_sub(ds1);
                            let nr = rem_g.saturating_sub(ds1 as u16);
                            let nh = if fp.did_hold { q_i[0] } else { h_i.unwrap() };
                            let next_cur = q_i.get(1).copied();
                            let mut avail = 1u8 << nh;
                            for &p in q_i.iter().skip(1).take(5) { avail |= 1u8 << p; }
                            let raw_v = sm_c.evaluate_board_with_bag(&b2, nr, next_cur, avail | mask);
                            let cap_h_after = (b2.rows as usize).saturating_sub(b2.garbage_rows as usize);
                            cands.push((rk, rating, raw_v, ds1, nds1, is_rot2, cap_h_after, b2.garbage_rows, fp));
                        }

                        if cands.len() >= 2 && cands[0].0 == 0 {
                            let mut rng_sel = seed.wrapping_mul(0x9E3779B97F4A7C15) ^ (pcs as u64) ^ 0xBF58476D1CE4E5B9;
                            let init_h = bottom_hole(&fb);
                            let m_sel = 24usize;
                            let worlds_sel: Vec<WorldStream> = (0..m_sel)
                                .map(|_| gen_world_stream(mask, init_h, &mut rng_sel))
                                .collect();

                            let mut best_alt_idx = 0usize;
                            let mut best_alt_mean = f64::INFINITY;
                            let mut cand_lines = Vec::new();

                            for (ci, c) in cands.iter().enumerate() {
                                let (p161, surv10, mean_tot, p10_tot, min_tot) = eval_cand_on_worlds(
                                    &fst, &fb, &snap, pcs, ds_tot, c.8, &worlds_sel, &mut cont_ai,
                                );
                                if mean_tot < best_alt_mean - 1e-9 {
                                    best_alt_mean = mean_tot;
                                    best_alt_idx = ci;
                                }
                                cand_lines.push(format!(
                                    "CAND,{},{},{},{},{},{},{:.4},{},{},{},{},{},{},{},{},{:.4},{:.4},{:.3},{:.1},{}",
                                    seed, tag, pcs, ds_tot, rem_g, w, u_nono,
                                    c.0, c.1, c.2, c.3, c.4, u8::from(c.5), c.6, c.7,
                                    p161, surv10, mean_tot, p10_tot, min_tot,
                                ));
                            }

                            let mut fresh_line = None;
                            if best_alt_idx != 0 {
                                let mut rng_fresh = seed.wrapping_mul(0xD6E8FEB86659FD93) ^ (pcs as u64) ^ 0x517CC1B727220A95;
                                let m_fresh = 32usize;
                                let worlds_fresh: Vec<WorldStream> = (0..m_fresh)
                                    .map(|_| gen_world_stream(mask, init_h, &mut rng_fresh))
                                    .collect();
                                let (bp161, bsurv, bmean, bp10, _) = eval_cand_on_worlds(
                                    &fst, &fb, &snap, pcs, ds_tot, cands[0].8, &worlds_fresh, &mut cont_ai,
                                );
                                let (ap161, asurv, amean, ap10, _) = eval_cand_on_worlds(
                                    &fst, &fb, &snap, pcs, ds_tot, cands[best_alt_idx].8, &worlds_fresh, &mut cont_ai,
                                );
                                fresh_line = Some(format!(
                                    "FRESH,{},{},{},{},{},{},{:.4},{},{},{},{:.4},{:.4},{:.4},{:.4},{:.3},{:.3},{:.1},{:.1}",
                                    seed, tag, pcs, ds_tot, rem_g, w, u_nono,
                                    cands[best_alt_idx].0, cands[best_alt_idx].3, u8::from(cands[best_alt_idx].5),
                                    bp161, ap161, bsurv, asurv, bmean, amean, bp10, ap10,
                                ));
                            }

                            let _g = out_c.lock().unwrap();
                            for l in cand_lines {
                                println!("{}", l);
                            }
                            if let Some(fl) = fresh_line {
                                println!("{}", fl);
                            }
                            let _ = std::io::stdout().flush();
                        }
                    }

                    // Advance formal baseline game
                    let mut inps = res.inputs;
                    if inps.pop() != Some(Input::HD) { break; }
                    st.run(inps);
                    let (_l, ds) = st.hard_drop();
                    pcs += 1;
                    ds_tot += ds;
                }
            }
        }));
    }
    for h in handles {
        h.join().unwrap();
    }
}
