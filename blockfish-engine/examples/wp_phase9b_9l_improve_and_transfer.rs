//! Phase 9B: Full Finite 9L Search/Blend Improvement (Q1) & Direct Transfer to Full 100L (Q2)
//!
//! Tasks 0..64  = `clean9` (64 games: 32 dev `700001..=700032` + 32 heldout `700033..=700064`),
//!   comparing 4 legal Next-5 arms (all same BC-4):
//!     - `A0_Formal`      : Production `FastAI_Formal` (`endgame_solver=true` -> 360/80, skips PIMC)
//!     - `A1_Wide600`     : `beam_width=600, max_per_root=120, endgame_solver=true`, skips PIMC
//!     - `A2_WidePlusPimc`: `endgame_solver=true` (360/80) + `force_root_pimc=true` (`weight_pct=100`)
//!     - `A3_WideBlend50` : `endgame_solver=true` (360/80) + `force_root_pimc=true` (`weight_pct=50`)
//!
//! Tasks 64..80 = `full100l` (16 untouched Official Jstris 180° 100L games `430001..=430016`),
//!   testing direct transfer of wide Stage-1 + PIMC blend to full continuous 100L:
//!     - `A0_Formal`      : Production `FastAI_Formal` (`80/16` midgame, `H=10, B=36, W=16, cvar=+25`)
//!     - `T1_WideMid240`  : Wide Stage-1 (`240/48`) across all 100L + `force_root_pimc=true` (`weight_pct=100`)
//!     - `T2_WideBlend50` : Wide Stage-1 (`240/48`) across all 100L + `force_root_pimc=true` (`weight_pct=50`)
//!
//! Measures true Linux thread CPU time (`CLOCK_THREAD_CPUTIME_ID`) alongside wall time.
//! CLI: `wp_phase9b_9l_improve_and_transfer <task_start> <task_count> [threads=4]`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, idx_to_color, FastBoard, FastShapeTable},
        BagTracker, BeamConfig, FastAI, GameContext, Snapshot, SpatialValueModel,
    },
    BasicMatrix, Input, StackerExt as _,
};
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
    cfg.force_root_pimc = false;
    cfg
}

fn run_clean9_arm(
    fst: &FastShapeTable,
    sm: Arc<SpatialValueModel>,
    seed: u64,
    arm: &str,
) -> (i32, u8, u8, u64, u64) {
    let st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let snap = st.snapshot().unwrap();
    let mut tracker = BagTracker::new();
    let bag_mask = tracker.observe(snap.hold, &snap.queue);
    let g_rows = st.garbage_rows() as u16;
    let mut b = FastBoard::from_basic_matrix(&snap.matrix, g_rows);
    let mut q6 = [0u8; 6];
    for i in 0..6 {
        q6[i] = color_to_idx(snap.queue[i]) as u8;
    }
    let (pieces, bag_after) = extend_7bag_stream(&q6, bag_mask, seed, 64);

    let mut cfg = build_formal_cfg(sm);
    cfg.simulate_cheese_spawn = false;
    match arm {
        "A0_Formal" => {}
        "A1_Wide600" => {
            cfg.beam_width = 600;
            cfg.max_per_root = 120;
        }
        "A2_WidePlusPimc" => {
            cfg.force_root_pimc = true;
            cfg.root_pimc_weight_pct = 100;
        }
        "A3_WideBlend50" => {
            cfg.force_root_pimc = true;
            cfg.root_pimc_weight_pct = 50;
        }
        other => panic!("unknown clean9 arm: {}", other),
    }
    let mut ai = FastAI::new(cfg);

    let t_wall = Instant::now();
    let t_cpu = thread_cpu_us();
    let mut hold: Option<u8> = None;
    let mut qi = 0usize;
    let mut rem_g = g_rows;
    const MAX_PCS: usize = 40;

    for step in 0..MAX_PCS {
        let cur_q6 = &pieces[qi..(qi + 6).min(pieces.len())];
        let bm = bag_after.get(qi).copied().unwrap_or(0x7F);
        let s = fast_board_to_snapshot(&b, hold, cur_q6);
        let ctx = GameContext {
            garbage_rows: Some(b.garbage_rows as u16),
            remaining_garbage: Some(rem_g),
            next_bag_mask: Some(bm),
        };
        let fp = match ai.search_with_ctx(&s, ctx) {
            Some(r) => r.best_place,
            None => {
                return (
                    MAX_PCS as i32,
                    0,
                    1,
                    thread_cpu_us().saturating_sub(t_cpu),
                    t_wall.elapsed().as_micros() as u64,
                );
            }
        };
        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (_l, ds, _) = b.place_and_sift(o, fp.norm_i, fp.norm_j);
        if b.rows >= 20 {
            return (
                MAX_PCS as i32,
                0,
                1,
                thread_cpu_us().saturating_sub(t_cpu),
                t_wall.elapsed().as_micros() as u64,
            );
        }
        rem_g = rem_g.saturating_sub(ds as u16);
        if fp.did_hold {
            if hold.is_none() {
                hold = Some(cur_q6[0]);
                qi += 2;
            } else {
                hold = Some(cur_q6[0]);
                qi += 1;
            }
        } else {
            qi += 1;
        }
        if rem_g == 0 {
            return (
                (step + 1) as i32,
                1,
                0,
                thread_cpu_us().saturating_sub(t_cpu),
                t_wall.elapsed().as_micros() as u64,
            );
        }
    }
    (
        MAX_PCS as i32,
        0,
        0,
        thread_cpu_us().saturating_sub(t_cpu),
        t_wall.elapsed().as_micros() as u64,
    )
}

fn run_full100l_arm(sm: Arc<SpatialValueModel>, seed: u64, arm: &str) -> (i32, u8, u8, u64, u64) {
    let mut cfg = build_formal_cfg(sm);
    cfg.simulate_cheese_spawn = true;
    match arm {
        "A0_Formal" => {}
        "T1_WideMid240" => {
            cfg.beam_width = 240;
            cfg.max_per_root = 48;
            cfg.force_root_pimc = true;
            cfg.root_pimc_weight_pct = 100;
        }
        "T2_WideBlend50" => {
            cfg.beam_width = 240;
            cfg.max_per_root = 48;
            cfg.force_root_pimc = true;
            cfg.root_pimc_weight_pct = 50;
        }
        other => panic!("unknown 100l arm: {}", other),
    }

    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tracker = BagTracker::new();
    let mut ai = FastAI::new(cfg);

    let t_wall = Instant::now();
    let t_cpu = thread_cpu_us();
    let mut ds_tot = 0usize;
    let mut pcs = 0usize;

    while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 320 {
        let snap = match st.snapshot() {
            Some(s) => s,
            None => {
                return (
                    pcs as i32,
                    0,
                    1,
                    thread_cpu_us().saturating_sub(t_cpu),
                    t_wall.elapsed().as_micros() as u64,
                );
            }
        };
        let bm = tracker.observe(snap.hold, &snap.queue);
        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
        let g_rows = st.garbage_rows() as u16;
        let ctx = GameContext {
            garbage_rows: Some(g_rows),
            remaining_garbage: Some(rem_g),
            next_bag_mask: Some(bm),
        };
        let mut mv = match ai.search_with_ctx(&snap, ctx) {
            Some(r) => r.inputs,
            None => {
                return (
                    pcs as i32,
                    0,
                    1,
                    thread_cpu_us().saturating_sub(t_cpu),
                    t_wall.elapsed().as_micros() as u64,
                );
            }
        };
        assert_eq!(mv.pop(), Some(Input::HD));
        st.run(mv);
        let (_, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
    }

    let ok = u8::from(ds_tot >= 100);
    let topout = u8::from(ds_tot < 100 && st.current_piece_type().is_none());
    (
        pcs as i32,
        ok,
        topout,
        thread_cpu_us().saturating_sub(t_cpu),
        t_wall.elapsed().as_micros() as u64,
    )
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let task_start: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(0);
    let task_count: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(16);
    let threads: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(4);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);
    let fst = FastShapeTable::jstris_180();

    // 80 total tasks: 0..64 = clean9 (32 dev + 32 heldout), 64..80 = full100l (16 untouched seeds)
    let mut specs: Vec<(&'static str, &'static str, u64)> = Vec::with_capacity(80);
    for i in 0..64u64 {
        let split = if i < 32 { "dev" } else { "heldout" };
        specs.push(("clean9", split, 700001 + i));
    }
    for i in 0..16u64 {
        specs.push(("full100l", "eval16", 430001 + i));
    }

    let task_end = (task_start + task_count).min(specs.len());
    let active = &specs[task_start..task_end];
    let out_rows: Arc<Mutex<Vec<String>>> = Arc::new(Mutex::new(Vec::new()));
    let next_idx = std::sync::atomic::AtomicUsize::new(0);

    std::thread::scope(|s| {
        for _ in 0..threads.max(1).min(active.len().max(1)) {
            let sm_ref = Arc::clone(&sm_arc);
            let fst_ref = &fst;
            let out_ref = Arc::clone(&out_rows);
            let ni = &next_idx;
            s.spawn(move || loop {
                let li = ni.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                if li >= active.len() {
                    break;
                }
                let (suite, split, seed) = active[li];
                if suite == "clean9" {
                    for &arm in &["A0_Formal", "A1_Wide600", "A2_WidePlusPimc", "A3_WideBlend50"] {
                        let (pcs, ok, top, cpu_us, wall_us) =
                            run_clean9_arm(fst_ref, Arc::clone(&sm_ref), seed, arm);
                        let line = format!(
                            "ROW,{},{},{},{},{},{},{},{:.2},{:.2}",
                            suite, split, seed, arm, pcs, ok, top,
                            (cpu_us as f64) / 1000.0, (wall_us as f64) / 1000.0
                        );
                        out_ref.lock().unwrap().push(line);
                    }
                } else {
                    for &arm in &["A0_Formal", "T1_WideMid240", "T2_WideBlend50"] {
                        let (pcs, ok, top, cpu_us, wall_us) =
                            run_full100l_arm(Arc::clone(&sm_ref), seed, arm);
                        let line = format!(
                            "ROW,{},{},{},{},{},{},{},{:.2},{:.2}",
                            suite, split, seed, arm, pcs, ok, top,
                            (cpu_us as f64) / 1000.0, (wall_us as f64) / 1000.0
                        );
                        out_ref.lock().unwrap().push(line);
                    }
                }
            });
        }
    });

    println!("TYPE,suite,split,seed,arm,pieces,ok,topout,cpu_ms,wall_ms");
    let mut rows = out_rows.lock().unwrap();
    rows.sort();
    for r in rows.iter() {
        println!("{}", r);
    }
}
