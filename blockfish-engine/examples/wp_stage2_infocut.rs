//! Stage 2: Clean Single-Revelation Non-Anticipativity Slice Diagnostic (Issue #5 / Review §10.4).
//!
//! Directly tests whether clairvoyant PIMC (`E[max_{a2} X_{a2}]`) causes genuine root-action
//! Strategy Fusion rank flips vs 1-step observation-consistent Expectimax (`E_O[max_{a2} E[X_{a2} | O]]`),
//! and compares both against blind shared-a2 (`max_{a2} E[X_{a2}]`) on IDENTICAL:
//!   - Official Jstris 100L (180°) midgame states (`rem_g in {60, 40, 25, 15}`, `hold.is_some()`),
//!   - Root candidate set `A_1` (`K_1 = 6`, preserving both `ds=0` and `ds>0`),
//!   - Step-2 legal candidate set `A_2(O_g)` (`K_2 = 8`),
//!   - Strictly legal Next-5 continuation evaluator `V_cont` (1-ply BC-4, `H_roll = 10` locks),
//!   - Both Mean-DS-Efficiency AND Tight-Budget-Hit (`1{ds_in_H >= target_ds}`) objectives!
//!
//! Any rank flip (`argmax Q_legal != argmax Q_pimc`) is evaluated on a COMPLETELY FRESH set of
//! `M_fresh = 64` independent legal Next-5 futures (zero selection bias).
//!
//! CLI: `wp_stage2_infocut <seed_start> <n_games>`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
        BagTracker, BeamConfig, FastAI, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use std::sync::Arc;
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";

#[inline]
fn next_u64(s: &mut u64) -> u64 {
    *s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
    *s
}

#[inline]
fn draw_from_bag(bag: &mut u8, rng: &mut u64) -> u8 {
    if *bag == 0 {
        *bag = 0x7F;
    }
    let cnt = bag.count_ones() as usize;
    let pick = ((next_u64(rng) >> 32) as usize) % cnt;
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

#[inline]
fn jstris_refill_count(g_after: u8, rem_g_after: u16, lines: u8, ds: u8) -> u8 {
    if rem_g_after == 0 {
        return 0;
    }
    let target = if lines > 0 && ds > 0 { 4u16 } else { 9u16 };
    let cap = target.min(rem_g_after);
    cap.saturating_sub(g_after as u16) as u8
}

fn push_one_garbage(b: &mut FastBoard, hole_col: u16) -> bool {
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

#[inline]
fn bottom_hole(b: &FastBoard) -> Option<u16> {
    if b.garbage_rows == 0 {
        None
    } else {
        let h = (!b.data[0] & 0x3FF).trailing_zeros() as u16;
        if h < 10 { Some(h) } else { None }
    }
}

/// Strictly legal Next-5 1-ply BC-4 rollout for `h_roll` locks on a deterministic world
/// `(future_pieces, future_holes)`. Returns `(ds_cleared_in_h, survived)` — higher `ds_cleared`
/// is strictly better.
fn legal_rollout_bc4(
    fst: &FastShapeTable,
    pgen: &mut FastPlaceGen,
    sm: &SpatialValueModel,
    mut board: FastBoard,
    mut hold: Option<u8>,
    init_q: &[u8],
    mut bag_mask: u8,
    future_pieces: &[u8],
    future_holes: &[u16],
    mut rem_g: u16,
    h_roll: usize,
) -> (u16, bool) {
    let mut q: Vec<u8> = init_q.to_vec();
    let mut fp_idx = 0usize;
    let mut fh_idx = 0usize;
    let mut ds_acc = 0u16;
    let mut places = Vec::with_capacity(96);

    for _step in 0..h_roll {
        if rem_g == 0 {
            break;
        }
        while q.len() < 6 && fp_idx < future_pieces.len() {
            q.push(future_pieces[fp_idx]);
            fp_idx += 1;
        }
        if q.is_empty() {
            break;
        }
        let cur = q[0];
        let c_h = if hold.is_some() { hold } else { q.get(1).copied() };
        pgen.generate_for_state(fst, &board, Some(cur), c_h, &mut places);
        if places.is_empty() {
            return (ds_acc, false);
        }

        // 1-ply legal BC-4 evaluation (observes ONLY current board, hold, visible q[0..6], bag_mask, rem_g)
        let mut best_sc = i64::MAX;
        let mut best_fp = places[0];
        for &fp in &places {
            let mut b2 = board;
            let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
            let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
            let nr = rem_g.saturating_sub(ds as u16);
            let (nh, consume) = if hold.is_some() {
                if fp.did_hold { (Some(cur), 1) } else { (hold, 1) }
            } else if fp.did_hold {
                (Some(cur), 2)
            } else {
                (None, 1)
            };
            let next_cur = q.get(consume).copied();
            let mut avail = 0u8;
            if let Some(h) = nh { avail |= 1u8 << h; }
            for &p in q.iter().skip(consume).take(5) { avail |= 1u8 << p; }
            let sc = sm.evaluate_board_with_bag(&b2, nr, next_cur, avail | bag_mask);
            if sc < best_sc {
                best_sc = sc;
                best_fp = fp;
            }
        }

        // Execute chosen move + true Official Jstris §2.1 refill from world hole stream
        let o = &fst.shapes[best_fp.color_idx as usize].orients[best_fp.tf.2 as usize];
        let (lines, ds, _) = board.place_and_sift(o, best_fp.norm_i, best_fp.norm_j);
        rem_g = rem_g.saturating_sub(ds as u16);
        ds_acc += ds as u16;
        if board.rows >= 20 {
            return (ds_acc, false);
        }
        let n_refill = jstris_refill_count(board.garbage_rows, rem_g, lines, ds);
        for _ in 0..n_refill {
            if fh_idx < future_holes.len() {
                if !push_one_garbage(&mut board, future_holes[fh_idx]) {
                    return (ds_acc, false);
                }
                fh_idx += 1;
            }
        }
        let consume = if hold.is_some() {
            if best_fp.did_hold { hold = Some(cur); }
            1
        } else if best_fp.did_hold {
            hold = Some(cur);
            2
        } else {
            1
        };
        let drain_n = consume.min(q.len());
        q.drain(0..drain_n);
        for _ in 0..drain_n {
            if fp_idx < future_pieces.len() {
                let p = future_pieces[fp_idx];
                bag_mask &= !(1u8 << p);
                if bag_mask == 0 { bag_mask = 0x7F; }
                q.push(p);
                fp_idx += 1;
            }
        }
    }
    (ds_acc, true)
}

struct MidgameState {
    seed: u64,
    rem_g: u16,
    board: FastBoard,
    hold: u8,
    queue: Vec<u8>,
    bag_mask: u8,
}

fn collect_midgame_states(sm: Arc<SpatialValueModel>, seed_start: u64, n_games: usize) -> Vec<MidgameState> {
    let mut cfg = BeamConfig::default();
    cfg.spatial_model = Some(sm);
    cfg.beam_width = 80;
    cfg.max_per_root = 16;
    cfg.bag_det_extend = true;
    cfg.endgame_solver = true;
    cfg.simulate_cheese_spawn = true;
    cfg.jstris_official_rules = true;
    cfg.exact_mlp_bound = true;
    cfg.no_hallucinated_goal = true;
    cfg.root_pimc_worlds = 0;
    cfg.rollout_top_k = 0;

    let targets = [60u16, 40, 25, 15];
    let mut out = Vec::new();
    for gi in 0..n_games {
        let seed = seed_start + gi as u64;
        let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
        let mut ai = FastAI::new(cfg.clone());
        let mut tracker = BagTracker::new();
        let mut ds_tot = 0usize;
        let mut pcs = 0usize;
        let mut hit = [false; 4];

        while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 320 {
            let snap = match st.snapshot() { Some(s) => s, None => break };
            let mask = tracker.observe(snap.hold, &snap.queue);
            let g = st.garbage_rows() as u16;
            let rem_g = 100usize.saturating_sub(ds_tot) as u16;
            if let Some(h_col) = snap.hold {
                for (ti, &t_rem) in targets.iter().enumerate() {
                    if !hit[ti] && rem_g <= t_rem {
                        hit[ti] = true;
                        let fb = FastBoard::from_basic_matrix(&snap.matrix, g);
                        let q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
                        if q.len() >= 6 {
                            out.push(MidgameState {
                                seed,
                                rem_g,
                                board: fb,
                                hold: color_to_idx(h_col) as u8,
                                queue: q,
                                bag_mask: mask,
                            });
                        }
                    }
                }
            }
            let res = match ai.best_move(&snap, Some(g), Some(rem_g)) { Some(r) => r, None => break };
            let mut inps = res.inputs;
            if inps.pop() != Some(Input::HD) { break; }
            st.run(inps);
            let (_l, ds) = st.hard_drop();
            pcs += 1;
            ds_tot += ds;
        }
    }
    out
}

fn select_top_moves(
    fst: &FastShapeTable,
    pgen: &mut FastPlaceGen,
    sm: &SpatialValueModel,
    board: &FastBoard,
    hold: u8,
    queue: &[u8],
    bag_mask: u8,
    rem_g: u16,
    k: usize,
) -> Vec<FastPlace> {
    let mut places = Vec::with_capacity(96);
    pgen.generate_for_state(fst, board, Some(queue[0]), Some(hold), &mut places);
    let mut scored: Vec<(i64, u8, FastPlace)> = Vec::with_capacity(places.len());
    for &fp in &places {
        let mut b2 = *board;
        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
        if b2.rows >= 20 { continue; }
        let nr = rem_g.saturating_sub(ds as u16);
        let nh = if fp.did_hold { queue[0] } else { hold };
        let next_cur = queue.get(1).copied();
        let mut avail = 1u8 << nh;
        for &p in queue.iter().skip(1).take(5) { avail |= 1u8 << p; }
        let sc = sm.evaluate_board_with_bag(&b2, nr, next_cur, avail | bag_mask);
        scored.push((sc, ds, fp));
    }
    scored.sort_unstable_by_key(|x| x.0);
    let mut out = Vec::with_capacity(k + 1);
    let (mut has0, mut has1) = (false, false);
    for &(_, ds, fp) in scored.iter().take(k) {
        if ds == 0 { has0 = true; } else { has1 = true; }
        out.push(fp);
    }
    if !has0 || !has1 {
        for &(_, ds, fp) in scored.iter().skip(k) {
            if !has0 && ds == 0 { out.push(fp); has0 = true; }
            else if !has1 && ds > 0 { out.push(fp); has1 = true; }
            if has0 && has1 { break; }
        }
    }
    out
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let seed_start: u64 = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(380_001);
    let n_games: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(4);
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(4);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm = Arc::new(sm);

    println!("seed,rem_g,n_a1,ineq_ok,blind_cnt,gap_leg_minus_blind,gap_pimc_minus_leg,gap_pimc_minus_leg_hit,flip_mean,fresh_gain_mean,flip_hit,fresh_gain_hit");
    let _ = std::io::Write::flush(&mut std::io::stdout());

    let next_g = Arc::new(std::sync::Mutex::new(0usize));
    let out_lock = Arc::new(std::sync::Mutex::new(()));
    let mut handles = Vec::new();
    for _ in 0..threads.min(n_games).max(1) {
        let sm_c = sm.clone();
        let next_c = next_g.clone();
        let out_c = out_lock.clone();
        handles.push(std::thread::spawn(move || {
            let fst = FastShapeTable::jstris_180();
            let mut pgen = FastPlaceGen::new();
            let g_obs = 8usize;
            let m_in = 8usize;
            let h_roll = 10usize;
            let target_ds_12 = 8u16;

            loop {
                let gi = {
                    let mut g = next_c.lock().unwrap();
                    let cur = *g;
                    if cur >= n_games { break; }
                    *g += 1;
                    cur
                };
                let states = collect_midgame_states(sm_c.clone(), seed_start + gi as u64, 1);
                for st in &states {
                    let a1_list = select_top_moves(&fst, &mut pgen, &sm_c, &st.board, st.hold, &st.queue, st.bag_mask, st.rem_g, 6);
                    if a1_list.len() < 2 { continue; }

                    let mut q_legal_mean = vec![0.0f64; a1_list.len()];
                    let mut q_pimc_mean = vec![0.0f64; a1_list.len()];
                    let mut q_legal_hit = vec![0.0f64; a1_list.len()];
                    let mut q_pimc_hit = vec![0.0f64; a1_list.len()];
                    let base_seed = st.seed.wrapping_mul(0x9E3779B97F4A7C15) ^ (st.rem_g as u64);

                    let mut ineq_ok = 0usize;
                    let mut blind_cnt = 0usize;
                    let mut sum_lb = 0.0f64;
                    let mut sum_pl = 0.0f64;
                    let mut sum_pl_h = 0.0f64;

                    for (ai, &a1) in a1_list.iter().enumerate() {
                        let mut b1 = st.board;
                        let o1 = &fst.shapes[a1.color_idx as usize].orients[a1.tf.2 as usize];
                        let (l1, ds1, _) = b1.place_and_sift(o1, a1.norm_i, a1.norm_j);
                        let rem1 = st.rem_g.saturating_sub(ds1 as u16);
                        let hold1 = if a1.did_hold { st.queue[0] } else { st.hold };
                        let n_refill1 = jstris_refill_count(b1.garbage_rows, rem1, l1, ds1);

                        let mut rng = base_seed ^ 0xBF58476D1CE4E5B9;
                        let mut bag_bits = Vec::new();
                        let mut bm = if st.bag_mask == 0 { 0x7F } else { st.bag_mask };
                        while bm != 0 {
                            bag_bits.push(bm.trailing_zeros() as u8);
                            bm &= bm - 1;
                        }

                        let (mut sum_legal_m, mut sum_pimc_m, mut sum_legal_h, mut sum_pimc_h) = (0.0, 0.0, 0.0, 0.0);
                        let can_blind = n_refill1 == 0;
                        let blind_a2_list = if can_blind {
                            let q1_base: Vec<u8> = st.queue[1..].to_vec();
                            select_top_moves(&fst, &mut pgen, &sm_c, &b1, hold1, &q1_base, st.bag_mask, rem1, 8)
                        } else {
                            Vec::new()
                        };
                        let mut blind_sums = vec![0.0f64; blind_a2_list.len()];

                        for g in 0..g_obs {
                            let p_new = bag_bits[g % bag_bits.len()];
                            let mut bag_after_o = if st.bag_mask == 0 { 0x7F } else { st.bag_mask };
                            bag_after_o &= !(1u8 << p_new);
                            if bag_after_o == 0 { bag_after_o = 0x7F; }

                            let mut b_o = b1;
                            let mut prev_h = bottom_hole(&b_o);
                            let mut ok_o = true;
                            for _ in 0..n_refill1 {
                                let h_new = FastBoard::sample_jstris_hole(prev_h, &mut rng);
                                prev_h = Some(h_new);
                                if !push_one_garbage(&mut b_o, h_new) { ok_o = false; break; }
                            }
                            if !ok_o { continue; }

                            let mut q_o: Vec<u8> = st.queue[1..].to_vec();
                            q_o.push(p_new);
                            let a2_list = if can_blind {
                                blind_a2_list.clone()
                            } else {
                                select_top_moves(&fst, &mut pgen, &sm_c, &b_o, hold1, &q_o, bag_after_o, rem1, 8)
                            };
                            if a2_list.is_empty() { continue; }

                            let mut tails_p = vec![[0u8; 16]; m_in];
                            let mut tails_h = vec![[0u16; 16]; m_in];
                            for m in 0..m_in {
                                let mut tb = bag_after_o;
                                let mut th = prev_h;
                                for k in 0..16 {
                                    tails_p[m][k] = draw_from_bag(&mut tb, &mut rng);
                                    let nh = FastBoard::sample_jstris_hole(th, &mut rng);
                                    th = Some(nh);
                                    tails_h[m][k] = nh;
                                }
                            }

                            let mut x_mean = vec![vec![0.0f64; m_in]; a2_list.len()];
                            let mut x_hit = vec![vec![0.0f64; m_in]; a2_list.len()];
                            for (j, &a2) in a2_list.iter().enumerate() {
                                let mut b2 = b_o;
                                let o2 = &fst.shapes[a2.color_idx as usize].orients[a2.tf.2 as usize];
                                let (l2, ds2, _) = b2.place_and_sift(o2, a2.norm_i, a2.norm_j);
                                let rem2 = rem1.saturating_sub(ds2 as u16);
                                let hold2 = if a2.did_hold { q_o[0] } else { hold1 };
                                let n_ref2 = jstris_refill_count(b2.garbage_rows, rem2, l2, ds2);

                                for m in 0..m_in {
                                    let mut b2m = b2;
                                    let mut h_idx = 0usize;
                                    let mut ok2 = b2m.rows < 20;
                                    for _ in 0..n_ref2 {
                                        if !push_one_garbage(&mut b2m, tails_h[m][h_idx]) { ok2 = false; break; }
                                        h_idx += 1;
                                    }
                                    if !ok2 {
                                        x_mean[j][m] = (ds1 + ds2) as f64;
                                        x_hit[j][m] = 0.0;
                                        continue;
                                    }
                                    let (ds_rest, surv) = legal_rollout_bc4(
                                        &fst, &mut pgen, &sm_c,
                                        b2m, Some(hold2), &q_o[1..], bag_after_o,
                                        &tails_p[m], &tails_h[m][h_idx..], rem2, h_roll,
                                    );
                                    let tot_ds = (ds1 as u16) + (ds2 as u16) + ds_rest;
                                    x_mean[j][m] = if surv { tot_ds as f64 } else { (tot_ds as f64) - 4.0 };
                                    x_hit[j][m] = if surv && tot_ds >= target_ds_12 { 1.0 } else { 0.0 };
                                }
                                if can_blind {
                                    blind_sums[j] += x_mean[j].iter().sum::<f64>();
                                }
                            }

                            let best_leg_m = (0..a2_list.len())
                                .map(|j| x_mean[j].iter().sum::<f64>() / (m_in as f64))
                                .fold(f64::NEG_INFINITY, f64::max);
                            let best_leg_h = (0..a2_list.len())
                                .map(|j| x_hit[j].iter().sum::<f64>() / (m_in as f64))
                                .fold(f64::NEG_INFINITY, f64::max);
                            let (mut pimc_m, mut pimc_h) = (0.0, 0.0);
                            for m in 0..m_in {
                                pimc_m += (0..a2_list.len()).map(|j| x_mean[j][m]).fold(f64::NEG_INFINITY, f64::max);
                                pimc_h += (0..a2_list.len()).map(|j| x_hit[j][m]).fold(f64::NEG_INFINITY, f64::max);
                            }
                            pimc_m /= m_in as f64;
                            pimc_h /= m_in as f64;
                            assert!(best_leg_m <= pimc_m + 1e-9);
                            assert!(best_leg_h <= pimc_h + 1e-9);
                            sum_legal_m += best_leg_m;
                            sum_pimc_m += pimc_m;
                            sum_legal_h += best_leg_h;
                            sum_pimc_h += pimc_h;
                        }

                        let ql_m = sum_legal_m / (g_obs as f64);
                        let qp_m = sum_pimc_m / (g_obs as f64);
                        let ql_h = sum_legal_h / (g_obs as f64);
                        let qp_h = sum_pimc_h / (g_obs as f64);
                        q_legal_mean[ai] = ql_m;
                        q_pimc_mean[ai] = qp_m;
                        q_legal_hit[ai] = ql_h;
                        q_pimc_hit[ai] = qp_h;
                        if ql_m <= qp_m + 1e-9 && ql_h <= qp_h + 1e-9 { ineq_ok += 1; }
                        sum_pl += qp_m - ql_m;
                        sum_pl_h += qp_h - ql_h;

                        if can_blind && !blind_sums.is_empty() {
                            let qb_m = blind_sums.iter().copied().fold(f64::NEG_INFINITY, f64::max) / ((g_obs * m_in) as f64);
                            assert!(qb_m <= ql_m + 1e-9);
                            sum_lb += ql_m - qb_m;
                            blind_cnt += 1;
                        }
                    }

                    let best_leg_m_idx = (0..a1_list.len()).max_by(|&i, &j| q_legal_mean[i].partial_cmp(&q_legal_mean[j]).unwrap()).unwrap();
                    let best_pimc_m_idx = (0..a1_list.len()).max_by(|&i, &j| q_pimc_mean[i].partial_cmp(&q_pimc_mean[j]).unwrap()).unwrap();
                    let best_leg_h_idx = (0..a1_list.len()).max_by(|&i, &j| q_legal_hit[i].partial_cmp(&q_legal_hit[j]).unwrap()).unwrap();
                    let best_pimc_h_idx = (0..a1_list.len()).max_by(|&i, &j| q_pimc_hit[i].partial_cmp(&q_pimc_hit[j]).unwrap()).unwrap();

                    let eval_fresh = |fp: FastPlace, pgen: &mut FastPlaceGen| -> (f64, f64) {
                        let mut b1 = st.board;
                        let o1 = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                        let (l1, ds1, _) = b1.place_and_sift(o1, fp.norm_i, fp.norm_j);
                        let rem1 = st.rem_g.saturating_sub(ds1 as u16);
                        let hold1 = if fp.did_hold { st.queue[0] } else { st.hold };
                        let n_ref1 = jstris_refill_count(b1.garbage_rows, rem1, l1, ds1);
                        let mut frng = base_seed ^ 0x517CC1B727220A95;
                        let (mut sm_ds, mut sm_hit) = (0.0, 0.0);
                        let m_fresh = 64usize;
                        for _ in 0..m_fresh {
                            let mut tb = st.bag_mask;
                            let mut f_p = [0u8; 16];
                            let mut f_h = [0u16; 16];
                            let mut th = bottom_hole(&b1);
                            for k in 0..16 {
                                f_p[k] = draw_from_bag(&mut tb, &mut frng);
                                let nh = FastBoard::sample_jstris_hole(th, &mut frng);
                                th = Some(nh);
                                f_h[k] = nh;
                            }
                            let mut b1w = b1;
                            let mut hi = 0usize;
                            let mut ok = b1w.rows < 20;
                            for _ in 0..n_ref1 {
                                if !push_one_garbage(&mut b1w, f_h[hi]) { ok = false; break; }
                                hi += 1;
                            }
                            if !ok { continue; }
                            let (ds_r, surv) = legal_rollout_bc4(
                                &fst, pgen, &sm_c,
                                b1w, Some(hold1), &st.queue[1..], st.bag_mask,
                                &f_p, &f_h[hi..], rem1, h_roll + 1,
                            );
                            let tot = (ds1 as u16) + ds_r;
                            sm_ds += if surv { tot as f64 } else { (tot as f64) - 4.0 };
                            if surv && tot >= target_ds_12 { sm_hit += 1.0; }
                        }
                        (sm_ds / (m_fresh as f64), sm_hit / (m_fresh as f64))
                    };

                    let (flip_m, fg_m) = if best_leg_m_idx != best_pimc_m_idx {
                        let (fl, _) = eval_fresh(a1_list[best_leg_m_idx], &mut pgen);
                        let (fp, _) = eval_fresh(a1_list[best_pimc_m_idx], &mut pgen);
                        (1, fl - fp)
                    } else {
                        (0, 0.0)
                    };
                    let (flip_h, fg_h) = if best_leg_h_idx != best_pimc_h_idx {
                        let (_, hl) = eval_fresh(a1_list[best_leg_h_idx], &mut pgen);
                        let (_, hp) = eval_fresh(a1_list[best_pimc_h_idx], &mut pgen);
                        (1, hl - hp)
                    } else {
                        (0, 0.0)
                    };

                    let na = a1_list.len() as f64;
                    let _g = out_c.lock().unwrap();
                    println!(
                        "{},{},{},{},{},{:.5},{:.5},{:.5},{},{:.5},{},{:.5}",
                        st.seed, st.rem_g, a1_list.len(), ineq_ok, blind_cnt,
                        if blind_cnt > 0 { sum_lb / (blind_cnt as f64) } else { 0.0 },
                        sum_pl / na, sum_pl_h / na,
                        flip_m, fg_m, flip_h, fg_h,
                    );
                    let _ = std::io::Write::flush(&mut std::io::stdout());
                }
            }
        }));
    }
    for h in handles {
        h.join().unwrap();
    }
}
