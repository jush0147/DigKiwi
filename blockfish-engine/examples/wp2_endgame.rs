//! WP2 (#4): Bounded Exact Endgame Certifier vs DigKiwi's Current `solve_endgame_ds`
//!
//! Strictly read-only with respect to frozen DigKiwi 22c5b76 baseline.
//! - Exact IDA* with exact failed-budget transposition table `(FastBoard, held, qc, rem_g) -> max_failed_budget`
//! - Uses ONLY proven exact lower bound `rem_budget >= rem_g` (no-adjacent-equal-hole theorem)
//! - Uses heuristic ordering ONLY for search ordering, never pruning
//! - Returns `Unknown` on unknown future or node-budget timeout (never falsely claims impossible)
//! - Independently replays every certified solution on `block_stacker::Stacker`
//! - Compares exact certified `L*` head-to-head against DigKiwi's actual `solve_endgame_ds` rollout!

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
        BeamConfig, FastAI, SpatialValueModel,
    },
    Input, StackerExt as _,
};
use serde::Deserialize;
use std::collections::HashMap;
use std::fs::File;
use std::io::BufReader;
use std::sync::Arc;
use std::time::Instant;

const PINNED_MODEL_PATH: &str = "models/spatial_bc4.txt";

fn garbage_rows_stacker(stacker: &Stacker) -> u16 {
    let mut max_g = 0u16;
    let mut any_g = false;
    for ((r, _), cc) in stacker.matrix() {
        if cc == 'G' {
            any_g = true;
            max_g = max_g.max(r + 1);
        }
    }
    if any_g { max_g } else { 0 }
}

fn parse_input(s: &str) -> Input {
    match s {
        "Left" => Input::Left,
        "Right" => Input::Right,
        "CW" => Input::CW,
        "CCW" => Input::CCW,
        "SD" => Input::SD,
        "HD" => Input::HD,
        "Hold" => Input::Hold,
        other => panic!("unknown input: {}", other),
    }
}

fn next_hand_state(
    hold: Option<u8>,
    cur: Option<u8>,
    q_cursor: usize,
    q_len: usize,
    did_hold: bool,
) -> (Option<u8>, usize) {
    if hold.is_some() {
        if did_hold {
            (cur, (q_cursor + 1).min(q_len))
        } else {
            (hold, (q_cursor + 1).min(q_len))
        }
    } else if did_hold {
        (cur, (q_cursor + 2).min(q_len))
    } else {
        (None, (q_cursor + 1).min(q_len))
    }
}

fn spawn_collides(fst: &FastShapeTable, board: &FastBoard, p: u8) -> bool {
    let shape = &fst.shapes[p as usize];
    shape.intersects(board, 20, 4, 0)
}

#[derive(Clone, Eq, PartialEq, Hash)]
struct TTKey {
    board: FastBoard,
    held: Option<u8>,
    qc: u8,
    rem_g: u16,
}

enum CertResult {
    CertifiedOptimal { locks: usize, path: Vec<FastPlace>, nodes: usize },
    Unknown { reason: &'static str, nodes: usize, max_depth_checked: usize },
}

struct ExactIDA<'a> {
    fst: &'a FastShapeTable,
    q: &'a [u8],
    node_budget: usize,
    nodes: usize,
    timed_out: bool,
    hit_unknown_future: bool,
    failed_tt: HashMap<TTKey, u8>,
    pgen_pool: Vec<FastPlaceGen>,
    places_pool: Vec<Vec<FastPlace>>,
}

impl<'a> ExactIDA<'a> {
    fn new(fst: &'a FastShapeTable, q: &'a [u8], node_budget: usize, max_d: usize) -> Self {
        let mut pgen_pool = Vec::with_capacity(max_d + 2);
        let mut places_pool = Vec::with_capacity(max_d + 2);
        for _ in 0..=(max_d + 1) {
            pgen_pool.push(FastPlaceGen::new());
            places_pool.push(Vec::with_capacity(96));
        }
        Self {
            fst,
            q,
            node_budget,
            nodes: 0,
            timed_out: false,
            hit_unknown_future: false,
            failed_tt: HashMap::with_capacity(65536),
            pgen_pool,
            places_pool,
        }
    }

    fn dfs(
        &mut self,
        board: &FastBoard,
        held: Option<u8>,
        qc: usize,
        rem_g: u16,
        rem_budget: usize,
        depth: usize,
        path: &mut Vec<FastPlace>,
    ) -> bool {
        if rem_g == 0 {
            return true;
        }
        // Proven exact lower bound: remaining_locks >= rem_g
        if rem_budget < rem_g as usize {
            return false;
        }
        if self.nodes >= self.node_budget {
            self.timed_out = true;
            return false;
        }

        let key = TTKey {
            board: *board,
            held,
            qc: qc as u8,
            rem_g,
        };
        if let Some(&failed_b) = self.failed_tt.get(&key) {
            if (rem_budget as u8) <= failed_b {
                return false;
            }
        }

        let cur = self.q.get(qc).copied();
        let c_h = if held.is_some() {
            held
        } else {
            self.q.get(qc + 1).copied()
        };

        // Strict known-information boundary: if we need a piece beyond visible queue, we cannot certify
        if cur.is_none() {
            self.hit_unknown_future = true;
            return false;
        }
        if spawn_collides(self.fst, board, cur.unwrap()) {
            return false;
        }

        // Generate legal moves relative to FastPlaceGen
        let mut local_places = std::mem::take(&mut self.places_pool[depth]);
        let mut local_pgen = std::mem::replace(&mut self.pgen_pool[depth], FastPlaceGen::new());
        local_pgen.generate_for_state(self.fst, board, cur, c_h, &mut local_places);
        self.pgen_pool[depth] = local_pgen;

        // Evaluate & sort moves for ORDERING ONLY (never pruning!)
        let mut scored: Vec<(i32, FastPlace, FastBoard, u16, Option<u8>, usize)> =
            Vec::with_capacity(local_places.len());
        for &fp in &local_places {
            let mut b2 = *board;
            let orient = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
            let (l2, ds2, _) = b2.place_and_sift(orient, fp.norm_i, fp.norm_j);
            let rem2 = rem_g.saturating_sub(ds2 as u16);
            if rem2 == 0 {
                // Immediate legal completion!
                path.push(fp);
                self.places_pool[depth] = local_places;
                return true;
            }
            // Exact lower bound check for child
            if rem_budget - 1 < rem2 as usize {
                continue;
            }
            let (held2, qc2) = next_hand_state(held, cur, qc, self.q.len(), fp.did_hold);
            // Simple fast ordering heuristic: ds>0 first, then fewer blocks above top garbage hole, then lower rows
            let mut ord = -(ds2 as i32) * 1000 - (l2 as i32) * 50 + (b2.rows as i32) * 10;
            if b2.garbage_rows > 0 {
                let h1 = (!b2.data[(b2.garbage_rows - 1) as usize] & 0x3FF).trailing_zeros() as usize;
                if h1 < 10 {
                    let mut cov = 0i32;
                    for r in (b2.garbage_rows as usize)..(b2.rows as usize) {
                        if ((b2.data[r] >> h1) & 1) != 0 {
                            cov += 1;
                        }
                    }
                    ord += cov * 120;
                }
            }
            scored.push((ord, fp, b2, rem2, held2, qc2));
        }
        self.places_pool[depth] = local_places;

        scored.sort_unstable_by_key(|x| x.0);

        let mut any_unknown_child = false;
        for (_, fp, b2, rem2, held2, qc2) in scored {
            self.nodes += 1;
            if self.nodes >= self.node_budget {
                self.timed_out = true;
                return false;
            }
            let prev_unk = self.hit_unknown_future;
            self.hit_unknown_future = false;
            path.push(fp);
            if self.dfs(&b2, held2, qc2, rem2, rem_budget - 1, depth + 1, path) {
                return true;
            }
            path.pop();
            if self.hit_unknown_future {
                any_unknown_child = true;
            }
            self.hit_unknown_future = prev_unk || any_unknown_child;
            if self.timed_out {
                return false;
            }
        }

        // Only cache exact failure if no child hit an unknown-future boundary or timeout!
        if !any_unknown_child && !self.timed_out {
            let entry = self.failed_tt.entry(key).or_insert(0);
            if (rem_budget as u8) > *entry {
                *entry = rem_budget as u8;
            }
        }
        false
    }
}

fn certify_exact_endgame(
    fst: &FastShapeTable,
    root_board: &FastBoard,
    hold0: Option<u8>,
    q: &[u8],
    rem_g0: u16,
    max_depth: usize,
    node_budget: usize,
) -> CertResult {
    if rem_g0 == 0 {
        return CertResult::CertifiedOptimal { locks: 0, path: vec![], nodes: 0 };
    }
    if rem_g0 != root_board.garbage_rows as u16 {
        return CertResult::Unknown {
            reason: "unspawned_garbage",
            nodes: 0,
            max_depth_checked: 0,
        };
    }
    // Maximum locks strictly decidable from known (hold0, q[..]):
    // Every lock uses 1 piece; holding when hold0==None consumes 1 extra from q, so max known locks <= q.len()
    // (or q.len()+1 if hold0.is_some(), since last lock can place held piece without drawing unknown).
    let max_known = q.len() + usize::from(hold0.is_some());
    let cap = max_depth.min(max_known);
    if (rem_g0 as usize) > cap {
        return CertResult::Unknown {
            reason: "rem_g_exceeds_known_horizon",
            nodes: 0,
            max_depth_checked: 0,
        };
    }

    let mut ida = ExactIDA::new(fst, q, node_budget, cap);
    let mut path = Vec::with_capacity(cap);
    let mut last_complete_depth = 0usize;

    for limit in (rem_g0 as usize)..=cap {
        path.clear();
        ida.hit_unknown_future = false;
        let found = ida.dfs(root_board, hold0, 0, rem_g0, limit, 0, &mut path);
        if found {
            return CertResult::CertifiedOptimal {
                locks: path.len(),
                path,
                nodes: ida.nodes,
            };
        }
        if ida.timed_out {
            return CertResult::Unknown {
                reason: "node_budget_timeout",
                nodes: ida.nodes,
                max_depth_checked: last_complete_depth,
            };
        }
        if ida.hit_unknown_future {
            return CertResult::Unknown {
                reason: "hit_unknown_future_piece",
                nodes: ida.nodes,
                max_depth_checked: last_complete_depth,
            };
        }
        last_complete_depth = limit;
    }

    CertResult::Unknown {
        reason: "no_solution_within_known_horizon",
        nodes: ida.nodes,
        max_depth_checked: last_complete_depth,
    }
}

/// Run DigKiwi's actual pinned `solve_endgame_ds` (via `FastAI::best_move`) from a `Stacker` state
/// until completion or topout/cap, returning `Some(locks_used)` if completed.
fn rollout_digkiwi_endgame(
    stacker_init: &Stacker,
    ds_total_init: usize,
    sm: Arc<SpatialValueModel>,
    max_locks: usize,
) -> Option<usize> {
    let mut cfg = BeamConfig::default();
    cfg.spatial_model = Some(sm);
    cfg.rollout_top_k = 0;
    cfg.beam_width = 80;
    cfg.max_per_root = 16;
    cfg.bag_det_extend = true;
    cfg.endgame_solver = true;
    cfg.simulate_cheese_spawn = true;
    cfg.spatial_rerank_only = false;
    cfg.spatial_no_pe_internal = false;
    cfg.root_pimc_worlds = 16;
    cfg.root_pimc_horizon = 8;
    cfg.root_pimc_width = 28;
    cfg.root_pimc_roots = 32;
    cfg.root_pimc_fine_roots = 10;
    cfg.root_pimc_margin = 500;
    cfg.root_pimc_weight_pct = 100;
    cfg.root_pimc_cvar_pct = 25;

    let mut ai = FastAI::new(cfg);
    let mut st = stacker_init.clone();
    let mut ds_total = ds_total_init;
    for locks in 1..=max_locks {
        let snap = st.snapshot()?;
        let g_rows = garbage_rows_stacker(&st);
        let rem_g = 100usize.saturating_sub(ds_total) as u16;
        let res = ai.best_move(&snap, Some(g_rows), Some(rem_g))?;
        let mut inps = res.inputs;
        assert_eq!(inps.pop(), Some(Input::HD));
        st.run(inps);
        let (_l, ds) = st.hard_drop();
        ds_total += ds;
        if ds_total >= 100 {
            return Some(locks);
        }
    }
    None
}

fn verify_path_on_stacker(
    stacker_init: &Stacker,
    ds_total_init: usize,
    path: &[FastPlace],
    helper_ai: &mut FastAI,
) -> bool {
    let mut sim = stacker_init.clone();
    let mut sim_ds = ds_total_init;
    for &fp in path {
        let snap = match sim.snapshot() {
            Some(s) => s,
            None => return false,
        };
        let mut inps = match helper_ai.inputs_for_place(&snap.matrix, fp) {
            Some(v) => v,
            None => return false,
        };
        if inps.pop() != Some(Input::HD) {
            return false;
        }
        sim.run(inps);
        let (_l, ds) = sim.hard_drop();
        sim_ds += ds;
    }
    sim_ds >= 100
}

#[derive(Deserialize)]
struct ReplayFile {
    record: ReplayRecord,
    moves: Vec<ReplayMove>,
}
#[derive(Deserialize)]
struct ReplayRecord {
    seed: u64,
    pieces: usize,
}
#[derive(Deserialize)]
struct ReplayMove {
    step: usize,
    inputs: Vec<String>,
    rem_g_before: u16,
    g_rows_before: u16,
}

fn main() {
    let mut sm = SpatialValueModel::load_from_file(PINNED_MODEL_PATH).expect("load spatial_bc4.txt");
    sm.prepare_fast();
    let sm = Arc::new(sm);
    let fst = FastShapeTable::srs();
    let mut helper_ai = FastAI::new(BeamConfig::default());

    println!("=== WP2 (#4) Part A: Exact IDA* Certification on 168-piece PB Replay (seed 102015) ===");
    let rep_path = "benchmarks/bc4_m5005/seed_102015_pcs_168.replay.json";
    let rep: ReplayFile =
        serde_json::from_reader(BufReader::new(File::open(rep_path).unwrap())).unwrap();
    let rules = Ruleset::guideline();
    let mut game_cfg = BSConfig::default();
    game_cfg.garbage.total_lines = Some(100);
    game_cfg.prng_seed = Some(rep.record.seed);
    let mut stacker = Stacker::new(rules.into(), game_cfg);
    let mut ds_total = 0usize;

    for m in &rep.moves {
        let snap = stacker.snapshot().unwrap();
        let g_rows = garbage_rows_stacker(&stacker);
        let rem_g = 100usize.saturating_sub(ds_total) as u16;
        if rem_g <= 6 && rem_g == g_rows {
            let root_board = FastBoard::from_basic_matrix(&snap.matrix, g_rows);
            let hold0 = snap.hold.map(|c| color_to_idx(c) as u8);
            let q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
            let actual = rep.record.pieces - m.step + 1;
            let t0 = Instant::now();
            let res = certify_exact_endgame(&fst, &root_board, hold0, &q, rem_g, 7, 1_500_000);
            let dt = t0.elapsed().as_secs_f64() * 1000.0;
            match res {
                CertResult::CertifiedOptimal { locks, path, nodes } => {
                    let ok = verify_path_on_stacker(&stacker, ds_total, &path, &mut helper_ai);
                    assert!(ok, "certified path failed Stacker verification!");
                    println!(
                        "  step={:3} rem_g={} | EXACT L*={} (nodes={:7}, {:6.1}ms) | DigKiwi_actual={} (SAVED={:+}) | Stacker=OK",
                        m.step, rem_g, locks, nodes, dt, actual, (actual as i64) - (locks as i64)
                    );
                }
                CertResult::Unknown { reason, nodes, max_depth_checked } => {
                    println!(
                        "  step={:3} rem_g={} | UNKNOWN ({}, checked<=d={}, nodes={:7}, {:6.1}ms) | DigKiwi_actual={}",
                        m.step, rem_g, reason, max_depth_checked, nodes, dt, actual
                    );
                }
            }
        }
        let mut inps: Vec<Input> = m.inputs.iter().map(|s| parse_input(s)).collect();
        assert_eq!(inps.pop(), Some(Input::HD));
        stacker.run(inps);
        let (_l, ds) = stacker.hard_drop();
        ds_total += ds;
    }

    println!("\n=== WP2 (#4) Part B: Exact IDA* vs DigKiwi `solve_endgame_ds` on Untouched BC-4 Endgame Cohort (seeds 240001..=240060) ===");
    // Reach endgame quickly with 1-ply BC-4 (no beam overhead), then evaluate EVERY state with
    // `rem_g in 2..=5 && rem_g == g_rows` head-to-head against DigKiwi's full `solve_endgame_ds`!
    let mut pgen_pref = FastPlaceGen::new();
    let mut places_pref = Vec::with_capacity(128);

    let mut games_reached = 0usize;
    let mut tested = 0usize;
    let mut certified = 0usize;
    let mut shorter_found = 0usize;
    let mut total_pieces_saved = 0i64;
    let mut equal_optimal = 0usize;
    let mut unknown_cnt = 0usize;
    let mut digkiwi_failed = 0usize;

    for seed in 240001u64..=240060 {
        let rules = Ruleset::guideline();
        let mut gcfg = BSConfig::default();
        gcfg.garbage.total_lines = Some(100);
        gcfg.prng_seed = Some(seed);
        let mut st = Stacker::new(rules.into(), gcfg);
        let mut ds_t = 0usize;
        let mut game_counted = false;
        let mut sampled_rg: u16 = 99;

        while ds_t < 100 && st.current_piece_type().is_some() {
            let snap = st.snapshot().unwrap();
            let g_rows = garbage_rows_stacker(&st);
            let rem_g = 100usize.saturating_sub(ds_t) as u16;
            let root_board = FastBoard::from_basic_matrix(&snap.matrix, g_rows);
            let hold0 = snap.hold.map(|c| color_to_idx(c) as u8);
            let q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();

            // Sample first occurrence of each rem_g in {5, 4, 3, 2} where all remaining garbage is visible
            if rem_g >= 2 && rem_g <= 5 && rem_g == g_rows && rem_g < sampled_rg {
                sampled_rg = rem_g;
                if !game_counted {
                    games_reached += 1;
                    game_counted = true;
                }
                tested += 1;

                let t0 = Instant::now();
                let res = certify_exact_endgame(&fst, &root_board, hold0, &q, rem_g, 7, 400_000);
                let dt_exact = t0.elapsed().as_secs_f64() * 1000.0;

                match res {
                    CertResult::CertifiedOptimal { locks, path, nodes } => {
                        let ok = verify_path_on_stacker(&st, ds_t, &path, &mut helper_ai);
                        assert!(ok, "certified path failed Stacker verification on seed {}!", seed);
                        certified += 1;
                        let dk_locks = rollout_digkiwi_endgame(&st, ds_t, sm.clone(), 16);
                        match dk_locks {
                            Some(dk) => {
                                let saved = (dk as i64) - (locks as i64);
                                if saved > 0 {
                                    shorter_found += 1;
                                    total_pieces_saved += saved;
                                    println!(
                                        "  [SHORTER!] seed={} rem_g={} | EXACT L*={} ({:6.1}ms, nodes={}) vs DigKiwi={} (SAVED +{} pcs!) | Stacker=OK",
                                        seed, rem_g, locks, dt_exact, nodes, dk, saved
                                    );
                                } else {
                                    equal_optimal += 1;
                                }
                            }
                            None => {
                                digkiwi_failed += 1;
                                println!(
                                    "  [NEWLY SOLVED!] seed={} rem_g={} | EXACT L*={} ({:6.1}ms, nodes={}) vs DigKiwi=FAILED",
                                    seed, rem_g, locks, dt_exact, nodes
                                );
                            }
                        }
                    }
                    CertResult::Unknown { reason: _, nodes: _, max_depth_checked: _ } => {
                        unknown_cnt += 1;
                    }
                }
            }

            // Fast 1-ply BC-4 step to advance prefix
            let cur0 = q.first().copied();
            let c_h0 = if hold0.is_some() { hold0 } else { q.get(1).copied() };
            pgen_pref.generate_for_state(&fst, &root_board, cur0, c_h0, &mut places_pref);
            if places_pref.is_empty() {
                break;
            }
            let mut best_sc = i64::MAX;
            let mut best_fp = places_pref[0];
            for &fp in &places_pref {
                let mut b2 = root_board;
                let orient = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (_l2, ds2, _) = b2.place_and_sift(orient, fp.norm_i, fp.norm_j);
                let rem2 = rem_g.saturating_sub(ds2 as u16);
                let (held2, qc2) = next_hand_state(hold0, cur0, 0, q.len(), fp.did_hold);
                let in_hand2 = held2.or_else(|| q.get(qc2).copied());
                let sc = sm.evaluate_board_with_bag(&b2, rem2, in_hand2, 0x7F);
                if sc < best_sc {
                    best_sc = sc;
                    best_fp = fp;
                }
            }
            if let Some(mut inps) = helper_ai.inputs_for_place(&snap.matrix, best_fp) {
                assert_eq!(inps.pop(), Some(Input::HD));
                st.run(inps);
                let (_l, ds) = st.hard_drop();
                ds_t += ds;
            } else {
                break;
            }
        }
    }

    println!("\n=== WP2 Summary (Untouched Cohort 240001..=240060) ===");
    println!(
        "  Games_Reached={}/60 | States_Tested={} | Certified_Optimal={} | Unknown={} | Shorter_Than_DigKiwi={} (total_saved={} pcs) | Equal_Optimal={} | DigKiwi_Failed={}",
        games_reached, tested, certified, unknown_cnt, shorter_found, total_pieces_saved, equal_optimal, digkiwi_failed
    );
}
