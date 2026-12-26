//! A slot game with late validation of nonvertical locks.
//! See ALGORITHM.md. Modes "eager", "lazy", "drop", "free" have the same output type.
include!("../../prep_timing/edges.rs");
use serde::Deserialize;
use serde_json::json;
use std::collections::HashMap;
use std::io::{self, BufRead};
use std::rc::Rc;
type Word = u128;
const MASK: Word = (1 << 90) - 1;
fn pack(b: &Cap) -> Word {
    b.iter().rev().fold(0, |s, &v| (s << 10) + v as Word)
}
fn unpack(v: Word) -> Cap {
    std::array::from_fn(|i| ((v >> (10 * i)) & 1023) as u16)
}
fn clear(mut v: Word) -> Word {
    let mut out = 0;
    let mut offset = 0;
    while v > 0 {
        if v & 1023 != 1023 {
            out |= (v & 1023) << offset;
            offset += 10;
        }
        v >>= 10;
    }
    out
}
#[derive(Clone, Copy)]
struct Tile {
    m: Word,
    sky: Word,
}
impl Tile {
    fn new(m: Word) -> Self {
        let mut sky = m;
        for i in [10, 20, 40, 80] {
            sky |= (sky << i) & MASK
        }
        Self { m, sky }
    }
}
struct Library {
    rotations: Shape,
    dig: [Vec<Tile>; 10],
    prep: Vec<Tile>,
}
impl Library {
    fn new(r: &Ruleset, p: char) -> Self {
        let rotations = Shape::new(r, p);
        let mut dig: [Vec<Tile>; 10] = Default::default();
        let mut prep = vec![];
        let mut distinct = BTreeSet::new();
        for cells in &rotations.cells {
            let bottom = cells.iter().map(|c| c.0).min().unwrap();
            for x in -3..10 {
                if cells.iter().any(|&(_, j)| !(0..10).contains(&(x + j))) {
                    continue;
                }
                let m = cells
                    .iter()
                    .fold(0, |v, &(i, j)| v | (1u128 << (10 * (i - bottom) + x + j)));
                if !distinct.insert(m) {
                    continue;
                }
                let toe = m & 1023;
                if toe.count_ones() == 1 {
                    dig[toe.trailing_zeros() as usize].push(Tile::new(m >> 10));
                }
                prep.push(Tile::new(m));
            }
        }
        Self {
            rotations,
            dig,
            prep,
        }
    }
    // Each output board appears once. True denotes a certified direct vertical descent.
    fn candidates(&self, k: Key, only_drop: bool) -> Vec<(Word, bool)> {
        let Key { v, h, dig, .. } = k;
        let mut out = vec![];
        if dig {
            for t in &self.dig[h as usize] {
                if v & t.m == 0 {
                    let direct = v & t.sky == 0;
                    if direct || !only_drop {
                        out.push((clear(v | t.m), direct))
                    }
                }
            }
        } else {
            for &Tile { mut m, mut sky } in &self.prep {
                // Lowest row 1 is grounded unless the only foot fits in the garbage hole.
                let mut rests = m & 1023 != 1 << h;
                while m & !MASK == 0 {
                    if rests && v & m == 0 {
                        let direct = v & sky == 0;
                        if direct || !only_drop {
                            let next = clear(v | m);
                            if next & (1 << h) == 0 {
                                out.push((next, direct))
                            }
                        }
                    }
                    rests = m & v != 0;
                    m <<= 10;
                    sky = (sky << 10) & MASK;
                }
            }
        }
        out.sort_unstable_by_key(|&(v, d)| (v, !d));
        out.dedup_by_key(|t| t.0);
        out
    }
}
#[derive(Deserialize)]
struct Input {
    id: String,
    holes: String,
    pile: [u16; 5],
    tape: String,
    q: String,
    actual: Cap,
    carry: char,
}
#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct Key {
    v: Word,
    h: u8,
    p: char,
    dig: bool,
}
#[derive(Clone, Copy)]
struct Node {
    v: Word,
    hold: char,
    d: usize,
    j: i8,
    q: char,
    x: Option<u8>,
}
type B = (Word, char, bool);
type Sig = BTreeMap<B, BTreeSet<(i8, u8, char, char)>>;
type Cache = HashMap<Key, Rc<Vec<(Word, bool)>>>;
struct Work<'a> {
    lib: &'a BTreeMap<char, Library>,
    mode: &'a str,
    tape: Vec<char>,
    holes: Vec<u8>,
    qs: Vec<char>,
    geom: Cache,
    exact: HashMap<Key, BTreeSet<Word>>,
    pending: Vec<(Key, Word)>,
    hits: Sig,
    leaves: usize,
    rejected: usize,
    certified: usize,
    queries: usize,
}
impl Work<'_> {
    fn actual(&mut self, k: Key) -> &BTreeSet<Word> {
        self.exact.entry(k).or_insert_with(|| {
            self.lib[&k.p]
                .rotations
                .moves(&unpack(k.v), k.h, 9, k.dig)
                .keys()
                .map(pack)
                .collect()
        })
    }
    fn options(&mut self, k: Key) -> Rc<Vec<(Word, bool)>> {
        if let Some(v) = self.geom.get(&k) {
            return v.clone();
        }
        let items = if self.mode == "eager" {
            self.actual(k)
                .iter()
                .filter(|&&v| k.dig || v & (1 << k.h) == 0)
                .map(|&v| (v, true))
                .collect()
        } else {
            self.lib[&k.p].candidates(k, self.mode == "drop")
        };
        let a = Rc::new(items);
        self.geom.insert(k, a.clone());
        a
    }
    fn accepted(&mut self) -> bool {
        self.leaves += 1;
        if self.pending.is_empty() {
            self.certified += 1;
            return true;
        }
        if self.mode != "lazy" {
            return true;
        }
        for i in 0..self.pending.len() {
            let (k, v) = self.pending[i];
            self.queries += 1;
            if !self.actual(k).contains(&v) {
                self.rejected += 1;
                return false;
            }
        }
        true
    }
    fn walk(&mut self, s: Node, first: Option<B>) {
        let g = self.holes.len();
        let i = 2 + s.d + usize::from(s.j >= 0);
        if i == 7 && s.q == '-' {
            for z in 0..self.qs.len() {
                self.walk(Node { q: self.qs[z], ..s }, first)
            }
            return;
        }
        if s.d == g && s.x.is_none() {
            for h in 0..10 {
                if h != self.holes[g - 1] {
                    self.walk(Node { x: Some(h), ..s }, first)
                }
            }
            return;
        }
        let h = s.x.unwrap_or_else(|| self.holes[s.d]);
        let blocked = s.v & (1 << h) != 0;
        if blocked && (s.j >= 0 || (s.v & 1023).count_ones() < 6) {
            return;
        }
        let mut draws = ['-'; 7];
        let mut len = 0;
        match i {
            2..=6 => {
                draws[0] = self.tape[i];
                len = 1
            }
            7 => {
                draws[0] = s.q;
                len = 1
            }
            8 => {
                for p in TYPES.chars() {
                    if self.qs.len() == 1 || (p != s.q && self.qs.contains(&p)) {
                        draws[len] = p;
                        len += 1
                    }
                }
            }
            _ => unreachable!(),
        }
        for &cur in &draws[..len] {
            for swap in [false, true] {
                if swap && s.hold == cur {
                    continue;
                }
                let (p, carry) = if swap { (s.hold, cur) } else { (cur, s.hold) };
                for dig in [true, false] {
                    if (dig && blocked) || (!dig && s.j >= 0) {
                        continue;
                    }
                    let k = Key { v: s.v, h, p, dig };
                    let tag = (s.j, h, s.q, if i == 8 { cur } else { '-' });
                    let end = dig && s.d == g;
                    if end
                        && self
                            .hits
                            .get(&first.unwrap())
                            .is_some_and(|a| a.contains(&tag))
                    {
                        continue;
                    }
                    let options = self.options(k);
                    for &(v, direct) in options.iter() {
                        let b = first.unwrap_or((v, carry, dig));
                        if !direct {
                            self.pending.push((k, v))
                        }
                        if end {
                            let ok = self.accepted();
                            if !direct {
                                self.pending.pop();
                            }
                            if ok {
                                self.hits.entry(b).or_default().insert(tag);
                                break;
                            }
                        } else {
                            self.walk(
                                Node {
                                    v,
                                    hold: carry,
                                    d: s.d + usize::from(dig),
                                    j: if dig { s.j } else { s.d as i8 },
                                    ..s
                                },
                                Some(b),
                            );
                            if !direct {
                                self.pending.pop();
                            }
                        }
                    }
                }
            }
        }
    }
}
fn main() {
    let mode = std::env::args().nth(1).unwrap();
    let find = mode == "find";
    let mode = if find { "lazy".to_owned() } else { mode };
    assert!(["eager", "lazy", "drop", "free"].contains(&mode.as_str()));
    let r = Ruleset::jstris_180();
    let lib = TYPES
        .chars()
        .map(|p| (p, Library::new(&r, p)))
        .collect::<BTreeMap<_, _>>();
    for line in io::stdin().lock().lines() {
        let u: Input = serde_json::from_str(&line.unwrap()).unwrap();
        let mut work = Work {
            lib: &lib,
            mode: &mode,
            tape: u.tape.chars().collect(),
            holes: u.holes.bytes().map(|x| x - 48).collect(),
            qs: u.q.chars().collect(),
            geom: HashMap::new(),
            exact: HashMap::new(),
            pending: vec![],
            hits: Sig::new(),
            leaves: 0,
            rejected: 0,
            certified: 0,
            queries: 0,
        };
        if find {
            assert!(work.holes.len() == 5 && work.qs.len() == 7);
            work.walk(
                Node {
                    v: pack(&u.actual),
                    hold: u.carry,
                    d: 0,
                    j: -1,
                    q: '-',
                    x: None,
                },
                None,
            );
            let ds = deletion(work.hits);
            let n = ds[1..].iter().filter(|&&x| x < ds[0]).count();
            println!("{} {} {:?}", u.id, n, ds);
            continue;
        }
        let mut pile = [0; 9];
        pile[..5].copy_from_slice(&u.pile);
        let mut seen = BTreeSet::new();
        let mut table = BTreeMap::new();
        let mut observed = None;
        for (i, prefix) in [(1, ""), (0, "H")] {
            let p = work.tape[i];
            let hold = work.tape[1 - i];
            for (cap, k) in lib[&p]
                .rotations
                .moves(&pile, work.holes[0], work.holes.len(), false)
            {
                let v = pack(&cap);
                if v.count_ones() != pack(&pile).count_ones() + 4 || !seen.insert((v, hold)) {
                    continue;
                }
                let a = format!("{prefix}{k}");
                if cap == u.actual && hold == u.carry {
                    observed = Some(a.clone())
                }
                work.walk(
                    Node {
                        v,
                        hold,
                        d: 0,
                        j: -1,
                        q: '-',
                        x: None,
                    },
                    None,
                );
                let sig = std::mem::take(&mut work.hits)
                    .into_values()
                    .collect::<BTreeSet<_>>();
                if !sig.is_empty() {
                    table.insert(a, sig);
                }
            }
        }
        let stat = [
            seen.len(),
            work.geom.len(),
            work.exact.len(),
            work.leaves,
            work.rejected,
            work.certified,
            work.queries,
        ];
        println!(
            "{}",
            json!({"id":u.id,"actual":observed.unwrap(),"stat":stat,"table":table})
        );
    }
}
// Discovery only, evaluate a fixed trigger and all six single deletions.
// These inputs have g=5, q uniform over a new bag, r over the remaining six.
fn deletion(s: Sig) -> [i32; 7] {
    let mut top = [[[0i32; 7]; 7]; 10];
    let index = |p| TYPES.find(p).unwrap();
    for row in s.into_values() {
        let mut cell = [[[0u8; 7]; 7]; 10];
        for (j, x, q, r) in row {
            cell[x as usize][index(q)][(j + 1) as usize] |= if r == '-' {
                127 ^ (1 << index(q))
            } else {
                1 << index(r)
            };
        }
        for (x, t) in cell.iter().enumerate() {
            for (q, m) in t.iter().enumerate() {
                for j in 0..=6 {
                    let mut mask = m[0];
                    for (i, &r) in m.iter().enumerate().skip(1) {
                        if i != j {
                            mask |= r
                        }
                    }
                    top[x][q][j] = top[x][q][j].max(mask.count_ones() as i32)
                }
            }
        }
    }
    std::array::from_fn(|j| {
        top.iter()
            .enumerate()
            .map(|(x, t)| {
                t.iter()
                    .map(|c| c[j] * if x == 0 || x == 9 { 1 } else { 2 })
                    .sum::<i32>()
            })
            .sum()
    })
}
