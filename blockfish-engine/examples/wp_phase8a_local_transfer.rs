//! Phase 8A: No-Training Local-Transfer, Boundary/Exit Sensitivity & Skill Self-Composability Diagnostic
//! (Supplement §§10.1–10.5 — Gates 1 & 2 before any training or MoE architecture).
//!
//! Strictly isolates 4 executable legal Next-5 policies sharing the EXACT same `H=8, B=36, W=16, cvar=+25`
//! `FastAI` search engine (`endgame_solver=false, endgame_wide=false` per §10.1 isolation) and `BC-4` model,
//! executed inside the EXACT SAME true continuous 100L `9/3` refill environment over 9 garbage lines
//! (`Seg 1: lines 1..3`, `Seg 2: lines 4..6`, `Seg 3: lines 7..9`) WITHOUT resetting cap/Hold/bag/holes:
//!   - `A_FiniteDrain`: Finite visible-`G` drain (`simulate_cheese_spawn=false, rem_g=G_vis`, no refill)
//!   - `B1_LocalK1`   : True continuous `9/3` refill, exit-blind `k=1`-line goal (`local_seg_goal_ds=Some(1)`), chained 9x
//!   - `B3_LocalK3`   : True continuous `9/3` refill, exit-blind `k=3`-line goal (`local_seg_goal_ds=Some(rem_seg)`), chained 3x
//!   - `C_FormalCont` : True continuous `9/3` refill + full `BC-4` exit value (`local_seg_goal_ds=None`)
//!
//! Entry sources (strictly separated, never pooled):
//!   - `natural`: untouched `FastAI_Formal` Official 180° games (`600001..=600012`) captured at `r <= 55` (`r >= 18` internal kernel)
//!   - `oracle_disc`: certified `430004` & `500425` witnesses at `r = 60, 40` (discovery only)
//!
//! Measures TRUE thread CPU time via `clock_gettime(CLOCK_THREAD_CPUTIME_ID)` alongside wall time.
//! CLI: `wp_phase8a_local_transfer <entry_start> <entry_count> [m_worlds=16] [threads=4]`

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, idx_to_color, FastBoard, FastPlace, FastShapeTable},
        BagTracker, BeamConfig, FastAI, GameContext, Snapshot, SpatialValueModel,
    },
    BasicMatrix, Input, StackerExt as _,
};
use std::fs::File;
use std::io::{BufRead, BufReader};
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

/// Exact Linux thread CPU time in microseconds (`CLOCK_THREAD_CPUTIME_ID = 3`).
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
fn bottom_hole(b: &FastBoard) -> Option<u16> {
    if b.garbage_rows == 0 {
        None
    } else {
        let h = (!b.data[0] & 0x3FF).trailing_zeros() as u16;
        if h < 10 { Some(h) } else { None }
    }
}

#[inline]
fn top_hole_buried_cells(b: &FastBoard) -> usize {
    let g = b.garbage_rows as usize;
    if g == 0 { return 0; }
    let top_g = g - 1;
    let hole_col = (!b.data[top_g] & 0x3FF).trailing_zeros() as usize;
    if hole_col >= 10 { return 0; }
    let mut buried = 0usize;
    for r in g..(b.rows as usize) {
        if (b.data[r] & (1u16 << hole_col)) != 0 {
            buried += 1;
        }
    }
    buried
}

#[inline]
fn cap_player_cells(b: &FastBoard) -> usize {
    let g = b.garbage_rows as usize;
    let mut c = 0usize;
    for r in g..(b.rows as usize) {
        c += (b.data[r] & 0x3FF).count_ones() as usize;
    }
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

fn fast_board_to_snapshot(b: &FastBoard, hold: Option<u8>, legal_q6: &[u8]) -> Snapshot {
    let mut mat = BasicMatrix::with_cols(10);
    for i in 0..(b.rows as usize) {
        let row = b.data[i];
        for j in 0..10u16 {
            if (row & (1u16 << j)) != 0 {
                mat.set((i as u16, j));
            }
        }
    }
    Snapshot {
        matrix: mat,
        hold: hold.map(|h| idx_to_color(h as usize)),
        queue: legal_q6.iter().take(6).map(|&p| idx_to_color(p as usize)).collect(),
    }
}

fn build_base_midgame_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
    let mut c = BeamConfig::default();
    c.spatial_model = Some(sm);
    c.rollout_top_k = 0;
    c.beam_width = 80;
    c.max_per_root = 16;
    c.bag_det_extend = true;
    c.endgame_solver = false; // §10.1 strict task isolation
    c.endgame_wide = false;   // §10.1 strict task isolation
    c.simulate_cheese_spawn = true;
    c.jstris_official_rules = true;
    c.root_pimc_prescreen_worlds = 0;
    c.root_pimc_roots = 32;
    c.root_pimc_fine_roots = 10;
    c.root_pimc_worlds = 16;
    c.root_pimc_horizon = 8; // H=8 (statistically tied with H=10, 21% faster)
    c.root_pimc_width = 36;
    c.root_pimc_margin = 500;
    c.root_pimc_weight_pct = 100;
    c.root_pimc_cvar_pct = 25;
    c.exact_mlp_bound = true;
    c.no_hallucinated_goal = true;
    c.local_seg_goal_ds = None;
    c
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
struct EntryState {
    source: &'static str,
    label: String,
    seed: u64,
    init_r: u16,
    init_w: i32,
    board: FastBoard,
    hold: Option<u8>,
    legal_q: [u8; 6],
    bag_mask: u8,
    bottom_hole: Option<u16>,
}

fn capture_natural_entry(seed: u64, target_r: u16, sm: Arc<SpatialValueModel>) -> EntryState {
    let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
    let mut tracker = BagTracker::new();
    let mut ai = FastAI::new(build_base_midgame_cfg(sm));
    let mut ds_tot = 0usize;
    let mut pcs = 0usize;

    while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 220 {
        let snap = st.snapshot().unwrap();
        let bag_mask = tracker.observe(snap.hold, &snap.queue);
        let rem_g = 100usize.saturating_sub(ds_tot) as u16;
        let g_rows = st.garbage_rows() as u16;
        if rem_g <= target_r {
            let fb = FastBoard::from_basic_matrix(&snap.matrix, g_rows);
            let mut lq = [0u8; 6];
            for i in 0..6 { lq[i] = color_to_idx(snap.queue[i]) as u8; }
            let h_i = snap.hold.map(|c| color_to_idx(c) as u8);
            let w = 61i32 - (pcs as i32 - ds_tot as i32);
            return EntryState {
                source: "natural",
                label: format!("nat_{}_r{}", seed, rem_g),
                seed, init_r: rem_g, init_w: w,
                board: fb, hold: h_i, legal_q: lq, bag_mask,
                bottom_hole: bottom_hole(&fb),
            };
        }
        let mut mv = ai.best_move(&snap, Some(g_rows), Some(rem_g)).unwrap().inputs;
        assert_eq!(mv.pop(), Some(Input::HD));
        st.run(mv);
        let (_, ds) = st.hard_drop();
        pcs += 1;
        ds_tot += ds;
    }
    panic!("natural entry target_r={} not reached for seed {}", target_r, seed);
}

fn capture_oracle_entry(seed: u64, csv_path: &str, target_r: u16) -> EntryState {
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
            let w = 61i32 - (pcs as i32 - ds_tot as i32);
            return EntryState {
                source: "oracle_disc",
                label: format!("orc_{}_r{}", seed, rem_g),
                seed, init_r: rem_g, init_w: w,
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
    panic!("oracle entry target_r={} not reached", target_r);
}

struct CondWorld {
    pieces: Vec<u8>,
    bag_after: Vec<u8>,
    holes: Vec<u16>,
}

fn gen_cond_world(entry: &EntryState, rng: &mut u64) -> CondWorld {
    let need_p = 56usize;
    let mut pieces = Vec::with_capacity(need_p);
    let mut bag_after = Vec::with_capacity(need_p);
    for i in 0..6 { pieces.push(entry.legal_q[i]); }
    let mut bm = entry.bag_mask;
    bag_after.push(bm);
    for _ in 6..need_p {
        let p = draw_from_bag_uniform(&mut bm, rng);
        pieces.push(p);
        bag_after.push(bm);
    }
    let need_h = 24usize;
    let mut holes = Vec::with_capacity(need_h);
    let mut prev_h = entry.bottom_hole;
    for _ in 0..need_h {
        let h = FastBoard::sample_jstris_hole(prev_h, rng);
        prev_h = Some(h);
        holes.push(h);
    }
    CondWorld { pieces, bag_after, holes }
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum ArmKind {
    FiniteDrain,
    LocalK1,
    LocalK3,
    FormalCont,
}

impl ArmKind {
    fn name(&self) -> &'static str {
        match self {
            ArmKind::FiniteDrain => "A_FiniteDrain",
            ArmKind::LocalK1 => "B1_LocalK1",
            ArmKind::LocalK3 => "B3_LocalK3",
            ArmKind::FormalCont => "C_FormalCont",
        }
    }
}

fn choose_arm_move(
    ai: &mut FastAI,
    arm: ArmKind,
    b: &FastBoard,
    hold: Option<u8>,
    lq6: &[u8],
    bm: u8,
    true_rem_g: u16,
    ds_cum: usize,
) -> Option<FastPlace> {
    let snap = fast_board_to_snapshot(b, hold, lq6);
    let g_vis = b.garbage_rows as u16;
    match arm {
        ArmKind::FiniteDrain => {
            ai.beam_config.simulate_cheese_spawn = false;
            ai.beam_config.local_seg_goal_ds = Some(g_vis.max(1));
            let ctx = GameContext {
                garbage_rows: Some(g_vis),
                remaining_garbage: Some(g_vis),
                next_bag_mask: Some(bm),
            };
            ai.search_with_ctx(&snap, ctx).map(|r| r.best_place)
        }
        ArmKind::LocalK1 => {
            ai.beam_config.simulate_cheese_spawn = true;
            ai.beam_config.local_seg_goal_ds = Some(1);
            let ctx = GameContext {
                garbage_rows: Some(g_vis),
                remaining_garbage: Some(true_rem_g),
                next_bag_mask: Some(bm),
            };
            ai.search_with_ctx(&snap, ctx).map(|r| r.best_place)
        }
        ArmKind::LocalK3 => {
            let rem_seg = (3 - (ds_cum % 3)) as u16;
            ai.beam_config.simulate_cheese_spawn = true;
            ai.beam_config.local_seg_goal_ds = Some(rem_seg);
            let ctx = GameContext {
                garbage_rows: Some(g_vis),
                remaining_garbage: Some(true_rem_g),
                next_bag_mask: Some(bm),
            };
            ai.search_with_ctx(&snap, ctx).map(|r| r.best_place)
        }
        ArmKind::FormalCont => {
            ai.beam_config.simulate_cheese_spawn = true;
            ai.beam_config.local_seg_goal_ds = None;
            let ctx = GameContext {
                garbage_rows: Some(g_vis),
                remaining_garbage: Some(true_rem_g),
                next_bag_mask: Some(bm),
            };
            ai.search_with_ctx(&snap, ctx).map(|r| r.best_place)
        }
    }
}

fn eval_bc4_exit(sm: &SpatialValueModel, b: &FastBoard, hold: Option<u8>, lq6: &[u8], bm: u8, rem_g: u16) -> i64 {
    let ih = hold.or_else(|| lq6.first().copied());
    let start = if hold.is_some() { 0 } else { 1 };
    let mut av = 0u8;
    for &p in lq6.iter().skip(start).take(3) { av |= 1u8 << p; }
    if av == 0 { av = bm; }
    sm.evaluate_board_with_bag(b, rem_g, ih, av)
}

struct RolloutMetrics {
    root_fp: Option<FastPlace>,
    seg1_pcs: i32,
    seg2_pcs: i32,
    seg3_pcs: i32,
    tot9_pcs: i32,
    ok_9l: u8,
    topout: u8,
    e3_cap: u8,
    e3_cells: usize,
    e3_buried: usize,
    e3_bc4: i64,
    e9_cap: u8,
    e9_cells: usize,
    e9_buried: usize,
    e9_bc4: i64,
    cpu_us: u64,
    wall_us: u64,
}

fn run_chained_9l(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    ai: &mut FastAI,
    entry: &EntryState,
    w: &CondWorld,
    arm: ArmKind,
) -> RolloutMetrics {
    let t_wall = Instant::now();
    let t_cpu = thread_cpu_us();

    let mut b = entry.board;
    let mut hold = entry.hold;
    let mut qi = 0usize;
    let mut rem_g = entry.init_r;
    let unspawned_0 = (entry.init_r as usize).saturating_sub(entry.board.garbage_rows as usize);

    let mut ds_cum = 0usize;
    let mut seg1_end: i32 = -1;
    let mut seg2_end: i32 = -1;
    let mut seg3_end: i32 = -1;
    let mut root_fp: Option<FastPlace> = None;
    let mut topout = 0u8;

    let mut e3_cap = 0u8; let mut e3_cells = 0usize; let mut e3_buried = 0usize; let mut e3_bc4 = 0i64;
    let mut e9_cap = 0u8; let mut e9_cells = 0usize; let mut e9_buried = 0usize; let mut e9_bc4 = 0i64;

    const MAX_PCS: usize = 36;
    for step in 0..MAX_PCS {
        let lq6 = &w.pieces[qi..(qi + 6).min(w.pieces.len())];
        let bm = w.bag_after.get(qi).copied().unwrap_or(0x7F);
        let fp = match choose_arm_move(ai, arm, &b, hold, lq6, bm, rem_g, ds_cum) {
            Some(p) => p,
            None => { topout = 1; break; }
        };
        if step == 0 { root_fp = Some(fp); }

        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (l, ds, _) = b.place_and_sift(o, fp.norm_i, fp.norm_j);
        if b.rows >= 20 { topout = 1; break; }
        rem_g = rem_g.saturating_sub(ds as u16);
        ds_cum += ds as usize;

        if !spawn_jstris_official_holes(&mut b, rem_g, l, ds, unspawned_0, &w.holes) {
            topout = 1;
            break;
        }
        if fp.did_hold {
            if hold.is_none() { hold = Some(lq6[0]); qi += 2; }
            else { hold = Some(lq6[0]); qi += 1; }
        } else {
            qi += 1;
        }

        let next_lq6 = &w.pieces[qi..(qi + 6).min(w.pieces.len())];
        let next_bm = w.bag_after.get(qi).copied().unwrap_or(0x7F);

        if seg1_end < 0 && ds_cum >= 3 {
            seg1_end = (step + 1) as i32;
            e3_cap = b.rows.saturating_sub(b.garbage_rows);
            e3_cells = cap_player_cells(&b);
            e3_buried = top_hole_buried_cells(&b);
            e3_bc4 = eval_bc4_exit(sm, &b, hold, next_lq6, next_bm, rem_g);
        }
        if seg2_end < 0 && ds_cum >= 6 {
            seg2_end = (step + 1) as i32;
        }
        if seg3_end < 0 && ds_cum >= 9 {
            seg3_end = (step + 1) as i32;
            e9_cap = b.rows.saturating_sub(b.garbage_rows);
            e9_cells = cap_player_cells(&b);
            e9_buried = top_hole_buried_cells(&b);
            e9_bc4 = eval_bc4_exit(sm, &b, hold, next_lq6, next_bm, rem_g);
            break;
        }
    }

    let ok_9l = u8::from(seg3_end > 0);
    let seg1_pcs = seg1_end;
    let seg2_pcs = if seg1_end > 0 && seg2_end > 0 { seg2_end - seg1_end } else { -1 };
    let seg3_pcs = if seg2_end > 0 && seg3_end > 0 { seg3_end - seg2_end } else { -1 };
    RolloutMetrics {
        root_fp,
        seg1_pcs, seg2_pcs, seg3_pcs, tot9_pcs: seg3_end,
        ok_9l, topout,
        e3_cap, e3_cells, e3_buried, e3_bc4,
        e9_cap, e9_cells, e9_buried, e9_bc4,
        cpu_us: thread_cpu_us().saturating_sub(t_cpu),
        wall_us: t_wall.elapsed().as_micros() as u64,
    }
}

fn fp_eq(a: Option<FastPlace>, b: Option<FastPlace>) -> u8 {
    match (a, b) {
        (Some(x), Some(y)) => u8::from(
            x.color_idx == y.color_idx && x.norm_i == y.norm_i && x.norm_j == y.norm_j
                && (x.tf.2 as u8) == (y.tf.2 as u8) && x.did_hold == y.did_hold
        ),
        _ => 0,
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let entry_start: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(0);
    let entry_count: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(2);
    let m_worlds: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(16);
    let threads: usize = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(4);

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);
    let fst = FastShapeTable::jstris_180();

    // 12 natural legal entries (indices 0..12) + 4 oracle discovery entries (indices 12..16)
    let mut specs: Vec<(bool, u64, &str, u16)> = Vec::new();
    for i in 0..12u64 {
        specs.push((true, 600001 + i, "", 55));
    }
    specs.push((false, 430004, "research/wp_stage3c_info_decomp/witness_430004_161pcs.csv", 60));
    specs.push((false, 430004, "research/wp_stage3c_info_decomp/witness_430004_161pcs.csv", 40));
    specs.push((false, 500425, "research/wp_phase5_compat/witness_500425_160pcs.csv", 60));
    specs.push((false, 500425, "research/wp_phase5_compat/witness_500425_160pcs.csv", 40));

    let entry_end = (entry_start + entry_count).min(specs.len());
    let active_specs = &specs[entry_start..entry_end];

    // Capture entries in parallel
    let entries: Arc<Mutex<Vec<(usize, EntryState)>>> = Arc::new(Mutex::new(Vec::new()));
    std::thread::scope(|s| {
        for (local_i, &(is_nat, seed, path, tr)) in active_specs.iter().enumerate() {
            let sm_ref = Arc::clone(&sm_arc);
            let ent_ref = Arc::clone(&entries);
            s.spawn(move || {
                let e = if is_nat {
                    capture_natural_entry(seed, tr, sm_ref)
                } else {
                    capture_oracle_entry(seed, path, tr)
                };
                ent_ref.lock().unwrap().push((entry_start + local_i, e));
            });
        }
    });
    let mut entry_list = entries.lock().unwrap().clone();
    entry_list.sort_by_key(|x| x.0);

    let arms = [ArmKind::FormalCont, ArmKind::FiniteDrain, ArmKind::LocalK1, ArmKind::LocalK3];
    let out_rows: Arc<Mutex<Vec<String>>> = Arc::new(Mutex::new(Vec::new()));

    for (eid, entry) in &entry_list {
        let mut rng = (entry.seed ^ 0xCAFE_BABE_1234_5678u64).wrapping_mul(6364136223846793005) ^ ((entry.init_r as u64) << 16);
        let worlds: Vec<CondWorld> = (0..m_worlds).map(|_| gen_cond_world(entry, &mut rng)).collect();

        // Precompute root_fp of C_FormalCont for exact root-action reversal check
        let mut root_ai = FastAI::new(build_base_midgame_cfg(Arc::clone(&sm_arc)));
        let c_root_fp = choose_arm_move(
            &mut root_ai, ArmKind::FormalCont, &entry.board, entry.hold,
            &entry.legal_q, entry.bag_mask, entry.init_r, 0,
        );

        let next_w = std::sync::atomic::AtomicUsize::new(0);
        std::thread::scope(|s| {
            for _ in 0..threads.max(1).min(m_worlds.max(1)) {
                let sm_ref = Arc::clone(&sm_arc);
                let fst_ref = &fst;
                let w_ref = &worlds;
                let out_ref = Arc::clone(&out_rows);
                let nw = &next_w;
                s.spawn(move || {
                    let mut ai = FastAI::new(build_base_midgame_cfg(Arc::clone(&sm_ref)));
                    loop {
                        let wi = nw.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                        if wi >= m_worlds { break; }
                        for &arm in &arms {
                            let m = run_chained_9l(fst_ref, &sm_ref, &mut ai, entry, &w_ref[wi], arm);
                            let rmatch = fp_eq(m.root_fp, c_root_fp);
                            let line = format!(
                                "ROW,{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{:.2},{:.2}",
                                entry.source, eid, entry.label, entry.init_r, entry.board.garbage_rows,
                                entry.board.rows.saturating_sub(entry.board.garbage_rows), entry.init_w,
                                arm.name(), wi, rmatch,
                                m.seg1_pcs, m.seg2_pcs, m.seg3_pcs, m.tot9_pcs, m.ok_9l, m.topout,
                                m.e3_cap, m.e3_cells, m.e3_buried, m.e3_bc4,
                                m.e9_cap, m.e9_cells, m.e9_buried, m.e9_bc4,
                                (m.cpu_us as f64) / 1000.0, (m.wall_us as f64) / 1000.0
                            );
                            out_ref.lock().unwrap().push(line);
                        }
                    }
                });
            }
        });
    }

    println!("TYPE,source,eid,label,init_r,init_gvis,init_cap,init_w,arm,wi,root_match_C,seg1_pcs,seg2_pcs,seg3_pcs,tot9_pcs,ok_9l,topout,e3_cap,e3_cells,e3_buried,e3_bc4,e9_cap,e9_cells,e9_buried,e9_bc4,cpu_ms,wall_ms");
    let mut rows = out_rows.lock().unwrap();
    rows.sort();
    for r in rows.iter() {
        println!("{}", r);
    }
}
