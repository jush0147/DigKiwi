//! Phase 10 / E1: Numerical `rem_garbage` (`r`) Coupling & Cancellability Audit in Frozen BC-4 & FastAI
//!
//! Directly tests GPT-6 Pro Fifth Review §5 & §16.1 (E1) across 24 pre-selected snapshots:
//!   - 18 natural midgame snapshots (untouched seeds `620001..=620006`, 3 snapshots per game
//!     covering diverse `g_vis` in 3..=9, cap, hold, bag; generated via fast 5-ply legal play
//!     so total snapshot generation + audit stays well under 0.2 CPU hours).
//!   - 6 Oracle witness snapshots (`430004` and `500425` at `r = 75, 55, 35`), reported strictly
//!     separately from natural snapshots.
//!
//! For each snapshot, compares `r = 53` vs `r = 73` (both satisfy interior sufficient condition `r > D + 9 = 20`):
//!   1. Pure model `evaluate_board_with_bag` across all 1-ply children: checks `F(x,73) - F(x,53)` vs exact
//!      theoretical shift `round(100 * 1.6797075 * 20) = 3359 cp`.
//!   2. Full `FastAI_Formal` search (`H=10, B=36, W=16, cvar=+25`, continuous refill ON) with
//!      `decouple_crn_seed_from_r = true`: checks best-move match, top-10 candidate set/order match,
//!      max centered top-10 rating difference, and winner margin.
//!   3. Full `FastAI_Formal` search with `decouple_crn_seed_from_r = false` (current production engine):
//!      isolates flips caused purely by hashing `rem_g0` into `crn_seed`.

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
        BagTracker, BeamConfig, FastAI, GameContext, Snapshot, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use std::fs::File;
use std::io::{BufRead, BufReader};
use std::sync::Arc;
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";
const EXPECTED_SHIFT_20_CP: i64 = 3359; // round(100 * 1.6797075 * 20)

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

fn build_formal_cfg(sm: Arc<SpatialValueModel>, decouple_crn: bool) -> BeamConfig {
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
    cfg.decouple_crn_seed_from_r = decouple_crn;
    cfg
}

fn build_fast_capture_cfg(sm: Arc<SpatialValueModel>) -> BeamConfig {
    let mut cfg = build_formal_cfg(sm, false);
    cfg.root_pimc_worlds = 0; // fast 5-ply legal play to reach diverse natural midgame states quickly
    cfg
}

struct AuditSnap {
    source: &'static str,
    label: String,
    snap: Snapshot,
    g_vis: u16,
    cap_h: u8,
    bag_mask: u8,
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

fn capture_natural_snapshots(sm: Arc<SpatialValueModel>) -> Vec<AuditSnap> {
    let mut out = Vec::new();
    // 6 untouched seeds x 3 snapshots targeting diverse g_vis bands: low (3..5), mid (6..7), high (8..9)
    for seed in 620001..=620006u64 {
        let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
        let mut tracker = BagTracker::new();
        let mut ai = FastAI::new(build_fast_capture_cfg(Arc::clone(&sm)));
        let mut ds_tot = 0usize;
        let mut pcs = 0usize;
        let mut got_low = false;
        let mut got_mid = false;
        let mut got_high = false;

        while ds_tot < 100 && st.current_piece_type().is_some() && pcs < 220 {
            let snap = st.snapshot().unwrap();
            let bm = tracker.observe(snap.hold, &snap.queue);
            let rem_g = 100usize.saturating_sub(ds_tot) as u16;
            let g_vis = st.garbage_rows() as u16;
            if rem_g <= 80 && rem_g >= 25 {
                let fb = FastBoard::from_basic_matrix(&snap.matrix, g_vis);
                let cap_h = fb.rows.saturating_sub(fb.garbage_rows);
                let take = if !got_low && (3..=5).contains(&g_vis) {
                    got_low = true;
                    Some("lowG")
                } else if !got_mid && (6..=7).contains(&g_vis) && pcs >= 35 {
                    got_mid = true;
                    Some("midG")
                } else if !got_high && (8..=9).contains(&g_vis) && pcs >= 55 {
                    got_high = true;
                    Some("highG")
                } else {
                    None
                };
                if let Some(tag) = take {
                    out.push(AuditSnap {
                        source: "natural",
                        label: format!("nat_{}_{}_g{}", seed, tag, g_vis),
                        snap: snap.clone(),
                        g_vis,
                        cap_h,
                        bag_mask: bm,
                    });
                    if got_low && got_mid && got_high {
                        break;
                    }
                }
            }
            let ctx = GameContext {
                garbage_rows: Some(g_vis),
                remaining_garbage: Some(rem_g),
                next_bag_mask: Some(bm),
            };
            let mut mv = ai.search_with_ctx(&snap, ctx).unwrap().inputs;
            assert_eq!(mv.pop(), Some(Input::HD));
            st.run(mv);
            let (_, ds) = st.hard_drop();
            pcs += 1;
            ds_tot += ds;
        }
    }
    out
}

fn capture_oracle_snapshots() -> Vec<AuditSnap> {
    let mut out = Vec::new();
    let specs = [
        (430004u64, "research/wp_stage3c_info_decomp/witness_430004_161pcs.csv"),
        (500425u64, "research/wp_phase5_compat/witness_500425_160pcs.csv"),
    ];
    for (seed, path) in specs {
        let f = File::open(path).unwrap_or_else(|e| panic!("open {}: {}", path, e));
        let mut st = Stacker::new(Ruleset::jstris_180().into(), BSConfig::jstris_100l(Some(seed)));
        let mut tracker = BagTracker::new();
        let mut ds_tot = 0usize;
        let targets = [75u16, 55, 35];
        let mut ti = 0usize;
        for (li, line) in BufReader::new(f).lines().flatten().enumerate() {
            if li == 0 {
                continue;
            }
            let cols: Vec<&str> = line.split(',').collect();
            if cols.len() < 9 {
                continue;
            }
            let snap = st.snapshot().unwrap();
            let bm = tracker.observe(snap.hold, &snap.queue);
            let rem_g = 100usize.saturating_sub(ds_tot) as u16;
            let g_vis = st.garbage_rows() as u16;
            if ti < targets.len() && rem_g <= targets[ti] {
                let fb = FastBoard::from_basic_matrix(&snap.matrix, g_vis);
                let cap_h = fb.rows.saturating_sub(fb.garbage_rows);
                out.push(AuditSnap {
                    source: "oracle_disc",
                    label: format!("orc_{}_r{}_g{}", seed, rem_g, g_vis),
                    snap: snap.clone(),
                    g_vis,
                    cap_h,
                    bag_mask: bm,
                });
                ti += 1;
            }
            let mut toks: Vec<Input> = cols[3]
                .split_whitespace()
                .filter(|t| !t.is_empty())
                .map(parse_input)
                .collect();
            assert_eq!(toks.pop(), Some(Input::HD));
            st.run(toks);
            let (_, ds) = st.hard_drop();
            ds_tot += ds;
        }
    }
    out
}

#[inline]
fn fp_eq(a: FastPlace, b: FastPlace) -> u8 {
    u8::from(
        a.color_idx == b.color_idx
            && a.norm_i == b.norm_i
            && a.norm_j == b.norm_j
            && (a.tf.2 as u8) == (b.tf.2 as u8)
            && a.did_hold == b.did_hold,
    )
}

fn check_leaf_shift(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    s: &AuditSnap,
) -> (usize, i64, i64) {
    let fb = FastBoard::from_basic_matrix(&s.snap.matrix, s.g_vis);
    let cur = s.snap.queue.first().map(|&c| color_to_idx(c) as u8);
    let hold = s.snap.hold.map(|c| color_to_idx(c) as u8);
    let alt = if hold.is_some() {
        hold
    } else {
        s.snap.queue.get(1).map(|&c| color_to_idx(c) as u8)
    };
    let mut pgen = FastPlaceGen::new();
    let mut places = Vec::with_capacity(64);
    pgen.generate_for_state(fst, &fb, cur, alt, &mut places);
    let mut max_dev = 0i64;
    let mut min_diff = i64::MAX;
    let mut n_checked = 0usize;
    for &fp in &places {
        let mut b2 = fb;
        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (_l, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
        if b2.rows >= 20 {
            continue;
        }
        let v53 = sm.evaluate_board_with_bag(&b2, 53u16.saturating_sub(ds as u16), hold, s.bag_mask);
        let v73 = sm.evaluate_board_with_bag(&b2, 73u16.saturating_sub(ds as u16), hold, s.bag_mask);
        let diff = v73 - v53;
        let dev = (diff - EXPECTED_SHIFT_20_CP).abs();
        if dev > max_dev {
            max_dev = dev;
        }
        if diff < min_diff {
            min_diff = diff;
        }
        n_checked += 1;
    }
    (n_checked, max_dev, min_diff)
}

fn compare_top10(
    t53: &[(char, i16, i16, u8, bool, i64)],
    t73: &[(char, i16, i16, u8, bool, i64)],
) -> (u8, u8, i64, i64, i64) {
    let k = t53.len().min(t73.len());
    let mut order_eq = u8::from(t53.len() == t73.len());
    let mut set_eq = u8::from(t53.len() == t73.len());
    let mut max_centered_diff = 0i64;
    for i in 0..k {
        let a = t53[i];
        let b = t73[i];
        if (a.0, a.1, a.2, a.3, a.4) != (b.0, b.1, b.2, b.3, b.4) {
            order_eq = 0;
        }
        if let Some(m) = t73.iter().find(|x| (x.0, x.1, x.2, x.3, x.4) == (a.0, a.1, a.2, a.3, a.4)) {
            let d = ((m.5 - a.5) - EXPECTED_SHIFT_20_CP).abs();
            if d > max_centered_diff {
                max_centered_diff = d;
            }
        } else {
            set_eq = 0;
        }
    }
    let gap53 = if t53.len() >= 2 { t53[1].5 - t53[0].5 } else { 0 };
    let gap73 = if t73.len() >= 2 { t73[1].5 - t73[0].5 } else { 0 };
    (set_eq, order_eq, max_centered_diff, gap53, gap73)
}

fn main() {
    let t_wall = Instant::now();
    let t_cpu0 = thread_cpu_us();

    let mut sm = SpatialValueModel::load_from_file(BC4_PATH).expect("load BC-4");
    sm.prepare_fast();
    let sm_arc = Arc::new(sm);
    let fst = FastShapeTable::jstris_180();

    let mut snaps = capture_natural_snapshots(Arc::clone(&sm_arc));
    snaps.extend(capture_oracle_snapshots());

    let mut ai_dec = FastAI::new(build_formal_cfg(Arc::clone(&sm_arc), true));
    let mut ai_cpl = FastAI::new(build_formal_cfg(Arc::clone(&sm_arc), false));

    println!("TYPE,source,label,g_vis,cap_h,bag_cnt,leaf_n,leaf_max_dev_cp,dec_best_eq,dec_set_eq,dec_ord_eq,dec_max_diff_cp,dec_gap53,dec_gap73,dec_nodes53,dec_nodes73,cpl_best_eq,cpl_ord_eq,cpl_gap53,cpl_gap73");

    for s in &snaps {
        let (leaf_n, leaf_max_dev, _min_d) = check_leaf_shift(&fst, &sm_arc, s);

        let ctx53 = GameContext {
            garbage_rows: Some(s.g_vis),
            remaining_garbage: Some(53),
            next_bag_mask: Some(s.bag_mask),
        };
        let ctx73 = GameContext {
            garbage_rows: Some(s.g_vis),
            remaining_garbage: Some(73),
            next_bag_mask: Some(s.bag_mask),
        };

        // Decoupled CRN seed (r=53 vs r=73)
        let r53d = ai_dec.search_with_ctx(&s.snap, ctx53).unwrap();
        let top53d = ai_dec.last_top_candidates().to_vec();
        let r73d = ai_dec.search_with_ctx(&s.snap, ctx73).unwrap();
        let top73d = ai_dec.last_top_candidates().to_vec();
        let dec_best_eq = fp_eq(r53d.best_place, r73d.best_place);
        let (dec_set_eq, dec_ord_eq, dec_max_diff, dec_gap53, dec_gap73) = compare_top10(&top53d, &top73d);

        // Coupled CRN seed (current production engine, r=53 vs r=73)
        let r53c = ai_cpl.search_with_ctx(&s.snap, ctx53).unwrap();
        let top53c = ai_cpl.last_top_candidates().to_vec();
        let r73c = ai_cpl.search_with_ctx(&s.snap, ctx73).unwrap();
        let top73c = ai_cpl.last_top_candidates().to_vec();
        let cpl_best_eq = fp_eq(r53c.best_place, r73c.best_place);
        let (_cpl_set_eq, cpl_ord_eq, _cpl_max_diff, cpl_gap53, cpl_gap73) = compare_top10(&top53c, &top73c);

        println!(
            "ROW,{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{}",
            s.source, s.label, s.g_vis, s.cap_h, s.bag_mask.count_ones(),
            leaf_n, leaf_max_dev,
            dec_best_eq, dec_set_eq, dec_ord_eq, dec_max_diff, dec_gap53, dec_gap73,
            r53d.nodes_evaluated, r73d.nodes_evaluated,
            cpl_best_eq, cpl_ord_eq, cpl_gap53, cpl_gap73
        );
    }

    let cpu_s = (thread_cpu_us().saturating_sub(t_cpu0) as f64) / 1e6;
    let wall_s = t_wall.elapsed().as_secs_f64();
    eprintln!("E1 DONE: {} snapshots | cpu={:.2}s wall={:.2}s", snaps.len(), cpu_s, wall_s);
}
