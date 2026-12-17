//! Stage 1: Official Jstris 100L (180°) Real `161 - n` Budget Trajectory,
//! Exact 7-Bag Non-O Feasibility Horizon (`U_nonO == 0`), and Non-O Setup Depletion Audit.
//!
//! Policy: Provisional Official 180° Baseline (`BC-4 + H=10, B=36 + #13A + jstris_official_rules + no_hallucinated_goal`).
//! Environment: `BSConfig::jstris_100l(Some(seed))` + `Ruleset::jstris_180()`.
//!
//! IMPORTANT INTERPRETATION BOUNDARIES:
//! - `w = 61 - (n - g)` is remaining non-garbage lock allowance (`w = 0` is STILL feasible if all
//!   remaining `r` locks clear garbage; `w < 0` or `U_nonO == 0` is provably infeasible under ANY policy).
//! - This measures the trajectory & entry distribution of the current baseline policy; it does NOT
//!   upper-bound the reachable entry distribution of all legal Next-5 policies.
//!
//! CLI: `wp_stage1_reachability <seed_start> <count> <threads>`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard},
        BagTracker, BeamConfig, FastAI, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use std::collections::HashMap;
use std::io::Write;
use std::sync::{Arc, Mutex};
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";
const O_IDX: u8 = 1;

/// Exact O(1) 7-bag upper bound on `Pr(at least r non-O pieces exist in the pool reachable within b = r + w locks)`.
///
/// Proof of soundness (for ideal 7-bag + single Hold + `ds <= 1` per lock + O cannot clear garbage):
/// - If `w < 0` (so `b < r`), impossible -> `0.0`.
/// - In `b` locks, every locked piece comes from `{hold} U source[0..max_q_used]`, where
///   `max_q_used = b + usize::from(hold.is_none())`.
/// - All `known_q = max_q_used.min(queue.len())` known queue pieces + `hold` are counted deterministically.
/// - Any remaining `unknown_draws = max_q_used.saturating_sub(queue.len())` pieces are drawn from
///   `bag_mask` (the exact remaining pieces of the current 7-bag immediately AFTER `queue`), followed by
///   complete fresh 7-bags (`0x7F`), each containing deterministically 6 non-O and 1 O piece.
/// - Therefore the number of non-O pieces in the unknown draws takes at most 2 values:
///   `max_unknown_non_o` (with prob `1 - p_lose_one`) and `max_unknown_non_o - 1` (with prob `p_lose_one`).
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
            // Must draw the entire remaining bag including O
            (unknown_draws - 1, 0.0)
        } else {
            // Draws `unknown_draws` without replacement from `cur_bag_rem` containing 1 O
            (unknown_draws, (unknown_draws as f64) / (cur_bag_rem as f64))
        }
    } else {
        // Exhaust current bag deterministically, then full 7-bags, then partial tail from 0x7F
        let cur_non_o = cur_bag_rem - o_in_cur;
        let rem = unknown_draws - cur_bag_rem;
        let full_bags = rem / 7;
        let tail = rem % 7;
        let det_non_o = cur_non_o + full_bags * 6;
        if tail == 0 {
            (det_non_o, 0.0)
        } else {
            // `tail` draws from fresh 7-bag: O appears with prob `tail / 7`
            (det_non_o + tail, (tail as f64) / 7.0)
        }
    };

    let best_total_non_o = known_non_o + max_unk_non_o;
    let worst_total_non_o = if p_lose_one > 0.0 {
        best_total_non_o.saturating_sub(1)
    } else {
        best_total_non_o
    };

    if worst_total_non_o >= r as usize {
        1.0
    } else if best_total_non_o >= r as usize {
        1.0 - p_lose_one
    } else {
        0.0
    }
}

/// Brute-force recursive DP reference to cross-verify `upper_bound_non_o_7bag` exhaustively.
fn verify_non_o_bound_exhaustive() {
    fn dp(
        draws: usize,
        need: usize,
        mask: u8,
        memo: &mut HashMap<(usize, usize, u8), f64>,
    ) -> f64 {
        if need == 0 {
            return 1.0;
        }
        if draws < need {
            return 0.0;
        }
        let m = if mask == 0 { 0x7F } else { mask };
        if let Some(&v) = memo.get(&(draws, need, m)) {
            return v;
        }
        let cnt = m.count_ones() as f64;
        let has_o = (m & (1 << O_IDX)) != 0;
        let v = if has_o {
            let m_no_o = m & !(1 << O_IDX);
            let mut s = (1.0 / cnt) * dp(draws - 1, need, m_no_o, memo);
            if cnt > 1.0 {
                let b0 = m_no_o.trailing_zeros() as u8;
                s += ((cnt - 1.0) / cnt) * dp(draws - 1, need - 1, m & !(1 << b0), memo);
            }
            s
        } else {
            let b0 = m.trailing_zeros() as u8;
            dp(draws - 1, need - 1, m & !(1 << b0), memo)
        };
        memo.insert((draws, need, m), v);
        v
    }

    // 1. Pro's exact counterexample + boundary cases
    assert_eq!(upper_bound_non_o_7bag(&[0, 2, 3, 4, 5, 6], Some(O_IDX), 1 << O_IDX, 1, 0), 1.0);
    assert_eq!(upper_bound_non_o_7bag(&[O_IDX, 0], Some(O_IDX), 1 << 0, 1, 0), 0.0);
    assert_eq!(upper_bound_non_o_7bag(&[O_IDX, 0], None, 1 << O_IDX, 1, 0), 1.0);
    assert!((upper_bound_non_o_7bag(&[O_IDX], Some(O_IDX), (1 << O_IDX) | (1 << 0), 1, 1) - 0.5).abs() < 1e-12);
    assert_eq!(upper_bound_non_o_7bag(&[0, 2, 3, 4, 5, 6], Some(0), 0x7F, 10, -1), 0.0);

    // 2. Exhaustive cross-check against recursive DP for all masks 1..=127, draws 1..=16, r 1..=16
    let mut memo = HashMap::new();
    for mask in 1u8..=0x7F {
        for r in 1u16..=14 {
            for w in 0i32..=4 {
                let b = (r as usize) + (w as usize);
                // hold = Some(O), empty queue => unknown_draws = b, need = r
                let closed = upper_bound_non_o_7bag(&[], Some(O_IDX), mask, r, w);
                let ref_dp = dp(b, r as usize, mask, &mut memo);
                assert!(
                    (closed - ref_dp).abs() < 1e-12,
                    "mismatch mask={:#x} r={} w={}: closed={} ref={}",
                    mask, r, w, closed, ref_dp
                );
            }
        }
    }
}

fn build_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
    let mut c = BeamConfig::default();
    c.spatial_model = Some(sm);
    c.rollout_top_k = 0;
    c.beam_width = 80;
    c.max_per_root = 16;
    c.bag_det_extend = true;
    c.endgame_solver = true;
    c.simulate_cheese_spawn = true;
    c.jstris_official_rules = true;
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
    c.no_hallucinated_goal = true;
    c
}

const CHECKPOINTS: [u16; 7] = [80, 60, 40, 20, 12, 8, 4];

fn play_and_audit(seed: u64, sm: Arc<SpatialValueModel>) -> String {
    let rules = Ruleset::jstris_180();
    let gcfg = BSConfig::jstris_100l(Some(seed));
    let mut st = Stacker::new(rules.into(), gcfg);
    let mut ai = FastAI::new(build_cfg(sm));
    let mut tracker = BagTracker::new();

    let t0 = Instant::now();
    let mut ds_total = 0usize;
    let mut pieces = 0usize;
    let mut o_locks = 0usize;
    let mut nono_z_locks = 0usize;
    let mut nds_lines = 0usize;
    let mut rot180_moves = 0usize;

    // Exact feasibility milestones for <= 161 target
    let mut lock_first_u_lt_1: i32 = -1;
    let mut lock_first_u_zero: i32 = -1;
    let mut g_at_u_zero: i32 = -1;
    let mut w_at_u_zero: i32 = -999;
    let mut lock_first_w_neg: i32 = -1;
    let mut g_at_w_neg: i32 = -1;

    // Checkpoint snapshots at first entry with rem_g <= cp
    let mut cp_hit = [false; 7];
    let mut cp_w = [-999i32; 7];
    let mut cp_u = [-1.0f64; 7];
    let mut cp_nono_z = [0usize; 7];
    let mut cp_cap_h = [0usize; 7];

    // 10-line segment breakdown: seg 0 = g in 0..10, ..., seg 9 = g in 90..100
    let mut seg_pcs = [0usize; 10];
    let mut seg_o = [0usize; 10];
    let mut seg_nono_z = [0usize; 10];
    let mut seg_nds = [0usize; 10];

    while ds_total < 100 && st.current_piece_type().is_some() && pieces < 500 {
        let snap = match st.snapshot() {
            Some(s) => s,
            None => break,
        };
        let bag_mask = tracker.observe(snap.hold, &snap.queue);
        let g_rows = st.garbage_rows() as u16;
        let rem_g = 100usize.saturating_sub(ds_total) as u16;
        let w = 61i32 - (pieces as i32 - ds_total as i32);
        let q_idx: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
        let h_idx = snap.hold.map(|c| color_to_idx(c) as u8);
        let u_nono = upper_bound_non_o_7bag(&q_idx, h_idx, bag_mask, rem_g, w);

        if lock_first_u_lt_1 < 0 && u_nono < 1.0 - 1e-12 {
            lock_first_u_lt_1 = pieces as i32;
        }
        if lock_first_u_zero < 0 && u_nono == 0.0 {
            lock_first_u_zero = pieces as i32;
            g_at_u_zero = ds_total as i32;
            w_at_u_zero = w;
        }
        if lock_first_w_neg < 0 && w < 0 {
            lock_first_w_neg = pieces as i32;
            g_at_w_neg = ds_total as i32;
        }

        let fb = FastBoard::from_basic_matrix(&snap.matrix, g_rows);
        let cap_h = (fb.rows as usize).saturating_sub(g_rows as usize);
        for (ci, &cp) in CHECKPOINTS.iter().enumerate() {
            if !cp_hit[ci] && rem_g <= cp {
                cp_hit[ci] = true;
                cp_w[ci] = w;
                cp_u[ci] = u_nono;
                cp_nono_z[ci] = nono_z_locks;
                cp_cap_h[ci] = cap_h;
            }
        }

        let res = match ai.best_move(&snap, Some(g_rows), Some(rem_g)) {
            Some(r) => r,
            None => break,
        };
        let mut inps = res.inputs;
        let did_hold = inps.first() == Some(&Input::Hold);
        let used_180 = inps.iter().any(|&x| x == Input::Rot180);
        if inps.pop() != Some(Input::HD) {
            break;
        }
        let placed_color = if did_hold {
            snap.hold.unwrap_or(snap.queue[1])
        } else {
            snap.queue[0]
        };
        let is_o = color_to_idx(placed_color) as u8 == O_IDX;
        let seg = (ds_total / 10).min(9);

        st.run(inps);
        let (lines, ds) = st.hard_drop();
        let nds = lines.saturating_sub(ds);

        pieces += 1;
        ds_total += ds;
        if is_o {
            o_locks += 1;
            seg_o[seg] += 1;
        } else if ds == 0 {
            nono_z_locks += 1;
            seg_nono_z[seg] += 1;
        }
        seg_pcs[seg] += 1;
        seg_nds[seg] += nds;
        nds_lines += nds;
        if used_180 {
            rot180_moves += 1;
        }
    }

    let sec = t0.elapsed().as_secs_f64();
    let mut fields: Vec<String> = vec![
        seed.to_string(),
        pieces.to_string(),
        ds_total.to_string(),
        format!("{:.2}", sec),
        o_locks.to_string(),
        nono_z_locks.to_string(),
        nds_lines.to_string(),
        rot180_moves.to_string(),
        lock_first_u_lt_1.to_string(),
        lock_first_u_zero.to_string(),
        g_at_u_zero.to_string(),
        w_at_u_zero.to_string(),
        lock_first_w_neg.to_string(),
        g_at_w_neg.to_string(),
    ];
    for ci in 0..7 {
        fields.push(cp_w[ci].to_string());
        fields.push(format!("{:.4}", cp_u[ci]));
        fields.push(cp_nono_z[ci].to_string());
        fields.push(cp_cap_h[ci].to_string());
    }
    for s in 0..10 {
        fields.push(seg_pcs[s].to_string());
        fields.push(seg_nono_z[s].to_string());
        fields.push(seg_nds[s].to_string());
    }
    fields.join(",")
}

fn main() {
    verify_non_o_bound_exhaustive();

    let args: Vec<String> = std::env::args().collect();
    let seed_start: u64 = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(370_001);
    let count: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(8);
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(4);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4 model");
    sm.prepare_fast();
    let sm = Arc::new(sm);

    let mut header = vec![
        "seed", "pieces", "ds_total", "sec", "o_locks", "nono_z_locks", "nds_lines", "rot180_moves",
        "lock_u_lt_1", "lock_u_zero", "g_at_u_zero", "w_at_u_zero", "lock_w_neg", "g_at_w_neg",
    ]
    .into_iter()
    .map(String::from)
    .collect::<Vec<_>>();
    for &cp in &CHECKPOINTS {
        header.push(format!("cp{}_w", cp));
        header.push(format!("cp{}_u", cp));
        header.push(format!("cp{}_nono_z", cp));
        header.push(format!("cp{}_cap_h", cp));
    }
    for s in 0..10 {
        header.push(format!("seg{}_pcs", s));
        header.push(format!("seg{}_nono_z", s));
        header.push(format!("seg{}_nds", s));
    }
    println!("{}", header.join(","));
    let _ = std::io::stdout().flush();

    let seeds: Vec<u64> = (0..count).map(|i| seed_start + i as u64).collect();
    let next_idx = Arc::new(Mutex::new(0usize));
    let out_lock = Arc::new(Mutex::new(()));

    let mut handles = Vec::new();
    for _ in 0..threads.min(count).max(1) {
        let sm_c = sm.clone();
        let seeds_c = seeds.clone();
        let next_c = next_idx.clone();
        let out_c = out_lock.clone();
        handles.push(std::thread::spawn(move || loop {
            let idx = {
                let mut g = next_c.lock().unwrap();
                let cur = *g;
                if cur >= seeds_c.len() {
                    break;
                }
                *g += 1;
                cur
            };
            let line = play_and_audit(seeds_c[idx], sm_c.clone());
            let _g = out_c.lock().unwrap();
            println!("{}", line);
            let _ = std::io::stdout().flush();
        }));
    }
    for h in handles {
        h.join().unwrap();
    }
}
