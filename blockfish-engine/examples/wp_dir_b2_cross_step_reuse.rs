//! Neon Direction B2: Cross-Step Subgraph & Transition Reuse Under TRUE Official Jstris 9/3 Continuous Refill
//!
//! Tests whether cross-step graph persistence (`B_CrossStep`) beats BOTH:
//!   - `M1_FreshDP`: Per-turn fresh multi-exit DP + TT (no cross-turn state)
//!   - `M2_PersistTT_GeomA`: Persistent cross-turn full multi-exit DP TT
//!       `(FastBoard, hold, rem_q_packed, rem_d, z_rem, rem_g)` + persistent Direction-A
//!       factored single-piece geometry cache `(piece, g_vis, top_hole, cap_rows)`
//!
//! Along 12 real Official Jstris 100L Cheese Race trajectories (`panel_v1_dev24.jsonl` midgame entries,
//! reconstructed via exact `prefix_inputs` on `block_stacker::Stacker` with TRUE §2.1 9/3 refill),
//! playing `T = 12` consecutive turns per trajectory (144 consecutive real turns per regime!).
//!
//! Explicitly separates:
//!   - `refill_n == 0` turns (no new garbage row inserted after lock) vs
//!   - `refill_n > 0` turns (real 9/3 refill pushed new garbage row(s) with new bottom hole(s),
//!     shifting the board up by `+refill_n`!)
//!
//! Hard invariants:
//!   - `val_M1 == val_M2 == val_B` and identical optimal root action on EVERY turn (`mismatches == 0`).
//!   - Tracks exact Thread CPU (`us`), Peak RSS (`KiB`), cache memory (`KiB`), transition reuse rate,
//!     value-TT hit rate, and `refill_n == 0` vs `refill_n > 0` CPU breakdown.

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
        BagTracker, SpatialValueModel,
    },
    finesse::FinesseFinder,
    shape::jstris_180,
    Input, StackerExt as _,
};
use serde::Deserialize;
use std::collections::HashMap;
use std::fs::File;
use std::io::{BufRead, BufReader, BufWriter, Write};
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";
const NEG_INF: i64 = i64::MIN / 4;
const ROLLOUT_TURNS: usize = 12;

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

fn str_to_input(s: &str) -> Input {
    match s {
        "L" => Input::Left,
        "R" => Input::Right,
        "CW" => Input::CW,
        "CCW" => Input::CCW,
        "180" => Input::Rot180,
        "SD" => Input::SD,
        "HD" => Input::HD,
        "HOLD" => Input::Hold,
        other => panic!("unknown input {}", other),
    }
}

// =========================================================================
// Factored Geometry Cache Key (Direction A exact single-piece key)
// =========================================================================

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct FactoredGeomKey {
    piece: u8,
    g_vis: u8,
    top_hole: u8,
    cap_h: u8,
    cap_rows: [u16; 16],
}

impl FactoredGeomKey {
    #[inline]
    fn from_board(board: &FastBoard, piece: u8) -> Option<Self> {
        let g = board.garbage_rows;
        let cap_h = board.rows.saturating_sub(g);
        if cap_h as usize > 16 || board.rows >= 20 {
            return None;
        }
        let top_hole = if g > 0 {
            (!board.data[(g - 1) as usize] & 0x3FF).trailing_zeros() as u8
        } else {
            10
        };
        let mut cap_rows = [0u16; 16];
        for i in 0..(cap_h as usize) {
            cap_rows[i] = board.data[(g as usize) + i] & 0x3FF;
        }
        Some(Self { piece, g_vis: g, top_hole, cap_h, cap_rows })
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
struct RootActKey {
    color_idx: u8,
    did_hold: bool,
    orient_r: u8,
    norm_i: i16,
    norm_j: i16,
}

impl RootActKey {
    #[inline]
    fn from_fp(fp: &FastPlace) -> Self {
        Self {
            color_idx: fp.color_idx,
            did_hold: fp.did_hold,
            orient_r: fp.tf.2 as u8,
            norm_i: fp.norm_i,
            norm_j: fp.norm_j,
        }
    }
}

/// Pack remaining queue slice `q[qc..6]` into a compact `u32` (4 bits per piece + len in top 4 bits)
/// so cross-step persistent DP TT keys are completely independent of absolute turn index!
#[inline]
fn pack_rem_q(q: &[u8]) -> u32 {
    let mut v = (q.len() as u32) << 28;
    for (i, &p) in q.iter().enumerate() {
        v |= ((p as u32) & 0xF) << (i * 4);
    }
    v
}

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct PersistDpKey {
    board: FastBoard,
    hold: Option<u8>,
    rem_q_pack: u32,
    rem_d: u8,
    z_rem: u8,
    rem_g: u16,
    bag_mask: u8,
}

#[derive(Clone, Copy)]
struct StepState {
    board: FastBoard,
    hold: Option<u8>,
    q6: [u8; 6],
    bag_mask: u8,
    r_true: u16,
    d_target: u8,
    z_budget: u8,
}

#[inline]
fn eval_bc4_exit(sm: &SpatialValueModel, board: &FastBoard, hold: Option<u8>, q_rem: &[u8], bag_mask: u8, rem_g: u16) -> i64 {
    let mut avail = 0u8;
    if let Some(h) = hold { avail |= 1u8 << h; }
    for &p in q_rem { avail |= 1u8 << p; }
    if avail == 0 { avail = bag_mask; }
    -sm.evaluate_board_with_bag(board, rem_g, hold, avail)
}

fn gen_single_piece(
    fst: &FastShapeTable,
    pgen: &mut FastPlaceGen,
    board: &FastBoard,
    piece: u8,
    geom_cache: Option<&mut HashMap<FactoredGeomKey, Vec<FastPlace>>>,
    geom_calls: &mut usize,
    geom_hits: &mut usize,
    out: &mut Vec<FastPlace>,
) {
    out.clear();
    if let Some(cache) = geom_cache {
        if let Some(gk) = FactoredGeomKey::from_board(board, piece) {
            if let Some(cached) = cache.get(&gk) {
                *geom_hits += 1;
                out.extend_from_slice(cached);
                return;
            }
            *geom_calls += 1;
            pgen.generate_for_state(fst, board, Some(piece), None, out);
            cache.insert(gk, out.clone());
            return;
        }
    }
    *geom_calls += 1;
    pgen.generate_for_state(fst, board, Some(piece), None, out);
}

// =========================================================================
// M1 (Fresh DP) & M2 (Persistent Full Multi-Exit DP TT + Direction-A Geom Cache)
// =========================================================================

struct DpStats {
    val: i64,
    best_fp: Option<FastPlace>,
    tt_hits: usize,
    tt_misses: usize,
    geom_calls: usize,
    geom_hits: usize,
    cpu_us: u64,
}

fn solve_turn_dp(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    st: &StepState,
    persist_tt: Option<&mut HashMap<PersistDpKey, i64>>,
    mut geom_cache: Option<&mut HashMap<FactoredGeomKey, Vec<FastPlace>>>,
) -> DpStats {
    let t0 = thread_cpu_us();
    let mut pgen = FastPlaceGen::new();
    let mut local_tt: HashMap<PersistDpKey, i64> = HashMap::new();
    let tt_ref = match persist_tt {
        Some(t) => t,
        None => &mut local_tt,
    };
    let mut tt_hits = 0usize;
    let mut tt_misses = 0usize;
    let mut geom_calls = 0usize;
    let mut geom_hits = 0usize;

    fn dfs(
        fst: &FastShapeTable,
        sm: &SpatialValueModel,
        st: &StepState,
        pgen: &mut FastPlaceGen,
        tt: &mut HashMap<PersistDpKey, i64>,
        geom_cache: &mut Option<&mut HashMap<FactoredGeomKey, Vec<FastPlace>>>,
        tt_hits: &mut usize,
        tt_misses: &mut usize,
        geom_calls: &mut usize,
        geom_hits: &mut usize,
        board: FastBoard,
        hold: Option<u8>,
        qc: usize,
        rem_d: u8,
        z_rem: u8,
        rem_g: u16,
    ) -> i64 {
        let q_rem = &st.q6[qc..6];
        let key = PersistDpKey {
            board,
            hold,
            rem_q_pack: pack_rem_q(q_rem),
            rem_d,
            z_rem,
            rem_g,
            bag_mask: st.bag_mask,
        };
        if let Some(&v) = tt.get(&key) {
            *tt_hits += 1;
            return v;
        }
        *tt_misses += 1;
        if rem_d == 0 {
            let v = eval_bc4_exit(sm, &board, hold, q_rem, st.bag_mask, rem_g);
            tt.insert(key, v);
            return v;
        }
        if qc >= 6 {
            tt.insert(key, NEG_INF);
            return NEG_INF;
        }
        let cur = st.q6[qc];
        let productive_only = z_rem == 0;
        let mut best = NEG_INF;
        let mut buf: Vec<FastPlace> = Vec::with_capacity(48);
        let mut arms: Vec<(u8, bool)> = vec![(cur, false)];
        if let Some(h) = hold {
            if h != cur { arms.push((h, true)); }
        }
        for (piece, did_hold) in arms {
            gen_single_piece(fst, pgen, &board, piece, geom_cache.as_deref_mut(), geom_calls, geom_hits, &mut buf);
            for &fp in &buf {
                let mut b2 = board;
                let o = &fst.shapes[piece as usize].orients[fp.tf.2 as usize];
                let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                if b2.rows >= 20 { continue; }
                if productive_only && ds == 0 { continue; }
                let new_rd = rem_d.saturating_sub(ds as u8);
                let new_z = if ds > 0 { z_rem } else { z_rem - 1 };
                let new_hold = if did_hold { Some(cur) } else { hold };
                let new_rg = rem_g.saturating_sub(ds as u16);
                let cv = dfs(fst, sm, st, pgen, tt, geom_cache, tt_hits, tt_misses, geom_calls, geom_hits, b2, new_hold, qc + 1, new_rd, new_z, new_rg);
                if cv > best { best = cv; }
            }
        }
        tt.insert(key, best);
        best
    }

    let cur = st.q6[0];
    let productive_only = st.z_budget == 0;
    let mut best_val = NEG_INF;
    let mut best_fp: Option<FastPlace> = None;
    let mut buf: Vec<FastPlace> = Vec::with_capacity(48);
    let mut arms: Vec<(u8, bool)> = vec![(cur, false)];
    if let Some(h) = st.hold {
        if h != cur { arms.push((h, true)); }
    }

    for (piece, did_hold) in arms {
        gen_single_piece(fst, &mut pgen, &st.board, piece, geom_cache.as_deref_mut(), &mut geom_calls, &mut geom_hits, &mut buf);
        for &fp in &buf {
            let mut fp_act = fp;
            fp_act.did_hold = did_hold;
            let mut b2 = st.board;
            let o = &fst.shapes[piece as usize].orients[fp.tf.2 as usize];
            let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
            if b2.rows >= 20 { continue; }
            if productive_only && ds == 0 { continue; }
            let new_rd = st.d_target.saturating_sub(ds as u8);
            let new_z = if ds > 0 { st.z_budget } else { st.z_budget - 1 };
            let new_hold = if did_hold { Some(cur) } else { st.hold };
            let new_rg = st.r_true.saturating_sub(ds as u16);
            let cv = dfs(fst, sm, st, &mut pgen, tt_ref, &mut geom_cache, &mut tt_hits, &mut tt_misses, &mut geom_calls, &mut geom_hits, b2, new_hold, 1, new_rd, new_z, new_rg);
            if cv > best_val {
                best_val = cv;
                best_fp = Some(fp_act);
            }
        }
    }

    DpStats {
        val: best_val,
        best_fp,
        tt_hits,
        tt_misses,
        geom_calls,
        geom_hits,
        cpu_us: thread_cpu_us().saturating_sub(t0),
    }
}

// =========================================================================
// Direction B_CrossStep: Persistent Cross-Step Transition Graph + Value TT
// =========================================================================

#[derive(Clone, Copy)]
struct CachedEdge {
    next_board: FastBoard,
    ds: u8,
    fp: FastPlace,
}

/// Persistent transition graph keyed by `(FastBoard, piece)` — completely independent of
/// `hold`, `qc`, `rem_d`, `z_rem`, and `rem_g`!
/// Reuses BOTH placement generation (via `geom_cache`) AND applied `place_and_sift` child boards
/// across consecutive turns `t -> t+1` (especially when `refill_n == 0` and horizon deepens!).
struct CrossStepGraphCache {
    geom_cache: HashMap<FactoredGeomKey, Vec<FastPlace>>,
    trans_edges: HashMap<(FastBoard, u8), Vec<CachedEdge>>,
    value_tt: HashMap<PersistDpKey, i64>,
    trans_hits: usize,
    trans_misses: usize,
}

impl CrossStepGraphCache {
    fn new() -> Self {
        Self {
            geom_cache: HashMap::new(),
            trans_edges: HashMap::new(),
            value_tt: HashMap::new(),
            trans_hits: 0,
            trans_misses: 0,
        }
    }

    fn approx_kib(&self) -> f64 {
        let g_b = self.geom_cache.len() * (std::mem::size_of::<FactoredGeomKey>() + 32 * std::mem::size_of::<FastPlace>());
        let e_cnt: usize = self.trans_edges.values().map(|v| v.len()).sum();
        let t_b = self.trans_edges.len() * (std::mem::size_of::<(FastBoard, u8)>() + 24) + e_cnt * std::mem::size_of::<CachedEdge>();
        let v_b = self.value_tt.len() * (std::mem::size_of::<PersistDpKey>() + 16);
        ((g_b + t_b + v_b) as f64) / 1024.0
    }
}

fn solve_turn_cross_step_graph(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    st: &StepState,
    gcache: &mut CrossStepGraphCache,
) -> (i64, Option<FastPlace>, usize, usize, u64) {
    let t0 = thread_cpu_us();
    let mut pgen = FastPlaceGen::new();
    let hits_before = gcache.trans_hits;
    let misses_before = gcache.trans_misses;

    fn get_or_build_edges<'a>(
        fst: &FastShapeTable,
        pgen: &mut FastPlaceGen,
        gcache: &'a mut CrossStepGraphCache,
        board: FastBoard,
        piece: u8,
    ) -> &'a [CachedEdge] {
        let tk = (board, piece);
        if gcache.trans_edges.contains_key(&tk) {
            gcache.trans_hits += 1;
            return gcache.trans_edges.get(&tk).unwrap().as_slice();
        }
        gcache.trans_misses += 1;
        let mut buf: Vec<FastPlace> = Vec::with_capacity(48);
        let mut gc = 0usize;
        let mut gh = 0usize;
        gen_single_piece(fst, pgen, &board, piece, Some(&mut gcache.geom_cache), &mut gc, &mut gh, &mut buf);
        let mut edges = Vec::with_capacity(buf.len());
        for &fp in &buf {
            let mut b2 = board;
            let o = &fst.shapes[piece as usize].orients[fp.tf.2 as usize];
            let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
            if b2.rows >= 20 { continue; }
            edges.push(CachedEdge { next_board: b2, ds: ds as u8, fp });
        }
        gcache.trans_edges.entry(tk).or_insert(edges).as_slice()
    }

    fn dfs(
        fst: &FastShapeTable,
        sm: &SpatialValueModel,
        st: &StepState,
        pgen: &mut FastPlaceGen,
        gcache: &mut CrossStepGraphCache,
        board: FastBoard,
        hold: Option<u8>,
        qc: usize,
        rem_d: u8,
        z_rem: u8,
        rem_g: u16,
    ) -> i64 {
        let q_rem = &st.q6[qc..6];
        let key = PersistDpKey {
            board,
            hold,
            rem_q_pack: pack_rem_q(q_rem),
            rem_d,
            z_rem,
            rem_g,
            bag_mask: st.bag_mask,
        };
        if let Some(&v) = gcache.value_tt.get(&key) {
            return v;
        }
        if rem_d == 0 {
            let v = eval_bc4_exit(sm, &board, hold, q_rem, st.bag_mask, rem_g);
            gcache.value_tt.insert(key, v);
            return v;
        }
        if qc >= 6 {
            gcache.value_tt.insert(key, NEG_INF);
            return NEG_INF;
        }
        let cur = st.q6[qc];
        let productive_only = z_rem == 0;
        let mut best = NEG_INF;
        let mut arms: Vec<(u8, bool)> = vec![(cur, false)];
        if let Some(h) = hold {
            if h != cur { arms.push((h, true)); }
        }
        for (piece, did_hold) in arms {
            // Clone edge slice cheaply (small Vec <= 40 items) so we can recurse mutably on gcache
            let edges: Vec<CachedEdge> = get_or_build_edges(fst, pgen, gcache, board, piece).to_vec();
            for ed in edges {
                if productive_only && ed.ds == 0 { continue; }
                let new_rd = rem_d.saturating_sub(ed.ds);
                let new_z = if ed.ds > 0 { z_rem } else { z_rem - 1 };
                let new_hold = if did_hold { Some(cur) } else { hold };
                let new_rg = rem_g.saturating_sub(ed.ds as u16);
                let cv = dfs(fst, sm, st, pgen, gcache, ed.next_board, new_hold, qc + 1, new_rd, new_z, new_rg);
                if cv > best { best = cv; }
            }
        }
        gcache.value_tt.insert(key, best);
        best
    }

    let cur = st.q6[0];
    let productive_only = st.z_budget == 0;
    let mut best_val = NEG_INF;
    let mut best_fp: Option<FastPlace> = None;
    let mut arms: Vec<(u8, bool)> = vec![(cur, false)];
    if let Some(h) = st.hold {
        if h != cur { arms.push((h, true)); }
    }
    for (piece, did_hold) in arms {
        let edges: Vec<CachedEdge> = get_or_build_edges(fst, &mut pgen, gcache, st.board, piece).to_vec();
        for ed in edges {
            if productive_only && ed.ds == 0 { continue; }
            let mut fp_act = ed.fp;
            fp_act.did_hold = did_hold;
            let new_rd = st.d_target.saturating_sub(ed.ds);
            let new_z = if ed.ds > 0 { st.z_budget } else { st.z_budget - 1 };
            let new_hold = if did_hold { Some(cur) } else { st.hold };
            let new_rg = st.r_true.saturating_sub(ed.ds as u16);
            let cv = dfs(fst, sm, st, &mut pgen, gcache, ed.next_board, new_hold, 1, new_rd, new_z, new_rg);
            if cv > best_val {
                best_val = cv;
                best_fp = Some(fp_act);
            }
        }
    }

    let cpu_us = thread_cpu_us().saturating_sub(t0);
    (best_val, best_fp, gcache.trans_hits - hits_before, gcache.trans_misses - misses_before, cpu_us)
}

#[derive(Deserialize)]
struct PanelCase {
    case_id: String,
    source_seed: u64,
    regime_target: String,
    captured: bool,
    prefix_inputs: Vec<Vec<String>>,
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let panel_path = args.get(1).map(|s| s.as_str()).unwrap_or("research/p1_shared/panel_v1_dev24.jsonl");
    let out_csv = args.get(2).map(|s| s.as_str()).unwrap_or("research/dir_b_graph/dir_b2_cross_step_results.csv");

    let t_wall = Instant::now();
    let fst = FastShapeTable::jstris_180();
    let shtb = jstris_180();
    let mut ffind = FinesseFinder::new();
    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();

    let fin = BufReader::new(File::open(panel_path).expect("open panel"));
    let mid_cases: Vec<PanelCase> = fin
        .lines()
        .filter_map(|l| {
            let s = l.ok()?;
            if s.trim().is_empty() { return None; }
            let pc: PanelCase = serde_json::from_str(&s).ok()?;
            if pc.captured && pc.regime_target == "midgame_continuous_refill" { Some(pc) } else { None }
        })
        .collect();

    if let Some(parent) = std::path::Path::new(out_csv).parent() {
        std::fs::create_dir_all(parent).expect("create dir");
    }
    let mut f_csv = BufWriter::new(File::create(out_csv).expect("create csv"));
    writeln!(
        f_csv,
        "case_id,regime,turn,g_vis,cap_h,r_true,prev_refill_n,feasible,m1_ms,m2_ms,b_ms,m2_tt_hits,m2_tt_misses,b_trans_hits,b_trans_misses,b_cache_kib"
    ).unwrap();

    // Test 3 rolling horizons under TRUE Official Jstris 9/3 continuous refill:
    let regimes: [(&str, u8, u8); 3] = [
        ("S1_roll_d2_z1", 2, 1),
        ("S2_roll_d2_z2", 2, 2),
        ("S3_roll_d3_z1", 3, 1),
    ];

    let mut tot_cpu_us = 0u64;
    let mut mismatches = 0usize;

    for &(reg_name, d_target, z_budget) in &regimes {
        let mut r_m1_all = 0u64;
        let mut r_m2_all = 0u64;
        let mut r_b_all = 0u64;
        let mut r_m1_r0 = 0u64;
        let mut r_m2_r0 = 0u64;
        let mut r_b_r0 = 0u64;
        let mut r_m1_rp = 0u64;
        let mut r_m2_rp = 0u64;
        let mut r_b_rp = 0u64;
        let mut n_turns = 0usize;
        let mut n_r0 = 0usize;
        let mut n_rp = 0usize;
        let mut n_feas = 0usize;
        let mut tot_m2_hits = 0usize;
        let mut tot_m2_miss = 0usize;
        let mut tot_b_thits = 0usize;
        let mut tot_b_tmiss = 0usize;
        let mut max_kib = 0.0f64;

        for pc in &mid_cases {
            // Reconstruct exact Stacker at midgame entry (with TRUE Official Jstris 9/3 continuous refill!)
            let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(pc.source_seed)));
            let mut tracker = BagTracker::new();
            let mut ds_tot = 0usize;
            for mv in &pc.prefix_inputs {
                if let Some(s) = st.snapshot() { let _ = tracker.observe(s.hold, &s.queue); }
                let mut inps: Vec<Input> = mv.iter().map(|s| str_to_input(s)).collect();
                inps.pop();
                st.run(inps);
                let (_, ds) = st.hard_drop();
                ds_tot += ds;
            }

            // Persistent cross-step caches for M2 and B (reset per trajectory, persisted across turns 0..12)
            let mut m2_tt: HashMap<PersistDpKey, i64> = HashMap::new();
            let mut m2_geom: HashMap<FactoredGeomKey, Vec<FastPlace>> = HashMap::new();
            let mut b_cache = CrossStepGraphCache::new();
            let mut prev_refill_n = 0usize;

            for turn in 0..ROLLOUT_TURNS {
                if st.is_top_out() || st.current_piece_type().is_none() || ds_tot >= 100 {
                    break;
                }
                let snap = match st.snapshot() { Some(s) => s, None => break };
                let bm = tracker.observe(snap.hold, &snap.queue);
                let g_vis = st.garbage_rows() as u16;
                let rem_g = 100usize.saturating_sub(ds_tot) as u16;
                let fb = FastBoard::from_basic_matrix(&snap.matrix, g_vis);
                if fb.rows >= 19 || g_vis < d_target as u16 {
                    break;
                }
                let mut q6 = [0u8; 6];
                for i in 0..6 { q6[i] = color_to_idx(snap.queue[i]) as u8; }
                let hold = snap.hold.map(|c| color_to_idx(c) as u8);

                let step_st = StepState {
                    board: fb,
                    hold,
                    q6,
                    bag_mask: bm,
                    r_true: rem_g,
                    d_target,
                    z_budget,
                };

                // Run M1, M2, B on the exact same real Stacker state!
                let s1 = solve_turn_dp(&fst, &sm, &step_st, None, None);
                let s2 = solve_turn_dp(&fst, &sm, &step_st, Some(&mut m2_tt), Some(&mut m2_geom));
                let (bv, bfp, b_th, b_tm, b_us) = solve_turn_cross_step_graph(&fst, &sm, &step_st, &mut b_cache);

                tot_cpu_us += s1.cpu_us + s2.cpu_us + b_us;

                let a1 = s1.best_fp.as_ref().map(RootActKey::from_fp);
                let a2 = s2.best_fp.as_ref().map(RootActKey::from_fp);
                let ab = bfp.as_ref().map(RootActKey::from_fp);
                if s1.val != s2.val || s1.val != bv || a1 != a2 || a1 != ab {
                    mismatches += 1;
                    eprintln!("MISMATCH on {} {} turn={}: M1={}/{:?} M2={}/{:?} B={}/{:?}", pc.case_id, reg_name, turn, s1.val, a1, s2.val, a2, bv, ab);
                }

                n_turns += 1;
                if a1.is_some() { n_feas += 1; }
                r_m1_all += s1.cpu_us;
                r_m2_all += s2.cpu_us;
                r_b_all += b_us;
                if turn > 0 {
                    if prev_refill_n == 0 {
                        n_r0 += 1;
                        r_m1_r0 += s1.cpu_us;
                        r_m2_r0 += s2.cpu_us;
                        r_b_r0 += b_us;
                    } else {
                        n_rp += 1;
                        r_m1_rp += s1.cpu_us;
                        r_m2_rp += s2.cpu_us;
                        r_b_rp += b_us;
                    }
                }
                tot_m2_hits += s2.tt_hits;
                tot_m2_miss += s2.tt_misses;
                tot_b_thits += b_th;
                tot_b_tmiss += b_tm;
                let kib = b_cache.approx_kib();
                if kib > max_kib { max_kib = kib; }

                writeln!(
                    f_csv,
                    "{},{},{},{},{},{},{},{},{:.3},{:.3},{:.3},{},{},{},{},{:.1}",
                    pc.case_id, reg_name, turn, g_vis, fb.rows.saturating_sub(fb.garbage_rows), rem_g,
                    prev_refill_n, u8::from(a1.is_some()),
                    (s1.cpu_us as f64) / 1000.0, (s2.cpu_us as f64) / 1000.0, (b_us as f64) / 1000.0,
                    s2.tt_hits, s2.tt_misses, b_th, b_tm, kib
                ).unwrap();

                // Advance REAL Stacker (with TRUE Official Jstris 9/3 continuous refill!)
                // Use best_fp if feasible, else 1-ply BC-4 greedy fallback to keep trajectory alive.
                let chosen_fp = match s1.best_fp {
                    Some(fp) => fp,
                    None => {
                        let mut pgen = FastPlaceGen::new();
                        let mut cands = Vec::new();
                        pgen.generate_for_state(&fst, &fb, Some(q6[0]), hold, &mut cands);
                        let mut best_g = NEG_INF;
                        let mut best_c = None;
                        for fp in cands {
                            let mut b2 = fb;
                            let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                            let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                            if b2.rows >= 20 { continue; }
                            let nh = if fp.did_hold { Some(q6[0]) } else { hold };
                            let sc = eval_bc4_exit(&sm, &b2, nh, &q6[1..6], bm, rem_g.saturating_sub(ds as u16));
                            if sc > best_g { best_g = sc; best_c = Some(fp); }
                        }
                        match best_c { Some(c) => c, None => break }
                    }
                };
                let sh_ref = shtb.shape(blockfish::ai::fast::idx_to_color(chosen_fp.color_idx as usize)).unwrap();
                let mut inps = match ffind.find(&snap.matrix, sh_ref, sh_ref.normalize(chosen_fp.tf)) {
                    Ok(seq) => seq,
                    Err(_) => break,
                };
                if chosen_fp.did_hold { inps.insert(0, Input::Hold); }
                let spawned_before = st.garbage_spawned();
                st.run(inps);
                let (_lines, ds) = st.hard_drop();
                ds_tot += ds;
                prev_refill_n = st.garbage_spawned().saturating_sub(spawned_before);
            }
        }

        let m2_hit_pct = 100.0 * (tot_m2_hits as f64) / ((tot_m2_hits + tot_m2_miss).max(1) as f64);
        let b_thit_pct = 100.0 * (tot_b_thits as f64) / ((tot_b_thits + tot_b_tmiss).max(1) as f64);
        println!(
            "REGIME {:14}: turns={} feas={} (r=0:{} r>0:{}) | ALL: M1={:7.1}ms M2={:7.1}ms B={:7.1}ms (B/M1={:.2}x B/M2={:.2}x) | r=0(B/M2={:.2}x) r>0(B/M2={:.2}x) | M2_TT_hit={:.1}% B_trans_hit={:.1}% max_kib={:.0}",
            reg_name, n_turns, n_feas, n_r0, n_rp,
            (r_m1_all as f64)/1000.0, (r_m2_all as f64)/1000.0, (r_b_all as f64)/1000.0,
            if r_b_all > 0 { (r_m1_all as f64)/(r_b_all as f64) } else { 0.0 },
            if r_b_all > 0 { (r_m2_all as f64)/(r_b_all as f64) } else { 0.0 },
            if r_b_r0 > 0 { (r_m2_r0 as f64)/(r_b_r0 as f64) } else { 0.0 },
            if r_b_rp > 0 { (r_m2_rp as f64)/(r_b_rp as f64) } else { 0.0 },
            m2_hit_pct, b_thit_pct, max_kib
        );
        let _ = (r_m1_r0, r_m1_rp);
    }

    f_csv.flush().unwrap();
    println!(
        "DONE Direction B2 Cross-Step Reuse: mismatches={} | Total Thread CPU={:.2}s ({:.4} CPU-h) | Wall={:.2}s | Peak RSS={} KiB",
        mismatches,
        (tot_cpu_us as f64) / 1e6,
        (tot_cpu_us as f64) / 3.6e9,
        t_wall.elapsed().as_secs_f64(),
        peak_rss_kib()
    );
    assert_eq!(mismatches, 0, "FATAL: equivalence mismatch!");
}
