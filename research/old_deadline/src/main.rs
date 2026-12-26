// Adapted from second_hole/src/main.rs. Isolate the #205 support correction,
// preserve before/after-reveal prefix identities and record old-deadline witnesses.
include!("../../prep_timing/edges.rs");
#[path = "../../second_hole/src/engine.rs"]
mod engine;
use serde::Deserialize;
use serde_json::json;
use std::collections::HashMap;
use std::io::{self, BufRead};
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
    fn candidates(&self, k: Key, only_drop: bool, required: Word) -> Vec<(Word, bool)> {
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
                if required != 0 {
                    if m & required == required && v & m == 0 && (!only_drop || v & sky == 0) {
                        // A bottom vacancy matched, so the tile touches the floor.
                        out.push((clear(v | m), v & sky == 0));
                    }
                    continue;
                }
                // #205. A higher cell can also support a piece whose foot is over h.
                let mut rests = m & 1023 != 1 << h || (m >> 10) & v != 0;
                while m & !MASK == 0 {
                    if rests && v & m == 0 {
                        let direct = v & sky == 0;
                        if direct || !only_drop {
                            out.push((clear(v | m), direct))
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
    tape: String,
    q: String,
    remaining: usize,
    dug: usize,
    actual: Cap,
    carry: char,
}
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
struct Key {
    v: Word,
    h: u8,
    p: char,
    dig: bool,
}
#[derive(Clone, Copy)]
struct State {
    v: Word,
    hold: char,
    d: usize,
    n: usize,
    draws: [u8; 4],
    x: u8,
    y: u8,
    at_old: usize,
    at_x: usize,
    heads: [Word; 3],
}
type Tag = [u8; 5];
// x=10 is reserved for old-only marks, bits 0 and 1 for arrival slack used.
// Actual x uses three 10-bit fields, one per old arrival cost 0,1,2.
#[derive(Default, serde::Serialize)]
struct Stats {
    nodes: usize,
    ends: usize,
    exits: usize,
    calls: usize,
    rows: usize,
}
struct Search<'a> {
    lib: &'a BTreeMap<char, Library>,
    mode: &'a str,
    tape: Vec<char>,
    holes: Vec<u8>,
    residual: u8,
    exact: HashMap<Key, BTreeSet<Word>>,
    native: HashMap<(Key, usize), BTreeSet<Word>>,
    remaining: usize,
    old: usize,
    trace: Vec<(Key, Word, bool)>,
    hits: BTreeMap<[Word; 3], BTreeMap<Tag, u32>>,
    stats: Stats,
    emit: bool,
    filter: Option<(u8, u8, String)>,
}
const PIECES: &[u8; 7] = b"IJLOSTZ";
fn possible(mut v: Word, h: u8, left: usize) -> bool {
    // Each consecutive blocked row has to disappear before the next dig.
    let mut need = 0;
    while v & (1 << h) != 0 {
        need += 10 - (v & 1023).count_ones() as usize;
        if need > 4 * left {
            return false;
        }
        v >>= 10;
    }
    true
}
// Every original blocked row must be filled using at most left intervals.
fn required(mut v: Word, h: u8, left: usize) -> Option<Word> {
    let mut needed = 0;
    let mut i = 0;
    while v & (1 << h) != 0 {
        let gaps = 1023 ^ (v & 1023);
        if (gaps & !(gaps << 1)).count_ones() as usize > left {
            return None;
        }
        needed |= gaps << i;
        i += 10;
        v >>= 10;
    }
    Some(if left == 1 { needed } else { 0 })
}
fn show(v: Word) -> String {
    format!("{v:x}")
}
impl Search<'_> {
    fn accepted(&mut self, from: usize) -> bool {
        if self.mode == "free" {
            return true;
        }
        if self.mode == "native" {
            let (mut g, mut r) = (9, self.remaining);
            for &(k, v, _) in &self.trace {
                if !self
                    .native
                    .entry((k, g))
                    .or_insert_with(|| engine::all(&unpack(k.v), k.h, g, k.p, k.dig))
                    .contains(&v)
                {
                    return false;
                }
                if k.dig {
                    g -= 1;
                    r -= 1;
                }
                let zero = !k.dig && v.count_ones() > k.v.count_ones();
                g = if zero { 9 } else { g.max(3) }.min(r);
            }
            return true;
        }
        for &(k, v, direct) in &self.trace[from..] {
            if direct && self.mode != "force" {
                continue;
            }
            if !self
                .exact
                .entry(k)
                .or_insert_with(|| {
                    closure(&self.lib[&k.p].rotations, k.v, k.h)[k.dig as usize]
                        .iter()
                        .copied()
                        .collect()
                })
                .contains(&v)
            {
                return false;
            }
        }
        true
    }
    fn record(&mut self, s: State, tag: Tag, mask: u32) {
        let slot = self
            .hits
            .entry(s.heads)
            .or_default()
            .entry(tag)
            .or_default();
        let extra = mask & !*slot;
        *slot |= mask;
        if self.emit && extra != 0 {
            let row = self
                .trace
                .iter()
                .map(|&(k, v, _)| (k.p, k.dig, show(v)))
                .collect::<Vec<_>>();
            eprintln!("{}", json!([tag, mask, row]));
        }
    }
    fn walk(&mut self, s: State) {
        let i = 2 + s.d + s.n;
        let g = self.holes.len();
        let post = s.d > g;
        if s.d == g && s.x == 10 {
            for x in 0..10 {
                if x != self.holes[g - 1] && self.filter.as_ref().is_none_or(|a| x == a.0) {
                    self.walk(State { x, ..s });
                }
            }
            return;
        }
        if post && s.y == 10 {
            for y in 0..10 {
                if y != s.x && self.filter.as_ref().is_none_or(|a| y == a.1) {
                    self.walk(State { y, ..s });
                }
            }
            return;
        }
        let h = if post {
            s.y
        } else if s.d == g {
            s.x
        } else {
            self.holes[s.d]
        };
        let blocked = s.v & (1 << h) != 0;
        let mut must = 0;
        if self.mode != "raw" && blocked {
            if !possible(s.v, h, 2 - s.n) {
                return;
            }
            let Some(m) = required(s.v, h, 2 - s.n) else {
                return;
            };
            must = m;
        }
        self.stats.nodes += 1;
        let draws = if i >= 7 {
            let mut m = self.residual;
            for j in 0..i - 7 {
                m &= !(1 << s.draws[j]);
                if m == 0 {
                    m = 127;
                }
            }
            m
        } else {
            1
        };
        for bit in 0..7 {
            if draws & (1 << bit) == 0 {
                continue;
            }
            let mut s = s;
            let cur = if i < 7 {
                self.tape[i]
            } else {
                s.draws[i - 7] = bit;
                let p = PIECES[bit as usize] as char;
                if self
                    .filter
                    .as_ref()
                    .is_some_and(|a| a.2.as_bytes().get(i - 7).is_some_and(|&q| p != q as char))
                {
                    continue;
                }
                p
            };
            let tag = [s.x, s.draws[0], s.draws[1], s.draws[2], s.draws[3]];
            let mask = 1u32 << (h as usize + 10 * s.at_old);
            let mut done = post
                && self
                    .hits
                    .get(&s.heads)
                    .and_then(|m| m.get(&tag))
                    .is_some_and(|v| v & mask == mask);
            for swap in [false, true] {
                if swap && s.hold == cur {
                    continue;
                }
                let (p, hold) = if swap { (s.hold, cur) } else { (cur, s.hold) };
                for dig in [true, false] {
                    if dig && (blocked || done) || !dig && s.n == 2 {
                        continue;
                    }
                    let k = Key { v: s.v, h, p, dig };
                    for (v, direct) in self.lib[&p].candidates(k, self.mode == "drop", must) {
                        self.trace.push((k, v, direct));
                        if post && dig {
                            let good = self.accepted(g + 1 + s.at_x);
                            if good {
                                self.record(s, tag, mask);
                                done = true
                            }
                            self.trace.pop();
                            if good {
                                break;
                            }
                            continue;
                        }
                        let mut next = State { v, hold, ..s };
                        if i < g {
                            next.heads[i - 2] = v | ((hold as u128) << 90) | ((dig as u128) << 97);
                        }
                        if dig {
                            next.d += 1
                        } else {
                            next.n += 1
                        }
                        if dig && next.d == self.old {
                            next.at_old = next.n;
                            if next.n <= 1 && self.accepted(0) {
                                assert_eq!(tag[0], 10);
                                self.record(next, tag, 1 << next.n);
                            }
                        }
                        if s.d == g && dig {
                            self.stats.ends += 1;
                            if self.accepted(0) {
                                self.stats.exits += 1;
                                next.at_x = s.n;

                                self.walk(next);
                            }
                        } else {
                            self.walk(next)
                        }
                        self.trace.pop();
                    }
                }
            }
        }
    }
}
fn main() {
    let args = std::env::args().collect::<Vec<_>>();
    let mode = args.get(1).map(String::as_str).unwrap_or("lazy");
    assert!(["lazy", "force", "free", "drop", "raw", "native"].contains(&mode));
    let emit = args.get(3).is_some_and(|x| x == "trace");
    let filter = args.get(4).map(|v| {
        (
            v.parse::<u8>().unwrap(),
            args[5].parse::<u8>().unwrap(),
            args[6].clone(),
        )
    });
    let r = Ruleset::jstris_180();
    let lib = TYPES
        .chars()
        .map(|p| (p, Library::new(&r, p)))
        .collect::<BTreeMap<_, _>>();
    for line in io::stdin().lock().lines() {
        let u: Input = serde_json::from_str(&line.unwrap()).unwrap();
        assert!((3..=5).contains(&u.holes.len()) && u.remaining >= 9);
        let old = 9usize.saturating_sub(u.dug);
        let g = u.holes.len();
        assert!(old <= g && (old == 0 || old >= g - 2));
        let mut z = Search {
            lib: &lib,
            mode,
            emit,
            filter: filter.clone(),
            tape: u.tape.chars().collect(),
            holes: u.holes.bytes().map(|x| x - 48).collect(),
            residual: u.q.chars().fold(0, |v, p| v | 1 << TYPES.find(p).unwrap()),
            exact: HashMap::new(),
            native: HashMap::new(),
            remaining: u.remaining,
            old: 9usize.saturating_sub(u.dug),
            trace: vec![],
            hits: BTreeMap::new(),
            stats: Stats::default(),
        };
        z.walk(State {
            v: pack(&u.actual),
            hold: u.carry,
            d: 0,
            n: 0,
            draws: [7; 4],
            x: 10,
            y: 10,
            at_old: 0,
            at_x: 0,
            heads: [0; 3],
        });
        z.stats.calls = z.exact.len() + z.native.len();
        z.stats.rows = z.hits.values().map(|m| m.len()).sum();
        let table = z
            .hits
            .into_iter()
            .map(|(keys, m)| {
                let words = keys[..z.holes.len() - 2]
                    .iter()
                    .map(|&x| show(x))
                    .collect::<Vec<_>>();
                (words, m.into_iter().collect::<Vec<_>>())
            })
            .collect::<Vec<_>>();
        println!("{}", json!({"id":u.id,"stats":z.stats,"table":table}));
    }
}

fn closure(shape: &Shape, v: Word, h: u8) -> [Vec<Word>; 2] {
    let b = unpack(v);
    let mut out: [Vec<Word>; 2] = Default::default();
    let mut seen = [0u64; 44];
    let mut queue = Vec::with_capacity(160);
    let start = Pos(shape.spawn.0 - 8, shape.spawn.1, 0);
    let mut enter = |q: &mut Vec<Pos>, u: Pos| {
        let bit = 1u64 << ((u.1 + 3) * 4 + u.2 as i16);
        let row = &mut seen[(u.0 + 3) as usize];
        if *row & bit == 0 {
            *row |= bit;
            q.push(u)
        }
    };
    enter(&mut queue, start);
    while let Some(u) = queue.pop() {
        for k in 0..5 {
            if let Some(w) = shape.apply(&b, h, u, k) {
                enter(&mut queue, w)
            }
        }
        let w = shape.drop(&b, h, u);
        if w != u {
            enter(&mut queue, w);
            continue;
        }
        let mut m = v;
        let mut dig = false;
        for &(i, j) in &shape.cells[u.2 as usize] {
            let y = i + u.0;
            if y > 9 {
                m = MASK + 1;
                break;
            } else if y == 0 {
                dig = true
            } else {
                m |= 1u128 << (10 * (y - 1) + j + u.1)
            }
        }
        if m <= MASK {
            out[dig as usize].push(clear(m))
        }
    }
    out
}
