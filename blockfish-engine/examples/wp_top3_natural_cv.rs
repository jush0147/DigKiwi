//! Step B Natural-State Audit: Zero-Bias Full-to-Finish (rem_g=0) Fresh-CV Top-3 Regret
//!
//! On 20 untouched natural DigKiwi states (rem_g ~ 14..15, seeds 280001..=280020):
//!   1. Run formal DigKiwi PIMC (exact_mlp_bound=true) to get Top-3 candidates (c0, c1, c2).
//!   2. Phase 1 (M_sel=24 CRN worlds): Legal Next-5 beam_width=12 full-to-finish (rem_g=0)
//!      rollouts — ZERO terminal value function bias!
//!   3. Phase 2 (M_eval=48 FRESH CRN worlds): Whenever c1 or c2 beats c0 on M_sel,
//!      cross-validate (c0 vs best_alt) on 48 independent fresh worlds to eliminate
//!      Monte Carlo winner's curse, and inspect physical/search root causes!

use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable, EMPTY_ROW},
        BagTracker, BeamConfig, FastAI, GameContext, Snapshot, SpatialValueModel,
    },
    BasicMatrix, Color,
};
use std::convert::TryInto;
use std::io::Write;
use std::sync::Arc;
use std::time::Instant;

const PINNED_MODEL_PATH: &str = "models/spatial_bc4.txt";

fn idx_to_color(idx: u8) -> Color {
    const CHARS: [char; 7] = ['I', 'O', 'T', 'S', 'Z', 'J', 'L'];
    CHARS[idx as usize].try_into().unwrap()
}

fn fast_board_to_basic_matrix(b: &FastBoard) -> BasicMatrix {
    let mut mat = BasicMatrix::with_cols(10);
    for r in 0..(b.rows as usize) {
        let bits = b.data[r] & 0x3FF;
        for c in 0..10 {
            if ((bits >> c) & 1) != 0 {
                mat.set((r as u16, c as u16));
            }
        }
    }
    mat
}

fn stack_cells(b: &FastBoard) -> i32 {
    ((b.garbage_rows as usize)..(b.rows as usize))
        .map(|r| (b.data[r] & 0x3FF).count_ones() as i32)
        .sum()
}

fn bumpiness(b: &FastBoard) -> i32 {
    let ch = b.col_heights();
    let g = b.garbage_rows as i32;
    let mut sum = 0i32;
    for c in 0..9 {
        let h0 = (ch[c] as i32 - g).max(0);
        let h1 = (ch[c + 1] as i32 - g).max(0);
        sum += (h0 - h1).abs();
    }
    sum
}

struct Rng(u64);
impl Rng {
    fn next_u64(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.0 = x;
        x.wrapping_mul(0x2545F4914F6CDD1D)
    }
    fn next_usize(&mut self, n: usize) -> usize {
        (self.next_u64() as usize) % n
    }
}

fn gen_bag_stream(rng: &mut Rng, init_mask: u8, len: usize) -> Vec<u8> {
    let mut out = Vec::with_capacity(len);
    let mut mask = init_mask & 0x7F;
    if mask == 0 { mask = 0x7F; }
    while out.len() < len {
        let mut bag = Vec::with_capacity(7);
        for c in 0..7u8 {
            if (mask & (1 << c)) != 0 {
                bag.push(c);
            }
        }
        for i in (1..bag.len()).rev() {
            let j = rng.next_usize(i + 1);
            bag.swap(i, j);
        }
        for c in bag {
            out.push(c);
            if out.len() >= len { break; }
        }
        mask = 0x7F;
    }
    out
}

fn gen_hole_stream(rng: &mut Rng, prev_hole: usize, len: usize) -> Vec<usize> {
    let mut out = Vec::with_capacity(len);
    let mut last = prev_hole;
    for _ in 0..len {
        let mut h = rng.next_usize(9);
        if h >= last { h += 1; }
        out.push(h);
        last = h;
    }
    out
}

fn push_bottom_garbage(b: &mut FastBoard, hole_col: usize) {
    let n = (b.rows as usize).min(31);
    for r in (0..n).rev() {
        b.data[r + 1] = b.data[r];
    }
    b.data[0] = EMPTY_ROW | (0x3FFu16 & !(1u16 << hole_col));
    b.rows = (n + 1).min(32) as u8;
    b.garbage_rows = (b.garbage_rows + 1).min(32);
}

fn refill_cheese(b: &mut FastBoard, rem_g: u16, holes: &[usize], hole_ptr: &mut usize) {
    let target_g = rem_g.min(9) as u8;
    while b.garbage_rows < target_g && *hole_ptr < holes.len() {
        push_bottom_garbage(b, holes[*hole_ptr]);
        *hole_ptr += 1;
    }
}

fn apply_move(
    fst: &FastShapeTable,
    b: &mut FastBoard,
    hold: &mut Option<u8>,
    q: &[u8],
    q_pos: &mut usize,
    rem_g: &mut u16,
    holes: &[usize],
    hole_ptr: &mut usize,
    fp: FastPlace,
) {
    let cur = q[*q_pos];
    if fp.did_hold {
        if hold.is_some() {
            *hold = Some(cur);
            *q_pos += 1;
        } else {
            *hold = Some(cur);
            *q_pos += 2;
        }
    } else {
        *q_pos += 1;
    }
    let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
    let (_, ds, _) = b.place_and_sift(o, fp.norm_i, fp.norm_j);
    *rem_g = rem_g.saturating_sub(ds as u16);
    refill_cheese(b, *rem_g, holes, hole_ptr);
}

/// Full-to-finish (rem_g == 0) legal Next-5 rollout using fast beam_width=12 (ZERO value bias!)
fn rollout_beam12_to_finish(
    fst: &FastShapeTable,
    ai_b12: &mut FastAI,
    mut b: FastBoard,
    mut hold: Option<u8>,
    q: &[u8],
    mut q_pos: usize,
    mut rem_g: u16,
    holes: &[usize],
    mut hole_ptr: usize,
) -> f64 {
    let mut pcs = 1usize;
    let mut bt = BagTracker::new();
    while rem_g > 0 && pcs < 120 && q_pos + 6 < q.len() {
        let hold_col = hold.map(idx_to_color);
        let q_cols: Vec<Color> = q[q_pos..(q_pos + 6)].iter().map(|&c| idx_to_color(c)).collect();
        let bag_mask = bt.observe(hold_col, &q_cols);
        let snap = Snapshot {
            hold: hold_col,
            queue: q_cols,
            matrix: fast_board_to_basic_matrix(&b),
        };
        let ctx = GameContext {
            garbage_rows: Some(b.garbage_rows as u16),
            remaining_garbage: Some(rem_g),
            next_bag_mask: Some(bag_mask),
        };
        let res = match ai_b12.search_with_ctx(&snap, ctx) {
            Some(r) => r,
            None => return 120.0,
        };
        apply_move(fst, &mut b, &mut hold, q, &mut q_pos, &mut rem_g, holes, &mut hole_ptr, res.best_place);
        pcs += 1;
    }
    pcs as f64
}

fn base_pimc_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
    let mut c = BeamConfig::default();
    c.spatial_model = Some(sm);
    c.rollout_top_k = 0;
    c.beam_width = 80;
    c.max_per_root = 16;
    c.bag_det_extend = true;
    c.endgame_solver = true;
    c.simulate_cheese_spawn = true;
    c.spatial_rerank_only = false;
    c.spatial_no_pe_internal = false;
    c.root_pimc_prescreen_worlds = 0;
    c.root_pimc_roots = 32;
    c.root_pimc_fine_roots = 10;
    c.root_pimc_worlds = 16;
    c.root_pimc_horizon = 8;
    c.root_pimc_width = 28;
    c.root_pimc_margin = 500;
    c.root_pimc_weight_pct = 100;
    c.root_pimc_cvar_pct = 25;
    c.exact_mlp_bound = true;
    c
}

fn main() {
    let mut sm = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).expect("load spatial_bc4.txt");
    sm.prepare_fast();
    let sm = Arc::new(sm);
    let fst = FastShapeTable::srs();
    let mut pgen = FastPlaceGen::new();
    let mut places = Vec::with_capacity(128);

    let mut ai_pimc = FastAI::new(base_pimc_cfg(sm.clone()));
    let mut cfg_b12 = base_pimc_cfg(sm.clone());
    cfg_b12.root_pimc_worlds = 0;
    cfg_b12.beam_width = 12;
    cfg_b12.max_per_root = 5;
    cfg_b12.bag_det_extend = false;
    cfg_b12.endgame_solver = false;
    let mut ai_b12 = FastAI::new(cfg_b12);

    let mut cfg_d2 = base_pimc_cfg(sm.clone());
    cfg_d2.root_pimc_d2_top_k = 3;
    let mut ai_d2 = FastAI::new(cfg_d2);

    let mut cfg_h10 = base_pimc_cfg(sm.clone());
    cfg_h10.root_pimc_horizon = 10;
    cfg_h10.root_pimc_width = 36;
    let mut ai_h10 = FastAI::new(cfg_h10);

    let args: Vec<String> = std::env::args().skip(1).collect();
    let seed_start: u64 = args.get(0).and_then(|s| s.parse().ok()).unwrap_or(280001);
    let n_games: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(16);
    let m_sel = 20usize;
    let m_eval = 40usize;
    let t0 = Instant::now();

    println!("=== Step B Natural-State Zero-Bias Full-to-Finish Top-3 Audit (seeds {}..={}, M_sel={}, M_eval={}) ===",
        seed_start, seed_start + n_games as u64 - 1, m_sel, m_eval);
    let _ = std::io::stdout().flush();

    let mut total_states = 0usize;
    let mut sel_flips = 0usize;
    let mut cv_pos_flips = 0usize;
    let mut cv_sig_flips = 0usize; // gain > 1.5*SE
    let mut sum_sel_regret = 0.0f64;
    let mut sum_cv_regret = 0.0f64;
    let mut d2_picks_alt = 0usize;
    let mut h10_picks_alt = 0usize;

    for g_idx in 0..n_games {
        let seed = seed_start + g_idx as u64;
        let mut rng_game = Rng(seed.wrapping_mul(0x9E3779B97F4A7C15));
        let q_game = gen_bag_stream(&mut rng_game, 0x7F, 200);
        let init_hole = rng_game.next_usize(10);
        let holes_game = gen_hole_stream(&mut rng_game, init_hole, 40);

        let mut b = FastBoard::empty();
        let mut hold: Option<u8> = None;
        let mut qp = 0usize;
        let mut rem_g: u16 = 25;
        let mut hp = 0usize;
        refill_cheese(&mut b, rem_g, &holes_game, &mut hp);

        // Play natural beam_width=12 prefix down to rem_g == 14..15
        let mut bt = BagTracker::new();
        let mut steps = 0usize;
        while rem_g > 15 && steps < 40 {
            let hold_col = hold.map(idx_to_color);
            let q_cols: Vec<Color> = q_game[qp..(qp + 6)].iter().map(|&c| idx_to_color(c)).collect();
            let bag_mask = bt.observe(hold_col, &q_cols);
            let snap = Snapshot {
                hold: hold_col,
                queue: q_cols,
                matrix: fast_board_to_basic_matrix(&b),
            };
            let ctx = GameContext {
                garbage_rows: Some(b.garbage_rows as u16),
                remaining_garbage: Some(rem_g),
                next_bag_mask: Some(bag_mask),
            };
            let res = match ai_b12.search_with_ctx(&snap, ctx) {
                Some(r) => r,
                None => break,
            };
            apply_move(&fst, &mut b, &mut hold, &q_game, &mut qp, &mut rem_g, &holes_game, &mut hp, res.best_place);
            steps += 1;
        }
        if rem_g < 12 || rem_g > 15 { continue; }

        let hold_col = hold.map(idx_to_color);
        let vis_q: Vec<u8> = q_game[qp..(qp + 6)].to_vec();
        let q_cols: Vec<Color> = vis_q.iter().map(|&c| idx_to_color(c)).collect();
        let bag_mask = bt.observe(hold_col, &q_cols);
        let snap = Snapshot {
            hold: hold_col,
            queue: q_cols,
            matrix: fast_board_to_basic_matrix(&b),
        };
        let ctx = GameContext {
            garbage_rows: Some(b.garbage_rows as u16),
            remaining_garbage: Some(rem_g),
            next_bag_mask: Some(bag_mask),
        };

        let _res = ai_pimc.search_with_ctx(&snap, ctx).unwrap();
        let top = ai_pimc.last_top_candidates().to_vec();
        if top.len() < 2 { continue; }

        // Resolve Top-3 FastPlace structs
        let cur0 = Some(vis_q[0]);
        let c_h0 = if hold.is_some() { hold } else { Some(vis_q[1]) };
        pgen.generate_for_state(&fst, &b, cur0, c_h0, &mut places);
        let mut cands: Vec<(FastPlace, i64)> = Vec::new();
        let best_sc = top[0].5;
        for &(ch, ni, nj, rot, dh, sc) in top.iter().take(3) {
            if !cands.is_empty() && sc - best_sc > 150 { continue; }
            let c_idx = color_to_idx(ch.try_into().unwrap()) as u8;
            if let Some(&fp) = places.iter().find(|p| p.did_hold == dh && p.color_idx == c_idx && p.norm_i == ni && p.norm_j == nj && p.tf.2 as u8 == rot) {
                cands.push((fp, sc));
            }
        }
        if cands.len() < 2 { continue; }
        total_states += 1;

        let prev_hole = if b.garbage_rows > 0 {
            (!b.data[0] & 0x3FF).trailing_zeros() as usize
        } else { 0 }.min(9);

        // Phase 1: M_sel CRN full-to-finish rollouts
        let mut rng_sel = Rng(seed ^ 0xA5A5A5A5A5A5A5A5);
        let mut sel_sums = vec![0.0f64; cands.len()];
        for _w in 0..m_sel {
            let mut q_full = vis_q.clone();
            q_full.extend(gen_bag_stream(&mut rng_sel, bag_mask, 140));
            let holes = gen_hole_stream(&mut rng_sel, prev_hole, 30);
            for (ci, &(fp, _)) in cands.iter().enumerate() {
                let mut b2 = b;
                let mut h2 = hold;
                let mut qp2 = 0usize;
                let mut rg2 = rem_g;
                let mut hp2 = 0usize;
                apply_move(&fst, &mut b2, &mut h2, &q_full, &mut qp2, &mut rg2, &holes, &mut hp2, fp);
                sel_sums[ci] += rollout_beam12_to_finish(&fst, &mut ai_b12, b2, h2, &q_full, qp2, rg2, &holes, hp2);
            }
        }
        let sel_means: Vec<f64> = sel_sums.iter().map(|&s| s / m_sel as f64).collect();
        let mut best_ci = 0usize;
        for ci in 1..cands.len() {
            if sel_means[ci] < sel_means[best_ci] {
                best_ci = ci;
            }
        }

        if best_ci == 0 {
            println!("  seed={} rem_g={:2} | PIMC_top1 WINS M_sel (c0={:.2}, best_alt={:.2})",
                seed, rem_g, sel_means[0], sel_means[1..].iter().copied().fold(f64::INFINITY, f64::min));
            let _ = std::io::stdout().flush();
            continue;
        }

        // Phase 2: Fresh M_eval CRN cross-validation (c0 vs best_alt)
        sel_flips += 1;
        let sel_gain = sel_means[0] - sel_means[best_ci];
        sum_sel_regret += sel_gain;

        let mut rng_eval = Rng(seed ^ 0x5A5A5A5A5A5A5A5A);
        let mut sum_d = 0.0f64;
        let mut sum_d2 = 0.0f64;
        for _w in 0..m_eval {
            let mut q_full = vis_q.clone();
            q_full.extend(gen_bag_stream(&mut rng_eval, bag_mask, 140));
            let holes = gen_hole_stream(&mut rng_eval, prev_hole, 30);

            let mut b0 = b; let mut h0 = hold; let mut qp0 = 0; let mut rg0 = rem_g; let mut hp0 = 0;
            apply_move(&fst, &mut b0, &mut h0, &q_full, &mut qp0, &mut rg0, &holes, &mut hp0, cands[0].0);
            let l0 = rollout_beam12_to_finish(&fst, &mut ai_b12, b0, h0, &q_full, qp0, rg0, &holes, hp0);

            let mut ba = b; let mut ha = hold; let mut qpa = 0; let mut rga = rem_g; let mut hpa = 0;
            apply_move(&fst, &mut ba, &mut ha, &q_full, &mut qpa, &mut rga, &holes, &mut hpa, cands[best_ci].0);
            let la = rollout_beam12_to_finish(&fst, &mut ai_b12, ba, ha, &q_full, qpa, rga, &holes, hpa);

            let gain = l0 - la; // >0 means alt genuinely beats PIMC top-1
            sum_d += gain;
            sum_d2 += gain * gain;
        }
        let cv_gain = sum_d / m_eval as f64;
        let cv_se = ((sum_d2 / m_eval as f64 - cv_gain * cv_gain).max(0.0) / m_eval as f64).sqrt();
        sum_cv_regret += cv_gain;
        if cv_gain > 0.0 { cv_pos_flips += 1; }
        let is_sig = cv_gain > 1.5 * cv_se && cv_gain > 0.3;
        if is_sig { cv_sig_flips += 1; }

        // Physical delta (alt - c0) + check H1_d2 and H3_h10
        let mut b0 = b; let o0 = &fst.shapes[cands[0].0.color_idx as usize].orients[cands[0].0.tf.2 as usize];
        let (_, ds0, _) = b0.place_and_sift(o0, cands[0].0.norm_i, cands[0].0.norm_j);
        let mut ba = b; let oa = &fst.shapes[cands[best_ci].0.color_idx as usize].orients[cands[best_ci].0.tf.2 as usize];
        let (_, dsa, _) = ba.place_and_sift(oa, cands[best_ci].0.norm_i, cands[best_ci].0.norm_j);

        let d2_fp = ai_d2.search_with_ctx(&snap, ctx).unwrap().best_place;
        let h10_fp = ai_h10.search_with_ctx(&snap, ctx).unwrap().best_place;
        let alt_fp = cands[best_ci].0;
        let d2_hit = d2_fp.did_hold == alt_fp.did_hold && d2_fp.color_idx == alt_fp.color_idx && d2_fp.norm_i == alt_fp.norm_i && d2_fp.norm_j == alt_fp.norm_j && d2_fp.tf.2 == alt_fp.tf.2;
        let h10_hit = h10_fp.did_hold == alt_fp.did_hold && h10_fp.color_idx == alt_fp.color_idx && h10_fp.norm_i == alt_fp.norm_i && h10_fp.norm_j == alt_fp.norm_j && h10_fp.tf.2 == alt_fp.tf.2;
        if is_sig && d2_hit { d2_picks_alt += 1; }
        if is_sig && h10_hit { h10_picks_alt += 1; }

        println!(
            "  seed={} rem_g={:2} | ALT=#{} gap={:+3}cp | sel_gain={:+.2} -> FRESH_CV={:+.2}±{:.2}{} | Δ(alt-c0): ds={:+} cells={:+} bump={:+} | d2={} h10={}",
            seed, rem_g, best_ci + 1, cands[best_ci].1 - cands[0].1,
            sel_gain, cv_gain, cv_se, if is_sig { " [SIG!]" } else { "" },
            dsa as i32 - ds0 as i32, stack_cells(&ba) - stack_cells(&b0), bumpiness(&ba) - bumpiness(&b0),
            u8::from(d2_hit), u8::from(h10_hit)
        );
        let _ = std::io::stdout().flush();
    }

    println!("\n=== Natural-State Zero-Bias Top-3 Summary ({} states in {:.1}s) ===", total_states, t0.elapsed().as_secs_f64());
    if total_states > 0 {
        println!("  In-sample flips (M_sel={}): {}/{} | Mean in-sample regret: {:+.3} pcs/state",
            m_sel, sel_flips, total_states, sum_sel_regret / total_states as f64);
        println!("  Fresh-CV positive flips (M_eval={}): {}/{} | Significant (>1.5SE & >0.3): {}/{} | Mean FRESH-CV regret: {:+.3} pcs/state",
            m_eval, cv_pos_flips, total_states, cv_sig_flips, total_states, sum_cv_regret / total_states as f64);
        if cv_sig_flips > 0 {
            println!("  On significant witnesses: H1_d2 fixes={}/{} | H3_h10 fixes={}/{}",
                d2_picks_alt, cv_sig_flips, h10_picks_alt, cv_sig_flips);
        }
    }
}
