//! Relative move geometry adapted from ../lazy_exits. G and the reveal clock now vary.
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
    g: usize,
    words: Vec<String>,
}
#[derive(Copy, Clone, Serialize, Eq, PartialEq, Hash, Ord, PartialOrd)]
struct State(usize, usize, Cap, char, usize); // n, d, bottom first, held, visible G

#[derive(Clone, Copy)]
struct Candidate {
    to: State,
    guard: Mask,
    piece: char,
    swap: bool,
}

type Wins = [Mask; 10];
type Edge = (State, Mask, String);
type Finish = Vec<(Mask, Vec<String>)>;
struct Problem<'a> {
    lib: &'a BTreeMap<char, Shape>,
    shapes: &'a BTreeMap<char, Vec<Vec<u16>>>,
    draws: Vec<Vec<(char, Mask)>>,
    all: Mask,
    holes: Vec<u8>,
    upper: HashMap<(State, u8), bool>,
    wins: BTreeMap<State, (Wins, Vec<Edge>, Vec<(u8, Finish)>)>,
    controls: HashMap<(Cap, u8, usize, char, bool), BTreeMap<Cap, String>>,
    peak: usize,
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
    fn dead(&self, State(n, d, b, _, _): State, hole: u8) -> bool {
        let col = 1 << hole;
        b[0] & col != 0 && b[0].count_ones() + 4 * ((2 - (n - d)) as u32) < 10
    }
    fn children(&self, State(n, d, b, h, g): State, col: u8) -> Vec<Candidate> {
        let mut out = vec![];
        let top = b.iter().rposition(|&m| m != 0).map_or(0, |i| i + 1);
        let hole = 1 << col;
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
                            let g2 = if dig {
                                g.saturating_sub(1).max(3)
                            } else if k < top.max(y + rows.len() - 1) {
                                g
                            } else {
                                9
                            };
                            out.push(Candidate {
                                to: State(n + 1, d + usize::from(dig), next, hold, g2),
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

    fn control(&mut self, s: State, col: u8, c: Candidate) -> Option<String> {
        let key = (s.2, col, s.4, c.piece, c.to.1 != s.1);
        let lib = self.lib;
        let tab = self
            .controls
            .entry(key)
            .or_insert_with(|| lib[&c.piece].moves(&s.2, col, s.4, key.4));
        let cmd = tab.get(&c.to.2)?;
        let peak = c.to.2.iter().rposition(|&r| r != 0).map_or(0, |j| j + 1) + c.to.4;
        self.peak = self.peak.max(peak);
        assert!(peak <= 19);
        Some(if c.swap {
            format!("H{cmd}")
        } else {
            cmd.clone()
        })
    }
    fn possible(&mut self, s: State, col: u8) -> bool {
        if self.dead(s, col) {
            return false;
        }
        if let Some(&r) = self.upper.get(&(s, col)) {
            return r;
        }
        let mut result = false;
        for c in self.children(s, col) {
            let t = c.to;
            if t.1 > self.holes.len() {
                return true;
            }
            let ok = if t.1 < self.holes.len() {
                self.possible(t, self.holes[t.1])
            } else if s.1 == t.1 {
                self.possible(t, col)
            } else {
                (0..10u8).any(|x| x != col && self.possible(t, x))
            };
            if ok {
                result = true;
                break;
            }
        }
        self.upper.insert((s, col), result);
        result
    }
    fn maybe(&mut self, t: State) -> bool {
        if t.1 < self.holes.len() {
            return self.possible(t, self.holes[t.1]);
        }
        let last = *self.holes.last().unwrap();
        (0..10u8).any(|x| x != last && self.possible(t, x))
    }
    // After all original rows have gone, both the hole and the relevant
    // source letters are public. One witness per successful world suffices.
    fn finish(&mut self, s: State, x: u8, need: Mask) -> Finish {
        if self.dead(s, x) {
            return vec![];
        }
        let mut ans = vec![];
        let mut todo = need;
        for c in self.children(s, x) {
            let tag = todo & c.guard;
            if tag == 0 {
                continue;
            }
            let done = c.to.1 > self.holes.len();
            if !done && !self.possible(c.to, x) {
                continue;
            }
            let Some(k) = self.control(s, x, c) else {
                continue;
            };
            if done {
                todo &= !tag;
                ans.push((tag, vec![k]));
            } else {
                for (m, mut p) in self.finish(c.to, x, tag) {
                    todo &= !m;
                    p.insert(0, k.clone());
                    ans.push((m, p));
                }
            }
            if todo == 0 {
                break;
            }
        }
        ans
    }
    fn graph(&mut self, s: State) -> Wins {
        if let Some(z) = self.wins.get(&s) {
            return z.0;
        }
        let mut wins = [0; 10];
        let mut edges = vec![];
        let mut tail = vec![];
        if s.1 == self.holes.len() {
            let last = *self.holes.last().unwrap();
            for x in 0..10u8 {
                if x == last {
                    continue;
                }
                let witness = self.finish(s, x, self.all);
                if witness.is_empty() {
                    continue;
                }
                wins[x as usize] = witness.iter().fold(0, |v, a| v | a.0);
                tail.push((x, witness));
            }
        } else {
            let mut seen = BTreeSet::new();
            let col = self.holes[s.1];
            if self.dead(s, col) {
                return wins;
            }
            for c in self.children(s, col) {
                if !self.maybe(c.to) {
                    continue;
                }
                let Some(k) = self.control(s, col, c) else {
                    continue;
                };
                if !seen.insert((c.to, c.guard)) {
                    continue;
                }
                let m = self.graph(c.to);
                let mut good = false;
                for i in 0..10 {
                    let hit = m[i] & c.guard;
                    if hit != 0 {
                        good = true;
                        wins[i] |= hit;
                    }
                }
                if good {
                    edges.push((c.to, c.guard, k))
                }
            }
        }
        self.wins.insert(s, (wins, edges, tail));
        wins
    }
    fn solve(&mut self, root: State) -> serde_json::Value {
        let possible = self.graph(root);
        let mut ids = BTreeMap::new();
        for (&s, (m, _, _)) in &self.wins {
            if m.iter().any(|&v| v != 0) {
                ids.insert(s, ids.len());
            }
        }
        let mut nodes = vec![];
        for s in ids.keys() {
            let (_, edges, tail) = &self.wins[s];
            let a: Vec<_> = edges.iter().map(|(t, w, k)| (ids[t], w, k)).collect();
            nodes.push((s, a, tail))
        }
        serde_json::json!([
            possible,
            [
                self.upper.len(),
                self.controls.len(),
                self.wins.len(),
                self.peak
            ],
            nodes
        ])
    }
}
fn main() {
    let r = Ruleset::jstris_180();
    let lib: BTreeMap<_, _> = TYPES.chars().map(|p| (p, Shape::new(&r, p))).collect();
    let shapes = lib.iter().map(|(&p, s)| (p, footprints(s))).collect();
    for line in io::stdin().lock().lines() {
        let z: Root = serde_json::from_str(&line.unwrap()).unwrap();
        assert!((3..=5).contains(&z.g) && z.g == z.holes.len() && z.tape.len() == 6);
        assert!(z.words.len() <= 42 && !z.words.is_empty());
        let all = (1 << z.words.len()) - 1;
        let mut draws: Vec<_> = z.tape.chars().map(|p| vec![(p, all)]).collect();
        for n in 0..z.g - 3 {
            let mut bucket = BTreeMap::new();
            for (i, w) in z.words.iter().enumerate() {
                *bucket.entry(w.as_bytes()[n] as char).or_insert(0) |= 1 << i;
            }
            draws.push(bucket.into_iter().collect());
        }
        let mut b = [0; 15];
        b[..9].copy_from_slice(&z.b);
        assert!(b[2..].iter().all(|&v| v == 0));
        let mut p = Problem {
            lib: &lib,
            shapes: &shapes,
            draws,
            all,
            holes: z.holes.bytes().map(|v| v - 48).collect(),
            upper: HashMap::new(),
            controls: HashMap::new(),
            wins: BTreeMap::new(),
            peak: 0,
        };
        println!("{}", p.solve(State(0, 0, b, z.hold, z.g)));
    }
}
