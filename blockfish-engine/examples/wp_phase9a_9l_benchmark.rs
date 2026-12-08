//! Phase 9A: Representative Full Finite 9L Benchmark & Room-for-Improvement Audit (Q1)
//!
//! Strictly separates two representative full finite 9L suites (each with fixed dev/heldout splits):
//!   - `clean9`  (64 games, seeds 700001..=700064): Official Jstris 180° 9L Cheese Race
//!     (`rem_g = 9`, `cap = 0`, `hold = None`, no refill, strict legal Next-5).
//!     `dev`: 700001..=700032 (32 games); `heldout`: 700033..=700064 (32 games).
//!   - `midcap9` (32 games, seeds 610001..=610032): Untouched natural 100L midgame states
//!     captured by `FastAI_Formal` at `r <= 55` (`G_vis` ~ 8..9, realistic cap/Hold/bag),
//!     then drained as a full finite problem (`rem_g = G_vis`, no refill, strict legal Next-5).
//!     `dev`: 610001..=610016 (16 games); `heldout`: 610017..=610032 (16 games).
//!
//! Benchmarks 5 paired arms on every game (all legal arms use strict Next-5 + BC-4):
//!   - `L0_Formal`     : Production `FastAI_Formal` (`H=10, B=36, W=16, cvar=+25, endgame_solver=true`)
//!   - `L1_NoEndgame`  : Same as `L0_Formal` with `endgame_solver=false, endgame_wide=false`
//!   - `L2_Cvar0`      : Same as `L0_Formal` with `cvar=0` (risk-neutral mean)
//!   - `L3_ScaleW24B72`: Stronger legal PIMC (`H=10, B=72, W=24, cvar=0, roots=12, fine=12, endgame_solver=true`)
//!   - `Oracle_9L`     : Full piece-sequence beam search (`B=1200`) — tight upper bound on full-info 9L optimal
//!
//! Measures true Linux thread CPU time (`CLOCK_THREAD_CPUTIME_ID`) alongside wall time.
//! CLI: `wp_phase9a_9l_benchmark <task_start> <task_count> [threads=4]`
//! Tasks 0..64 = clean9 (700001..=700064); Tasks 64..96 = midcap9 (610001..=610032).

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, idx_to_color, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
        BagTracker, BeamConfig, FastAI, GameContext, Snapshot, SpatialValueModel,
    },
    BasicMatrix, Input, StackerExt as _,
};
use std::collections::HashSet;
use std::sync::{Arc, Mutex};
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";

#[repr(C)]
struct Timespec {
    tv_sec: i64,
    tv_nsec: i64,
}

extern "C" {
    fn clock_gettime(clk_id: i32, tp: *mut Timespec) -> i32;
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

#[derive(Clone)]
struct Finite9LProblem {
    suite: &'static str,
    split: &'static str,
    seed: u64,
    board: FastBoard,
    hold: Option<u8>,
    pieces: Vec<u8>,     // full piece sequence starting from Current (len >= 60)
    bag_after: Vec<u8>,  // legal bag_mask after visible 6-piece window pieces[i..i+6]
    init_gvis: u16,
    init_cap: u8,
}

fn fast_board_to_snapshot(b: &FastBoard, hold: Option<u8>, q6: &[u8]) -> Snapshot {
    let mut mat = BasicMatrix::with_cols(10);
    for r in 0..(b.rows as usize) {
        for c in 0..10 {
            if (b.data[r] & (1u16 << c)) != 0 {
                mat.set((r as u16, c as u16));
            }
        }
    }
    Snapshot {
        matrix: mat,
        hold: hold.map(|idx| idx_to_color(idx as usize)),
        queue: q6.iter().map(|&idx| idx_to_color(idx as usize)).collect(),
    }
}

fn build_formal_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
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

fn extend_7bag_stream(initial_q6: &[u8; 6], init_bag_mask: u8, seed: u64, total_len: usize) -> (Vec<u8>, Vec<u8>) {
    let mut pieces = Vec::with_capacity(total_len);
    pieces.extend_from_slice(initial_q6);
    let mut bag = if init_bag_mask == 0 { 0x7F } else { init_bag_mask };
    let mut rng = (seed ^ 0x517C_C1B7_2722_0A95u64).wrapping_mul(6364136223846793005);
    while pieces.len() < total_len {
        pieces.push(draw_from_bag_uniform(&mut bag, &mut rng));
    }

    // Track exact legal bag_mask after each 6-piece visible window pieces[i..i+6]
    let mut bag_after = Vec::with_capacity(total_len);
    let mut cur_mask = if init_bag_mask == 0 { 0x7F } else { init_bag_mask };
    bag_after.push(cur_mask);
    for i in 1..total_len {
        if i + 5 < total_len {
            let new_p = pieces[i + 5];
            cur_mask &= !(1u8 << new_p);
            if cur_mask == 0 {
                cur_mask = 0x7F;
            }
        }
        bag_after.push(cur_mask);
    }
    (pieces, bag_after)
}

fn build_clean9_problem(seed: u64, split: &'static str) -> Finite9LProblem {
    let st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let snap = st.snapshot().unwrap();
    let mut tracker = BagTracker::new();
    let bag_mask = tracker.observe(snap.hold, &snap.queue);
    let g_rows = st.garbage_rows() as u16;
    assert_eq!(g_rows, 9, "clean9 must start with exactly 9 garbage rows");
    let fb = FastBoard::from_basic_matrix(&snap.matrix, g_rows);
    let mut q6 = [0u8; 6];
    for i in 0..6 {
        q6[i] = color_to_idx(snap.queue[i]) as u8;
    }
    let (pieces, bag_after) = extend_7bag_stream(&q6, bag_mask, seed, 64);

    Finite9LProblem {
        suite: "clean9",
        split,
        seed,
        board: fb,
        hold: None,
        pieces,
        bag_after,
        init_gvis: fb.garbage_rows as u16,
        init_cap: fb.rows.saturating_sub(fb.garbage_rows),
    }
}

fn build_midcap9_problem(seed: u64, split: &'static str, sm: Arc<SpatialValueModel>) -> Finite9LProblem {
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tracker = BagTracker::new();
    let mut ai = FastAI::new(build_formal_cfg(sm));
    let mut ds_tot = 0usize;
    let mut pcs = 0usize;

    while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 220 {
        let snap = st.snapshot().unwrap();
        let bag_mask = tracker.observe(snap.hold, &snap.queue);
        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
        let g_rows = st.garbage_rows() as u16;
        if rem_g <= 55 {
            let fb = FastBoard::from_basic_matrix(&snap.matrix, g_rows);
            let mut q6 = [0u8; 6];
            for i in 0..6 {
                q6[i] = color_to_idx(snap.queue[i]) as u8;
            }
            let hold = snap.hold.map(|c| color_to_idx(c) as u8);
            let (pieces, bag_after) = extend_7bag_stream(&q6, bag_mask, seed ^ ((rem_g as u64) << 16), 64);
            return Finite9LProblem {
                suite: "midcap9",
                split,
                seed,
                board: fb,
                hold,
                pieces,
                bag_after,
                init_gvis: fb.garbage_rows as u16,
                init_cap: fb.rows.saturating_sub(fb.garbage_rows),
            };
        }
        let mut mv = ai.best_move(&snap, Some(g_rows), Some(rem_g)).unwrap().inputs;
        assert_eq!(mv.pop(), Some(Input::HD));
        st.run(mv);
        let (_, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
    }
    panic!("midcap9 target_r=55 not reached for seed {}", seed);
}

#[derive(Clone, Copy)]
enum ArmKind {
    Formal,
    NoEndgame,
    Cvar0,
    ScaleW24B72,
    Oracle9L,
}

impl ArmKind {
    fn name(&self) -> &'static str {
        match self {
            ArmKind::Formal => "L0_Formal",
            ArmKind::NoEndgame => "L1_NoEndgame",
            ArmKind::Cvar0 => "L2_Cvar0",
            ArmKind::ScaleW24B72 => "L3_ScaleW24B72",
            ArmKind::Oracle9L => "Oracle_9L",
        }
    }
}

struct ArmResult {
    pieces: i32,
    ok: u8,
    topout: u8,
    cpu_us: u64,
    wall_us: u64,
}

fn configure_legal_ai(ai: &mut FastAI, arm: ArmKind) {
    ai.beam_config.simulate_cheese_spawn = false;
    ai.beam_config.local_seg_goal_ds = None;
    ai.beam_config.local_seg_exit_eval = false;
    match arm {
        ArmKind::Formal => {
            ai.beam_config.root_pimc_worlds = 16;
            ai.beam_config.root_pimc_horizon = 10;
            ai.beam_config.root_pimc_roots = 32;
            ai.beam_config.root_pimc_fine_roots = 10;
            ai.beam_config.root_pimc_width = 36;
            ai.beam_config.root_pimc_cvar_pct = 25;
            ai.beam_config.endgame_solver = true;
            ai.beam_config.endgame_wide = true;
        }
        ArmKind::NoEndgame => {
            ai.beam_config.root_pimc_worlds = 16;
            ai.beam_config.root_pimc_horizon = 10;
            ai.beam_config.root_pimc_roots = 32;
            ai.beam_config.root_pimc_fine_roots = 10;
            ai.beam_config.root_pimc_width = 36;
            ai.beam_config.root_pimc_cvar_pct = 25;
            ai.beam_config.endgame_solver = false;
            ai.beam_config.endgame_wide = false;
        }
        ArmKind::Cvar0 => {
            ai.beam_config.root_pimc_worlds = 16;
            ai.beam_config.root_pimc_horizon = 10;
            ai.beam_config.root_pimc_roots = 32;
            ai.beam_config.root_pimc_fine_roots = 10;
            ai.beam_config.root_pimc_width = 36;
            ai.beam_config.root_pimc_cvar_pct = 0;
            ai.beam_config.endgame_solver = false;
            ai.beam_config.endgame_wide = false;
        }
        ArmKind::ScaleW24B72 => {
            ai.beam_config.root_pimc_worlds = 24;
            ai.beam_config.root_pimc_horizon = 10;
            ai.beam_config.root_pimc_roots = 32;
            ai.beam_config.root_pimc_fine_roots = 12;
            ai.beam_config.root_pimc_width = 72;
            ai.beam_config.root_pimc_cvar_pct = 0;
            ai.beam_config.endgame_solver = false;
            ai.beam_config.endgame_wide = false;
        }
        ArmKind::Oracle9L => {}
    }
}

fn run_legal_finite9l(
    fst: &FastShapeTable,
    ai: &mut FastAI,
    prob: &Finite9LProblem,
    arm: ArmKind,
) -> ArmResult {
    let t_wall = Instant::now();
    let t_cpu = thread_cpu_us();
    configure_legal_ai(ai, arm);

    let mut b = prob.board;
    let mut hold = prob.hold;
    let mut qi = 0usize;
    let mut rem_g = prob.init_gvis;
    let mut topout = 0u8;
    const MAX_PCS: usize = 40;

    for step in 0..MAX_PCS {
        let q6 = &prob.pieces[qi..(qi + 6).min(prob.pieces.len())];
        let bm = prob.bag_after.get(qi).copied().unwrap_or(0x7F);
        let snap = fast_board_to_snapshot(&b, hold, q6);
        let ctx = GameContext {
            garbage_rows: Some(b.garbage_rows as u16),
            remaining_garbage: Some(rem_g),
            next_bag_mask: Some(bm),
        };
        let fp = match ai.search_with_ctx(&snap, ctx) {
            Some(r) => r.best_place,
            None => {
                topout = 1;
                return ArmResult {
                    pieces: MAX_PCS as i32,
                    ok: 0,
                    topout,
                    cpu_us: thread_cpu_us().saturating_sub(t_cpu),
                    wall_us: t_wall.elapsed().as_micros() as u64,
                };
            }
        };
        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (_l, ds, _) = b.place_and_sift(o, fp.norm_i, fp.norm_j);
        if b.rows >= 20 {
            topout = 1;
            return ArmResult {
                pieces: MAX_PCS as i32,
                ok: 0,
                topout,
                cpu_us: thread_cpu_us().saturating_sub(t_cpu),
                wall_us: t_wall.elapsed().as_micros() as u64,
            };
        }
        rem_g = rem_g.saturating_sub(ds as u16);
        if fp.did_hold {
            if hold.is_none() {
                hold = Some(q6[0]);
                qi += 2;
            } else {
                hold = Some(q6[0]);
                qi += 1;
            }
        } else {
            qi += 1;
        }
        if rem_g == 0 {
            return ArmResult {
                pieces: (step + 1) as i32,
                ok: 1,
                topout: 0,
                cpu_us: thread_cpu_us().saturating_sub(t_cpu),
                wall_us: t_wall.elapsed().as_micros() as u64,
            };
        }
    }

    ArmResult {
        pieces: MAX_PCS as i32,
        ok: 0,
        topout,
        cpu_us: thread_cpu_us().saturating_sub(t_cpu),
        wall_us: t_wall.elapsed().as_micros() as u64,
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct OracleDedupKey {
    board: FastBoard,
    held: Option<u8>,
    rem_g: u16,
}

#[derive(Clone, Copy)]
struct OracleNode {
    board: FastBoard,
    held: Option<u8>,
    qc: usize,
    rem_g: u16,
    score: i64,
}

/// Full piece-sequence beam search (`B = 1200`) on finite 9L (all holes already visible!).
/// Returns the minimum piece count found to clear `rem_g -> 0`.
fn run_oracle_finite9l(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    prob: &Finite9LProblem,
) -> ArmResult {
    let t_wall = Instant::now();
    let t_cpu = thread_cpu_us();
    const BEAM_W: usize = 1200;
    const MAX_PCS: usize = 36;

    let mut pgen = FastPlaceGen::new();
    let mut tmp_places: Vec<FastPlace> = Vec::with_capacity(128);
    let mut beam: Vec<OracleNode> = vec![OracleNode {
        board: prob.board,
        held: prob.hold,
        qc: 0,
        rem_g: prob.init_gvis,
        score: 0,
    }];
    let mut next_nodes: Vec<OracleNode> = Vec::with_capacity(BEAM_W * 40);
    let mut seen: HashSet<OracleDedupKey> = HashSet::with_capacity(BEAM_W * 2);

    for step in 0..MAX_PCS {
        next_nodes.clear();
        for &node in &beam {
            let qc = node.qc;
            let (c_nh, c_h) = if node.held.is_some() {
                (prob.pieces.get(qc).copied(), node.held)
            } else {
                (prob.pieces.get(qc).copied(), prob.pieces.get(qc + 1).copied())
            };
            pgen.generate_for_state(fst, &node.board, c_nh, c_h, &mut tmp_places);

            for &fp in &tmp_places {
                let mut b2 = node.board;
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                if b2.rows >= 20 {
                    continue;
                }
                let rem2 = node.rem_g.saturating_sub(ds as u16);
                if rem2 == 0 {
                    return ArmResult {
                        pieces: (step + 1) as i32,
                        ok: 1,
                        topout: 0,
                        cpu_us: thread_cpu_us().saturating_sub(t_cpu),
                        wall_us: t_wall.elapsed().as_micros() as u64,
                    };
                }
                let (new_held, next_qc) = if node.held.is_some() {
                    if fp.did_hold {
                        (c_nh, qc + 1)
                    } else {
                        (node.held, qc + 1)
                    }
                } else if fp.did_hold {
                    (c_nh, qc + 2)
                } else {
                    (None, qc + 1)
                };
                let ih = new_held.or_else(|| prob.pieces.get(next_qc).copied());
                let av_start = if new_held.is_some() { next_qc } else { next_qc + 1 };
                let mut av = 0u8;
                for &p in prob.pieces.iter().skip(av_start).take(3) {
                    av |= 1u8 << p;
                }
                if av == 0 {
                    av = 0x7F;
                }
                let sc = sm.evaluate_board_with_bag(&b2, rem2, ih, av);
                next_nodes.push(OracleNode {
                    board: b2,
                    held: new_held,
                    qc: next_qc,
                    rem_g: rem2,
                    score: sc,
                });
            }
        }
        if next_nodes.is_empty() {
            break;
        }
        next_nodes.sort_unstable_by_key(|n| n.score);
        beam.clear();
        seen.clear();
        for &n in &next_nodes {
            if beam.len() >= BEAM_W {
                break;
            }
            let k = OracleDedupKey { board: n.board, held: n.held, rem_g: n.rem_g };
            if seen.insert(k) {
                beam.push(n);
            }
        }
    }

    ArmResult {
        pieces: MAX_PCS as i32,
        ok: 0,
        topout: 0,
        cpu_us: thread_cpu_us().saturating_sub(t_cpu),
        wall_us: t_wall.elapsed().as_micros() as u64,
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let task_start: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(0);
    let task_count: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(12);
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(4);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);
    let fst = FastShapeTable::jstris_180();

    // 96 total tasks: 0..64 = clean9 (32 dev + 32 heldout), 64..96 = midcap9 (16 dev + 16 heldout)
    let mut specs: Vec<(&'static str, &'static str, u64)> = Vec::with_capacity(96);
    for i in 0..64u64 {
        let split = if i < 32 { "dev" } else { "heldout" };
        specs.push(("clean9", split, 700001 + i));
    }
    for i in 0..32u64 {
        let split = if i < 16 { "dev" } else { "heldout" };
        specs.push(("midcap9", split, 610001 + i));
    }

    let task_end = (task_start + task_count).min(specs.len());
    let active = &specs[task_start..task_end];
    let arms = [
        ArmKind::Formal,
        ArmKind::NoEndgame,
        ArmKind::Cvar0,
        ArmKind::ScaleW24B72,
        ArmKind::Oracle9L,
    ];

    let out_rows: Arc<Mutex<Vec<String>>> = Arc::new(Mutex::new(Vec::new()));
    let next_idx = std::sync::atomic::AtomicUsize::new(0);

    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(active.len().max(1)) {
            let sm_ref = Arc::clone(&sm_arc);
            let fst_ref = &fst;
            let out_ref = Arc::clone(&out_rows);
            let ni = &next_idx;
            s.spawn(move || {
                let mut ai = FastAI::new(build_formal_cfg(Arc::clone(&sm_ref)));
                loop {
                    let li = ni.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    if li >= active.len() {
                        break;
                    }
                    let (suite, split, seed) = active[li];
                    let prob = if suite == "clean9" {
                        build_clean9_problem(seed, split)
                    } else {
                        build_midcap9_problem(seed, split, Arc::clone(&sm_ref))
                    };
                    for &arm in &arms {
                        let r = match arm {
                            ArmKind::Oracle9L => run_oracle_finite9l(fst_ref, &sm_ref, &prob),
                            _ => run_legal_finite9l(fst_ref, &mut ai, &prob, arm),
                        };
                        let ppl = (r.pieces as f64) / (prob.init_gvis.max(1) as f64);
                        let line = format!(
                            "ROW,{},{},{},{},{},{},{},{},{},{:.4},{:.2},{:.2}",
                            prob.suite, prob.split, prob.seed, prob.init_gvis, prob.init_cap,
                            arm.name(), r.pieces, r.ok, r.topout, ppl,
                            (r.cpu_us as f64) / 1000.0, (r.wall_us as f64) / 1000.0
                        );
                        out_ref.lock().unwrap().push(line);
                    }
                }
            });
        }
    });

    println!("TYPE,suite,split,seed,init_gvis,init_cap,arm,pieces,ok,topout,pcs_per_line,cpu_ms,wall_ms");
    let mut rows = out_rows.lock().unwrap();
    rows.sort();
    for r in rows.iter() {
        println!("{}", r);
    }
}
