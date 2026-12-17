//! Independent finite, non-empty Hold negative checker. Only shares static
//! piece definitions and kick tables. Neither FastPlaceGen nor Stacker BFS.
use block_stacker::Ruleset;
use serde_json::{json, Value};
use std::collections::{HashMap, HashSet};
type Cells = [(i32, i32); 4];
type Pose = (i32, i32, i32);
#[derive(Clone, Copy, Hash, Eq, PartialEq)]
struct State {
    rows: [u16; 20],
    g: usize,
    held: char,
    depth: usize,
}
impl State {
    fn height(&self) -> usize {
        self.rows.iter().rposition(|&x| x != 0).map_or(0, |i| i + 1)
    }
    fn fits(&self, p: &Cells) -> bool {
        p.iter().all(|&(y, x)| {
            y >= 0 && (0..10).contains(&x) && (y >= 20 || self.rows[y as usize] & (1 << x) == 0)
        })
    }
    fn lock(mut self, p: Cells) -> Self {
        for (y, x) in p {
            self.rows[y as usize] |= 1 << x;
        }
        let mut j = 0;
        let g = self.g;
        for i in 0..20 {
            if self.rows[i] == 1023 {
                self.g -= usize::from(i < g);
            } else {
                self.rows[j] = self.rows[i];
                j += 1;
            }
        }
        self.rows[j..].fill(0);
        self.depth += 1;
        self
    }
}
fn cells(rules: &Ruleset, c: char, (y, x, r): Pose) -> Cells {
    let mut p = [(0, 0); 4];
    for (v, (i, j)) in p.iter_mut().zip(rules.coords(c, r)) {
        *v = (y + i as i32, x + j as i32);
    }
    p.sort_unstable();
    p
}
// Grant ALL valid air starts. An excursion above origin 22 can only
// reenter at >=21 (kick down at most two); those poses are already seeds.
fn reachable(rules: &Ruleset, s: State, c: char) -> (HashSet<Cells>, usize) {
    let mut stack = Vec::new();
    let mut seen = HashSet::new();
    let mut locks = HashSet::new();
    for y in (s.height() as i32).min(17)..=22 {
        for x in -3..10 {
            for r in 0..4 {
                stack.push((y, x, r));
            }
        }
    }
    while let Some((y, x, r)) = stack.pop() {
        if y > 22 || !seen.insert((y, x, r)) {
            continue;
        }
        let p = cells(rules, c, (y, x, r));
        if !s.fits(&p) {
            continue;
        }
        if !s.fits(&p.map(|(i, j)| (i - 1, j))) {
            locks.insert(p);
        }
        stack.extend([(y - 1, x, r), (y, x - 1, r), (y, x + 1, r)]);
        for dr in [1, -1, 2] {
            for (dy, dx) in rules.kicks(c, r, r + dr) {
                let next = (y + dy as i32, x + dx as i32, (r + dr).rem_euclid(4));
                if s.fits(&cells(rules, c, next)) {
                    stack.push(next);
                    break;
                }
            }
        }
    }
    (locks, seen.len())
}
struct Test {
    rules: Ruleset,
    q: Vec<char>,
    geom: HashMap<State, bool>,
    poses: usize,
    calls: usize,
    blocked: usize,
    limit: usize,
}
impl Test {
    fn possible(&mut self, s: State, motion: bool) -> Result<bool, &'static str> {
        if s.g == 0 {
            return Ok(true);
        }
        let left = self.q.len() - s.depth;
        if left < s.g {
            return Ok(false);
        }
        if let Some(&v) = self.geom.get(&s) {
            if !motion || !v {
                return Ok(v);
            }
        }
        self.calls += 1;
        if self.calls > self.limit {
            return Err("state limit");
        }
        let cur = self.q[s.depth];
        for (c, h) in [(cur, s.held), (s.held, cur)] {
            let mut checked = HashSet::new();
            let mut legal = None;
            for r in 0..4 {
                let mut shape = cells(&self.rules, c, (0, 0, r));
                let bottom = shape[0].0;
                let col = shape.iter().map(|v| v.1).min().unwrap();
                for v in &mut shape {
                    v.0 -= bottom;
                    v.1 -= col;
                }
                if !checked.insert(shape) {
                    continue;
                }
                // Adjacent garbage holes differ: lower empty cells are isolated.
                let last = if left == s.g { s.g - 1 } else { s.height() };
                for y in s.g - 1..=last {
                    for x in 0..10 {
                        let p = shape.map(|(i, j)| (i + y as i32, j + x));
                        if !s.fits(&p) || s.fits(&p.map(|(i, j)| (i - 1, j))) {
                            continue;
                        }
                        // A non-dig when left==g cannot succeed.
                        if y >= s.g && left == s.g {
                            continue;
                        }
                        if p[3].0 >= 20 {
                            return Err("ceiling");
                        }
                        let mut t = s.lock(p);
                        t.held = h;
                        if !self.possible(t, false)? {
                            continue;
                        }
                        if !motion {
                            self.geom.insert(s, true);
                            return Ok(true);
                        }
                        if legal.is_none() {
                            let (set, n) = reachable(&self.rules, s, c);
                            self.poses += n;
                            legal = Some(set);
                        }
                        if !legal.as_ref().unwrap().contains(&p) {
                            self.blocked += 1;
                            continue;
                        }
                        if self.possible(t, true)? {
                            return Ok(true);
                        }
                    }
                }
            }
        }
        if !motion {
            self.geom.insert(s, false);
        }
        Ok(false)
    }
}
fn main() {
    let v: Value = serde_json::from_reader(std::io::stdin()).unwrap();
    let rows: [u16; 20] = serde_json::from_value(v["rows"].clone()).unwrap();
    let g = v["g"].as_u64().unwrap() as usize;
    let s = State {
        rows,
        g,
        held: serde_json::from_value(v["hold"].clone()).unwrap(),
        depth: 0,
    };
    let q: Vec<char> = serde_json::from_value(v["stream"].clone()).unwrap();
    let mut t = Test {
        rules: Ruleset::jstris_180(),
        q,
        geom: HashMap::new(),
        poses: 0,
        calls: 0,
        blocked: 0,
        limit: v["limit"].as_u64().unwrap_or(500000) as usize,
    };
    let valid = (1..=9).contains(&g)
        && rows.iter().all(|&r| r < 1023)
        && rows[..g].iter().all(|r| r.count_ones() == 9)
        && rows[..g].windows(2).all(|p| p[0] != p[1])
        && v["deadline"] == 0
        && v["finite"] == true
        && t.q.len() >= g
        && t.q.len() <= 9
        && s.height().max(g + 3) + 4 * (t.q.len() - g) <= 20;
    let result = if !valid {
        Err("domain")
    } else {
        t.possible(s, false)
            .and_then(|ok| if ok { t.possible(s, true) } else { Ok(false) })
    };
    let (status, reason) = match result {
        Ok(false) => (
            "UNSAT",
            if t.poses == 0 {
                "geometry"
            } else {
                "air-superset"
            },
        ),
        Ok(true) => ("UNKNOWN", "relaxed path"),
        Err(e) => ("UNKNOWN", e),
    };
    println!(
        "{}",
        json!({"status":status,"reason":reason,"calls":t.calls,"poses":t.poses,"blocked":t.blocked})
    );
}
