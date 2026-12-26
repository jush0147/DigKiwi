// Geometry and movement closure reused from #163 and #167.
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
}
#[derive(Deserialize)]
struct Input {
    holes: String,
    tape: String,
    q: String,
    actual: Cap,
    carry: char,
}
const P: &[u8; 7] = b"IJLOSTZ";
fn index(p: u8) -> usize {
    P.iter().position(|&x| x == p).unwrap()
}
fn bits(mut v: u16) -> impl Iterator<Item = usize> {
    std::iter::from_fn(move || {
        if v == 0 {
            return None;
        }
        let k = v.trailing_zeros() as usize;
        v &= v - 1;
        Some(k)
    })
}
// Compile the translations of each single-toe rotation as column offsets.
struct Foot {
    allowed: u16,
    cells: [(usize, i32); 3],
}
fn feet(lib: &Library) -> Vec<Foot> {
    let mut list = BTreeMap::new();
    for (x, ts) in lib.dig.iter().enumerate() {
        for t in ts {
            let mut b = t.m;
            let cells: [(usize, i32); 3] = std::array::from_fn(|_| {
                let j = b.trailing_zeros() as usize;
                b &= b - 1;
                (j / 10, (j % 10) as i32 - x as i32)
            });
            *list.entry(cells).or_insert(0u16) |= 1 << x;
        }
    }
    list.into_iter()
        .map(|(cells, allowed)| Foot { cells, allowed })
        .collect()
}
#[inline]
fn fit(feet: &[Foot], v: Word) -> u16 {
    let mut ans = 0;
    for f in feet {
        let mut set = f.allowed;
        for &(j, x) in &f.cells {
            let row = (v >> (10 * j)) as u16 & 1023;
            set &= !(if x >= 0 { row >> x } else { row << (-x) });
        }
        ans |= set;
    }
    ans
}
#[inline]
fn roof(mut v: Word) -> Word {
    for i in [10, 20, 40, 80] {
        v |= v >> i
    }
    v
}
fn required(mut v: Word, h: usize, left: usize) -> Option<Word> {
    if v & (1 << h) == 0 {
        return Some(0);
    }
    if left == 0 {
        return None;
    }
    let mut need = 0;
    let mut shift = 0;
    while v & (1 << h) != 0 {
        let gaps = 1023 ^ (v & 1023);
        if (gaps & !(gaps << 1)).count_ones() as usize > left {
            return None;
        }
        need |= gaps << shift;
        if need.count_ones() as usize > 4 * left {
            return None;
        }
        v >>= 10;
        shift += 10;
    }
    Some(if left == 1 { need } else { 0 })
}
#[derive(Copy, Clone, Default)]
struct Step {
    before: Word,
    after: Word,
    piece: usize,
    h: usize,
    dig: bool,
}
#[derive(Default)]
struct Path {
    v: [Step; 9],
    len: usize,
}
impl Path {
    fn push(&mut self, k: Step) {
        self.v[self.len] = k;
        self.len += 1;
    }
}
#[derive(Default)]
struct Reach {
    cache: HashMap<(Word, usize, usize), [Vec<Word>; 2]>,
}
impl Reach {
    fn query(
        &mut self,
        lib: &[Library],
        before: Word,
        h: usize,
        p: usize,
        dig: bool,
        goal: Option<Word>,
    ) -> bool {
        let set = &self
            .cache
            .entry((before, h, p))
            .or_insert_with(|| closure(&lib[p].rotations, before, h as u8))[dig as usize];
        if let Some(v) = goal {
            set.contains(&v)
        } else {
            !set.is_empty()
        }
    }
    fn test(&mut self, lib: &[Library], path: &Path) -> bool {
        path.v[..path.len].iter().all(|step| {
            self.query(
                lib,
                step.before,
                step.h,
                step.piece,
                step.dig,
                Some(step.after),
            )
        })
    }
}
// Same collision and kicks as #99. Start at actual spawn for G=9, without strings.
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

// A node in the ordered tree of unseen draws q,r,s,t. Level 0 is the empty word.
#[derive(Default)]
struct Draw {
    edges: Vec<(usize, usize)>,
    start: usize,
    end: usize,
    parent: usize,
    q: usize,
}
struct Domain {
    levels: [Vec<Draw>; 5],
    depth: usize,
    words: usize,
    n: usize,
}
impl Domain {
    fn new(qs: &str, m: usize) -> Self {
        let mut z = Self {
            levels: Default::default(),
            depth: m + 1,
            words: 0,
            n: 0,
        };
        let mask = qs.bytes().map(|p| 1u16 << index(p)).sum();
        z.visit(0, 0, 0, mask);
        z.n = z.words / qs.len();
        z
    }
    fn visit(&mut self, k: usize, parent: usize, q: usize, mask: u16) -> usize {
        let i = self.levels[k].len();
        self.levels[k].push(Draw::default());
        let start = self.words;
        let mut edges = vec![];
        if k == self.depth {
            self.words += 1
        } else {
            for p in bits(if mask == 0 { 127 } else { mask }) {
                edges.push((
                    p,
                    self.visit(
                        k + 1,
                        i,
                        if k == 0 { i + edges.len() } else { q },
                        (if mask == 0 { 127 } else { mask }) ^ (1 << p),
                    ),
                ));
            }
        }
        self.levels[k][i] = Draw {
            edges,
            parent,
            start,
            end: self.words,
            q,
        };
        i
    }
}
type Score = [u8; 10];
#[derive(Clone, Copy, Default, PartialEq, Eq, Debug)]
struct Bound {
    lo: Score,
    hi: Score,
}
impl Bound {
    fn add(&mut self, s: &Self) {
        for i in 0..10 {
            self.lo[i] += s.lo[i];
            self.hi[i] += s.hi[i]
        }
    }
    fn merge(&mut self, s: &Self) {
        for i in 0..10 {
            self.lo[i] = self.lo[i].max(s.lo[i]);
            self.hi[i] = self.hi[i].max(s.hi[i])
        }
    }
    fn empty(&self) -> bool {
        self.hi == [0; 10]
    }
}
#[derive(Default)]
struct Layer {
    v: Vec<Bound>,
    active: Vec<usize>,
}
impl Layer {
    fn get(&mut self, i: usize) -> &mut Bound {
        let b = &mut self.v[i];
        if b.empty() {
            self.active.push(i)
        }
        b
    }
}
struct Back {
    d: Domain,
    hit: Vec<(u16, u16)>,
    dirty: Vec<usize>,
    layer: [Layer; 4],
    scratch: Layer,
}
impl Back {
    fn new(d: Domain) -> Self {
        let layer = std::array::from_fn(|k| Layer {
            v: vec![Bound::default(); 10 * d.levels[k].len()],
            active: vec![],
        });
        Self {
            hit: vec![(0, 0); 10 * d.words],
            dirty: vec![],
            layer,
            scratch: Layer {
                v: vec![Bound::default(); 10 * d.levels[d.depth - 1].len()],
                active: vec![],
            },
            d,
        }
    }
    // An atomic word and x carry all ten y simultaneously.
    fn mark(&mut self, at: usize, lo: u16, hi: u16) {
        if hi == 0 {
            return;
        }
        let b = &mut self.hit[at];
        if b.1 == 0 {
            self.dirty.push(at)
        }
        b.0 |= lo;
        b.1 |= hi;
    }
    fn close(&mut self, k: usize) {
        let Self {
            hit,
            dirty,
            d,
            layer,
            scratch,
        } = self;
        if k + 1 == d.depth {
            for i in dirty.drain(..) {
                let (lo, hi) = std::mem::take(&mut hit[i]);
                let b = scratch.get(d.levels[k + 1][i / 10].parent * 10 + i % 10);
                for j in bits(lo) {
                    b.lo[j] += 1
                }
                for j in bits(hi) {
                    b.hi[j] += 1
                }
            }
        } else {
            let s = &mut layer[k + 1];
            for i in s.active.drain(..) {
                let b = scratch.get(d.levels[k + 1][i / 10].parent * 10 + i % 10);
                b.add(&std::mem::take(&mut s.v[i]));
            }
        }
        for i in scratch.active.drain(..) {
            layer[k].get(i).merge(&std::mem::take(&mut scratch.v[i]));
        }
    }
    fn finish(&mut self) -> Vec<Bound> {
        let s = &mut self.layer[1];
        let out = s.v.clone();
        for i in s.active.drain(..) {
            s.v[i] = Bound::default()
        }
        out
    }
}

#[derive(Clone, Copy)]
struct Node {
    v: Word,
    hold: usize,
    d: usize,
    n: usize,
    t: usize,
    x: usize,
    y: usize,
}
#[derive(Default, Clone, serde::Serialize)]
struct Stats {
    nodes: u64,
    steps: u64,
    ends: u64,
    tests: u64,
    rows: usize,
    queries: usize,
}
struct Scan<'a> {
    lib: &'a [Library],
    feet: &'a [Vec<Foot>],
    tape: [usize; 5],
    old: Vec<usize>,
    path: Path,
    reach: Reach,
    back: Back,
    stats: Stats,
    needed: Vec<u16>,
}
impl Scan<'_> {
    fn visit<const EXACT: bool>(&mut self, s: Node) {
        let g = self.old.len();
        let i = s.d + s.n;
        if s.d == g && s.x == 10 {
            for x in 0..10 {
                if x != self.old[g - 1]
                    && (i <= 5 || self.needed[10 * self.back.d.levels[i - 5][s.t].q + x] != 0)
                {
                    self.visit::<EXACT>(Node { x, ..s });
                }
            }
            return;
        }
        let h = if s.d < g { self.old[s.d] } else { s.x };
        let must = if s.d <= g {
            let Some(m) = required(s.v, h, 2 - s.n) else {
                return;
            };
            m
        } else {
            0
        };
        self.stats.nodes += 1;
        if i < 5 {
            self.play::<EXACT>(s, h, must, self.tape[i], 0);
        } else {
            let n = self.back.d.levels[i - 5][s.t].edges.len();
            for j in 0..n {
                let (p, t) = self.back.d.levels[i - 5][s.t].edges[j];
                let q = self.back.d.levels[i - 4][t].q;
                if s.x == 10 || self.needed[10 * q + s.x] != 0 {
                    self.play::<EXACT>(Node { t, ..s }, h, must, p, q);
                }
            }
        }
    }
    fn play<const EXACT: bool>(&mut self, s: Node, h: usize, must: Word, p: usize, q: usize) {
        if s.d > self.old.len() {
            let mut want = if s.y == 10 {
                1023 ^ (1 << s.x)
            } else {
                1 << s.y
            };
            let i = s.d + s.n;
            let k = (i + 1).saturating_sub(5);
            let draw = &self.back.d.levels[k][s.t];
            if k != 0 {
                want &= self.needed[q * 10 + s.x]
            }
            if want == 0 {
                return;
            }
            let start = draw.start;
            let end = draw.end;
            if end == start + 1 {
                want &= !self.back.hit[10 * start + s.x].0;
                if want == 0 {
                    return;
                }
            }
            self.stats.ends += 1;
            let mut hi = want & (fit(&self.feet[p], s.v) | fit(&self.feet[s.hold], s.v));
            let mut lo = 0;
            if hi != 0 {
                if EXACT && self.path.len > 0 {
                    self.stats.tests += 1;
                    if !self.reach.test(self.lib, &self.path) {
                        return;
                    }
                }
                if EXACT || self.path.len == 0 {
                    let clear = roof(s.v);
                    lo = hi & (fit(&self.feet[p], clear) | fit(&self.feet[s.hold], clear));
                }
                if EXACT {
                    for y in bits(hi & !lo) {
                        for u in [p, s.hold] {
                            if fit(&self.feet[u], s.v) & (1 << y) != 0
                                && self.reach.query(self.lib, s.v, y, u, true, None)
                            {
                                lo |= 1 << y;
                                break;
                            }
                        }
                    }
                    hi = lo;
                }
                if hi != 0 {
                    for j in start..end {
                        let need = self.needed[10 * (j / self.back.d.n) + s.x];
                        self.back.mark(j * 10 + s.x, lo & need, hi & need);
                    }
                }
            }
            if s.n < 2 {
                // Any y certified by this ending needs no later alternative on this branch.
                for y in bits(want & !lo) {
                    if let Some(r) = required(s.v, y, 2 - s.n) {
                        for (u, w) in [(p, s.hold), (s.hold, p)] {
                            self.place::<EXACT>(Node { y, ..s }, y, r, u, w, false);
                            if p == s.hold {
                                break;
                            }
                        }
                    }
                }
            }
            return;
        }
        self.place::<EXACT>(s, h, must, p, s.hold, true);
        if p != s.hold {
            self.place::<EXACT>(s, h, must, s.hold, p, true)
        }
    }
    fn place<const EXACT: bool>(
        &mut self,
        s: Node,
        h: usize,
        must: Word,
        p: usize,
        hold: usize,
        allow_dig: bool,
    ) {
        let i = s.d + s.n;
        let hmask = 1u128 << h;
        let lib = &self.lib[p];
        let mut descend = |piece: Word, sky: Word, dig: bool| {
            let v = clear(s.v | piece);
            let n = s.n + usize::from(!dig);
            let d = s.d + usize::from(dig);
            if d < self.old.len() && n == 2 && v & (1 << self.old[d]) != 0 {
                return;
            }
            let checkpoint = self.path.len;
            if s.v & sky != 0 {
                self.path.push(Step {
                    before: s.v,
                    after: v,
                    piece: p,
                    h,
                    dig,
                })
            }
            self.stats.steps += 1;
            self.visit::<EXACT>(Node { v, d, n, hold, ..s });
            if i + 1 < self.back.d.depth {
                self.back.close(i + 1)
            }
            self.path.len = checkpoint;
        };
        if allow_dig && s.v & hmask == 0 {
            for t in &lib.dig[h] {
                if t.m & s.v == 0 {
                    descend(t.m, t.sky, true)
                }
            }
        }
        if s.n >= 2 {
            return;
        }
        for &Tile { mut m, mut sky } in &lib.prep {
            if must != 0 {
                if m & must == must && m & s.v == 0 {
                    descend(m, sky, false)
                }
                continue;
            }
            let mut rests = m & 1023 != hmask || (m >> 10) & s.v != 0;
            while m <= MASK {
                if rests && m & s.v == 0 {
                    descend(m, sky, false)
                }
                rests = m & s.v != 0;
                m <<= 10;
                sky <<= 10;
                if !rests && m > s.v && (m.trailing_zeros() >= 128 - s.v.leading_zeros()) {
                    break;
                }
            }
        }
    }
    fn first(&self, u: &Input) -> BTreeMap<Word, Node> {
        let before = pack(&u.actual);
        let h = self.old[0];
        let mut set = BTreeMap::new();
        let hold = index(u.carry as u8);
        let cur = self.tape[0];
        for (p, held) in [(cur, hold), (hold, cur)] {
            for (d, vs) in closure(&self.lib[p].rotations, before, h as u8)
                .into_iter()
                .enumerate()
            {
                for v in vs {
                    let b = v | ((P[held] as Word) << 90) | ((d as Word) << 97);
                    set.insert(
                        b,
                        Node {
                            v,
                            hold: held,
                            d,
                            n: 1 - d,
                            t: 0,
                            x: 10,
                            y: 10,
                        },
                    );
                }
            }
            if hold == cur {
                break;
            }
        }
        set
    }
    fn score<const EXACT: bool>(&mut self, s: Node) -> Vec<Bound> {
        self.stats.rows += 1;
        self.visit::<EXACT>(s);
        self.back.close(1);
        self.back.finish()
    }
}
mod pick;
fn main() {
    let mode = std::env::args().nth(1).unwrap();
    let r = Ruleset::jstris_180();
    let lib = TYPES
        .chars()
        .map(|p| Library::new(&r, p))
        .collect::<Vec<_>>();
    let feet = lib.iter().map(feet).collect::<Vec<_>>();
    for line in io::stdin().lock().lines() {
        let s = line.unwrap();
        let u: Input = serde_json::from_str(&s).unwrap();
        let now = std::time::Instant::now();
        let mut z = Scan {
            lib: &lib,
            feet: &feet,
            tape: std::array::from_fn(|j| index(u.tape.as_bytes()[j + 2])),
            old: u.holes.bytes().map(|x| (x - 48) as usize).collect(),
            back: Back::new(Domain::new(&u.q, u.holes.len() - 2)),
            path: Path::default(),
            reach: Reach::default(),
            stats: Stats::default(),
            needed: (0..u.q.len() * 10)
                .map(|i| 1023 ^ (1 << (i % 10)))
                .collect(),
        };
        let first = z.first(&u);
        if mode == "act" || mode == "prune" || mode == "full" {
            let result = pick::solve(&mut z, &first, mode != "full", mode == "act");
            z.stats.queries = z.reach.cache.len();
            println!(
                "{}",
                json!([now.elapsed().as_micros() as u64, z.stats, result])
            );
            continue;
        }
        assert!(mode == "exact" || mode == "bound");
        let mut all = vec![];
        for (&b, &node) in &first {
            let scores = if mode == "exact" {
                z.score::<true>(node)
            } else {
                z.score::<false>(node)
            };
            for (i, v) in scores.into_iter().enumerate() {
                if !v.empty() {
                    all.push((format!("{b:x}"), i, v.lo, v.hi))
                }
            }
        }
        z.stats.queries = z.reach.cache.len();
        println!(
            "{}",
            json!([now.elapsed().as_micros() as u64, z.stats, all])
        );
    }
}
