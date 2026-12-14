//! Neon New Direction Minimal Falsifiable Diagnostic: Paired-CRN Best-Arm Identification (Racing) in `root_pimc`
//!
//! Plays 4 fresh Official Jstris 100L Cheese Race games (`2026140001..=2026140004`, with safe budget
//! early-stop `n + r > 161` active) under frozen `BC-4` (`L0_Formal`, CVaR=+25%).
//!
//! On every `s1_plus_pimc` turn, records the exact `eval_k × 16` CRN world-score matrix `S[root][w]`
//! and exact `s1_nodes` vs `pimc_nodes` share, then evaluates strictly causal Paired-CRN Sequential
//! Elimination / Sequential Halving policies on the exact recorded matrices:
//!   - World-evaluation savings (%)
//!   - Exact top-1 decision agreement (%) with full uniform `16`-world `L0_Formal`
//!   - True 16-world CVaR score regret (mean, p95, max) on disagreeing turns
//!   - Fraction of turns with tight top-2 margin (`<= 50` score pts)

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{BagTracker, BeamConfig, FastAI, GameContext, SpatialValueModel},
    Input, StackerExt as _,
};
use std::fs::File;
use std::io::{BufWriter, Write};
use std::sync::{Arc, Mutex};
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";

#[repr(C)]
struct Timespec {
    tv_sec: i64,
    tv_nsec: i64,
}

#[repr(C)]
struct Rusage {
    ru_utime: Timespec,
    ru_stime: Timespec,
    ru_maxrss: i64,
    ru_ixrss: i64,
    ru_idrss: i64,
    ru_isrss: i64,
    ru_minflt: i64,
    ru_majflt: i64,
    ru_nswap: i64,
    ru_inblock: i64,
    ru_oublock: i64,
    ru_msgsnd: i64,
    ru_msgrcv: i64,
    ru_nsignals: i64,
    ru_nvcsw: i64,
    ru_nivcsw: i64,
}

extern "C" {
    fn clock_gettime(clk_id: i32, tp: *mut Timespec) -> i32;
    fn getrusage(who: i32, usage: *mut Rusage) -> i32;
}

#[inline]
fn thread_cpu_us() -> u64 {
    let mut ts = Timespec { tv_sec: 0, tv_nsec: 0 };
    unsafe {
        if clock_gettime(3, &mut ts as *mut Timespec) == 0 {
            (ts.tv_sec as u64) * 1_000_000 + (ts.tv_nsec as u64) / 1_000
        } else {
            0
        }
    }
}

fn peak_rss_kib() -> u64 {
    let mut ru: Rusage = unsafe { std::mem::zeroed() };
    unsafe {
        if getrusage(0, &mut ru as *mut Rusage) == 0 && ru.ru_maxrss > 0 {
            ru.ru_maxrss as u64
        } else {
            0
        }
    }
}

fn build_l0_formal_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
    let mut cfg = BeamConfig::default();
    cfg.beam_width = 80;
    cfg.max_per_root = 16;
    cfg.rollout_top_k = 0;
    cfg.rollout_horizon = 0;
    cfg.rollout_samples = 0;
    cfg.rerank_roots = 0;
    cfg.pimc_worlds = 0;
    cfg.pimc_horizon = 0;
    cfg.root_pimc_prescreen_worlds = 0;
    cfg.root_pimc_worlds = 16;
    cfg.root_pimc_horizon = 10;
    cfg.root_pimc_roots = 32;
    cfg.root_pimc_fine_roots = 10;
    cfg.root_pimc_width = 36;
    cfg.root_pimc_margin = 500;
    cfg.root_pimc_weight_pct = 100;
    cfg.bag_det_extend = true;
    cfg.fog_spawn = false;
    cfg.endgame_solver = true;
    cfg.endgame_wide = true;
    cfg.simulate_cheese_spawn = true;
    cfg.spatial_model = Some(sm);
    cfg.exact_mlp_bound = true;
    cfg.jstris_official_rules = true;
    cfg.no_hallucinated_goal = true;
    cfg.root_pimc_cvar_pct = 25;
    cfg
}

/// Exact `L0_Formal` CVaR=+25% integer aggregation over `scores[0..w_cnt]`.
fn cvar25_score(scores: &[i64]) -> i64 {
    let w_cnt = scores.len();
    let sum_w: i64 = scores.iter().sum();
    let mean_sc = sum_w / (w_cnt as i64);
    if w_cnt >= 4 {
        let mut tmp = scores.to_vec();
        let tail_k = (w_cnt + 3) / 4;
        tmp.sort_unstable_by(|a, b| b.cmp(a));
        let tail_sum: i64 = tmp[..tail_k].iter().sum();
        let tail_sc = tail_sum / (tail_k as i64);
        (75 * mean_sc + 25 * tail_sc) / 100
    } else {
        mean_sc
    }
}

struct TurnRecord {
    seed: u64,
    turn: usize,
    rem_g: u16,
    s1_nodes: usize,
    pimc_nodes: usize,
    /// `(s1_score, w_scores[0..w_cnt])` for each evaluated root
    roots: Vec<(i64, Vec<i64>)>,
}

/// Evaluate a strictly causal 3-stage Paired-CRN racing policy on recorded `TurnRecord`s:
/// - Checkpoint 1 at `w1`: keep roots passing `(top <= k1)` OR `(paired_t <= t_thresh_1)`
/// - Checkpoint 2 at `w2`: keep roots passing `(top <= k2)` OR `(paired_t <= t_thresh_2)`
/// - Final selection at `w = 16` among surviving roots.
fn eval_racing_policy(
    records: &[TurnRecord],
    name: &str,
    w1: usize,
    w2: usize,
    mode: &str, // "sh" (fixed top-K) | "crn_se" (paired-CRN t-stat) | "crn_margin" (fixed paired diff margin)
    p1: f64,
    p2: f64,
) -> String {
    let mut tot_full_evals = 0usize;
    let mut tot_used_evals = 0usize;
    let mut n_turns = 0usize;
    let mut agree = 0usize;
    let mut regrets: Vec<i64> = Vec::new();
    let mut zero_regret_ties = 0usize;

    for rec in records {
        let k = rec.roots.len();
        if k < 2 || rec.roots[0].1.len() < 16 {
            continue;
        }
        n_turns += 1;
        tot_full_evals += k * 16;

        // Ground-truth full 16-world CVaR=+25% scores & winner
        let full_scores: Vec<i64> = rec.roots.iter().map(|r| cvar25_score(&r.1[..16])).collect();
        let mut best_full_idx = 0usize;
        for i in 1..k {
            if full_scores[i] < full_scores[best_full_idx] {
                best_full_idx = i;
            }
        }
        let best_full_sc = full_scores[best_full_idx];

        // Stage 1: evaluate all k roots on worlds 0..w1
        tot_used_evals += k * w1;
        let mut active: Vec<usize> = (0..k).collect();

        let filter_stage = |active: &[usize], w_now: usize, param: f64| -> Vec<usize> {
            let scs: Vec<(usize, i64)> = active
                .iter()
                .map(|&idx| (idx, cvar25_score(&rec.roots[idx].1[..w_now])))
                .collect();
            let mut ranked = scs.clone();
            ranked.sort_unstable_by_key(|&(idx, sc)| (sc, idx));
            let leader = ranked[0].0;
            let leader_sc = ranked[0].1;

            match mode {
                "sh" => {
                    let keep = (param as usize).max(1).min(ranked.len());
                    ranked.into_iter().take(keep).map(|(idx, _)| idx).collect()
                }
                "crn_margin" => {
                    let mut out = Vec::new();
                    for &(idx, sc) in &ranked {
                        if idx == leader || (sc - leader_sc) as f64 <= param {
                            out.push(idx);
                        }
                    }
                    out
                }
                "crn_se" => {
                    let mut out = Vec::new();
                    for &(idx, sc) in &ranked {
                        if idx == leader {
                            out.push(idx);
                            continue;
                        }
                        // Paired CRN differences d_w = s_w(idx) - s_w(leader)
                        let mut sum_d = 0.0f64;
                        for w in 0..w_now {
                            sum_d += (rec.roots[idx].1[w] - rec.roots[leader].1[w]) as f64;
                        }
                        let mean_d = sum_d / (w_now as f64);
                        let mut var_d = 0.0f64;
                        for w in 0..w_now {
                            let d = (rec.roots[idx].1[w] - rec.roots[leader].1[w]) as f64 - mean_d;
                            var_d += d * d;
                        }
                        let se = (var_d / ((w_now * (w_now - 1)) as f64)).sqrt().max(1.0);
                        // Also check CVaR gap vs paired SE: eliminate only if BOTH mean_d > param * se AND cvar_gap > 0
                        if !(mean_d > param * se && sc > leader_sc) {
                            out.push(idx);
                        }
                    }
                    out
                }
                _ => active.to_vec(),
            }
        };

        active = filter_stage(&active, w1, p1);
        if active.len() > 1 && w2 > w1 {
            tot_used_evals += active.len() * (w2 - w1);
            active = filter_stage(&active, w2, p2);
        }
        if active.len() > 1 {
            tot_used_evals += active.len() * (16 - w2.max(w1));
        }

        // Final choice among surviving `active` roots
        let mut chosen = active[0];
        let mut chosen_sc = if active.len() == 1 {
            // Stopped early with 1 winner (no further worlds needed!)
            full_scores[chosen]
        } else {
            full_scores[chosen]
        };
        if active.len() > 1 {
            for &idx in active.iter().skip(1) {
                if full_scores[idx] < chosen_sc || (full_scores[idx] == chosen_sc && idx < chosen) {
                    chosen = idx;
                    chosen_sc = full_scores[idx];
                }
            }
        }

        let reg = full_scores[chosen] - best_full_sc;
        if chosen == best_full_idx {
            agree += 1;
        } else if reg == 0 {
            agree += 1;
            zero_regret_ties += 1;
        }
        regrets.push(reg);
    }

    regrets.sort_unstable();
    let saved_pct = 100.0 * (1.0 - (tot_used_evals as f64) / (tot_full_evals.max(1) as f64));
    let speedup = (tot_full_evals as f64) / (tot_used_evals.max(1) as f64);
    let agree_pct = 100.0 * (agree as f64) / (n_turns.max(1) as f64);
    let mean_reg = (regrets.iter().sum::<i64>() as f64) / (n_turns.max(1) as f64);
    let p95_reg = regrets[(regrets.len() * 95 / 100).min(regrets.len().saturating_sub(1))];
    let max_reg = *regrets.last().unwrap_or(&0);
    let nz_reg = regrets.iter().filter(|&&r| r > 0).count();
    let _ = zero_regret_ties;

    format!(
        "{:22} | saved={:5.1}% ({:.2}x) | agree={:5.2}% (nz_err={:3}/{}) | 16w_regret: mean={:5.2} p95={:3} max={:4}",
        name, saved_pct, speedup, agree_pct, nz_reg, n_turns, mean_reg, p95_reg, max_reg
    )
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let n_games: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(2);
    let max_turns: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(75);
    let t_wall = Instant::now();
    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);

    let seeds: Vec<u64> = (0..n_games).map(|i| 2026140001u64 + i as u64).collect();
    let records: Arc<Mutex<Vec<TurnRecord>>> = Arc::new(Mutex::new(Vec::new()));
    let tot_cpu_us = std::sync::atomic::AtomicU64::new(0);

    std::thread::scope(|s| {
        let chunk_sz = (seeds.len() + 1) / 2;
        for chunk in seeds.chunks(chunk_sz.max(1)) {
            let sm_ref = Arc::clone(&sm_arc);
            let rec_ref = Arc::clone(&records);
            let cpu_ref = &tot_cpu_us;
            s.spawn(move || {
                let mut ai = FastAI::new(build_l0_formal_cfg(Arc::clone(&sm_ref)));
                for &seed in chunk {
                    let t0 = thread_cpu_us();
                    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
                    let mut tracker = BagTracker::new();
                    let mut ds_tot = 0usize;
                    let mut pcs = 0usize;
                    let mut local_recs = Vec::new();

                    while ds_tot < 100 && pcs < max_turns && st.current_piece_type().is_some() && !st.is_top_out() {
                        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
                        // Safe mathematical budget early-stop `n + r > 161`
                        if pcs + (rem_g as usize) > 161 {
                            break;
                        }
                        let snap = match st.snapshot() { Some(x) => x, None => break };
                        let bm = tracker.observe(snap.hold, &snap.queue);
                        let g_vis = st.garbage_rows() as u16;
                        let ctx = GameContext {
                            garbage_rows: Some(g_vis),
                            remaining_garbage: Some(rem_g),
                            next_bag_mask: Some(bm),
                        };
                        let res = match ai.search_with_ctx(&snap, ctx) { Some(r) => r, None => break };
                        let (branch, s1_n, pimc_n) = ai.last_search_stats();
                        if branch == "s1_plus_pimc" {
                            let mat = ai.last_pimc_world_scores();
                            if !mat.is_empty() {
                                let roots: Vec<(i64, Vec<i64>)> = mat
                                    .iter()
                                    .map(|&(s1_sc, arr, wc)| (s1_sc, arr[..wc].to_vec()))
                                    .collect();
                                local_recs.push(TurnRecord {
                                    seed,
                                    turn: pcs,
                                    rem_g,
                                    s1_nodes: s1_n,
                                    pimc_nodes: pimc_n,
                                    roots,
                                });
                            }
                        }
                        let mut mv = res.inputs;
                        if mv.pop() != Some(Input::HD) { break; }
                        st.run(mv);
                        let (_, ds) = st.hard_drop();
                        pcs += 1;
                        ds_tot += ds;
                    }
                    let us = thread_cpu_us().saturating_sub(t0);
                    cpu_ref.fetch_add(us, std::sync::atomic::Ordering::Relaxed);
                    eprintln!("  [game seed={}] pcs={} rem_g={} pimc_turns={} cpu={:.2}s", seed, pcs, 100usize.saturating_sub(ds_tot), local_recs.len(), (us as f64)/1e6);
                    rec_ref.lock().unwrap().extend(local_recs);
                }
            });
        }
    });

    let mut recs = records.lock().unwrap();
    recs.sort_by_key(|r| (r.seed, r.turn));

    let n_pimc = recs.len();
    let tot_s1: usize = recs.iter().map(|r| r.s1_nodes).sum();
    let tot_pimc: usize = recs.iter().map(|r| r.pimc_nodes).sum();
    let pimc_share = 100.0 * (tot_pimc as f64) / ((tot_s1 + tot_pimc).max(1) as f64);
    let mean_k = (recs.iter().map(|r| r.roots.len()).sum::<usize>() as f64) / (n_pimc.max(1) as f64);
    let max_k = recs.iter().map(|r| r.roots.len()).max().unwrap_or(0);

    // Count how often top-2 are within <= 50 score pts after 16 worlds
    let mut tight_top2 = 0usize;
    for r in recs.iter() {
        if r.roots.len() >= 2 && r.roots[0].1.len() >= 16 {
            let mut scs: Vec<i64> = r.roots.iter().map(|x| cvar25_score(&x.1[..16])).collect();
            scs.sort_unstable();
            if scs[1] - scs[0] <= 50 {
                tight_top2 += 1;
            }
        }
    }

    std::fs::create_dir_all("research/dir_crn_bai").expect("create dir");
    let mut f = BufWriter::new(File::create("research/dir_crn_bai/bai_diag_summary.txt").expect("create summary"));

    let header = format!(
        "=== Paired-CRN Best-Arm Identification (Racing) Diagnostic ===\n\
         Games: {} fresh Official Jstris 100L (2026140001..+{}, max_turns={}, safe stop n+r>161)\n\
         Total s1_plus_pimc turns: {} | mean eval_k={:.2} (max={}) | PIMC node share={:.1}% (S1={} PIMC={})\n\
         Tight top-2 margin (<=50 pts after 16w): {}/{} ({:.1}%)\n",
        n_games, n_games, max_turns, n_pimc, mean_k, max_k, pimc_share, tot_s1, tot_pimc, tight_top2, n_pimc,
        100.0 * (tight_top2 as f64) / (n_pimc.max(1) as f64)
    );
    print!("{}", header);
    write!(f, "{}", header).unwrap();

    let policies: [(&str, usize, usize, &str, f64, f64); 9] = [
        ("SH_4_8_top8_top4",    4, 8, "sh",         8.0,   4.0),
        ("SH_4_8_top6_top3",    4, 8, "sh",         6.0,   3.0),
        ("SH_4_8_top4_top2",    4, 8, "sh",         4.0,   2.0),
        ("CRN_SE_4_8_t2.0_1.5", 4, 8, "crn_se",     2.0,   1.5),
        ("CRN_SE_4_8_t1.5_1.2", 4, 8, "crn_se",     1.5,   1.2),
        ("CRN_SE_4_8_t1.0_1.0", 4, 8, "crn_se",     1.0,   1.0),
        ("CRN_M_4_8_300_150",   4, 8, "crn_margin", 300.0, 150.0),
        ("CRN_M_4_8_200_100",   4, 8, "crn_margin", 200.0, 100.0),
        ("CRN_M_4_8_120_60",    4, 8, "crn_margin", 120.0,  60.0),
    ];

    for &(name, w1, w2, mode, p1, p2) in &policies {
        let line = eval_racing_policy(&recs, name, w1, w2, mode, p1, p2);
        println!("  {}", line);
        writeln!(f, "  {}", line).unwrap();
    }

    let cpu_s = (tot_cpu_us.load(std::sync::atomic::Ordering::Relaxed) as f64) / 1e6;
    let footer = format!(
        "Total Thread CPU: {:.2}s ({:.4} CPU-h) | Wall: {:.2}s | Peak RSS: {} KiB\n",
        cpu_s, cpu_s / 3600.0, t_wall.elapsed().as_secs_f64(), peak_rss_kib()
    );
    print!("{}", footer);
    write!(f, "{}", footer).unwrap();
    f.flush().unwrap();
}
