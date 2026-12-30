#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/audit.rs"));
type Board = (Vec<u16>, String, Vec<u8>);
type Row = (usize, usize, usize, Board, Board);
type Real = (Cap, usize, char, usize, bool);
#[derive(Clone, Copy, PartialEq, Eq)]
enum Kind {
    Static,
    Vertical,
    Legal,
}
use Kind::*;

fn seq(w: &str) -> Vec<char> {
    w.chars().collect()
}
fn hole_pose(s: &Shape, r: usize, h: u8) -> Pos {
    let &(y, x) = s.cells[r].iter().min().unwrap();
    Pos(-y, h as i16 - x, r as i32)
}
fn sky(s: &Shape, b: &Cap, g: usize) -> bool {
    highest(b) < s.start(g).0 as usize
}
fn vertical(s: &Shape, b: &Cap, u: Pos) -> bool {
    s.cells[u.2 as usize].iter().all(|&(y, x)| {
        let i = 0.max(u.0 + y - 1) as usize;
        b[i..].iter().all(|r| r >> (u.1 + x) & 1 == 0)
    })
}
fn enumerate(s: &Shape, b: &Cap, g: usize, h: u8, dug: bool, kind: Kind) -> Vec<Cap> {
    assert!(highest(b) + g <= 19);
    let mut out = Vec::new();
    if dug {
        let mut detailed = false;
        for r in 0..4 {
            let u = hole_pose(s, r, h);
            if !s.ok(b, h, u) {
                continue;
            }
            let direct = vertical(s, b, u);
            if kind == Legal && (!direct || !sky(s, b, g)) {
                detailed = true;
                break;
            }
            if kind == Static || direct {
                let v = s.result(b, u).1;
                if !out.contains(&v) {
                    out.push(v);
                }
            }
        }
        if !detailed {
            return out;
        }
    }
    if kind == Legal {
        return s
            .reach(b, g, false)
            .locks
            .into_iter()
            .filter_map(|((d, v), m)| (d == dug && m >> h & 1 != 0).then_some(v))
            .collect();
    }
    assert!(!dug);
    for r in 0..4 {
        let low = s.cells[r].iter().map(|a| a.0).min().unwrap();
        for x in -3..10 {
            for y in 1 - low..=highest(b) as i16 + 1 - low {
                let u = Pos(y, x, r as i32);
                if !s.ok(b, h, u) || s.ok(b, h, Pos(y - 1, x, r as i32)) {
                    continue;
                }
                if kind == Vertical && !vertical(s, b, u) {
                    continue;
                }
                let v = s.result(b, u).1;
                if !out.contains(&v) {
                    out.push(v)
                }
            }
        }
    }
    out
}

struct Sol<'a> {
    lib: &'a Lib,
    hand: Vec<char>,
    columns: &'a [u8],
    kind: Kind,
    cache: HashMap<Real, usize>,
    oracle: bool,
    left: usize,
}
impl<'a> Sol<'a> {
    fn new(
        lib: &'a Lib,
        w: &str,
        columns: &'a [u8],
        kind: Kind,
        oracle: bool,
        left: usize,
    ) -> Self {
        Self {
            lib,
            hand: seq(w),
            columns,
            kind,
            cache: HashMap::new(),
            oracle,
            left,
        }
    }
    fn depth(&mut self, b: Cap, g: usize, hold: char, depth: usize, used: bool) -> usize {
        let k = (b, g, hold, depth, used);
        if depth == self.columns.len() {
            return depth;
        }
        if let Some(&x) = self.cache.get(&k) {
            return x;
        }
        let h = self.columns[depth];
        let mut best = depth;
        for (p, next) in choices(hold, self.hand[depth + 1 + used as usize]) {
            for v in enumerate(&self.lib[&p], &b, g, h, true, self.kind) {
                best = best.max(self.depth(v, (g - 1).max(3), next, depth + 1, used));
                if best == self.columns.len() {
                    return best;
                }
            }
        }
        if !used {
            for (p, next) in choices(hold, self.hand[depth + 1]) {
                if self.oracle {
                    best = best.max(self.depth(b, g, next, depth, true));
                } else {
                    for v in enumerate(&self.lib[&p], &b, g, h, false, self.kind) {
                        let ng = advance(&b, &v, g, self.left - depth);
                        best = best.max(self.depth(v, ng, next, depth, true));
                        if best == self.columns.len() {
                            return best;
                        }
                    }
                }
            }
        }
        self.cache.insert(k, best);
        best
    }
}
fn distances(lib: &Lib, rows: &[u16], g: usize, w: &str, holes: &[u8], left: usize) -> [usize; 6] {
    let b = cap(rows);
    let solve = |kind, oracle, extra| {
        let mut s = Sol::new(lib, w, holes, kind, oracle, left);
        if extra {
            s.depth(b, g, s.hand[0], 0, false)
        } else {
            s.hand.insert(0, '-');
            s.depth(b, g, s.hand[1], 0, true)
        }
    };
    // Direct lower bound allows a straight path whenever the spawn layer is clear.
    // In tall positions use the high-layer equivalence for digs (see text).
    let a = solve(Vertical, true, true);
    let b0 = solve(Static, true, true);
    let l = solve(Vertical, false, true);
    let u = solve(Static, false, true);
    let f = solve(Legal, false, false);
    let r = solve(Legal, false, true);
    assert!(a <= b0 && l <= r && r <= u && f <= r);
    [a, b0, l, u, f, r]
}
fn main() {
    let mode = std::env::args().nth(1).unwrap_or_default();
    let lib = library();
    for line in io::stdin().lock().lines() {
        let row: Row = serde_json::from_str(&line.unwrap()).unwrap();
        if mode == "paths" || mode == "engine" {
            paths::trial(&lib, row, mode == "engine");
            continue;
        }
        if !mode.is_empty() {
            batch::trial(&lib, row, &mode);
            continue;
        }
        let (game, k, left, _, (b, w, holes)) = row;
        let results = distances(&lib, &b, 9, &w, &holes[..5], left);
        println!("{}", serde_json::to_string(&(game, k, results)).unwrap());
    }
}
mod batch;
mod paths;
