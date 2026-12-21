//! Exact Jstris SRS+180° reachability audit for all 133 games (24,909 locks)
//! and 4-way sub-classification of all Phase-1 `V_fit` moves:
//!   - V_unreach : geometric fit exists, but 0 reachable digs in SRS+180°
//!   - V_seal1   : >=1 reachable dig, ALL seal h_{d+1}
//!   - V_seal2   : >=1 reachable dig leaving h_{d+1} open, ALL (when g>=3) seal h_{d+2}
//!   - V_clean   : >=1 reachable dig leaving h_{d+1} (and h_{d+2} if g>=3) open, yet bot skipped dig
//!
//! Reads normalized JSONL on stdin (emitted by phase2/prep_reach.py).
//! Writes summary JSON to --out-json and per-V_fit CSV to --out-csv.

use block_stacker::Ruleset;
use serde_json::{json, Value};
use std::collections::{BTreeMap, HashSet, VecDeque};
use std::env;
use std::fs::File;
use std::io::{self, BufRead, Write};

const R_MIN: i16 = -3;
const R_MAX: i16 = 23;
const C_MIN: i16 = -3;
const C_MAX: i16 = 12;
const R_SPAN: usize = (R_MAX - R_MIN + 1) as usize; // 27
const C_SPAN: usize = (C_MAX - C_MIN + 1) as usize; // 16

#[derive(Clone)]
struct ShapeCache {
    // coords[piece_idx][rot] = [(dr, dc); 4]
    coords: [[[ (i16, i16); 4 ]; 4]; 7],
    spawn: [(i16, i16); 7],
    // kicks[piece_idx][rot0][dir_idx: 0=CW(+1), 1=CCW(-1), 2=180(+2)]
    kicks: [[[Vec<(i16, i16)>; 3]; 4]; 7],
}

fn piece_idx(c: char) -> usize {
    match c {
        'I' => 0,
        'O' => 1,
        'T' => 2,
        'S' => 3,
        'Z' => 4,
        'J' => 5,
        'L' => 6,
        _ => panic!("bad piece char: {c}"),
    }
}

impl ShapeCache {
    fn new(rules: &Ruleset) -> Self {
        let chars = ['I', 'O', 'T', 'S', 'Z', 'J', 'L'];
        let mut coords = [[[(0, 0); 4]; 4]; 7];
        let mut spawn = [(0, 0); 7];
        let mut kicks: [[[Vec<(i16, i16)>; 3]; 4]; 7] = Default::default();
        for (pi, &ch) in chars.iter().enumerate() {
            spawn[pi] = rules.spawn(ch);
            for r in 0..4 {
                let cs: Vec<(u16, u16)> = rules.coords(ch, r as i32).collect();
                assert_eq!(cs.len(), 4);
                for k in 0..4 {
                    coords[pi][r][k] = (cs[k].0 as i16, cs[k].1 as i16);
                }
                for (di, dr) in [(0, 1i32), (1, -1i32), (2, 2i32)] {
                    kicks[pi][r][di] = rules.kicks(ch, r as i32, r as i32 + dr).collect();
                }
            }
        }
        Self { coords, spawn, kicks }
    }

    #[inline]
    fn collides(&self, rows: &[u16; 20], pi: usize, r: i16, c: i16, rot: usize) -> bool {
        for &(dr, dc) in &self.coords[pi][rot] {
            let rr = r + dr;
            let cc = c + dc;
            if rr < 0 || cc < 0 || cc >= 10 {
                return true;
            }
            if rr < 20 && ((rows[rr as usize] >> cc) & 1) != 0 {
                return true;
            }
        }
        false
    }

    #[inline]
    fn locked_cells(&self, pi: usize, r: i16, c: i16, rot: usize) -> [(i16, i16); 4] {
        let mut out = [(0i16, 0i16); 4];
        for (k, &(dr, dc)) in self.coords[pi][rot].iter().enumerate() {
            out[k] = (r + dr, c + dc);
        }
        out.sort_unstable();
        out
    }

    /// Exact BFS matching block_stacker::Stacker (spawn shift + deadline block-out + Left/Right/Down/CW/CCW/180 + HD).
    /// Returns deduplicated set of reachable locked 4-cell sets (sorted).
    fn reachable_locks(&self, rows: &[u16; 20], deadline: u16, pi: usize) -> Vec<[(i16, i16); 4]> {
        let (mut sr, sc) = self.spawn[pi];
        // Jstris §2.4 spawn shift if row 19 overlaps
        if self.coords[pi][0].iter().any(|&(dr, dc)| {
            let rr = sr + dr;
            let cc = sc + dc;
            rr == 19 && cc >= 0 && cc < 10 && ((rows[19] >> cc) & 1) != 0
        }) {
            sr += 1;
        }
        // Check deadline block-out at row 20
        if self.coords[pi][0].iter().any(|&(dr, dc)| {
            let rr = sr + dr;
            let cc = sc + dc;
            rr == 20 && cc >= 0 && cc < 10 && ((deadline >> cc) & 1) != 0
        }) {
            return Vec::new();
        }
        // Note: Stacker::spawn does NOT reject overlap with rows < 19? Wait: match stacker.rs strictly!
        // In stacker.rs lines 486-501: only row 19 triggers shift and row 20 checks deadline.
        let mut vis = [false; R_SPAN * C_SPAN * 4];
        let mut q = VecDeque::with_capacity(256);
        let idx = |r: i16, c: i16, rot: usize| -> Option<usize> {
            if r < R_MIN || r > R_MAX || c < C_MIN || c > C_MAX {
                return None;
            }
            Some((((r - R_MIN) as usize) * C_SPAN + ((c - C_MIN) as usize)) * 4 + rot)
        };
        if let Some(id) = idx(sr, sc, 0) {
            vis[id] = true;
            q.push_back((sr, sc, 0usize));
        }

        let mut locks = HashSet::with_capacity(64);
        while let Some((r, c, rot)) = q.pop_front() {
            // Hard drop from current pose
            let mut dr = r;
            while !self.collides(rows, pi, dr - 1, c, rot) {
                dr -= 1;
            }
            locks.insert(self.locked_cells(pi, dr, c, rot));

            // Left, Right, Down(1)
            for (nr, nc) in [(r, c - 1), (r, c + 1), (r - 1, c)] {
                if !self.collides(rows, pi, nr, nc, rot) {
                    if let Some(id) = idx(nr, nc, rot) {
                        if !vis[id] {
                            vis[id] = true;
                            q.push_back((nr, nc, rot));
                        }
                    }
                }
            }
            // CW (+1), CCW (-1), Rot180 (+2)
            for (di, d_rot) in [(0, 1usize), (1, 3usize), (2, 2usize)] {
                let nrot = (rot + d_rot) & 3;
                for &(kr, kc) in &self.kicks[pi][rot][di] {
                    let nr = r + kr;
                    let nc = c + kc;
                    if !self.collides(rows, pi, nr, nc, nrot) {
                        if let Some(id) = idx(nr, nc, nrot) {
                            if !vis[id] {
                                vis[id] = true;
                                q.push_back((nr, nc, nrot));
                            }
                        }
                        break; // first non-colliding SRS kick wins
                    }
                }
            }
        }
        locks.into_iter().collect()
    }
}

/// Apply 4 locked cells to 21-row board (rows 0..19 + deadline 20, no-overwrite on 20).
/// Returns (dug, clears_l1, clears_high, total_clears, surviving_21, junk_after, max_junk_h_after).
fn apply_and_sift(
    rows: &[u16; 20],
    dl: u16,
    g: usize,
    cells: &[(i16, i16); 4],
) -> (usize, bool, bool, usize, [u16; 21], usize, usize) {
    let mut b = [0u16; 21];
    b[..20].copy_from_slice(rows);
    b[20] = dl;
    for &(r, c) in cells {
        if r >= 0 && r < 20 {
            b[r as usize] |= 1 << c;
        } else if r == 20 {
            b[20] |= 1 << c;
        }
    }
    let mut dug = 0usize;
    let mut clears_l1 = false;
    let mut clears_high = false;
    let mut total_clears = 0usize;
    let mut surv = [0u16; 21];
    let mut sp = 0usize;
    for r in 0..21 {
        if b[r] == 0x3FF {
            total_clears += 1;
            if r < g {
                dug += 1;
            } else if r == g {
                clears_l1 = true;
            } else {
                clears_high = true;
            }
        } else {
            surv[sp] = b[r];
            sp += 1;
        }
    }
    let g_after = g - dug;
    let mut junk_after = 0usize;
    let mut max_h = 0usize;
    for r in g_after..21 {
        let pop = surv[r].count_ones() as usize;
        if pop > 0 {
            junk_after += pop;
            max_h = r - g_after + 1;
        }
    }
    (dug, clears_l1, clears_high, total_clears, surv, junk_after, max_h)
}

fn empty_runs(mask: u16) -> usize {
    let mut runs = 0usize;
    let mut in_run = false;
    for c in 0..10 {
        let empty = ((mask >> c) & 1) == 0;
        if empty && !in_run {
            runs += 1;
            in_run = true;
        } else if !empty {
            in_run = false;
        }
    }
    runs
}

#[derive(Default)]
struct StratStats {
    locks_checked: usize,
    locks_missed: usize,
    vfit_total: usize,
    v_unreach: usize,
    v_seal1: usize,
    v_seal2: usize,
    v_clean: usize,
    v_clean_g_ge_3: usize,
    v_clean_g_eq_2: usize,
    v_clean_clears_l1: usize,
    v_clean_clears_high: usize,
    v_clean_no_clear: usize,
    v_clean_used_hold: usize,
    v_clean_l1_runs_before_sum: usize,
    v_clean_l1_runs_after_sum: usize,
    v_clean_junk_delta_sum: i64,
    v_clean_max_h_delta_sum: i64,
    v_clean_by_piece: BTreeMap<String, usize>,
    v_clean_alt_dig_only: usize, // cur couldn't dig cleanly, only hold/next0 could
    v_clean_cur_dig_ok: usize,
    v_unreach_by_piece: BTreeMap<String, usize>,
    v_seal1_by_piece: BTreeMap<String, usize>,
    v_seal2_by_piece: BTreeMap<String, usize>,
    v_clean_l1_runs_hist: BTreeMap<usize, usize>,
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut out_json = String::from("research/math_structure/phase2/data/vfit_anatomy.json");
    let mut out_csv = String::from("research/math_structure/phase2/data/vfit_anatomy.csv");
    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--out-json" => {
                i += 1;
                out_json = args[i].clone();
            }
            "--out-csv" => {
                i += 1;
                out_csv = args[i].clone();
            }
            _ => panic!("unknown arg: {}", args[i]),
        }
        i += 1;
    }

    let rules = Ruleset::jstris_180();
    let sc = ShapeCache::new(&rules);
    let mut csv_f = File::create(&out_csv).expect("create csv");
    writeln!(
        csv_f,
        "strategy,seed,turn,g,h,h_next,h_next2,piece,alt_piece,used_hold,subclass,n_reach_dig,n_open1,n_open2,clear_kind,l1_runs_before,l1_runs_after,junk_delta,max_h_delta"
    )
    .unwrap();

    let mut stats_map: BTreeMap<String, StratStats> = BTreeMap::new();
    let mut total_locks = 0usize;
    let mut total_missed = 0usize;
    let mut missed_examples: Vec<Value> = Vec::new();

    let stdin = io::stdin();
    for line in stdin.lock().lines() {
        let line = line.expect("stdin");
        if line.trim().is_empty() {
            continue;
        }
        let v: Value = serde_json::from_str(&line).expect("parse jsonl");
        let strat = v["strategy"].as_str().unwrap().to_string();
        let seed = v["seed"].as_str().unwrap();
        let turn = v["turn"].as_u64().unwrap() as usize;
        let g = v["g"].as_u64().unwrap() as usize;
        let dl = v["dl"].as_u64().unwrap() as u16;
        let cur_ch = v["cur"].as_str().unwrap().chars().next().unwrap();
        let alt_ch = v["alt"].as_str().unwrap().chars().next().unwrap();
        let actual_ch = v["piece"].as_str().unwrap().chars().next().unwrap();
        let used_hold = v["used_hold"].as_bool().unwrap();
        let is_vfit = v["is_vfit"].as_bool().unwrap();
        let h = v["h"].as_u64().unwrap() as usize;
        let h_next = v["h_next"].as_i64().unwrap();
        let h_next2 = v["h_next2"].as_i64().unwrap();

        let mut rows = [0u16; 20];
        for (r, rv) in v["rows"].as_array().unwrap().iter().enumerate() {
            rows[r] = rv.as_u64().unwrap() as u16;
        }
        let mut actual_cells = [(0i16, 0i16); 4];
        for (k, cv) in v["actual_cells"].as_array().unwrap().iter().enumerate() {
            actual_cells[k] = (cv[0].as_i64().unwrap() as i16, cv[1].as_i64().unwrap() as i16);
        }
        actual_cells.sort_unstable();

        // 1) Hard reachability check on actual lock
        let pi_actual = piece_idx(actual_ch);
        let reach_actual = sc.reachable_locks(&rows, dl, pi_actual);
        let hit = reach_actual.iter().any(|c| c == &actual_cells);

        let st = stats_map.entry(strat.clone()).or_default();
        st.locks_checked += 1;
        total_locks += 1;
        if !hit {
            st.locks_missed += 1;
            total_missed += 1;
            if missed_examples.len() < 10 {
                missed_examples.push(json!({
                    "strategy": strat, "seed": seed, "turn": turn,
                    "piece": actual_ch.to_string(), "actual_cells": actual_cells,
                    "n_reachable": reach_actual.len(),
                }));
            }
        }

        if !is_vfit {
            continue;
        }
        st.vfit_total += 1;

        // 2) Reachable dig enumeration across available pieces (cur, alt)
        let pi_cur = piece_idx(cur_ch);
        let pi_alt = piece_idx(alt_ch);
        let reach_cur_owned;
        let reach_cur: &[[(i16, i16); 4]] = if pi_cur == pi_actual {
            &reach_actual
        } else {
            reach_cur_owned = sc.reachable_locks(&rows, dl, pi_cur);
            &reach_cur_owned
        };
        let reach_alt_owned;
        let reach_alt: &[[(i16, i16); 4]] = if pi_alt == pi_cur {
            &[]
        } else if pi_alt == pi_actual {
            &reach_actual
        } else {
            reach_alt_owned = sc.reachable_locks(&rows, dl, pi_alt);
            &reach_alt_owned
        };

        let mut n_reach_dig = 0usize;
        let mut n_open1 = 0usize;
        let mut n_open2 = 0usize;
        let mut cur_has_clean = false;

        for (is_cur, list) in [(true, reach_cur), (false, reach_alt)] {
            for cells in list {
                let (dug, _, _, _, surv, _, _) = apply_and_sift(&rows, dl, g, cells);
                if dug == 1 {
                    n_reach_dig += 1;
                    let l1p = surv[g - 1];
                    let seals1 = h_next >= 0 && ((l1p >> (h_next as usize)) & 1) != 0;
                    if !seals1 {
                        n_open1 += 1;
                        let seals2 = g >= 3 && h_next2 >= 0 && ((l1p >> (h_next2 as usize)) & 1) != 0;
                        if !seals2 {
                            n_open2 += 1;
                            if is_cur {
                                cur_has_clean = true;
                            }
                        }
                    }
                }
            }
        }

        let subclass = if n_reach_dig == 0 {
            st.v_unreach += 1;
            *st.v_unreach_by_piece.entry(actual_ch.to_string()).or_default() += 1;
            "V_unreach"
        } else if n_open1 == 0 {
            st.v_seal1 += 1;
            *st.v_seal1_by_piece.entry(actual_ch.to_string()).or_default() += 1;
            "V_seal1"
        } else if n_open2 == 0 {
            st.v_seal2 += 1;
            *st.v_seal2_by_piece.entry(actual_ch.to_string()).or_default() += 1;
            "V_seal2"
        } else {
            st.v_clean += 1;
            if g >= 3 {
                st.v_clean_g_ge_3 += 1;
            } else {
                st.v_clean_g_eq_2 += 1;
            }
            if cur_has_clean {
                st.v_clean_cur_dig_ok += 1;
            } else {
                st.v_clean_alt_dig_only += 1;
            }
            *st.v_clean_by_piece.entry(actual_ch.to_string()).or_default() += 1;
            "V_clean"
        };

        // Analyze the actual chosen non-dig move
        let l1_before = if g < 20 { rows[g] } else { dl };
        let runs_before = empty_runs(l1_before);
        let mut junk_before = 0usize;
        let mut max_h_before = 0usize;
        for r in g..20 {
            let pop = rows[r].count_ones() as usize;
            if pop > 0 {
                junk_before += pop;
                max_h_before = r - g + 1;
            }
        }
        if dl != 0 {
            junk_before += dl.count_ones() as usize;
            max_h_before = 21 - g;
        }
        let (_, cl1, chigh, _, surv, junk_after, max_h_after) =
            apply_and_sift(&rows, dl, g, &actual_cells);
        let runs_after = empty_runs(surv[g]);
        let clear_kind = if cl1 {
            "clears_l1"
        } else if chigh {
            "clears_high"
        } else {
            "no_clear"
        };
        let jd = junk_after as i64 - junk_before as i64;
        let hd = max_h_after as i64 - max_h_before as i64;

        if subclass == "V_clean" {
            match clear_kind {
                "clears_l1" => st.v_clean_clears_l1 += 1,
                "clears_high" => st.v_clean_clears_high += 1,
                _ => st.v_clean_no_clear += 1,
            }
            if used_hold {
                st.v_clean_used_hold += 1;
            }
            st.v_clean_l1_runs_before_sum += runs_before;
            st.v_clean_l1_runs_after_sum += runs_after;
            st.v_clean_junk_delta_sum += jd;
            st.v_clean_max_h_delta_sum += hd;
            *st.v_clean_l1_runs_hist.entry(runs_before).or_default() += 1;
        }

        writeln!(
            csv_f,
            "{strat},{seed},{turn},{g},{h},{h_next},{h_next2},{actual_ch},{alt_ch},{used_hold},{subclass},{n_reach_dig},{n_open1},{n_open2},{clear_kind},{runs_before},{runs_after},{jd},{hd}"
        )
        .unwrap();
    }

    let mut by_strat = serde_json::Map::new();
    for (strat, st) in &stats_map {
        let vf = st.vfit_total.max(1) as f64;
        let vc = st.v_clean.max(1) as f64;
        by_strat.insert(
            strat.clone(),
            json!({
                "locks_checked": st.locks_checked,
                "locks_missed": st.locks_missed,
                "vfit_total": st.vfit_total,
                "V_unreach": st.v_unreach,
                "V_seal1": st.v_seal1,
                "V_seal2": st.v_seal2,
                "V_clean": st.v_clean,
                "shares": {
                    "V_unreach": (st.v_unreach as f64 / vf * 10000.0).round() / 10000.0,
                    "V_seal1": (st.v_seal1 as f64 / vf * 10000.0).round() / 10000.0,
                    "V_seal2": (st.v_seal2 as f64 / vf * 10000.0).round() / 10000.0,
                    "V_clean": (st.v_clean as f64 / vf * 10000.0).round() / 10000.0,
                },
                "V_clean_detail": {
                    "g_ge_3": st.v_clean_g_ge_3,
                    "g_eq_2": st.v_clean_g_eq_2,
                    "cur_can_clean_dig": st.v_clean_cur_dig_ok,
                    "alt_only_can_clean_dig": st.v_clean_alt_dig_only,
                    "clears_l1": st.v_clean_clears_l1,
                    "clears_high": st.v_clean_clears_high,
                    "no_clear": st.v_clean_no_clear,
                    "used_hold": st.v_clean_used_hold,
                    "mean_l1_runs_before": (st.v_clean_l1_runs_before_sum as f64 / vc * 1000.0).round() / 1000.0,
                    "mean_l1_runs_after": (st.v_clean_l1_runs_after_sum as f64 / vc * 1000.0).round() / 1000.0,
                    "mean_junk_delta": (st.v_clean_junk_delta_sum as f64 / vc * 1000.0).round() / 1000.0,
                    "mean_max_h_delta": (st.v_clean_max_h_delta_sum as f64 / vc * 1000.0).round() / 1000.0,
                    "by_piece": st.v_clean_by_piece,
                    "l1_runs_before_hist": st.v_clean_l1_runs_hist,
                },
                "V_unreach_by_piece": st.v_unreach_by_piece,
                "V_seal1_by_piece": st.v_seal1_by_piece,
                "V_seal2_by_piece": st.v_seal2_by_piece,
            }),
        );
    }

    let out = json!({
        "total_locks_checked": total_locks,
        "total_locks_missed": total_missed,
        "coverage_rate": if total_locks > 0 { (total_locks - total_missed) as f64 / total_locks as f64 } else { 0.0 },
        "missed_examples": missed_examples,
        "by_strategy": by_strat,
    });
    let mut jf = File::create(&out_json).expect("create json");
    writeln!(jf, "{}", serde_json::to_string_pretty(&out).unwrap()).unwrap();
    println!("Checked {total_locks} locks, missed {total_missed}");
    assert_eq!(total_missed, 0, "SRS+180° BFS missed {total_missed} actual locks!");
}
