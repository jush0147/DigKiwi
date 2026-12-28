// Extends the pair transfer and independent scalar checker in ../one_spare.
#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/closure.rs"));
use std::{collections::HashMap, rc::Rc};

type Pair = u128;
type Hist = Vec<(char, bool, Vec<u16>)>;
type Leaf = (Hist, Vec<String>);
type Triple = [Pair; 10];
type Input = (serde_json::Value, String, Vec<u16>, String, String, usize);

fn mass(v: &Cap) -> u32 {
    v.iter().map(|r| r.count_ones()).sum()
}
// At a P the visible count changes only if no ordinary line cleared.
fn advance(b: &Cap, v: &Cap, g: usize, left: usize) -> usize {
    if mass(v) == mass(b) + 4 {
        left.min(9)
    } else {
        g
    }
}
// A dig at visible count 3 reveals one more bottom row if available.
// 'remaining' excludes the row just dug. The last hidden columns are
// never inputs to this solver, which stops on the third new hole.
fn after_dig(g: usize, remaining: usize) -> usize {
    (g - 1).max(3).min(remaining)
}
fn choices(h: char, c: char) -> impl Iterator<Item = (char, char)> {
    [(c, h), (h, c)]
        .into_iter()
        .take(if c == h { 1 } else { 2 })
}
fn lift(s: u16) -> Pair {
    let mut m = 0;
    for x in 0..10 {
        if s >> x & 1 != 0 {
            m |= ((1023u128) ^ (1 << x)) << (10 * x)
        }
    }
    m
}
fn by_y(y: u16) -> Pair {
    (u128::from(y)) * ((1u128 << 100) - 1) / 1023
}
// Use a root-local cache. Reachability never inspects hidden holes below the top.
// Check each mask against an independent per-column BFS using ok/apply.
// If the cell over x is occupied, no collision-free pose can enter the top
// garbage hole. All such columns share one identical scalar query.
fn scalar_locks(shape: &Shape, b: &Cap, g: usize) -> Locks {
    let mut out = Locks::new();
    let mut open = FULL;
    while open != 0 {
        let x = open.trailing_zeros() as u8;
        let mask = if b[0] >> x & 1 != 0 { b[0] } else { 1 << x };
        open &= !mask;
        let start = shape.start(g);
        assert!(shape.ok(b, x, start));
        let mut seen = [false; 45 * 64];
        let mut q = vec![start];
        seen[index(start)] = true;
        while let Some(u) = q.pop() {
            for k in 0..6 {
                if let Some(v) = shape.apply(b, x, u, k) {
                    if k == 5 && u == v {
                        let mut z = *b;
                        let mut digs = false;
                        for &(i, j) in &shape.cells[u.2 as usize] {
                            let row = i + u.0;
                            if row == 0 {
                                digs = true
                            } else {
                                z[(row - 1) as usize] |= 1 << (j + u.1)
                            }
                        }
                        let mut v = [0u16; 15];
                        for (a, r) in v.iter_mut().zip(z.into_iter().filter(|r| *r != FULL)) {
                            *a = r
                        }
                        *out.entry((digs, v)).or_default() |= mask;
                    }
                    if !seen[index(v)] {
                        q.push(v);
                        seen[index(v)] = true
                    }
                }
            }
        }
    }
    out
}
struct Search<'a> {
    audit: bool,
    lib: &'a Lib,
    moves: HashMap<(Cap, usize, char), Rc<Locks>>,
    memo: HashMap<(Cap, usize, char, [char; 4]), Triple>,
    y: HashMap<(Cap, usize, char, char, char), u16>,
    pair: HashMap<(Cap, usize, char, char, char, char, u8), Pair>,
    h: Vec<u8>,
    left: usize,
    words: Vec<Vec<char>>,
    rows: Vec<Leaf>,
    old: usize,
    calls: usize,
    full: Pair,
}
impl Search<'_> {
    fn get(&mut self, b: Cap, g: usize, p: char) -> Rc<Locks> {
        assert!(g >= 2 && g <= 9 && highest(&b) + g <= 19);
        self.moves
            .entry((b, g, p))
            .or_insert_with(|| {
                self.calls += 1;
                let locks = self.lib[&p].reach(&b, g, false).locks;
                if self.audit {
                    assert_eq!(locks, scalar_locks(&self.lib[&p], &b, g))
                }
                assert!(locks.keys().all(|(d, z)| !d || highest(z) <= 10));
                Rc::new(locks)
            })
            .clone()
    }
    // Third new hole z. Optional P here iff next is a piece rather than '-'.
    fn last(&mut self, b: Cap, g: usize, h: char, c: char, next: char) -> u16 {
        let key = (b, g, h, c, next);
        if let Some(&m) = self.y.get(&key) {
            return m;
        }
        let mut m = 0;
        for (p, t) in choices(h, c) {
            if next == '-' {
                if p != 'O' {
                    m |= dig(&self.get(b, g, p))
                }
            } else {
                for (&(d, v), &s) in self.get(b, g, p).iter() {
                    if d || s & !m == 0 {
                        continue;
                    }
                    let ng = advance(&b, &v, g, self.left - self.h.len() - 2);
                    m |= s & self.last(v, ng, t, next, '-');
                }
            }
        }
        self.y.insert(key, m);
        m
    }
    // For y,z only: 0 DD, 1 PDD, 2 DPD. Each state has already seen all relevant sources.
    fn tail(&mut self, b: Cap, g: usize, h: char, q: &[char], mode: u8) -> Pair {
        let z = if mode == 0 { '-' } else { q[2] };
        let key = (b, g, h, q[0], q[1], z, mode);
        if let Some(&m) = self.pair.get(&key) {
            return m;
        }
        let mut m = 0;
        for (p, t) in choices(h, q[0]) {
            if mode != 1 && p == 'O' {
                continue;
            }
            for (&(d, v), &s) in self.get(b, g, p).iter() {
                if d == (mode == 1) {
                    continue;
                }
                let xs = lift(s) & self.full;
                if xs & !m == 0 {
                    continue;
                }
                let pairs = if d {
                    let ng = after_dig(g, self.left - self.h.len() - 2);
                    by_y(self.last(v, ng, t, q[1], z))
                } else {
                    let ng = advance(&b, &v, g, self.left - self.h.len() - 1);
                    self.tail(v, ng, t, &q[1..], 0)
                };
                m |= xs & pairs
            }
        }
        self.pair.insert(key, m);
        m
    }
    // A row x is the 100-bit mask of legal (y,z) pairs. Tail works on y,z.
    // No residual uncertainty at handoff: g>=3, W has already arrived.
    fn three(&mut self, b: Cap, g: usize, h: char, q: &[char], spent: bool) -> Triple {
        assert_eq!(q.len(), if spent { 3 } else { 4 });
        let key = (b, g, h, [q[0], q[1], q[2], if spent { '-' } else { q[3] }]);
        if let Some(m) = self.memo.get(&key) {
            return *m;
        }
        let mut out = [0; 10];
        let c = self.h[self.h.len() - 1];
        for (p, t) in choices(h, q[0]) {
            if spent && p == 'O' {
                continue;
            }
            for (&(d, v), &cols) in self.get(b, g, p).iter() {
                let mut pending = cols & !(1 << c);
                if pending == 0 || (!d && spent) {
                    continue;
                }
                let rest;
                if d {
                    let ng = after_dig(g, self.left - self.h.len() - 1);
                    let mut pairs = self.tail(v, ng, t, &q[1..], 0);
                    if !spent {
                        pairs |= self.tail(v, ng, t, &q[1..], 1);
                        pairs |= self.tail(v, ng, t, &q[1..], 2);
                    }
                    rest = [pairs; 10];
                } else {
                    let ng = advance(&b, &v, g, self.left - self.h.len());
                    rest = self.three(v, ng, t, &q[1..], true);
                }
                while pending != 0 {
                    let x = pending.trailing_zeros() as usize;
                    pending &= pending - 1;
                    out[x] |= rest[x] & !(1023 << (10 * x));
                }
            }
        }
        self.memo.insert(key, out);
        out
    }
    fn old(&mut self, b: Cap, g: usize, h: char, i: usize, spent: bool, path: &mut Hist) {
        let n = path.len();
        if i == self.h.len() {
            self.old += 1;
            let mut masks = vec![];
            let mut any = false;
            for j in 0..self.words.len() {
                let q = self.words[j][n + 1..].to_vec();
                let z = self.three(b, g, h, &q, spent);
                if z.iter().all(|&x| x == 0) {
                    masks.push(String::new());
                } else {
                    any = true;
                    masks.push(z.iter().rev().map(|v| format!("{v:025x}")).collect());
                }
            }
            if any {
                self.rows.push((path.clone(), masks))
            }
            return;
        }
        let x = self.h[i];
        if spent && b[0] >> x & 1 != 0 {
            return;
        }
        let c = self.words[0][n + 1];
        assert!(n < 6);
        for (p, t) in choices(h, c) {
            if spent && p == 'O' {
                continue;
            }
            for (&(d, v), &s) in self.get(b, g, p).iter() {
                if (spent && !d) || s >> x & 1 == 0 {
                    continue;
                }
                let ng = if d {
                    after_dig(g, self.left - i - 1)
                } else {
                    advance(&b, &v, g, self.left - i)
                };
                path.push((p, d, small(&v).to_vec()));
                self.old(v, ng, t, i + usize::from(d), spent || !d, path);
                path.pop();
            }
        }
    }
}
fn extend(bag: &str, tape: &str, n: usize, words: &mut Vec<Vec<char>>) {
    if n == 0 {
        words.push(tape.chars().collect());
        return;
    }
    let bag = if bag.is_empty() { TYPES } else { bag };
    for p in bag.chars() {
        extend(&bag.replace(p, ""), &format!("{tape}{p}"), n - 1, words)
    }
}
fn main() {
    let lib = library();
    for line in io::stdin().lock().lines() {
        let (id, hs, b, tape, bag, left): Input = serde_json::from_str(&line.unwrap()).unwrap();
        let h: Vec<u8> = hs.bytes().map(|c| c - b'0').collect();
        let full = lift(FULL);
        let mut words = vec![];
        extend(&bag, &tape, h.len() - 2, &mut words);
        let first = tape.chars().next().unwrap();
        let mut s = Search {
            audit: std::env::args().any(|x| x == "audit"),
            lib: &lib,
            moves: HashMap::new(),
            memo: HashMap::new(),
            y: HashMap::new(),
            pair: HashMap::new(),
            h,
            left,
            words,
            rows: vec![],
            old: 0,
            calls: 0,
            full,
        };
        s.old(cap(&b), 9, first, 0, false, &mut vec![]);
        println!("{}", serde_json::json!([id, s.calls, s.old, s.rows]));
    }
}
