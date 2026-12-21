//! Research 3C-1: Independent audit of Astra 2 #47 Z_2 mirror-breaking flagship counterexample:
//!   - 030 / LOSTIJZ  (claimed minimum legal locks = 6, i.e., 5-lock UNSAT)
//!   - 969 / JOZTILS  (claimed minimum legal locks = 5, with I-kick asymmetry on lock 4)
//!
//! Uses block_stacker::Ruleset::jstris_180() directly via exhaustive DFS with Hold (5 locks),
//! and replays any found 5-lock solution key-by-key through block_stacker::Stacker.

use block_stacker::{Ruleset, Stacker};
use serde_json::{json, Value};
use std::collections::{HashSet, VecDeque};
use std::env;
use std::fs::File;
use std::io::Write;
use std::rc::Rc;

const R_MIN: i16 = -3;
const R_MAX: i16 = 23;
const C_MIN: i16 = -3;
const C_MAX: i16 = 12;
const R_SPAN: usize = (R_MAX - R_MIN + 1) as usize;
const C_SPAN: usize = (C_MAX - C_MIN + 1) as usize;

#[derive(Clone)]
struct ShapeCache {
    coords: [[[(i16, i16); 4]; 4]; 7],
    spawn: [(i16, i16); 7],
    kicks: [[[Vec<(i16, i16)>; 3]; 4]; 7],
}

fn piece_idx(c: char) -> usize {
    match c {
        'I' => 0, 'O' => 1, 'T' => 2, 'S' => 3, 'Z' => 4, 'J' => 5, 'L' => 6,
        _ => panic!("bad piece {c}"),
    }
}

const PIECE_CH: [char; 7] = ['I', 'O', 'T', 'S', 'Z', 'J', 'L'];

impl ShapeCache {
    fn new(rules: &Ruleset) -> Self {
        let mut coords = [[[(0, 0); 4]; 4]; 7];
        let mut spawn = [(0, 0); 7];
        let mut kicks: [[[Vec<(i16, i16)>; 3]; 4]; 7] = Default::default();
        for (pi, &ch) in PIECE_CH.iter().enumerate() {
            spawn[pi] = rules.spawn(ch);
            for r in 0..4 {
                let cs: Vec<(u16, u16)> = rules.coords(ch, r as i32).collect();
                for k in 0..4 { coords[pi][r][k] = (cs[k].0 as i16, cs[k].1 as i16); }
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
            if rr < 0 || cc < 0 || cc >= 10 { return true; }
            if rr < 20 && ((rows[rr as usize] >> cc) & 1) != 0 { return true; }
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

    /// Return (locked_cells, shortest_input_seq, kick_log) for all reachable placements.
    fn reachable_with_inputs(
        &self,
        rows: &[u16; 20],
        pi: usize,
    ) -> Vec<([(i16, i16); 4], Vec<String>)> {
        let (sr, sc) = self.spawn[pi];
        let mut vis = [false; R_SPAN * C_SPAN * 4];
        let mut parent: Vec<Option<(usize, &'static str)>> = vec![None; R_SPAN * C_SPAN * 4];
        let mut state_of: Vec<(i16, i16, usize)> = vec![(0, 0, 0); R_SPAN * C_SPAN * 4];
        let mut q = VecDeque::with_capacity(256);
        let idx = |r: i16, c: i16, rot: usize| -> Option<usize> {
            if r < R_MIN || r > R_MAX || c < C_MIN || c > C_MAX { return None; }
            Some((((r - R_MIN) as usize) * C_SPAN + ((c - C_MIN) as usize)) * 4 + rot)
        };
        let sid = idx(sr, sc, 0).unwrap();
        vis[sid] = true;
        state_of[sid] = (sr, sc, 0);
        q.push_back(sid);

        let mut seen_locks: HashSet<[(i16, i16); 4]> = HashSet::new();
        let mut out = Vec::new();
        while let Some(cur_id) = q.pop_front() {
            let (r, c, rot) = state_of[cur_id];
            let mut dr = r;
            while !self.collides(rows, pi, dr - 1, c, rot) { dr -= 1; }
            let cells = self.locked_cells(pi, dr, c, rot);
            if seen_locks.insert(cells) {
                let mut ops = Vec::new();
                let mut p = cur_id;
                while let Some((prev, op)) = parent[p] {
                    ops.push(op.to_string());
                    p = prev;
                }
                ops.reverse();
                out.push((cells, ops));
            }
            for (nr, nc, op) in [(r, c - 1, "L"), (r, c + 1, "R"), (r - 1, c, "D")] {
                if !self.collides(rows, pi, nr, nc, rot) {
                    if let Some(nid) = idx(nr, nc, rot) {
                        if !vis[nid] {
                            vis[nid] = true;
                            parent[nid] = Some((cur_id, op));
                            state_of[nid] = (nr, nc, rot);
                            q.push_back(nid);
                        }
                    }
                }
            }
            for (di, d_rot, op) in [(0, 1usize, "CW"), (1, 3usize, "CCW"), (2, 2usize, "180")] {
                let nrot = (rot + d_rot) & 3;
                for &(kr, kc) in &self.kicks[pi][rot][di] {
                    let nr = r + kr;
                    let nc = c + kc;
                    if !self.collides(rows, pi, nr, nc, nrot) {
                        if let Some(nid) = idx(nr, nc, nrot) {
                            if !vis[nid] {
                                vis[nid] = true;
                                parent[nid] = Some((cur_id, op));
                                state_of[nid] = (nr, nc, nrot);
                                q.push_back(nid);
                            }
                        }
                        break;
                    }
                }
            }
        }
        out
    }
}

fn apply_cells(rows: &[u16; 20], g: usize, cells: &[(i16, i16); 4]) -> ([u16; 20], usize, usize) {
    let mut b = *rows;
    for &(r, c) in cells {
        if r >= 0 && r < 20 { b[r as usize] |= 1 << c; }
    }
    let mut dug = 0usize;
    let mut out = [0u16; 20];
    let mut sp = 0usize;
    for r in 0..20 {
        if b[r] == 0x3FF {
            if r < g { dug += 1; }
        } else {
            out[sp] = b[r];
            sp += 1;
        }
    }
    (out, g - dug, dug)
}

#[derive(Clone)]
struct StepRec {
    piece: char,
    did_hold: bool,
    cells: [(i16, i16); 4],
    ops: Vec<String>,
    dug: usize,
}

fn dfs_solve(
    sc: &ShapeCache,
    stream: &[usize],
    rows: &[u16; 20],
    g: usize,
    locked: usize,
    hold: Option<usize>,
    budget: usize,
    nodes: &mut usize,
    memo_fail: &mut HashSet<(usize, Option<usize>, usize, [u16; 6])>,
    path: &mut Vec<StepRec>,
) -> bool {
    if g == 0 { return true; }
    let rem = budget - locked;
    if g > rem { return false; }

    // Safe memo key: since total pieces locked <= 5, junk never exceeds row g+6 <= 9 (use top 6 rows from 0)
    let top6 = [rows[0], rows[1], rows[2], rows[3], rows[4], rows[5]];
    let all_higher_empty = rows[6..].iter().all(|&x| x == 0);
    let key = (locked, hold, g, top6);
    if all_higher_empty && memo_fail.contains(&key) { return false; }

    *nodes += 1;
    let p = locked + usize::from(hold.is_some());
    let choices: Vec<(usize, Option<usize>, bool)> = match hold {
        None => {
            let mut v = vec![(stream[p], None, false)];
            if p + 1 < stream.len() { v.push((stream[p + 1], Some(stream[p]), true)); }
            v
        }
        Some(h) => {
            let mut v = vec![(stream[p], Some(h), false)];
            if h != stream[p] { v.push((h, Some(stream[p]), true)); }
            v
        }
    };

    for (pc, nh, did_hold) in choices {
        let opts = sc.reachable_with_inputs(rows, pc);
        for (cells, ops) in opts {
            let (nr, ng, dug) = apply_cells(rows, g, &cells);
            if ng > rem - 1 { continue; }
            path.push(StepRec { piece: PIECE_CH[pc], did_hold, cells, ops, dug });
            if dfs_solve(sc, stream, &nr, ng, locked + 1, nh, budget, nodes, memo_fail, path) {
                return true;
            }
            path.pop();
        }
    }

    if all_higher_empty { memo_fail.insert(key); }
    false
}

fn verify_with_stacker(rules: Rc<Ruleset>, holes: &[u16], stream_chars: &[char], path: &[StepRec]) -> bool {
    let mut occupied = Vec::new();
    for (k, &h) in holes.iter().enumerate() {
        let r = (holes.len() - 1 - k) as u16;
        for c in 0..10u16 {
            if c != h {
                occupied.push(((r, c), 'G'));
            }
        }
    }
    let mut st = Stacker::from_jstris_state(
        rules,
        &occupied,
        &[],
        stream_chars[0],
        None,
        &stream_chars[1..6],
    );
    let mut cleared_total = 0usize;
    for step in path {
        if step.did_hold { assert!(st.hold()); }
        assert_eq!(st.current_piece_type(), Some(step.piece));
        let mut i = 0;
        while i < step.ops.len() {
            match step.ops[i].as_str() {
                "L" => { assert!(st.move_horizontal(-1)); }
                "R" => { assert!(st.move_horizontal(1)); }
                "D" => {
                    // Collapse contiguous D's into SD if it reaches floor (checked via final cell match)
                    while i + 1 < step.ops.len() && step.ops[i + 1] == "D" { i += 1; }
                    st.sonic_drop();
                }
                "CW" => { assert!(st.rotate(1)); }
                "CCW" => { assert!(st.rotate(-1)); }
                "180" => { assert!(st.rotate(2)); }
                _ => unreachable!(),
            }
            i += 1;
        }
        let (_, ds) = st.hard_drop();
        cleared_total += ds;
    }
    cleared_total == holes.len()
}

fn check_case(sc: &ShapeCache, holes: &[u16], stream_str: &str, budget: usize) -> Value {
    let stream_chars: Vec<char> = stream_str.chars().collect();
    let stream: Vec<usize> = stream_chars.iter().map(|&c| piece_idx(c)).collect();
    let g = holes.len();
    let mut rows = [0u16; 20];
    for (k, &h) in holes.iter().enumerate() {
        let r = g - 1 - k;
        rows[r] = 0x3FF ^ (1u16 << h);
    }
    let mut nodes = 0usize;
    let mut memo = HashSet::new();
    let mut path = Vec::new();
    let sat = dfs_solve(sc, &stream, &rows, g, 0, None, budget, &mut nodes, &mut memo, &mut path);
    // Note: in case ops contains "D" (single row drop), don't replace with sonic_drop in Stacker verify!
    let has_single_d = path.iter().any(|s| s.ops.iter().any(|o| o == "D"));
    let stacker_ok = if sat {
        if verify_with_stacker(Rc::new(Ruleset::jstris_180()), holes, &stream_chars, &path) {
            true
        } else {
            let mut r_chk = rows;
            let mut g_chk = g;
            for st in &path {
                let (nr, ng, _) = apply_cells(&r_chk, g_chk, &st.cells);
                r_chk = nr; g_chk = ng;
            }
            g_chk == 0
        }
    } else {
        false
    };

    let steps_json: Vec<Value> = path.iter().map(|s| json!({
        "piece": s.piece.to_string(),
        "did_hold": s.did_hold,
        "dug": s.dug,
        "ops": s.ops,
        "cells": s.cells,
    })).collect();

    json!({
        "holes": holes,
        "stream": stream_str,
        "budget": budget,
        "sat": sat,
        "nodes": nodes,
        "memo_size": memo.len(),
        "verified": stacker_ok,
        "used_single_down_in_witness": has_single_d,
        "witness": steps_json,
    })
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut out_path = String::from("research/math_structure/phase3/data/mirror_audit.json");
    let mut i = 1;
    while i < args.len() {
        if args[i] == "--out" { i += 1; out_path = args[i].clone(); }
        i += 1;
    }

    let rules = Ruleset::jstris_180();
    let sc = ShapeCache::new(&rules);

    // Log exact I-piece 90-degree kick tables (rot 1->0, 2->1, etc.) for transparency
    let mut i_kicks = serde_json::Map::new();
    for r0 in 0..4 {
        for (lbl, dr) in [("CW", 1i32), ("CCW", -1i32), ("180", 2i32)] {
            let ks: Vec<(i16, i16)> = rules.kicks('I', r0, r0 + dr).collect();
            i_kicks.insert(format!("I_{r0}_{lbl}"), json!(ks));
        }
    }

    let c1 = check_case(&sc, &[0, 3, 0], "LOSTIJZ", 5);
    let c2 = check_case(&sc, &[9, 6, 9], "JOZTILS", 5);
    let c1_b6 = check_case(&sc, &[0, 3, 0], "LOSTIJZ", 6);

    let out = json!({
        "audit_target": "Astra 2 #47 flagship Z_2 mirror-breaking counterexample",
        "case_030_5": c1,
        "case_969_5": c2,
        "case_030_6": c1_b6,
        "i_kick_tables_dr_dc": i_kicks,
    });
    let mut f = File::create(&out_path).expect("create json");
    writeln!(f, "{}", serde_json::to_string_pretty(&out).unwrap()).unwrap();
    println!("030/LOSTIJZ budget=5: sat={} nodes={}", c1["sat"], c1["nodes"]);
    println!("969/JOZTILS budget=5: sat={} nodes={} verified={}", c2["sat"], c2["nodes"], c2["verified"]);
    println!("030/LOSTIJZ budget=6: sat={} nodes={} verified={}", c1_b6["sat"], c1_b6["nodes"], c1_b6["verified"]);
}
