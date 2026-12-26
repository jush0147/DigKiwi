// Geometry extended from #163. The first preparation may leave a blocked hole.
include!("../../prep_timing/edges.rs");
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
                    if m & required == required && v & m == 0 {
                        // A bottom vacancy matched, so the tile touches the floor.
                        out.push((clear(v | m), v & sky == 0));
                    }
                    continue;
                }
                // Lowest row 1 is grounded unless the only foot fits in the garbage hole.
                let mut rests = m & 1023 != 1 << h;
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
    slots: [u8; 2],
    draws: [u8; 3],
    x: u8,
}
type Tag = [u8; 6];
type Head = (String, char, bool);
type Group = Vec<(Head, Vec<(Head, Vec<Tag>)>)>;
#[derive(Default, serde::Serialize)]
struct Stats {
    nodes: usize,
    options: usize,
    leaves: usize,
    blocked: usize,
    rejected: usize,
    direct: usize,
    closures: usize,
    candidates: usize,
}
struct Search<'a> {
    lib: &'a BTreeMap<char, Library>,
    mode: &'a str,
    tape: Vec<char>,
    holes: Vec<u8>,
    residual: u8,
    exact: HashMap<Key, BTreeSet<Word>>,
    trace: Vec<(Key, Word, bool)>,
    heads: [Head; 2],
    hits: BTreeMap<Head, BTreeMap<Head, BTreeSet<Tag>>>,
    stats: Stats,
    emit: bool,
    limit: usize,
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
    fn accepted(&mut self) -> bool {
        self.stats.leaves += 1;
        if self.mode == "free" {
            return true;
        }
        let mut certain = true;
        for &(k, v, direct) in &self.trace {
            if direct && self.mode != "force" {
                continue;
            }
            certain = false;
            let ok = self
                .exact
                .entry(k)
                .or_insert_with(|| {
                    self.lib[&k.p]
                        .rotations
                        .moves(&unpack(k.v), k.h, 9, k.dig)
                        .keys()
                        .map(pack)
                        .collect()
                })
                .contains(&v);
            if !ok {
                self.stats.rejected += 1;
                return false;
            }
        }
        if certain {
            self.stats.direct += 1
        }
        true
    }
    fn record(&mut self, t: Tag) {
        if self.emit {
            let row = self
                .trace
                .iter()
                .map(|&(k, v, _)| (k.p, k.dig, show(v)))
                .collect::<Vec<_>>();
            eprintln!("{}", json!([t, row]));
        }
        self.hits
            .entry(self.heads[0].clone())
            .or_default()
            .entry(self.heads[1].clone())
            .or_default()
            .insert(t);
    }
    fn walk(&mut self, s: State) {
        let i = 2 + s.d + s.n;
        let finish = s.d == self.holes.len();
        if finish && s.x == 10 {
            for x in 0..10 {
                if x != *self.holes.last().unwrap() {
                    self.walk(State { x, ..s });
                }
            }
            return;
        }
        let h = if finish { s.x } else { self.holes[s.d] };
        let blocked = s.v & (1 << h) != 0;
        if self.mode != "raw" && blocked && !possible(s.v, h, self.limit - s.n) {
            self.stats.blocked += 1;
            return;
        }
        let mut must = 0;
        if blocked && self.mode == "prefix" {
            let Some(mask) = required(s.v, h, self.limit - s.n) else {
                self.stats.blocked += 1;
                return;
            };
            must = mask;
        }
        self.stats.nodes += 1;
        let draws = if i >= 7 {
            let mut m = self.residual;
            for j in 0..i - 7 {
                m &= !(1 << s.draws[j]);
                if m == 0 {
                    m = 127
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
                PIECES[bit as usize] as char
            };
            let t = [
                s.slots[0], s.slots[1], h, s.draws[0], s.draws[1], s.draws[2],
            ];
            let mut done = finish
                && self
                    .hits
                    .get(&self.heads[0])
                    .and_then(|m| m.get(&self.heads[1]))
                    .is_some_and(|set| set.contains(&t));
            for swap in [false, true] {
                if swap && s.hold == cur {
                    continue;
                }
                let (p, hold) = if swap { (s.hold, cur) } else { (cur, s.hold) };
                for dig in [true, false] {
                    if dig && (blocked || done) || !dig && s.n == self.limit {
                        continue;
                    }
                    let k = Key { v: s.v, h, p, dig };
                    self.stats.options += 1;
                    let choices = self.lib[&p].candidates(k, self.mode == "drop", must);
                    self.stats.candidates += choices.len();
                    for (v, direct) in choices {
                        self.trace.push((k, v, direct));
                        if finish && dig {
                            let ok = self.accepted();
                            if ok {
                                self.record(t);
                                done = true;
                            }
                            self.trace.pop();
                            if ok {
                                break;
                            }
                        } else {
                            if i <= 3 {
                                self.heads[i - 2] = (show(v), hold, dig)
                            }
                            let mut next = State { v, hold, ..s };
                            if dig {
                                next.d += 1
                            } else {
                                let zero = v.count_ones() > s.v.count_ones();
                                let flag = (s.d + 1) as u8
                                    | ((zero as u8) << 3)
                                    | ((blocked as u8) << 4)
                                    | ((u8::from(v & (1 << h) != 0)) << 5);
                                next.slots[s.n] = flag;
                                next.n += 1;
                            }
                            self.walk(next);
                            self.trace.pop();
                        }
                    }
                }
            }
        }
    }
}
fn main() {
    let args = std::env::args().collect::<Vec<_>>();
    let mode = args.get(1).map(String::as_str).unwrap_or("lazy");
    assert!(["lazy", "force", "drop", "free", "raw", "prefix"].contains(&mode));
    let limit = args
        .get(2)
        .map(|x| x.parse::<usize>().unwrap())
        .unwrap_or(2);
    assert!(limit <= 2);
    let emit = args.len() > 3 && args[3] == "trace";
    let r = Ruleset::jstris_180();
    let lib = TYPES
        .chars()
        .map(|p| (p, Library::new(&r, p)))
        .collect::<BTreeMap<_, _>>();
    for line in io::stdin().lock().lines() {
        let u: Input = serde_json::from_str(&line.unwrap()).unwrap();
        assert!((3..=5).contains(&u.holes.len()) && u.remaining >= 9);
        let mut z = Search {
            lib: &lib,
            mode,
            limit,
            emit,
            tape: u.tape.chars().collect(),
            holes: u.holes.bytes().map(|x| x - 48).collect(),
            residual: u.q.chars().fold(0, |v, p| v | 1 << TYPES.find(p).unwrap()),
            exact: HashMap::new(),
            trace: vec![],
            heads: Default::default(),
            hits: Default::default(),
            stats: Stats::default(),
        };
        z.walk(State {
            v: pack(&u.actual),
            hold: u.carry,
            d: 0,
            n: 0,
            slots: [0; 2],
            draws: [7; 3],
            x: 10,
        });
        z.stats.closures = z.exact.len();
        let table = z
            .hits
            .into_iter()
            .map(|(b, m)| {
                (
                    b,
                    m.into_iter()
                        .map(|(c, t)| (c, t.into_iter().collect()))
                        .collect(),
                )
            })
            .collect::<Group>();
        println!("{}", json!({"id":u.id,"stats":z.stats,"table":table}));
    }
}
