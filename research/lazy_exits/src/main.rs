//! Mask-valued, acyclic reachability. One row per public root, no reference answers.
include!(concat!(env!("OUT_DIR"), "/end_moves.rs"));
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::io::{self, BufRead};
type Mask = u64;

#[derive(Deserialize)]
struct Root {
    b: [u16; 9],
    hold: char,
    holes: String,
    tape: String,
    cross: usize,
    words: Vec<String>,
}
#[derive(Copy, Clone, Serialize, Eq, PartialEq, Hash, Ord, PartialOrd)]
struct State(usize, usize, Cap, char); // locks, digs, bottom first, held

#[derive(Clone, Copy)]
struct Candidate {
    to: State,
    guard: Mask,
    piece: char,
    swap: bool,
}
type Edge = (State, Mask, String);
type Table = BTreeMap<State, Vec<Edge>>;
#[derive(Default, Serialize)]
struct Counts {
    geom_nodes: usize,
    geom_edges: usize,
    exact_nodes: usize,
    move_queries: usize,
    tested: usize,
    exact_edges: usize,
    graph_edges: usize,
    peak: usize,
}
struct Problem<'a> {
    lib: &'a BTreeMap<char, Shape>,
    shapes: &'a BTreeMap<char, Vec<Vec<u16>>>,
    draws: Vec<Vec<(char, Mask)>>,
    all: Mask,
    holes: Vec<u8>,
    cut: usize,
    upper: HashMap<State, Mask>,
    legal: HashMap<State, (Mask, Vec<Edge>)>,
    controls: HashMap<(Cap, usize, char, bool), BTreeMap<Cap, String>>,
    stats: Counts,
    direct: bool,
}
// All static placements of the occupied rows, without imposing movement.
fn footprints(piece: &Shape) -> Vec<Vec<u16>> {
    let mut all = BTreeSet::new();
    for c in &piece.cells {
        let y0 = c.iter().map(|p| p.0).min().unwrap();
        let left = c.iter().map(|p| p.1).min().unwrap();
        let right = c.iter().map(|p| p.1).max().unwrap();
        for x in -left..(10 - right) {
            let mut rows = vec![];
            for &(y, dx) in c {
                let r = (y - y0) as usize;
                if rows.len() <= r {
                    rows.resize(r + 1, 0u16);
                }
                rows[r] |= 1 << (x + dx);
            }
            all.insert(rows);
        }
    }
    all.into_iter().collect()
}
impl Problem<'_> {
    fn dead(&self, State(n, d, b, _): State) -> bool {
        let col = 1 << self.holes[d];
        b[0] & col != 0 && b[0].count_ones() + 4 * ((2 - (n - d)) as u32) < 10
    }
    fn children(&self, State(n, d, b, h): State) -> Vec<Candidate> {
        let mut out = vec![];
        let top = b.iter().rposition(|&m| m != 0).map_or(0, |i| i + 1);
        let hole = 1 << self.holes[d];
        let mut occupied = [0; 16];
        occupied[0] = FULL ^ hole;
        occupied[1..].copy_from_slice(&b);
        for dig in [true, false] {
            if !dig && n - d == 2 {
                continue;
            }
            if dig && b[0] & hole != 0 {
                continue;
            }
            for &(c, guard) in &self.draws[n] {
                for (piece, hold, swap) in [(c, h, false), (h, c, true)] {
                    if swap && c == h {
                        continue;
                    }
                    for rows in &self.shapes[&piece] {
                        if dig && rows[0] != hole {
                            continue;
                        }
                        let ys = if dig { 0..=0 } else { 1..=top + 1 };
                        for y in ys {
                            if rows
                                .iter()
                                .enumerate()
                                .any(|(j, v)| occupied[y + j] & v != 0)
                            {
                                continue;
                            }
                            // A non-dig may be supported at a higher cell even when its foot is over the hole.
                            if !dig
                                && rows
                                    .iter()
                                    .enumerate()
                                    .all(|(j, v)| occupied[y + j - 1] & v == 0)
                            {
                                continue;
                            }
                            let mut next = [0; 15];
                            let mut k = 0;
                            for r in 1..=top.max(y + rows.len() - 1) {
                                let mask = occupied[r]
                                    | if r >= y && r - y < rows.len() {
                                        rows[r - y]
                                    } else {
                                        0
                                    };
                                if mask != FULL {
                                    next[k] = mask;
                                    k += 1
                                }
                            }
                            out.push(Candidate {
                                to: State(n + 1, d + usize::from(dig), next, hold),
                                guard,
                                piece,
                                swap,
                            });
                        }
                    }
                }
            }
        }
        out
    }
    fn relaxed(&mut self, x: State) -> Mask {
        if x.1 == self.holes.len() {
            return self.all;
        }
        if self.dead(x) {
            return 0;
        }
        if let Some(&u) = self.upper.get(&x) {
            return u;
        }
        self.stats.geom_nodes += 1;
        let mut u = 0;
        for e in self.children(x) {
            if e.guard & !u == 0 {
                continue;
            }
            self.stats.geom_edges += 1;
            u |= e.guard & self.relaxed(e.to);
            if u == self.all {
                break;
            }
        }
        self.upper.insert(x, u);
        u
    }
    fn controls(&mut self, x: State, c: Candidate) -> Option<String> {
        let key = (x.2, x.1, c.piece, c.to.1 != x.1);
        let map = self.controls.entry(key).or_insert_with(|| {
            self.stats.move_queries += 1;
            let map =
                self.lib[&c.piece].moves(&x.2, self.holes[x.1], self.holes.len() - x.1, key.3);
            self.stats.tested += map.len();
            map
        });
        map.get(&c.to.2)
            .map(|s| if c.swap { format!("H{s}") } else { s.clone() })
    }
    // All words are interpreted at the root. A mask here evaluates a continuation
    // independently of the path to x. Its guards are intersected by the parent.
    fn exact(&mut self, x: State) -> Mask {
        if x.1 == self.holes.len() {
            return self.all;
        }
        if let Some(r) = self.legal.get(&x) {
            return r.0;
        }
        let bound = if self.direct {
            self.all
        } else {
            self.relaxed(x)
        };
        if bound == 0 || self.dead(x) {
            return 0;
        }
        self.stats.exact_nodes += 1;
        let mut answer = 0;
        let mut edges = vec![];
        for c in self.children(x) {
            if c.guard & !answer == 0 {
                continue;
            }
            if !self.direct && c.guard & !answer & self.relaxed(c.to) == 0 {
                continue;
            }
            let Some(cmd) = self.controls(x, c) else {
                continue;
            };
            let mask = self.exact(c.to) & c.guard;
            if mask & !answer != 0 {
                self.stats.exact_edges += 1;
                answer |= mask;
                edges.push((c.to, mask, cmd));
                if answer == bound {
                    break;
                }
            }
        }
        assert_eq!(answer & !bound, 0);
        self.legal.insert(x, (answer, edges));
        answer
    }
    // A fixed path through the crossing and through the second lock. Try paths
    // already paid for by the DP. Failure here never proves a lower bound.
    fn saturate(&self, root: State, u: Mask) -> Option<Table> {
        let mut remaining = u;
        while remaining != 0 {
            let bit = remaining & remaining.wrapping_neg();
            let mut x = root;
            let mut table = Table::new();
            let mut mask = u;
            while x.1 < self.cut || x.0 < 2 {
                let e = self.legal[&x].1.iter().find(|e| e.1 & bit != 0).unwrap();
                mask &= e.1;
                table.insert(x, vec![e.clone()]);
                x = e.0;
            }
            // Equal guards along the prefix imply common commands and a common exit.
            // At n>=7, tags on the edges include the consumed source.
            if mask == u {
                self.witness(x, &mut table);
                return Some(table);
            }
            remaining &= !bit;
        }
        None
    }
    fn witness(&self, x: State, out: &mut Table) {
        if out.contains_key(&x) {
            return;
        }
        if x.1 == self.holes.len() {
            out.insert(x, vec![]);
            return;
        }
        let edges = &self.legal[&x].1;
        for e in edges {
            self.witness(e.0, out);
        }
        out.insert(x, edges.clone());
    }
    // Expand a shared AND/OR circuit, never an (a,b,exit,word) path list.
    fn expand(&mut self, x: State, out: &mut Table) {
        if out.contains_key(&x) {
            return;
        }
        let mut live = vec![];
        if x.1 < self.holes.len() {
            let mut seen = BTreeSet::new();
            for c in self.children(x) {
                if !self.direct && c.guard & self.relaxed(c.to) == 0 {
                    continue;
                }
                let Some(cmd) = self.controls(x, c) else {
                    continue;
                };
                let m = c.guard & self.exact(c.to);
                if m != 0 && seen.insert((c.to, m)) {
                    self.expand(c.to, out);
                    live.push((c.to, m, cmd));
                }
            }
            assert_eq!(self.exact(x), live.iter().fold(0, |v, e| v | e.1));
        }
        out.insert(x, live);
    }
    fn emit(&mut self, root: State, mode: &str) -> serde_json::Value {
        let oracle = self.exact(root);
        let mut graph = Table::new();
        let kind = if oracle == 0 {
            "zero"
        } else if let Some(t) = if mode == "full" {
            None
        } else {
            self.saturate(root, oracle)
        } {
            graph = t;
            "fixed"
        } else {
            self.expand(root, &mut graph);
            "circuit"
        };
        let ids: BTreeMap<_, _> = graph
            .keys()
            .copied()
            .enumerate()
            .map(|(i, x)| (x, i))
            .collect();
        let mut rows = vec![];
        for (&x, edges) in &graph {
            let h = x.2.iter().rposition(|&v| v != 0).map_or(0, |k| k + 1);
            self.stats.peak = self.stats.peak.max(h + self.holes.len() - x.1);
            assert!(self.stats.peak <= 19);
            self.stats.graph_edges += edges.len();
            let links: Vec<_> = edges.iter().map(|e| (ids[&e.0], e.1, &e.2)).collect();
            rows.push((x, links));
        }
        serde_json::json!([kind, oracle, self.stats, rows])
    }
}
fn main() {
    let mode = std::env::args()
        .nth(1)
        .unwrap_or_else(|| "lazy".to_string());
    assert!(["lazy", "full", "direct"].contains(&mode.as_str()));
    let r = Ruleset::jstris_180();
    let lib: BTreeMap<_, _> = TYPES.chars().map(|p| (p, Shape::new(&r, p))).collect();
    let shapes = lib.iter().map(|(&p, s)| (p, footprints(s))).collect();
    for line in io::stdin().lock().lines() {
        let start = std::time::Instant::now();
        let z: Root = serde_json::from_str(&line.unwrap()).unwrap();
        let m = z.holes.len();
        assert!((5..=6).contains(&m) && z.cross > 0 && z.cross < m && z.tape.len() == 6);
        assert!(z.words.len() <= 42 && !z.words.is_empty());
        let all = (1 << z.words.len()) - 1;
        let mut draws: Vec<_> = z.tape.chars().map(|p| vec![(p, all)]).collect();
        for n in 0..m - 4 {
            let mut bucket = BTreeMap::new();
            for (i, w) in z.words.iter().enumerate() {
                *bucket.entry(w.as_bytes()[n] as char).or_insert(0) |= 1 << i;
            }
            draws.push(bucket.into_iter().collect());
        }
        let mut b = [0; 15];
        b[..9].copy_from_slice(&z.b);
        assert!(b[6..].iter().all(|&x| x == 0));
        let mut p = Problem {
            lib: &lib,
            shapes: &shapes,
            draws,
            all,
            holes: z.holes.bytes().map(|v| v - 48).collect(),
            cut: z.cross,
            upper: HashMap::new(),
            legal: HashMap::new(),
            controls: HashMap::new(),
            stats: Counts::default(),
            direct: mode == "direct",
        };
        println!("{}", p.emit(State(0, 0, b, z.hold), &mode));
        eprintln!("{}", start.elapsed().as_nanos());
    }
}
