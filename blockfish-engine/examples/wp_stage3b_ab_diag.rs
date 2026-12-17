//! Stage 3B Diagnostic: Separating Hypothesis A (Full-Info Clairvoyant Beam Feasible Upper Bound)
//! and Hypothesis B (Multi-Step Lower-CVaR Risk-Seeking Objective under Legal Next-5).
//!
//! All 6 arms play uninterrupted end-to-end Official Jstris 100L (180°) games from move 1 to 100L
//! on identical seeds (zero midgame reconstruction, zero bag-phase reset, exact Stacker spawn):
//!   - B0_cvar_p25   : Formal legal Next-5 baseline (BC-4 + H=10, B=36 + #13A cvar=+25)
//!   - B1_cvar_0     : Legal Next-5 risk-neutral mean (cvar=0)
//!   - B2_cvar_m50   : Legal Next-5 moderate Lower-CVaR (50% mean + 50% best-25%, cvar=-50)
//!   - B3_cvar_m100  : Legal Next-5 pure Lower-CVaR-25 (100% best-25%, cvar=-100)
//!   - A1_oracle_12  : Full-Info Clairvoyant Beam (true future pieces + true holes, H=12, B=128)
//!   - A2_oracle_16  : Full-Info Clairvoyant Beam (true future pieces + true holes, H=16, B=256)
//!
//! Note: A1/A2 provide feasible upper bounds on optimal piece count (not optimality certificates).
//!
//! CLI: `wp_stage3b_ab_diag <seed_start> <n_games> <threads>`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
        BagTracker, BeamConfig, FastAI, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use std::collections::HashSet;
use std::io::Write;
use std::sync::{Arc, Mutex};
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";
const O_IDX: u8 = 1;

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

fn build_legal_cfg(sm: Arc<SpatialValueModel>, cvar_pct: i64) -> BeamConfig {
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
    c.root_pimc_cvar_pct = cvar_pct;
    c.exact_mlp_bound = true;
    c.no_hallucinated_goal = true;
    c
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
        let dst_r = num - 1 - k;
        b.data[dst_r] = 0xFC00 | (0x3FF & !(1u16 << hole));
    }
    b.rows = (old_rows + num) as u8;
    b.garbage_rows = (g + num) as u8;
    true
}

#[derive(Clone, Copy)]
struct OracleNode {
    board: FastBoard,
    hold: Option<u8>,
    q_idx: u8,
    rem_g: u16,
    root_idx: u16,
    score: i64,
}

#[inline]
fn hash_oracle_state(b: &FastBoard, hold: Option<u8>, q_idx: u8, rem_g: u16) -> u64 {
    let mut h: u64 = 0xcbf29ce484222325;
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

/// Pure Full-Info Clairvoyant Beam Search (Official Jstris 180°, exact future pieces + true holes).
/// Evaluates ALL legal root moves without Stage-1 pruning; returns best `FastPlace`.
fn clairvoyant_beam_best_place(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    root_board: &FastBoard,
    hold0: Option<u8>,
    future_q: &[u8],
    future_holes: &[u16],
    rem_g0: u16,
    horizon: usize,
    width: usize,
) -> Option<FastPlace> {
    let unspawned_0 = (rem_g0 as usize).saturating_sub(root_board.garbage_rows as usize);
    let mut pgen = FastPlaceGen::new();
    let mut root_places = Vec::with_capacity(96);
    let cur0 = future_q.first().copied()?;
    let eff_hold0 = hold0.or_else(|| future_q.get(1).copied());
    pgen.generate_for_state(fst, root_board, Some(cur0), eff_hold0, &mut root_places);
    if root_places.is_empty() {
        return None;
    }

    let mut beam: Vec<OracleNode> = Vec::with_capacity(root_places.len());
    let mut best_goal: Option<(usize, i64, usize)> = None; // (depth, tie_score, root_idx)
    let mut seen: HashSet<u64> = HashSet::with_capacity(width * 8);

    // Depth 1: expand all legal root moves
    for (ri, &fp) in root_places.iter().enumerate() {
        let mut b1 = *root_board;
        let o1 = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (l1, ds1, _) = b1.place_and_sift(o1, fp.norm_i, fp.norm_j);
        if b1.rows >= 20 {
            continue;
        }
        let rem1 = rem_g0.saturating_sub(ds1 as u16);
        if rem1 == 0 {
            let tie = (b1.rows as i64) * 5;
            if best_goal.map_or(true, |(d, t, _)| 1 < d || (1 == d && tie < t)) {
                best_goal = Some((1, tie, ri));
            }
            continue;
        }
        if !spawn_jstris_official_holes(&mut b1, rem1, l1, ds1, unspawned_0, future_holes) {
            continue;
        }
        let (nh, nq_idx) = if fp.did_hold {
            if hold0.is_none() {
                (Some(cur0), 2u8)
            } else {
                (Some(cur0), 1u8)
            }
        } else {
            (hold0, 1u8)
        };
        let next_cur = future_q.get(nq_idx as usize).copied();
        let mut avail = nh.map(|h| 1u8 << h).unwrap_or(0);
        for &p in future_q.iter().skip(nq_idx as usize).take(6) {
            avail |= 1u8 << p;
        }
        let sc = 100 + sm.evaluate_board_with_bag(&b1, rem1, next_cur, avail);
        beam.push(OracleNode {
            board: b1,
            hold: nh,
            q_idx: nq_idx,
            rem_g: rem1,
            root_idx: ri as u16,
            score: sc,
        });
    }

    if let Some((1, _, ri)) = best_goal {
        return Some(root_places[ri]);
    }
    if beam.is_empty() {
        return Some(root_places[0]);
    }

    let mut next_beam: Vec<OracleNode> = Vec::with_capacity(width * 24);
    let mut places = Vec::with_capacity(96);

    for depth in 2..=horizon {
        if let Some((gd, _, ri)) = best_goal {
            if gd < depth {
                return Some(root_places[ri]);
            }
        }
        next_beam.clear();
        seen.clear();

        for node in &beam {
            let qi = node.q_idx as usize;
            let cur = match future_q.get(qi).copied() {
                Some(c) => c,
                None => continue,
            };
            let eff_h = node.hold.or_else(|| future_q.get(qi + 1).copied());
            places.clear();
            pgen.generate_for_state(fst, &node.board, Some(cur), eff_h, &mut places);

            for &fp in &places {
                let mut nb = node.board;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (l, ds, _) = nb.place_and_sift(o, fp.norm_i, fp.norm_j);
                if nb.rows >= 20 {
                    continue;
                }
                let nrem = node.rem_g.saturating_sub(ds as u16);
                if nrem == 0 {
                    let tie = (nb.rows as i64) * 5;
                    if best_goal.map_or(true, |(d, t, _)| depth < d || (depth == d && tie < t)) {
                        best_goal = Some((depth, tie, node.root_idx as usize));
                    }
                    continue;
                }
                if !spawn_jstris_official_holes(&mut nb, nrem, l, ds, unspawned_0, future_holes) {
                    continue;
                }
                let (nh, nq_idx) = if fp.did_hold {
                    if node.hold.is_none() {
                        (Some(cur), node.q_idx + 2)
                    } else {
                        (Some(cur), node.q_idx + 1)
                    }
                } else {
                    (node.hold, node.q_idx + 1)
                };
                let key = hash_oracle_state(&nb, nh, nq_idx, nrem);
                if !seen.insert(key) {
                    continue;
                }
                let next_cur = future_q.get(nq_idx as usize).copied();
                let mut avail = nh.map(|h| 1u8 << h).unwrap_or(0);
                for &p in future_q.iter().skip(nq_idx as usize).take(6) {
                    avail |= 1u8 << p;
                }
                let sc = (depth as i64) * 100 + sm.evaluate_board_with_bag(&nb, nrem, next_cur, avail);
                next_beam.push(OracleNode {
                    board: nb,
                    hold: nh,
                    q_idx: nq_idx,
                    rem_g: nrem,
                    root_idx: node.root_idx,
                    score: sc,
                });
            }
        }

        if let Some((_, _, ri)) = best_goal {
            return Some(root_places[ri]);
        }
        if next_beam.is_empty() {
            break;
        }
        if next_beam.len() > width {
            next_beam.select_nth_unstable_by_key(width, |n| n.score);
            next_beam.truncate(width);
        }
        std::mem::swap(&mut beam, &mut next_beam);
    }

    if let Some((_, _, ri)) = best_goal {
        return Some(root_places[ri]);
    }
    beam.iter()
        .min_by_key(|n| n.score)
        .map(|n| root_places[n.root_idx as usize])
        .or_else(|| Some(root_places[0]))
}

#[derive(Clone, Copy)]
enum ArmKind {
    LegalPimc { cvar_pct: i64 },
    OracleBeam { horizon: usize, width: usize },
}

struct ArmSpec {
    name: &'static str,
    kind: ArmKind,
}

fn run_game(
    arm: &ArmSpec,
    seed: u64,
    sm: Arc<SpatialValueModel>,
    fst: &FastShapeTable,
) -> String {
    let t0 = Instant::now();
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tracker = BagTracker::new();

    let mut ai = match arm.kind {
        ArmKind::LegalPimc { cvar_pct } => FastAI::new(build_legal_cfg(sm.clone(), cvar_pct)),
        ArmKind::OracleBeam { .. } => FastAI::new(build_legal_cfg(sm.clone(), 0)),
    };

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
        let snap = match st.snapshot() {
            Some(s) => s,
            None => break,
        };
        let mask = tracker.observe(snap.hold, &snap.queue);
        let g_rows = st.garbage_rows() as u16;
        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
        let w = 61i32 - (pcs as i32 - ds_tot as i32);

        if dead_lock < 0 {
            let q_i: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
            let h_i = snap.hold.map(|c| color_to_idx(c) as u8);
            if upper_bound_non_o_7bag(&q_i, h_i, mask, rem_g, w) == 0.0 {
                dead_lock = pcs as i32;
                dead_g = ds_tot as i32;
                dead_w = w;
            }
        }

        let mut mv = match arm.kind {
            ArmKind::LegalPimc { .. } => match ai.best_move(&snap, Some(g_rows), Some(rem_g)) {
                Some(r) => r.inputs,
                None => break,
            },
            ArmKind::OracleBeam { horizon, width } => {
                let fb = FastBoard::from_basic_matrix(&snap.matrix, g_rows);
                let fut_p: Vec<u8> = st
                    .peek_future_pieces(horizon + 4)
                    .into_iter()
                    .map(|p| match p {
                        'I' => 0u8,
                        'O' => 1,
                        'T' => 2,
                        'S' => 3,
                        'Z' => 4,
                        'J' => 5,
                        _ => 6,
                    })
                    .collect();
                let fut_h = st.peek_future_holes(48);
                let h_i = snap.hold.map(|c| color_to_idx(c) as u8);
                let fp = match clairvoyant_beam_best_place(
                    fst, &sm, &fb, h_i, &fut_p, &fut_h, rem_g, horizon, width,
                ) {
                    Some(p) => p,
                    None => break,
                };
                match ai.inputs_for_place(&snap.matrix, fp) {
                    Some(inp) => inp,
                    None => break,
                }
            }
        };

        if mv.pop() != Some(Input::HD) {
            break;
        }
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
        if is_o {
            o_locks += 1;
        } else if ds == 0 {
            non_o_z += 1;
        }
        if lines > ds {
            nds_clears += lines - ds;
        }
        if used_180 {
            rot180 += 1;
        }
        let h_now = st.matrix().map(|((r, _), _)| (r as usize) + 1).max().unwrap_or(0);
        if h_now > max_h {
            max_h = h_now;
        }
    }

    let completed = usize::from(ds_tot >= 100);
    let ms = t0.elapsed().as_millis();
    format!(
        "GAME,{},{},{},{},{},{},{},{},{},{},{},{},{}",
        arm.name, seed, completed, pcs, o_locks, non_o_z, nds_clears, rot180, max_h,
        dead_lock, dead_g, dead_w, ms
    )
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let seed_start: u64 = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(430_001);
    let n_games: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(4);
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(4);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm = Arc::new(sm);

    let arms: Arc<Vec<ArmSpec>> = Arc::new(vec![
        ArmSpec { name: "B0_cvar_p25", kind: ArmKind::LegalPimc { cvar_pct: 25 } },
        ArmSpec { name: "B1_cvar_0", kind: ArmKind::LegalPimc { cvar_pct: 0 } },
        ArmSpec { name: "B2_cvar_m50", kind: ArmKind::LegalPimc { cvar_pct: -50 } },
        ArmSpec { name: "B3_cvar_m100", kind: ArmKind::LegalPimc { cvar_pct: -100 } },
        ArmSpec { name: "A1_oracle_12", kind: ArmKind::OracleBeam { horizon: 12, width: 128 } },
        ArmSpec { name: "A2_oracle_16", kind: ArmKind::OracleBeam { horizon: 16, width: 256 } },
    ]);

    println!("TYPE,arm,seed,completed,pieces,o_locks,non_o_z,nds_clears,rot180,max_h,dead_lock,dead_g,dead_w,ms");
    let _ = std::io::stdout().flush();

    // Build flat task list (seed, arm_idx)
    let mut tasks = Vec::with_capacity(n_games * arms.len());
    for gi in 0..n_games {
        let seed = seed_start + gi as u64;
        for ai in 0..arms.len() {
            tasks.push((seed, ai));
        }
    }
    let next_t = Arc::new(Mutex::new(0usize));
    let tasks = Arc::new(tasks);
    let out_lock = Arc::new(Mutex::new(()));

    let mut handles = Vec::new();
    for _ in 0..threads.min(tasks.len()).max(1) {
        let sm_c = sm.clone();
        let arms_c = arms.clone();
        let tasks_c = tasks.clone();
        let next_c = next_t.clone();
        let out_c = out_lock.clone();
        handles.push(std::thread::spawn(move || {
            let fst = FastShapeTable::jstris_180();
            loop {
                let idx = {
                    let mut k = next_c.lock().unwrap();
                    let cur = *k;
                    if cur >= tasks_c.len() {
                        break;
                    }
                    *k += 1;
                    cur
                };
                let (seed, ai) = tasks_c[idx];
                let line = run_game(&arms_c[ai], seed, sm_c.clone(), &fst);
                let _g = out_c.lock().unwrap();
                println!("{}", line);
                let _ = std::io::stdout().flush();
            }
        }));
    }
    for h in handles {
        h.join().unwrap();
    }
}
