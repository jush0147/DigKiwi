//! A fourth-hole table as a disjunction of short, testable movement conditions.
#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/audit.rs"));
type State = (Cap, usize, char);
type Row = (usize, u16, Hist, Vec<[u16; 3]>);
type Value = [Pair; 3];

#[derive(Default, Serialize)]
struct Count {
    early: usize,
    late_t: usize,
    late_q: usize,
    paths: usize,
    clauses: usize,
    retained: usize,
    checked: usize,
    words: usize,
    uncertain: usize,
    forced: usize,
    proved: usize,
    possible: usize,
    successful: usize,
}
struct Solver {
    lib: Lib,
    moves: HashMap<State, Rc<Locks>>,
    finals: HashMap<State, Mask>,
    c: Count,
    audit: bool,
}
#[derive(Clone, Copy)]
struct Clause {
    k: usize,
    at: Option<(State, Cap)>,
    aq: Option<State>,
    mask: Pair,
}
#[derive(Default)]
struct Collect {
    lower: Value,
    higher: Value,
    tests: Vec<Clause>,
}

fn shift(m: u16, dx: i16) -> u16 {
    if dx >= 0 {
        m >> dx
    } else {
        m << (-dx)
    }
}
// One unique low cell lies at the top garbage hole. A direct drop
// requires clear columns from each final ordinary cell upwards.
fn feet(s: &Shape, b: &Cap, g: usize, mut emit: impl FnMut(usize, i16, i16, Mask, Mask)) {
    let mut over = [0; 4];
    let mut m = 0;
    for (i, &v) in b.iter().enumerate().rev() {
        m |= v;
        if i < 3 {
            over[i + 1] = m
        }
    }
    over[0] = m;
    let clear = (highest(b) as i16) < s.start(g).0;
    for (r, cells) in s.cells.iter().enumerate() {
        let &(y, x) = cells.iter().min().unwrap();
        if cells.iter().filter(|(u, _)| *u == y).count() != 1 {
            continue;
        }
        let mut hi = FULL;
        let mut lo = if clear { FULL } else { 0 };
        for &(r, c) in cells {
            let k = (r - y) as usize;
            let hit = if k == 0 { 0 } else { b[k - 1] };
            hi &= shift(FULL ^ hit, c - x);
            lo &= shift(FULL ^ over[k], c - x);
        }
        if hi != 0 {
            emit(r, y, x, lo, hi);
        }
    }
}
fn bounds(s: &Shape, b: &Cap, g: usize) -> (Mask, Mask) {
    let mut a = 0;
    let mut z = 0;
    feet(s, b, g, |_, _, _, lo, hi| {
        a |= lo;
        z |= hi;
    });
    (a, z)
}

impl Solver {
    fn closure(&mut self, k: State) -> Locks {
        let (b, g, p) = k;
        assert!(highest(&b) <= 10 && (3..=9).contains(&g));
        let s = &self.lib[&p];
        let v = s.reach(&b, g, false).locks;
        if self.audit {
            assert_eq!(v, scalar_locks(s, &b, g));
        }
        v
    }
    fn all(&mut self, k: State, early: bool) -> Rc<Locks> {
        if let Some(a) = self.moves.get(&k) {
            return a.clone();
        }
        if early {
            self.c.early += 1
        } else {
            self.c.late_t += 1
        }
        let v = Rc::new(self.closure(k));
        self.moves.insert(k, v.clone());
        v
    }
    fn finish(&mut self, k: State) -> Mask {
        if let Some(&v) = self.finals.get(&k) {
            return v;
        }
        if let Some(a) = self.moves.get(&k) {
            return dig(a);
        }
        self.c.late_q += 1;
        let v = dig(&self.closure(k));
        self.finals.insert(k, v);
        v
    }
    fn last(
        &mut self,
        out: &mut Collect,
        b: Cap,
        g: usize,
        h: char,
        q: &[char],
        k: usize,
        t: Mask,
        z: Mask,
    ) {
        for (p, u) in choices(h, q[0]) {
            if q.len() == 1 {
                self.leaf(out, (b, g, p), k, t, z, None);
            } else {
                let actions = self.all((b, g, p), true);
                for (&(d, v), &m) in actions.iter() {
                    let a = m & z;
                    if a == 0 {
                        continue;
                    }
                    if d {
                        let hits = lift(t) & by_y(a);
                        out.lower[k] |= hits;
                        out.higher[k] |= hits;
                    } else {
                        self.last(out, v, advance(&b, &v, g, 54), u, &q[1..], k, t, a)
                    }
                }
            }
        }
    }
    fn leaf(
        &mut self,
        out: &mut Collect,
        s: State,
        k: usize,
        t: Mask,
        z: Mask,
        at: Option<(State, Cap)>,
    ) {
        let scope = lift(t) & by_y(z) & !out.lower[k];
        if scope == 0 {
            return;
        }
        self.c.paths += 1;
        let (lo, hi) = bounds(&self.lib[&s.2], &s.0, s.1);
        let possible = scope & by_y(hi);
        if possible == 0 {
            return;
        }
        out.higher[k] |= possible;
        let easy = possible & by_y(lo);
        if at.is_none() {
            out.lower[k] |= easy;
        } else if easy != 0 {
            out.tests.push(Clause {
                k,
                at,
                aq: None,
                mask: easy,
            })
        }
        if possible != easy {
            out.tests.push(Clause {
                k,
                at,
                aq: Some(s),
                mask: possible ^ easy,
            })
        }
    }
    fn both(&mut self, out: &mut Collect, b: Cap, g: usize, h: char, q: &[char], allowed: Mask) {
        let k = 4 - q.len();
        for (p, u) in choices(h, q[0]) {
            let state = (b, g, p);
            if q.len() == 2 {
                let s = &self.lib[&p];
                let mut opts = Vec::new();
                feet(s, &b, g, |r, y, x, lo, hi| {
                    let mut ten = hi & allowed;
                    while ten != 0 {
                        let col = ten.trailing_zeros() as i16;
                        let t = 1 << col;
                        ten ^= t;
                        let v = s.result(&b, Pos(-y, col - x, r as i32)).1;
                        opts.push((t, v, lo & t == 0));
                    }
                });
                for (t, v, unknown) in opts {
                    for (f, _) in choices(u, q[1]) {
                        self.leaf(
                            out,
                            (v, (g - 1).max(3), f),
                            k,
                            t,
                            FULL,
                            unknown.then_some((state, v)),
                        );
                    }
                }
            } else {
                for (&(d, v), &m) in self.all(state, true).iter() {
                    let t = m & allowed;
                    if t == 0 {
                        continue;
                    }
                    if d {
                        self.last(out, v, (g - 1).max(3), u, &q[1..], k, t, FULL);
                    } else {
                        self.both(out, v, advance(&b, &v, g, 55), u, &q[1..], t);
                    }
                }
            }
        }
    }
    fn resolve(&mut self, out: &mut Collect, demand: Pair) -> Value {
        let mut exact = out.lower;
        self.c.clauses += out.tests.len();
        out.tests.retain(|x| x.mask & !out.lower[x.k] != 0);
        self.c.retained += out.tests.len();
        for both in [false, true] {
            for x in &out.tests {
                if (x.at.is_some() && x.aq.is_some()) != both {
                    continue;
                }
                let mut add = demand & x.mask & !exact[x.k];
                if add == 0 {
                    continue;
                }
                self.c.checked += 1;
                if let Some((s, v)) = x.at {
                    let a = self.all(s, false);
                    add &= lift(*a.get(&(true, v)).unwrap_or(&0));
                    if add == 0 {
                        continue;
                    }
                }
                if let Some(s) = x.aq {
                    add &= by_y(self.finish(s));
                }
                exact[x.k] |= add;
            }
        }
        exact
    }
    fn row(&mut self, id: usize, row: Row, bounds_only: bool) {
        let (e, s, path, m) = row;
        let (_, _, r, g, h) = path.last().unwrap();
        let mut ans = Vec::new();
        let mut fixed = Vec::new();
        let mut i = 0;
        for u in "JOSZ".chars() {
            for v in "JOSZ".chars().filter(|x| *x != u) {
                for w in "JOSZ".chars().filter(|x| *x != u && *x != v) {
                    let a = m[i][0] & !s;
                    let mut out = Collect::default();
                    if a != 0 {
                        self.c.words += 1;
                        self.both(
                            &mut out,
                            cap(r),
                            *g,
                            *h,
                            &['I', u, v, w][path.len() - 5..],
                            a,
                        );
                    }
                    let fold = |v: Value| v[0] | v[1] | v[2];
                    let lo = fold(out.lower);
                    let hi = fold(out.higher);
                    if lo != hi {
                        self.c.uncertain += 1;
                    }
                    self.c.proved += lo.count_ones() as usize;
                    self.c.possible += hi.count_ones() as usize;
                    fixed.push([format!("{lo:x}"), format!("{hi:x}")]);
                    if !bounds_only {
                        let exact = self.resolve(&mut out, !0);
                        if fold(exact) != lo {
                            self.c.forced += 1;
                        }
                        self.c.successful += fold(exact).count_ones() as usize;
                        ans.push(exact.map(|x| format!("{x:x}")));
                    }
                }
                i += 1;
            }
        }
        if bounds_only {
            println!("{}", serde_json::json!([id, e, s, fixed]));
        } else {
            println!("{}", serde_json::json!([id, e, s, ans]));
        }
        eprintln!("{}", serde_json::json!([id, e, self.c]));
        self.c = Count::default();
    }
}
mod policy;
fn main() {
    let args = std::env::args().collect::<Vec<_>>();
    let mut solver = Solver {
        lib: library(),
        moves: HashMap::new(),
        finals: HashMap::new(),
        c: Count::default(),
        audit: args.iter().any(|a| a == "audit"),
    };
    if args[1] == "policy" {
        return policy::run(solver, &args[2..]);
    }
    let start: usize = args[1].parse().unwrap();
    for (j, line) in io::stdin().lock().lines().enumerate() {
        let id = start + j;
        solver.row(
            id,
            serde_json::from_str(&line.unwrap()).unwrap(),
            args.iter().any(|a| a == "bounds"),
        );
        if id % 16 == 15 || solver.moves.len() > 5000 || solver.finals.len() > 250000 {
            solver.moves.clear();
            solver.finals.clear();
            solver.moves.shrink_to(8192);
            solver.finals.shrink_to(16384);
        }
    }
}
