//! Incremental extension of the S catalog. Project every pair (T,Q) to a bit.
//! One entry for each possible time of the T dig. No other preparation deadline.
#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/audit.rs"));
type State = (Cap, usize, char);
type Step = (Cap, usize, char, Vec<char>);
type Scores = ([u128; 3], u16);
type Row = (usize, u16, Hist, Vec<[u16; 3]>);
#[derive(Default, Serialize)]
struct Counts {
    roots: usize,
    words: usize,
    omitted: usize,
    pruned: usize,
    bfs: usize,
    final_hit: usize,
    final_test: usize,
    impossible: usize,
    straight: usize,
    q_states: usize,
    pair_states: usize,
    t_transitions: usize,
}
struct Search {
    lib: Lib,
    warm: bool,
    audit: bool,
    moves: HashMap<State, Rc<Locks>>,
    finals: HashMap<State, u16>,
    q: HashMap<Step, u16>,
    pair: HashMap<(Step, u16), Scores>,
    counts: Counts,
}
impl Search {
    fn closure(&mut self, b: Cap, g: usize, p: char) -> Locks {
        self.counts.bfs += 1;
        assert!(highest(&b) <= 10 && (3..=9).contains(&g));
        let locks = self.lib[&p].reach(&b, g, false).locks;
        if self.audit {
            assert_eq!(locks, scalar_locks(&self.lib[&p], &b, g));
        }
        locks
    }
    fn all(&mut self, b: Cap, g: usize, p: char) -> Rc<Locks> {
        if let Some(m) = self.moves.get(&(b, g, p)) {
            return m.clone();
        }
        let m = Rc::new(self.closure(b, g, p));
        self.moves.insert((b, g, p), m.clone());
        m
    }
    // Exact if the static column bound is achieved by straight drops.
    // Otherwise use the full closure. Need only the existence of a Q dig.
    fn finish(&mut self, b: Cap, g: usize, p: char) -> u16 {
        let key = (b, g, p);
        if let Some(&m) = self.finals.get(&key) {
            self.counts.final_hit += 1;
            return m;
        }
        self.counts.final_test += 1;
        assert!(highest(&b) <= 10);
        let s = &self.lib[&p];
        let mut possible = 0;
        for c in &s.cells {
            let &(y, x) = c.iter().min().unwrap();
            if c.iter().filter(|(r, _)| *r == y).count() != 1 {
                continue;
            }
            for j in 0..10 {
                if c.iter().all(|&(r, k)| {
                    let l = k - x + j;
                    (0..10).contains(&l) && (r == y || b[(r - y - 1) as usize] >> l & 1 == 0)
                }) {
                    possible |= 1 << j
                }
            }
        }
        let quick = if possible == 0 {
            self.counts.impossible += 1;
            true
        } else if (highest(&b) as i16) < s.start(g).0 && possible == s.straight(&b) {
            self.counts.straight += 1;
            true
        } else {
            false
        };
        let m = if quick && !self.audit {
            possible
        } else {
            let z = dig(&self.closure(b, g, p));
            if quick {
                assert_eq!(z, possible)
            }
            assert_eq!(z & !possible, 0);
            z
        };
        self.finals.insert(key, m);
        m
    }
    fn last(&mut self, b: Cap, g: usize, h: char, q: &[char]) -> u16 {
        let mut out = 0;
        if q.len() == 1 {
            for (p, _) in choices(h, q[0]) {
                out |= self.finish(b, g, p)
            }
            return out;
        }
        let k = (b, g, h, q.to_vec());
        if let Some(&v) = self.q.get(&k) {
            return v;
        }
        self.counts.q_states += 1;
        for (p, t) in choices(h, q[0]) {
            let edges = self.all(b, g, p);
            out |= dig(&edges);
            for (&(d, v), &s) in edges.iter() {
                if d || s & !out == 0 {
                    continue;
                }
                let ng = advance(&b, &v, g, 54);
                out |= s & self.last(v, ng, t, &q[1..]);
            }
        }
        self.q.insert(k, out);
        out
    }
    fn two(&mut self, b: Cap, g: usize, h: char, q: &[char], allowed: u16) -> Scores {
        let k = ((b, g, h, q.to_vec()), allowed);
        if let Some(&v) = self.pair.get(&k) {
            return v;
        }
        self.counts.pair_states += 1;
        let mut out = [0; 3];
        let mut reached = 0;
        for (p, t) in choices(h, q[0]) {
            if q.len() == 2 && self.finish(b, g, p) & allowed == 0 {
                continue;
            }
            for (&(d, v), &s) in self.all(b, g, p).iter() {
                let m = s & allowed;
                if m == 0 {
                    self.counts.pruned += 1;
                    continue;
                }
                if d {
                    reached |= m;
                    self.counts.t_transitions += 1;
                    let last = self.last(v, (g - 1).max(3), t, &q[1..]);
                    out[4 - q.len()] |= lift(m) & by_y(last);
                } else if q.len() > 2 {
                    let ng = advance(&b, &v, g, 55);
                    let (pairs, r) = self.two(v, ng, t, &q[1..], m);
                    reached |= r;
                    for (z, a) in out.iter_mut().zip(pairs) {
                        *z |= a
                    }
                }
            }
        }
        self.pair.insert(k, (out, reached));
        (out, reached)
    }
    fn row(&mut self, id: usize, row: Row) {
        let (e, s, path, m) = row;
        assert_eq!(s.count_ones(), 1);
        let (_, _, r, g, h) = path.last().unwrap();
        let b = cap(r);
        let mut result = Vec::new();
        let mut i = 0;
        self.counts.roots += 1;
        for u in "JOSZ".chars() {
            for v in "JOSZ".chars() {
                if u == v {
                    continue;
                }
                for w in "JOSZ".chars() {
                    if w == u || w == v {
                        continue;
                    }
                    self.counts.words += 1;
                    let known = m[i][0] & !s;
                    let a = if self.warm { known } else { FULL ^ s };
                    let pairs = if a == 0 {
                        self.counts.omitted += 1;
                        [0; 3]
                    } else {
                        let (pairs, z) = self.two(b, *g, *h, &['I', u, v, w][path.len() - 5..], a);
                        assert_eq!(z, known);
                        pairs
                    };
                    result.push(pairs.map(|x| format!("{x:x}")));
                }
                i += 1;
            }
        }
        assert_eq!(result.len(), 24);
        println!("{}", serde_json::json!([id, e, s, result]));
    }
}
fn main() {
    let args = std::env::args().collect::<Vec<_>>();
    let mut z = Search {
        lib: library(),
        warm: !args.iter().any(|s| s == "cold"),
        audit: args.iter().any(|s| s == "audit"),
        moves: HashMap::new(),
        finals: HashMap::new(),
        q: HashMap::new(),
        pair: HashMap::new(),
        counts: Counts::default(),
    };
    let skip: usize = args.get(1).unwrap().parse().unwrap();
    for (j, line) in io::stdin().lock().lines().enumerate() {
        let i = j + skip;
        z.row(i, serde_json::from_str(&line.unwrap()).unwrap());
        if i % 16 == 15 || z.finals.len() > 250000 || z.moves.len() > 5000 {
            z.moves.clear();
            z.finals.clear();
            z.q.clear();
            z.pair.clear()
        }
    }
    eprintln!("{}", serde_json::to_string(&z.counts).unwrap());
}
