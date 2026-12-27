// Legal moves use the archived BFS. The projected and full geometric bounds
// only use the piece shapes, without kick tables or movement assumptions.
include!("../../prep_timing/edges.rs");
use serde::Deserialize;
use std::collections::{HashMap, HashSet};
use std::io::{self, BufRead};
#[derive(Deserialize)]
struct Request {
    b: Cap,
    holes: String,
    hold: char,
    tape: String,
    left: usize,
    goal: usize,
}
type Board = [u16; 16];
type Stamp = Vec<u16>;
fn stamps(lib: &BTreeMap<char, Shape>) -> BTreeMap<char, Vec<Stamp>> {
    lib.iter()
        .map(|(&p, s)| {
            let mut masks = BTreeSet::new();
            for a in &s.cells {
                let bot = a.iter().map(|x| x.0).min().unwrap();
                for dx in
                    -a.iter().map(|x| x.1).min().unwrap()..10 - a.iter().map(|x| x.1).max().unwrap()
                {
                    let mut m = vec![0; (1 + a.iter().map(|x| x.0).max().unwrap() - bot) as usize];
                    for &(y, x) in a {
                        m[(y - bot) as usize] |= 1 << (x + dx);
                    }
                    masks.insert(m);
                }
            }
            (p, masks.into_iter().collect())
        })
        .collect()
}
fn mass(b: &Cap) -> u32 {
    b.iter().map(|r| r.count_ones()).sum()
}
fn enlarge(b: &Cap, k: usize) -> Board {
    let mut a = [0; 16];
    let n = k.min(9);
    a[..n].copy_from_slice(&b[..n]);
    a
}
fn choices(c: char, h: char) -> impl Iterator<Item = (char, char)> {
    [(c, h), (h, c)]
        .into_iter()
        .take(if c == h { 1 } else { 2 })
}
type Key = (Board, usize, char, usize, usize);
#[derive(Default)]
struct Work {
    seen: HashMap<Key, bool>,
    nodes: usize,
    cuts: usize,
    probes: usize,
}
struct Solver<'a> {
    shapes: &'a BTreeMap<char, Shape>,
    mask: &'a BTreeMap<char, Vec<Stamp>>,
    req: &'a Request,
    tape: Vec<char>,
    holes: Vec<u8>,
}
impl Solver<'_> {
    // k=16 denotes full grounded geometry. Partial boards permanently lose
    // rows that clear, leaving an arbitrary exterior at each decision.
    fn possible(
        &self,
        w: &mut Work,
        b: Board,
        k: usize,
        h: char,
        n: usize,
        d: usize,
        limit: usize,
    ) -> bool {
        if d == self.req.goal {
            return true;
        }
        let key = (b, k, h, n, d);
        if let Some(&v) = w.seen.get(&key) {
            return v;
        }
        w.nodes += 1;
        let ok = self.test(w, b, k, h, n, d, limit);
        w.seen.insert(key, ok);
        ok
    }
    fn test(
        &self,
        w: &mut Work,
        b: Board,
        k: usize,
        h: char,
        n: usize,
        d: usize,
        limit: usize,
    ) -> bool {
        let hole = 1u16 << self.holes[d];
        let full = k == 16;
        let height = b.iter().rposition(|&r| r != 0).map_or(0, |i| i + 1);
        let blocked = k > 0 && b[0] & hole != 0;
        if blocked && b[0].count_ones() + 4 * ((limit + d - n) as u32) < 10 {
            return false;
        }
        for dig in [true, false] {
            if dig && blocked || !dig && n - d >= limit {
                continue;
            }
            for (p, next) in choices(self.tape[n], h) {
                let mut uniq = HashSet::new();
                if !dig && !full {
                    // Whole piece above the remembered rows.
                    if self.possible(w, b, k, next, n + 1, d, limit) {
                        return true;
                    }
                    uniq.insert((b, k));
                }
                for piece in &self.mask[&p] {
                    if dig && piece[0] != hole {
                        continue;
                    }
                    let last = if dig {
                        0
                    } else if full {
                        height + 1
                    } else {
                        k
                    };
                    'landing: for y in usize::from(!dig)..=last {
                        let mut a = b;
                        let mut support = dig;
                        for (j, &m) in piece.iter().enumerate() {
                            let z = y + j;
                            if z > 0 && z <= k {
                                if b[z - 1] & m != 0 {
                                    continue 'landing;
                                }
                                a[z - 1] |= m;
                            }
                            if z > 0 {
                                let v = if z == 1 {
                                    FULL ^ hole
                                } else if z - 1 <= k {
                                    b[z - 2]
                                } else if full {
                                    0
                                } else {
                                    FULL ^ if j == 0 { 0 } else { piece[j - 1] }
                                };
                                if v & m != 0 {
                                    support = true
                                }
                            }
                        }
                        if !support {
                            continue;
                        }
                        assert!(!full || y + piece.len() - 1 <= k);
                        let mut t = 0;
                        for x in 0..k {
                            if a[x] != FULL {
                                a[t] = a[x];
                                t += 1;
                            }
                        }
                        a[t..k].fill(0);
                        if full {
                            t = k
                        }
                        if uniq.insert((a, t))
                            && self.possible(w, a, t, next, n + 1, d + usize::from(dig), limit)
                        {
                            return true;
                        }
                    }
                }
            }
        }
        false
    }
    fn legal(
        &self,
        w: &mut Work,
        b: Cap,
        g: usize,
        h: char,
        n: usize,
        d: usize,
        limit: usize,
        cut: usize,
        path: &mut Vec<String>,
    ) -> bool {
        if d == self.req.goal {
            return true;
        }
        w.probes += 1;
        if cut <= 16 && !self.possible(w, enlarge(&b, cut), cut, h, n, d, limit) {
            w.cuts += 1;
            return false;
        }
        for dig in [true, false] {
            if !dig && n - d >= limit {
                continue;
            }
            for (used, next) in choices(self.tape[n], h) {
                for (v, keys) in self.shapes[&used].moves(&b, self.holes[d], g, dig) {
                    let e = d + usize::from(dig);
                    let size = if dig {
                        (g - 1).max(3)
                    } else if mass(&v) > mass(&b) {
                        9
                    } else {
                        g
                    };
                    path.push(if used == h && h != self.tape[n] {
                        format!("H{keys}")
                    } else {
                        keys
                    });
                    if self.legal(
                        w,
                        v,
                        size.min(self.req.left - e),
                        next,
                        n + 1,
                        e,
                        limit,
                        cut,
                        path,
                    ) {
                        return true;
                    }
                    path.pop();
                }
            }
        }
        false
    }
    fn solve(&self, cuts: &[usize], levels: &[usize]) -> serde_json::Value {
        let z = self.req;
        let mut results = vec![];
        let mut totals = vec![];
        for &k in levels {
            let mut score = 3;
            let mut counts = vec![];
            for limit in 0..=2 {
                let mut w = Work::default();
                let ok = self.possible(&mut w, enlarge(&z.b, k), k, z.hold, 0, 0, limit);
                counts.push(w.nodes);
                if ok {
                    score = limit;
                    break;
                }
            }
            results.push(score);
            totals.push(counts);
        }
        assert!(results.windows(2).all(|s| s[0] <= s[1]));
        let mut route = vec![];
        let mut costs = vec![];
        for (i, &cut) in cuts.iter().enumerate() {
            let mut metrics = vec![];
            let mut v = vec![];
            for limit in 0..=2 {
                let mut w = Work::default();
                let ok = self.legal(
                    &mut w,
                    z.b,
                    self.holes.len(),
                    z.hold,
                    0,
                    0,
                    limit,
                    cut,
                    &mut v,
                );
                metrics.push([w.probes, w.cuts, w.nodes]);
                if ok {
                    break;
                }
            }
            if i == 0 {
                route = v
            } else {
                assert_eq!(v, route)
            }
            costs.push(metrics);
        }
        let actual = if route.is_empty() {
            3
        } else {
            route.len() - z.goal
        };
        assert!(results.is_empty() || actual >= *results.last().unwrap());
        serde_json::json!([results, actual, route, totals, costs])
    }
}
fn main() {
    let r = Ruleset::jstris_180();
    let lib = TYPES.chars().map(|p| (p, Shape::new(&r, p))).collect();
    let masks = stamps(&lib);
    let mode = std::env::args().nth(1).unwrap_or("curve".into());
    for line in io::stdin().lock().lines() {
        let req: Request = serde_json::from_str(&line.unwrap()).unwrap();
        let s = Solver {
            shapes: &lib,
            mask: &masks,
            req: &req,
            tape: req.tape.chars().collect(),
            holes: req.holes.bytes().map(|x| x - 48).collect(),
        };
        assert!(req.goal <= s.holes.len() && req.goal + 2 <= s.tape.len());
        let answer = match mode.as_str() {
            "curve" => s.solve(&[16], &[0, 1, 2, 3, 4, 5, 6, 9, 16]),
            "fast" => s.solve(&[16], &[]),
            "work" => s.solve(&[16, 2, 1, 17], &[]),
            _ => panic!(),
        };
        println!("{answer}");
    }
}
