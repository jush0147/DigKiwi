//! Neon Direction B Minimal Falsifiable Experiment: Parameterized Multi-Exit Search Graph
//!
//! Directly implements Sixth Followup Review §8-B:
//!   Tests whether building a shared, factored multi-exit legal search DAG ONCE (`T_build`)
//!   and re-evaluating multiple genuinely different terminal objectives `F_1..F_4` (`T_eval(F_j)`)
//!   beats BOTH:
//!     - `M1`: Standard top-down DP with full-state TT rebuilt per query `F_j` (`T_solve_M1`)
//!     - `M2`: Same DP + Direction-A factored single-piece geometry cache `(piece, g_vis, top_hole, cap)`
//!             persisted across queries `F_j` (`T_solve_M2`, isolating A's geometry savings from B's graph savings!)
//!
//! Regimes evaluated on all 12 natural Official Jstris 100L midgame entries (`panel_v1_dev24.jsonl`,
//! `g_vis = 6`, `cap_h ∈ {1,2,3}`, non-empty Hold, `r_true ∈ [81,97] >= 15` supply buffer):
//!   - `R1_d3_z0`: deterministic known prefix, 3 digs, `z = 0` (0 reveals)
//!   - `R2_d3_z1`: deterministic known prefix, 3 digs, `z = 1` (0 reveals)
//!   - `R3_d3_z1_1rev`: 3 digs, `z = 1`, with 1 legal piece reveal `e_1` after Lock 1
//!                      (exact alternating `MAX (lock 1) -> CHANCE E_{e_1} -> MAX (locks 2..4)`,
//!                      where `e_1` updates `bag_mask` / `avail_mask` at exits AND tests Step t->t+1 subgraph reuse)
//!   - `R4_d6_z1_1rev`: 6 digs, `z = 1`, with 1 legal piece reveal `e_1` playable on Lock 7
//!                      (exact alternating `MAX (lock 1) -> CHANCE E_{e_1} -> MAX (locks 2..7)`)
//!
//! Hard invariants:
//!   - `val_M1(F_j) == val_M2(F_j) == val_B(F_j)` and identical optimal root action for EVERY `(entry, regime, F_j)`.
//!   - Measures root-flip rate across `F_1..F_4`, exit convergence ratio, unique geom calls,
//!     control nodes/edges, graph bytes, Peak RSS, and `T_build + sum T_eval` vs `sum T_solve` for `M = 1, 2, 4`.

use blockfish::ai::{
    fast::{FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
    SpatialValueModel,
};
use serde::Deserialize;
use std::collections::HashMap;
use std::fs::File;
use std::io::{BufRead, BufReader, BufWriter, Write};
use std::time::Instant;

const BC4_PATH: &str = "models/spatial_bc4.txt";
const NEG_INF: i64 = i64::MIN / 4;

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

fn char_to_piece_idx(c: char) -> Option<u8> {
    match c {
        'I' => Some(0),
        'O' => Some(1),
        'T' => Some(2),
        'S' => Some(3),
        'Z' => Some(4),
        'J' => Some(5),
        'L' => Some(6),
        _ => None,
    }
}

fn update_bag_mask_reveal(mut bm: u8, revealed_p: u8) -> u8 {
    let bit = 1u8 << revealed_p;
    if (bm & bit) != 0 {
        bm &= !bit;
        if bm == 0 {
            bm = 0x7F;
        }
    } else {
        bm = 0x7F & !bit;
    }
    bm
}

// =========================================================================
// Factored Geometry Cache Key (Direction A / §5.1 exact single-piece key)
// =========================================================================

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct FactoredGeomKey {
    piece: u8,
    g_vis: u8,
    top_hole: u8,
    cap_h: u8,
    cap_rows: [u16; 16], // cap rows above g_vis (rows g_vis .. rows)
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
        Some(Self {
            piece,
            g_vis: g,
            top_hole,
            cap_h,
            cap_rows,
        })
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

/// Generate single-piece placements using `FastPlaceGen`, optionally backed by a factored geometry cache.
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
// Four Genuinely Distinct Terminal Objectives F_1..F_4 (higher = better)
// =========================================================================

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct ExitState {
    board: FastBoard,
    hold: Option<u8>,
    z_rem: u8,
    rem_g: u16,
    avail_mask: u8,
}

fn eval_terminal(sm: &SpatialValueModel, obj_id: usize, ex: &ExitState) -> i64 {
    let g = ex.board.garbage_rows as usize;
    let cap_h = ex.board.rows.saturating_sub(ex.board.garbage_rows) as i64;
    let mut cap_cells = 0i64;
    for r in g..(ex.board.rows as usize) {
        cap_cells += (ex.board.data[r] & 0x3FF).count_ones() as i64;
    }
    match obj_id {
        // F1: Real frozen BC-4 spatial value (negated so higher = better)
        0 => -sm.evaluate_board_with_bag(&ex.board, ex.rem_g, ex.hold, ex.avail_mask),
        // F2: Clean flat exit (minimize cap height & residual cap cells)
        1 => -cap_h * 1000 - cap_cells * 100 + (ex.z_rem as i64) * 500,
        // F3: Tight budget preservation + I/T Hold synergy
        2 => {
            let hold_bonus = match ex.hold {
                Some(0) | Some(2) => 2000, // I or T
                _ => 0,
            };
            (ex.z_rem as i64) * 10_000 + hold_bonus - cap_h * 200 - cap_cells * 20
        }
        // F4: Next-hole readiness (uncovered top garbage hole + low bumpiness)
        _ => {
            let mut cover = 0i64;
            if g > 0 {
                let h = (!ex.board.data[g - 1] & 0x3FF).trailing_zeros() as usize;
                for r in g..(ex.board.rows as usize) {
                    if (ex.board.data[r] & (1u16 << h)) != 0 {
                        cover += 1;
                    }
                }
            }
            let ch = ex.board.col_heights();
            let mut bump = 0i64;
            for c in 0..9 {
                bump += ((ch[c] as i64) - (ch[c + 1] as i64)).abs();
            }
            -cover * 5000 - bump * 200 + (ex.z_rem as i64) * 1000 - cap_h * 100
        }
    }
}

// =========================================================================
// Problem Spec & Control State Key
// =========================================================================

struct SearchProblem {
    b0: FastBoard,
    hold0: Option<u8>,
    q6: [u8; 6],
    bag_mask0: u8,
    r_true0: u16,
    d_target: u8,
    z_budget: u8,
    use_reveal: bool,
    reveal_choices: Vec<u8>,
}

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct CtrlKey {
    board: FastBoard,
    hold: Option<u8>,
    qc: u8,
    d_done: u8,
    z_rem: u8,
    rev_e1: u8, // 255 = before reveal, 0..7 = revealed piece e_1
}

impl SearchProblem {
    #[inline]
    fn queue_piece(&self, qc: u8, rev_e1: u8) -> Option<u8> {
        let idx = qc as usize;
        if idx < 6 {
            Some(self.q6[idx])
        } else if idx == 6 && rev_e1 < 7 {
            Some(rev_e1)
        } else {
            None
        }
    }

    #[inline]
    fn make_exit(&self, k: &CtrlKey) -> ExitState {
        let bm = if k.rev_e1 < 7 {
            update_bag_mask_reveal(self.bag_mask0, k.rev_e1)
        } else {
            self.bag_mask0
        };
        let mut avail = 0u8;
        if let Some(h) = k.hold {
            avail |= 1u8 << h;
        }
        for i in (k.qc as usize)..6 {
            avail |= 1u8 << self.q6[i];
        }
        if k.rev_e1 < 7 && (k.qc as usize) <= 6 {
            avail |= 1u8 << k.rev_e1;
        }
        if avail == 0 {
            avail = bm;
        }
        ExitState {
            board: k.board,
            hold: k.hold,
            z_rem: k.z_rem,
            rem_g: self.r_true0.saturating_sub(k.d_done as u16),
            avail_mask: avail,
        }
    }
}

// =========================================================================
// Baselines M1 (Persistent TT per query) & M2 (TT + Direction-A Geom Cache)
// =========================================================================

fn solve_dp_query(
    fst: &FastShapeTable,
    sm: &SpatialValueModel,
    prob: &SearchProblem,
    obj_id: usize,
    mut geom_cache: Option<&mut HashMap<FactoredGeomKey, Vec<FastPlace>>>,
) -> (i64, Option<RootActKey>, usize, usize, usize, u64) {
    let t0 = thread_cpu_us();
    let mut pgen = FastPlaceGen::new();
    let mut tt: HashMap<CtrlKey, i64> = HashMap::new();
    let mut geom_calls = 0usize;
    let mut geom_hits = 0usize;
    let mut ctrl_visits = 0usize;

    fn dfs(
        fst: &FastShapeTable,
        sm: &SpatialValueModel,
        prob: &SearchProblem,
        obj_id: usize,
        pgen: &mut FastPlaceGen,
        tt: &mut HashMap<CtrlKey, i64>,
        geom_cache: &mut Option<&mut HashMap<FactoredGeomKey, Vec<FastPlace>>>,
        geom_calls: &mut usize,
        geom_hits: &mut usize,
        ctrl_visits: &mut usize,
        k: CtrlKey,
    ) -> i64 {
        if let Some(&v) = tt.get(&k) {
            return v;
        }
        *ctrl_visits += 1;
        if k.d_done >= prob.d_target {
            let ex = prob.make_exit(&k);
            let val = eval_terminal(sm, obj_id, &ex);
            tt.insert(k, val);
            return val;
        }
        let cur = match prob.queue_piece(k.qc, k.rev_e1) {
            Some(p) => p,
            None => {
                tt.insert(k, NEG_INF);
                return NEG_INF;
            }
        };
        let productive_only = k.z_rem == 0;
        let mut best = NEG_INF;
        let mut buf: Vec<FastPlace> = Vec::with_capacity(48);

        let mut arms: Vec<(u8, bool)> = Vec::with_capacity(2);
        arms.push((cur, false));
        if let Some(h) = k.hold {
            if h != cur {
                arms.push((h, true));
            }
        }

        for (piece, did_hold) in arms {
            gen_single_piece(
                fst,
                pgen,
                &k.board,
                piece,
                geom_cache.as_deref_mut(),
                geom_calls,
                geom_hits,
                &mut buf,
            );
            for &fp in &buf {
                let mut b2 = k.board;
                let o = &fst.shapes[piece as usize].orients[fp.tf.2 as usize];
                let (_lines, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                if b2.rows >= 20 {
                    continue;
                }
                if productive_only && ds == 0 {
                    continue;
                }
                let new_d = k.d_done + (ds as u8);
                let new_z = if ds > 0 { k.z_rem } else { k.z_rem - 1 };
                let new_hold = if did_hold { Some(cur) } else { k.hold };
                let next_qc = k.qc + 1;

                let child_val = if prob.use_reveal && k.qc == 0 && k.rev_e1 == 255 {
                    // Exact legal chance node after Lock 1: average over `reveal_choices`
                    let mut sum: i128 = 0;
                    let mut any_infeas = false;
                    for &e1 in &prob.reveal_choices {
                        let ck = CtrlKey {
                            board: b2,
                            hold: new_hold,
                            qc: next_qc,
                            d_done: new_d,
                            z_rem: new_z,
                            rev_e1: e1,
                        };
                        let cv = dfs(fst, sm, prob, obj_id, pgen, tt, geom_cache, geom_calls, geom_hits, ctrl_visits, ck);
                        if cv <= NEG_INF / 2 {
                            any_infeas = true;
                            break;
                        }
                        sum += cv as i128;
                    }
                    if any_infeas {
                        NEG_INF
                    } else {
                        (sum / (prob.reveal_choices.len() as i128)) as i64
                    }
                } else {
                    let ck = CtrlKey {
                        board: b2,
                        hold: new_hold,
                        qc: next_qc,
                        d_done: new_d,
                        z_rem: new_z,
                        rev_e1: k.rev_e1,
                    };
                    dfs(fst, sm, prob, obj_id, pgen, tt, geom_cache, geom_calls, geom_hits, ctrl_visits, ck)
                };
                if child_val > best {
                    best = child_val;
                }
            }
        }
        tt.insert(k, best);
        best
    }

    // Root expansion (so we also return exact best_root_action!)
    let root = CtrlKey {
        board: prob.b0,
        hold: prob.hold0,
        qc: 0,
        d_done: 0,
        z_rem: prob.z_budget,
        rev_e1: 255,
    };
    let cur = prob.q6[0];
    let productive_only = prob.z_budget == 0;
    let mut best_val = NEG_INF;
    let mut best_act: Option<RootActKey> = None;
    let mut buf: Vec<FastPlace> = Vec::with_capacity(48);
    let mut arms: Vec<(u8, bool)> = vec![(cur, false)];
    if let Some(h) = prob.hold0 {
        if h != cur {
            arms.push((h, true));
        }
    }
    ctrl_visits += 1;

    for (piece, did_hold) in arms {
        gen_single_piece(
            fst,
            &mut pgen,
            &root.board,
            piece,
            geom_cache.as_deref_mut(),
            &mut geom_calls,
            &mut geom_hits,
            &mut buf,
        );
        for &fp in &buf {
            let mut fp_act = fp;
            fp_act.did_hold = did_hold;
            let mut b2 = root.board;
            let o = &fst.shapes[piece as usize].orients[fp.tf.2 as usize];
            let (_lines, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
            if b2.rows >= 20 {
                continue;
            }
            if productive_only && ds == 0 {
                continue;
            }
            let new_d = ds as u8;
            let new_z = if ds > 0 { prob.z_budget } else { prob.z_budget - 1 };
            let new_hold = if did_hold { Some(cur) } else { prob.hold0 };

            let child_val = if prob.use_reveal {
                let mut sum: i128 = 0;
                let mut any_infeas = false;
                for &e1 in &prob.reveal_choices {
                    let ck = CtrlKey {
                        board: b2,
                        hold: new_hold,
                        qc: 1,
                        d_done: new_d,
                        z_rem: new_z,
                        rev_e1: e1,
                    };
                    let cv = dfs(fst, sm, prob, obj_id, &mut pgen, &mut tt, &mut geom_cache, &mut geom_calls, &mut geom_hits, &mut ctrl_visits, ck);
                    if cv <= NEG_INF / 2 {
                        any_infeas = true;
                        break;
                    }
                    sum += cv as i128;
                }
                if any_infeas { NEG_INF } else { (sum / (prob.reveal_choices.len() as i128)) as i64 }
            } else {
                let ck = CtrlKey {
                    board: b2,
                    hold: new_hold,
                    qc: 1,
                    d_done: new_d,
                    z_rem: new_z,
                    rev_e1: 255,
                };
                dfs(fst, sm, prob, obj_id, &mut pgen, &mut tt, &mut geom_cache, &mut geom_calls, &mut geom_hits, &mut ctrl_visits, ck)
            };
            if child_val > best_val {
                best_val = child_val;
                best_act = Some(RootActKey::from_fp(&fp_act));
            }
        }
    }

    let cpu_us = thread_cpu_us().saturating_sub(t0);
    (best_val, best_act, geom_calls, geom_hits, ctrl_visits, cpu_us)
}

// =========================================================================
// Direction B: Shared Parameterized Multi-Exit Legal DAG
// =========================================================================

enum DagNode {
    Exit(usize),                     // index into `exits`
    Max(Vec<usize>),                 // child node IDs
    Chance(Vec<usize>),              // equal-weight reveal child node IDs
}

struct SharedMultiExitGraph {
    nodes: Vec<DagNode>,             // post-order topological: children ALWAYS have lower ID than parent!
    exits: Vec<ExitState>,
    root_edges: Vec<(RootActKey, usize)>,
    geom_calls: usize,
    geom_hits: usize,
    total_edges: usize,
    total_exit_hits: usize,
    build_cpu_us: u64,
}

impl SharedMultiExitGraph {
    fn build(fst: &FastShapeTable, prob: &SearchProblem) -> Self {
        let t0 = thread_cpu_us();
        let mut pgen = FastPlaceGen::new();
        let mut geom_cache: HashMap<FactoredGeomKey, Vec<FastPlace>> = HashMap::new();
        let mut node_map: HashMap<CtrlKey, usize> = HashMap::new();
        let mut exit_map: HashMap<ExitState, usize> = HashMap::new();
        let mut nodes: Vec<DagNode> = Vec::new();
        let mut exits: Vec<ExitState> = Vec::new();
        let mut geom_calls = 0usize;
        let mut geom_hits = 0usize;
        let mut total_edges = 0usize;
        let mut total_exit_hits = 0usize;

        fn build_dfs(
            fst: &FastShapeTable,
            prob: &SearchProblem,
            pgen: &mut FastPlaceGen,
            geom_cache: &mut HashMap<FactoredGeomKey, Vec<FastPlace>>,
            node_map: &mut HashMap<CtrlKey, usize>,
            exit_map: &mut HashMap<ExitState, usize>,
            nodes: &mut Vec<DagNode>,
            exits: &mut Vec<ExitState>,
            geom_calls: &mut usize,
            geom_hits: &mut usize,
            total_edges: &mut usize,
            total_exit_hits: &mut usize,
            k: CtrlKey,
        ) -> Option<usize> {
            if let Some(&id) = node_map.get(&k) {
                if matches!(nodes[id], DagNode::Exit(_)) {
                    *total_exit_hits += 1;
                }
                return Some(id);
            }
            if k.d_done >= prob.d_target {
                let ex = prob.make_exit(&k);
                *total_exit_hits += 1;
                let ex_id = match exit_map.get(&ex) {
                    Some(&eid) => eid,
                    None => {
                        let eid = exits.len();
                        exits.push(ex);
                        exit_map.insert(ex, eid);
                        eid
                    }
                };
                let nid = nodes.len();
                nodes.push(DagNode::Exit(ex_id));
                node_map.insert(k, nid);
                return Some(nid);
            }
            let cur = prob.queue_piece(k.qc, k.rev_e1)?;
            let productive_only = k.z_rem == 0;
            let mut children: Vec<usize> = Vec::new();
            let mut buf: Vec<FastPlace> = Vec::with_capacity(48);
            let mut arms: Vec<(u8, bool)> = vec![(cur, false)];
            if let Some(h) = k.hold {
                if h != cur {
                    arms.push((h, true));
                }
            }
            for (piece, did_hold) in arms {
                gen_single_piece(fst, pgen, &k.board, piece, Some(geom_cache), geom_calls, geom_hits, &mut buf);
                for &fp in &buf {
                    let mut b2 = k.board;
                    let o = &fst.shapes[piece as usize].orients[fp.tf.2 as usize];
                    let (_lines, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                    if b2.rows >= 20 { continue; }
                    if productive_only && ds == 0 { continue; }
                    let new_d = k.d_done + (ds as u8);
                    let new_z = if ds > 0 { k.z_rem } else { k.z_rem - 1 };
                    let new_hold = if did_hold { Some(cur) } else { k.hold };
                    let next_qc = k.qc + 1;
                    let ck = CtrlKey { board: b2, hold: new_hold, qc: next_qc, d_done: new_d, z_rem: new_z, rev_e1: k.rev_e1 };
                    if let Some(cid) = build_dfs(fst, prob, pgen, geom_cache, node_map, exit_map, nodes, exits, geom_calls, geom_hits, total_edges, total_exit_hits, ck) {
                        children.push(cid);
                    }
                }
            }
            if children.is_empty() {
                return None;
            }
            *total_edges += children.len();
            let nid = nodes.len();
            nodes.push(DagNode::Max(children));
            node_map.insert(k, nid);
            Some(nid)
        }

        // Root expansion
        let cur = prob.q6[0];
        let productive_only = prob.z_budget == 0;
        let mut root_edges: Vec<(RootActKey, usize)> = Vec::new();
        let mut buf: Vec<FastPlace> = Vec::with_capacity(48);
        let mut arms: Vec<(u8, bool)> = vec![(cur, false)];
        if let Some(h) = prob.hold0 {
            if h != cur { arms.push((h, true)); }
        }
        for (piece, did_hold) in arms {
            gen_single_piece(fst, &mut pgen, &prob.b0, piece, Some(&mut geom_cache), &mut geom_calls, &mut geom_hits, &mut buf);
            for &fp in &buf {
                let mut fp_act = fp;
                fp_act.did_hold = did_hold;
                let mut b2 = prob.b0;
                let o = &fst.shapes[piece as usize].orients[fp.tf.2 as usize];
                let (_lines, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                if b2.rows >= 20 { continue; }
                if productive_only && ds == 0 { continue; }
                let new_d = ds as u8;
                let new_z = if ds > 0 { prob.z_budget } else { prob.z_budget - 1 };
                let new_hold = if did_hold { Some(cur) } else { prob.hold0 };

                if prob.use_reveal {
                    let mut rev_children = Vec::with_capacity(prob.reveal_choices.len());
                    let mut all_ok = true;
                    for &e1 in &prob.reveal_choices {
                        let ck = CtrlKey { board: b2, hold: new_hold, qc: 1, d_done: new_d, z_rem: new_z, rev_e1: e1 };
                        match build_dfs(fst, prob, &mut pgen, &mut geom_cache, &mut node_map, &mut exit_map, &mut nodes, &mut exits, &mut geom_calls, &mut geom_hits, &mut total_edges, &mut total_exit_hits, ck) {
                            Some(cid) => rev_children.push(cid),
                            None => { all_ok = false; break; }
                        }
                    }
                    if all_ok {
                        total_edges += rev_children.len();
                        let cid = nodes.len();
                        nodes.push(DagNode::Chance(rev_children));
                        root_edges.push((RootActKey::from_fp(&fp_act), cid));
                    }
                } else {
                    let ck = CtrlKey { board: b2, hold: new_hold, qc: 1, d_done: new_d, z_rem: new_z, rev_e1: 255 };
                    if let Some(cid) = build_dfs(fst, prob, &mut pgen, &mut geom_cache, &mut node_map, &mut exit_map, &mut nodes, &mut exits, &mut geom_calls, &mut geom_hits, &mut total_edges, &mut total_exit_hits, ck) {
                        root_edges.push((RootActKey::from_fp(&fp_act), cid));
                    }
                }
            }
        }
        total_edges += root_edges.len();
        let build_cpu_us = thread_cpu_us().saturating_sub(t0);
        Self {
            nodes,
            exits,
            root_edges,
            geom_calls,
            geom_hits,
            total_edges,
            total_exit_hits,
            build_cpu_us,
        }
    }

    fn evaluate(&self, sm: &SpatialValueModel, obj_id: usize) -> (i64, Option<RootActKey>, u64) {
        let t0 = thread_cpu_us();
        if self.root_edges.is_empty() {
            return (NEG_INF, None, thread_cpu_us().saturating_sub(t0));
        }
        let mut exit_vals: Vec<i64> = Vec::with_capacity(self.exits.len());
        for ex in &self.exits {
            exit_vals.push(eval_terminal(sm, obj_id, ex));
        }
        let mut node_vals: Vec<i64> = vec![NEG_INF; self.nodes.len()];
        for (nid, node) in self.nodes.iter().enumerate() {
            let v = match node {
                DagNode::Exit(eid) => exit_vals[*eid],
                DagNode::Max(ch) => {
                    let mut m = NEG_INF;
                    for &c in ch {
                        if node_vals[c] > m { m = node_vals[c]; }
                    }
                    m
                }
                DagNode::Chance(ch) => {
                    let mut s: i128 = 0;
                    for &c in ch { s += node_vals[c] as i128; }
                    (s / (ch.len() as i128)) as i64
                }
            };
            node_vals[nid] = v;
        }
        let mut best_v = NEG_INF;
        let mut best_a: Option<RootActKey> = None;
        for &(act, cid) in &self.root_edges {
            if node_vals[cid] > best_v {
                best_v = node_vals[cid];
                best_a = Some(act);
            }
        }
        (best_v, best_a, thread_cpu_us().saturating_sub(t0))
    }

    fn approx_bytes(&self) -> usize {
        self.nodes.len() * std::mem::size_of::<DagNode>()
            + self.total_edges * std::mem::size_of::<usize>()
            + self.exits.len() * std::mem::size_of::<ExitState>()
            + self.root_edges.len() * std::mem::size_of::<(RootActKey, usize)>()
    }
}

// =========================================================================
// Panel Deserialization & Main Benchmark Driver
// =========================================================================

#[derive(Deserialize)]
struct EntryObs {
    board_rows_bottom_up: Vec<String>,
    g_vis: u8,
    cap_h: u8,
    current: String,
    hold: Option<String>,
    next_5: Vec<String>,
    bag_mask: u8,
    r_true: u16,
}

#[derive(Deserialize)]
struct PanelCase {
    case_id: String,
    regime_target: String,
    captured: bool,
    entry: Option<EntryObs>,
}

fn board_from_rows(rows: &[String], g: u8) -> FastBoard {
    let mut b = FastBoard::empty();
    for (r, s) in rows.iter().enumerate() {
        if r >= 24 { break; }
        let mut mask = 0u16;
        for (c, ch) in s.chars().take(10).enumerate() {
            if ch != '.' && ch != ' ' { mask |= 1u16 << c; }
        }
        b.data[r] = 0xFC00 | mask;
    }
    b.rows = rows.len().min(24) as u8;
    b.garbage_rows = g;
    b
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let panel_path = args.get(1).map(|s| s.as_str()).unwrap_or("research/p1_shared/panel_v1_dev24.jsonl");
    let out_csv = args.get(2).map(|s| s.as_str()).unwrap_or("research/dir_b_graph/dir_b_results.csv");

    let t_wall = Instant::now();
    let fst = FastShapeTable::jstris_180();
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
        std::fs::create_dir_all(parent).expect("create out dir");
    }
    let mut f_csv = BufWriter::new(File::create(out_csv).expect("create csv"));
    writeln!(
        f_csv,
        "case_id,regime,g,cap_h,n_rev,feasible,distinct_roots_4obj,ctrl_nodes,ctrl_edges,n_exits,exit_conv_ratio,graph_kib,m1_geom_4q,m2_geom_4q,b_geom,t_build_ms,t_eval_4q_ms,t_b_total_1q_ms,t_b_total_2q_ms,t_b_total_4q_ms,t_m1_1q_ms,t_m1_2q_ms,t_m1_4q_ms,t_m2_1q_ms,t_m2_2q_ms,t_m2_4q_ms"
    ).unwrap();

    // 5 Regimes spanning z=1, z=2, and 1 legal reveal:
    let regimes: [(&str, u8, u8, bool); 5] = [
        ("R1_d2_z1", 2, 1, false),
        ("R2_d3_z1", 3, 1, false),
        ("R3_d2_z2", 2, 2, false),
        ("R4_d3_z2", 3, 2, false),
        ("R5_d3_z1_1rev", 3, 1, true),
    ];

    let mut tot_cpu_us = 0u64;
    let mut mismatch_count = 0usize;

    for &(reg_name, d_target, z_budget, use_reveal) in &regimes {
        let mut reg_m1_1 = 0u64;
        let mut reg_m1_2 = 0u64;
        let mut reg_m1_4 = 0u64;
        let mut reg_m2_1 = 0u64;
        let mut reg_m2_2 = 0u64;
        let mut reg_m2_4 = 0u64;
        let mut reg_b_build = 0u64;
        let mut reg_b_eval1 = 0u64;
        let mut reg_b_eval2 = 0u64;
        let mut reg_b_eval4 = 0u64;
        let mut reg_flips = 0usize;
        let mut reg_feas = 0usize;
        let mut reg_nodes = 0usize;
        let mut reg_exits = 0usize;
        let mut reg_kib_max = 0.0f64;

        for pc in &mid_cases {
            let e = pc.entry.as_ref().unwrap();
            let b0 = board_from_rows(&e.board_rows_bottom_up, e.g_vis);
            let hold0 = e.hold.as_deref().and_then(|s| s.chars().next()).and_then(char_to_piece_idx);
            let mut q6 = [0u8; 6];
            q6[0] = char_to_piece_idx(e.current.chars().next().unwrap()).unwrap();
            for i in 0..5 {
                q6[i + 1] = char_to_piece_idx(e.next_5[i].chars().next().unwrap()).unwrap();
            }
            let bm = if e.bag_mask == 0 { 0x7Fu8 } else { e.bag_mask };
            let mut reveal_choices = Vec::new();
            for p in 0..7u8 {
                if (bm & (1u8 << p)) != 0 { reveal_choices.push(p); }
            }
            let prob = SearchProblem {
                b0, hold0, q6, bag_mask0: bm, r_true0: e.r_true,
                d_target, z_budget, use_reveal, reveal_choices: reveal_choices.clone(),
            };

            // 1. Run M1 (4 independent per-query DP + TT)
            let mut m1_vals = [0i64; 4];
            let mut m1_acts = [None; 4];
            let mut m1_us = [0u64; 4];
            let mut m1_geom_tot = 0usize;
            for j in 0..4 {
                let (v, a, gc, _gh, _cv, us) = solve_dp_query(&fst, &sm, &prob, j, None);
                m1_vals[j] = v;
                m1_acts[j] = a;
                m1_us[j] = us;
                m1_geom_tot += gc;
                tot_cpu_us += us;
            }

            // 2. Run M2 (4 queries with persistent Direction-A factored geometry cache)
            let mut m2_cache: HashMap<FactoredGeomKey, Vec<FastPlace>> = HashMap::new();
            let mut m2_us = [0u64; 4];
            let mut m2_geom_tot = 0usize;
            for j in 0..4 {
                let (v, a, gc, _gh, _cv, us) = solve_dp_query(&fst, &sm, &prob, j, Some(&mut m2_cache));
                if v != m1_vals[j] || a != m1_acts[j] {
                    mismatch_count += 1;
                    eprintln!("MISMATCH M2 vs M1 on {} {} obj={}: {:?}/{:?} vs {:?}/{:?}", pc.case_id, reg_name, j, v, a, m1_vals[j], m1_acts[j]);
                }
                m2_us[j] = us;
                m2_geom_tot += gc;
                tot_cpu_us += us;
            }

            // 3. Run Direction B (Build Shared Multi-Exit DAG once + Evaluate 4 objectives)
            let g_dag = SharedMultiExitGraph::build(&fst, &prob);
            tot_cpu_us += g_dag.build_cpu_us;
            let mut b_eval_us = [0u64; 4];
            for j in 0..4 {
                let (v, a, us) = g_dag.evaluate(&sm, j);
                if v != m1_vals[j] || a != m1_acts[j] {
                    mismatch_count += 1;
                    eprintln!("MISMATCH B vs M1 on {} {} obj={}: {:?}/{:?} vs {:?}/{:?}", pc.case_id, reg_name, j, v, a, m1_vals[j], m1_acts[j]);
                }
                b_eval_us[j] = us;
                tot_cpu_us += us;
            }

            let feasible = u8::from(m1_acts[0].is_some());
            let mut distinct_roots: Vec<RootActKey> = Vec::new();
            for j in 0..4 {
                if let Some(a) = m1_acts[j] {
                    if !distinct_roots.contains(&a) { distinct_roots.push(a); }
                }
            }
            if feasible == 1 {
                reg_feas += 1;
                if distinct_roots.len() >= 2 { reg_flips += 1; }
            }
            let conv_ratio = if g_dag.exits.is_empty() { 0.0 } else { (g_dag.total_exit_hits as f64) / (g_dag.exits.len() as f64) };
            let kib = (g_dag.approx_bytes() as f64) / 1024.0;
            reg_nodes += g_dag.nodes.len();
            reg_exits += g_dag.exits.len();
            if kib > reg_kib_max { reg_kib_max = kib; }

            let m1_1 = m1_us[0];
            let m1_2 = m1_us[0] + m1_us[1];
            let m1_4: u64 = m1_us.iter().sum();
            let m2_1 = m2_us[0];
            let m2_2 = m2_us[0] + m2_us[1];
            let m2_4: u64 = m2_us.iter().sum();
            let b_e1 = b_eval_us[0];
            let b_e2 = b_eval_us[0] + b_eval_us[1];
            let b_e4: u64 = b_eval_us.iter().sum();

            reg_m1_1 += m1_1;
            reg_m1_2 += m1_2;
            reg_m1_4 += m1_4;
            reg_m2_1 += m2_1;
            reg_m2_2 += m2_2;
            reg_m2_4 += m2_4;
            reg_b_build += g_dag.build_cpu_us;
            reg_b_eval1 += b_e1;
            reg_b_eval2 += b_e2;
            reg_b_eval4 += b_e4;

            writeln!(
                f_csv,
                "{},{},{},{},{},{},{},{},{},{},{:.2},{:.2},{},{},{},{:.3},{:.3},{:.3},{:.3},{:.3},{:.3},{:.3},{:.3},{:.3},{:.3},{:.3}",
                pc.case_id, reg_name, e.g_vis, e.cap_h, if use_reveal { reveal_choices.len() } else { 1 },
                feasible, distinct_roots.len(), g_dag.nodes.len(), g_dag.total_edges, g_dag.exits.len(),
                conv_ratio, kib,
                m1_geom_tot, m2_geom_tot, g_dag.geom_calls,
                (g_dag.build_cpu_us as f64) / 1000.0, (b_e4 as f64) / 1000.0,
                ((g_dag.build_cpu_us + b_e1) as f64) / 1000.0,
                ((g_dag.build_cpu_us + b_e2) as f64) / 1000.0,
                ((g_dag.build_cpu_us + b_e4) as f64) / 1000.0,
                (m1_1 as f64) / 1000.0, (m1_2 as f64) / 1000.0, (m1_4 as f64) / 1000.0,
                (m2_1 as f64) / 1000.0, (m2_2 as f64) / 1000.0, (m2_4 as f64) / 1000.0,
            ).unwrap();
        }
        let b_tot1 = reg_b_build + reg_b_eval1;
        let b_tot2 = reg_b_build + reg_b_eval2;
        let b_tot4 = reg_b_build + reg_b_eval4;
        println!(
            "REGIME {:14}: feas={:2}/12 flips={:2}/{} nodes={} exits={} max_kib={:.1} | M=1(B/M2={:.2}x) M=2(B/M2={:.2}x) M=4(M1={:.1}ms M2={:.1}ms B={:.1}ms [build={:.1}+eval4={:.1}] | B vs M1={:.2}x, B vs M2={:.2}x)",
            reg_name, reg_feas, reg_flips, reg_feas, reg_nodes, reg_exits, reg_kib_max,
            if b_tot1 > 0 { (reg_m2_1 as f64) / (b_tot1 as f64) } else { 0.0 },
            if b_tot2 > 0 { (reg_m2_2 as f64) / (b_tot2 as f64) } else { 0.0 },
            (reg_m1_4 as f64)/1000.0, (reg_m2_4 as f64)/1000.0, (b_tot4 as f64)/1000.0,
            (reg_b_build as f64)/1000.0, (reg_b_eval4 as f64)/1000.0,
            if b_tot4 > 0 { (reg_m1_4 as f64) / (b_tot4 as f64) } else { 0.0 },
            if b_tot4 > 0 { (reg_m2_4 as f64) / (b_tot4 as f64) } else { 0.0 },
        );
        let _ = (reg_m1_1, reg_m1_2);
    }
    f_csv.flush().unwrap();
    println!(
        "DONE Direction B Minimal Experiment: mismatches={} | Total Thread CPU={:.2}s ({:.4} CPU-h) | Wall={:.2}s | Peak RSS={} KiB",
        mismatch_count,
        (tot_cpu_us as f64) / 1e6,
        (tot_cpu_us as f64) / 3.6e9,
        t_wall.elapsed().as_secs_f64(),
        peak_rss_kib()
    );
    assert_eq!(mismatch_count, 0, "FATAL: equivalence mismatch detected!");
}
