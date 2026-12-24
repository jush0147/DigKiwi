//! The endless game on a fixed set of boards, solved instead of learned. See research/atlas/LOG.md.
//! A state is a board, Hold and the next two holes. With the next pieces fixed, one step backward
//! finds the best lock for every state at once. Averaged over many sequences this is the value of
//! seeing `m` pieces, playing them, then seeing the next `m`.
use super::*;
use std::convert::TryInto;

/// Values of one board: Hold, next hole, the hole after it.
const SIZE: usize = 700;
/// Rows that a state without a lock inside the atlas is worse than the empty board.
const STUCK: f32 = 8.;
const THREADS: usize = 4;

pub fn flip(a: u64) -> u64 {
    let mut b = 0;
    for x in 0..10 {
        b |= (a >> x & COL) << (9 - x)
    }
    b
}
/// Boards by number: twice the place in the list, plus one for the mirror image. Both are kept because
/// some kicks of S, Z, J and L have no mirrored counterpart, so their values differ a little.
pub struct Atlas {
    pub caps: Vec<u64>,
    table: Vec<u32>,
    bits: u32,
}
impl Atlas {
    pub fn new(caps: Vec<u64>) -> Self {
        let bits = (caps.len() * 2).next_power_of_two().trailing_zeros();
        let mut a = Self { table: vec![u32::MAX; 1 << bits], bits, caps };
        for i in 0..a.caps.len() {
            let c = a.caps[i];
            assert!(c <= flip(c));
            let mut at = a.start(c);
            while a.table[at] != u32::MAX {
                assert_ne!(a.caps[a.table[at] as usize], c);
                at = (at + 1) & (a.table.len() - 1)
            }
            a.table[at] = i as u32
        }
        a
    }
    fn start(&self, c: u64) -> usize {
        (c.wrapping_mul(0x9e3779b97f4a7c15) >> (64 - self.bits)) as usize
    }
    pub fn len(&self) -> usize {
        2 * self.caps.len()
    }
    pub fn cap(&self, id: usize) -> u64 {
        let c = self.caps[id / 2];
        if id & 1 == 0 { c } else { flip(c) }
    }
    pub fn find(&self, cap: u64) -> Option<u32> {
        let m = flip(cap);
        let c = cap.min(m);
        let mut at = self.start(c);
        loop {
            let i = self.table[at];
            if i == u32::MAX {
                return None;
            }
            if self.caps[i as usize] == c {
                return Some(2 * i + (c != cap) as u32);
            }
            at = (at + 1) & (self.table.len() - 1)
        }
    }
}
/// Chance of the hole after one in column `h`: the edge columns come half as often, repeats are drawn again.
pub fn chances(h: usize) -> [f32; 10] {
    let mut p: [f32; 10] = std::array::from_fn(|x| if x == h { 0. } else if x % 9 == 0 { 1. } else { 2. });
    let s: f32 = p.iter().sum();
    p.iter_mut().for_each(|x| *x /= s);
    p
}
fn split<T: Send, F: Fn(usize, &mut [T]) + Sync>(v: &mut [T], unit: usize, f: F) {
    let part = (v.len() / unit + THREADS - 1) / THREADS;
    std::thread::scope(|s| {
        for (k, x) in v.chunks_mut(part.max(1) * unit).enumerate() {
            let f = &f;
            s.spawn(move || f(k * part, x));
        }
    })
}
/// Where every piece can go from every board, inside the atlas.
pub struct Moves {
    /// Per board and piece: boards after a lock that stays above the garbage, whatever the next hole.
    plain: (Vec<u32>, Vec<u32>),
    /// Those that need the next hole at one place: board << 5 | dig << 4 | hole.
    holed: (Vec<u32>, Vec<u32>),
    /// Locks inside the atlas, all legal locks.
    pub kept: [u64; 2],
    /// Per board, piece and next hole: the best lock that leaves the atlas, in rows worse than the
    /// empty board, as `net` judges it. Nothing without a net.
    pub out: Vec<f32>,
}
/// What a net says about a board with this next hole, on average over Hold and the hole after it.
fn guess(p: &Planner, net: &Net, cap: u64, h: usize) -> f32 {
    // Four of the 63 cases, so that every hole after it comes up over the Holds.
    (0..4).map(|k| {
        let (hand, h2) = ((2 * k + h) % 7, (h + 1 + (3 * k + h) % 9) % 10);
        p.value(net, cap, hand as u8, 127, &[1 << h, 1 << h2])
    }).sum::<f32>() / 4.
}
impl Moves {
    /// `fee` rows on top for leaving the atlas.
    pub fn new(a: &Atlas, net: Option<(&Net, f32)>) -> Self {
        let mut geom = Search::new(&FastShapeTable::jstris_180());
        geom.enable_v2_landings();
        let n = a.len();
        let part = (n + THREADS - 1) / THREADS;
        let parts: Vec<_> = std::thread::scope(|s| {
            let hs: Vec<_> = (0..THREADS).map(|t| { let geom = &geom; s.spawn(move || {
                let p = Planner::new(1, 0);
                let empty = net.map_or(0., |n| (0..10).map(|h| guess(&p, n.0, 0, h)).sum::<f32>() / 10.);
                let mut leave = vec![];
                let (mut counts, mut plain, mut holed, mut kept) = (vec![], vec![], vec![], [0u64; 2]);
                for i in (t * part).min(n)..((t + 1) * part).min(n) {
                    let cap = a.cap(i);
                    for shape in &geom.shapes {
                        let mut all: [Vec<u32>; 10] = Default::default();
                        let mut left: Vec<(u64, usize)> = vec![];
                        for (h, list) in all.iter_mut().enumerate() {
                            left.clear();
                            for (form, &bits) in shape.forms.iter().zip(shape.landings(cap, 1 << h).iter()) {
                                let mut spots = bits;
                                while spots != 0 {
                                    let i = spots.trailing_zeros();
                                    spots &= spots - 1;
                                    let dig = i < 10;
                                    let placed = if dig { cap | (form.mask >> 10) << i } else { cap | form.mask << (i - 10) };
                                    kept[1] += 1;
                                    let next = sift(placed);
                                    if let Some(id) = a.find(next) {
                                        kept[0] += 1;
                                        list.push(id << 1 | dig as u32)
                                    } else {
                                        left.push((next, dig as usize))
                                    }
                                }
                            }
                            list.sort_unstable();
                            list.dedup();
                            if let Some((net, fee)) = net {
                                // After a dig any other column may be next.
                                leave.push(left.iter().map(|&(c, dig)| {
                                    let v = if dig == 0 { guess(&p, net, c, h) } else { (0..3).map(|k| guess(&p, net, c, (h + 2 + 3 * k) % 10)).sum::<f32>() / 3. - 1. };
                                    v - empty + fee
                                }).fold(STUCK, f32::min))
                            }
                        }
                        let (p, q) = (plain.len(), holed.len());
                        plain.extend(all[0].iter().filter(|x| *x & 1 == 0 && all[1..].iter().all(|l| l.binary_search(x).is_ok())).map(|x| x >> 1));
                        for (h, list) in all.iter().enumerate() {
                            holed.extend(list.iter().filter(|x| *x & 1 == 1 || plain[p..].binary_search(&(*x >> 1)).is_err()).map(|x| x << 4 | h as u32))
                        }
                        counts.push(((plain.len() - p) as u32, (holed.len() - q) as u32))
                    }
                }
                (counts, plain, holed, kept, leave)
            })}).collect();
            hs.into_iter().map(|h| h.join().unwrap()).collect()
        });
        let mut m = Self { plain: (vec![0], vec![]), holed: (vec![0], vec![]), kept: [0; 2], out: vec![] };
        for (counts, p, h, kept, leave) in parts {
            m.out.extend(leave);
            for (x, y) in counts {
                m.plain.0.push(m.plain.0.last().unwrap() + x);
                m.holed.0.push(m.holed.0.last().unwrap() + y)
            }
            m.plain.1.extend(p);
            m.holed.1.extend(h);
            m.kept[0] += kept[0];
            m.kept[1] += kept[1]
        }
        m
    }
    fn of(list: &(Vec<u32>, Vec<u32>), board: usize, piece: usize) -> &[u32] {
        let i = board * 7 + piece;
        &list.1[list.0[i] as usize..list.0[i + 1] as usize]
    }
    pub fn len(&self) -> [usize; 2] {
        [self.plain.1.len(), self.holed.1.len()]
    }
}
#[inline(always)]
fn low(a: &mut [f32], b: &[f32]) {
    for (x, y) in a.iter_mut().zip(b) {
        *x = if *y < *x { *y } else { *x }
    }
}
/// A value for every state, in rows. Smaller is better.
pub struct Values {
    pub v: Vec<f32>,
    /// Per board, Hold and next hole: the mean over the hole after it.
    mean: Vec<f32>,
}
impl Values {
    pub fn new(boards: usize) -> Self {
        Self { v: vec![0.; boards * SIZE], mean: vec![0.; boards * 70] }
    }
    pub fn set(&mut self, each: impl Fn(usize, &mut [f32]) + Sync) {
        split(&mut self.v, SIZE, |from, out| out.chunks_mut(SIZE).enumerate().for_each(|(j, x)| each(from + j, x)));
        let p: [[f32; 10]; 10] = std::array::from_fn(chances);
        let v = &self.v;
        split(&mut self.mean, 70, |from, out| {
            for (j, out) in out.chunks_mut(70).enumerate() {
                let v = &v[(from + j) * SIZE..][..SIZE];
                for (x, o) in out.iter_mut().enumerate() {
                    *o = v[x * 10..x * 10 + 10].iter().zip(&p[x % 10]).map(|(a, b)| a * b).sum()
                }
            }
        })
    }
    /// The empty board, over Hold and holes.
    pub fn level(&self, a: &Atlas) -> f32 {
        let i = a.find(0).unwrap() as usize;
        let edge = chances(10);
        let s: f32 = (0..70).map(|x| self.mean[i * 70 + x] * edge[x % 10]).sum(); // `edge`: no hole before
        s / 7.
    }
    /// One lock earlier, when `piece` is the current one.
    /// With `after`, the third hole is known from the first two; without it a dig reveals it.
    pub fn back(&self, a: &Atlas, m: &Moves, piece: usize, after: Option<&[usize; 100]>, out: &mut Values) {
        let level = self.level(a);
        out.set(|i, best| {
            best.fill(level + STUCK);
            for &id in Moves::of(&m.plain, i, piece) {
                low(best, &self.v[id as usize * SIZE..][..SIZE])
            }
            for hold in 0..7 {
                // Lock the current piece and keep Hold, or the other way round.
                let best = &mut best[hold * 100..][..100];
                for (lock, keep) in [(piece, hold), (hold, piece)] {
                    if !m.out.is_empty() {
                        for h in 0..10 {
                            let x = level + m.out[(i * 7 + lock) * 10 + h];
                            best[h * 10..][..10].iter_mut().for_each(|b| *b = b.min(x))
                        }
                    }
                    if keep == piece && hold != piece {
                        for &id in Moves::of(&m.plain, i, lock) {
                            low(best, &self.v[id as usize * SIZE + keep * 100..][..100])
                        }
                    }
                    for &x in Moves::of(&m.holed, i, lock) {
                        let (id, dig, h) = ((x >> 5) as usize, x >> 4 & 1 != 0, (x & 15) as usize);
                        let best = &mut best[h * 10..][..10];
                        if let (true, Some(after)) = (dig, after) {
                            let v = &self.v[id * SIZE + keep * 100..][..100];
                            for (b, &j) in best.iter_mut().zip(&after[h * 10..h * 10 + 10]) {
                                *b = b.min(v[j] - 1.)
                            }
                        } else if dig {
                            for (b, y) in best.iter_mut().zip(&self.mean[id * 70 + keep * 10..][..10]) {
                                *b = b.min(y - 1.)
                            }
                        } else {
                            low(best, &self.v[id * SIZE + keep * 100 + h * 10..][..10])
                        }
                    }
                }
            }
        })
    }
}
/// The fewest locks that finish a game whose pieces and holes are all known, among the games that
/// never leave the atlas. No beam: every board of the atlas is kept with every Hold and every
/// number of rows dug, one bit each. `path` keeps all steps and returns the locks themselves.
pub(crate) fn fewest_path(a: &Atlas, m: &Moves, tape: &limit::Tape, limit: usize, path: bool) -> Option<(usize, Vec<Move>)> {
    let goal = tape.holes.len();
    assert!(goal < 128);
    let mut at = [0u128; 10];
    for (r, h) in tape.holes.iter().enumerate() {
        at[h.trailing_zeros() as usize] |= 1 << r
    }
    let mut now = vec![0u128; a.len() * 7];
    let mut next = now.clone();
    now[a.find(0)? as usize * 7 + tape.pieces[0] as usize] = 1;
    let mut trail = vec![];
    for t in 0..limit {
        // Nobody digs more than one row per lock.
        let late = goal.saturating_sub(limit - t);
        let piece = tape.pieces[t + 1] as usize;
        next.iter_mut().for_each(|x| *x = 0);
        for i in 0..a.len() {
            let x: [u128; 7] = now[i * 7..][..7].try_into().unwrap();
            let mut any = 0;
            x.iter().for_each(|x| any |= x);
            if any >> late == 0 {
                continue;
            }
            for &id in Moves::of(&m.plain, i, piece) {
                next[id as usize * 7..][..7].iter_mut().zip(&x).for_each(|(y, x)| *y |= x)
            }
            for &c in Moves::of(&m.holed, i, piece) {
                let (id, dig, on) = ((c >> 5) as usize, c >> 4 & 1, at[(c & 15) as usize]);
                next[id * 7..][..7].iter_mut().zip(&x).for_each(|(y, x)| *y |= (x & on) << dig)
            }
            for hold in (0..7).filter(|&k| k != piece && x[k] != 0) {
                for &id in Moves::of(&m.plain, i, hold) {
                    next[id as usize * 7 + piece] |= x[hold]
                }
                for &c in Moves::of(&m.holed, i, hold) {
                    next[(c >> 5) as usize * 7 + piece] |= (x[hold] & at[(c & 15) as usize]) << (c >> 4 & 1)
                }
            }
        }
        if path {
            trail.push(now.clone())
        }
        std::mem::swap(&mut now, &mut next);
        if let Some(end) = now.iter().position(|x| x >> goal & 1 != 0) {
            return Some((t + 1, if path { back_track(a, tape, &trail, end / 7, end % 7) } else { vec![] }));
        }
    }
    None
}
/// Any locks that reach this board and Hold with every row dug.
fn back_track(a: &Atlas, tape: &limit::Tape, trail: &[Vec<u128>], mut id: usize, mut hand: usize) -> Vec<Move> {
    let mut geom = Search::new(&FastShapeTable::jstris_180());
    geom.enable_v2_landings();
    let mut r = tape.holes.len();
    let mut path = vec![];
    'step: for (t, had) in trail.iter().enumerate().rev() {
        let current = tape.pieces[t + 1] as usize;
        // Which boards could be before is not listed, so look at all that were reached.
        for i in 0..a.len() {
            for hold in 0..7 {
                let x = had[i * 7 + hold];
                if x >> r & 1 == 0 && (r == 0 || x >> (r - 1) & 1 == 0) {
                    continue;
                }
                for (lock, keep, swap) in [(current, hold, false), (hold, current, true)] {
                    if keep != hand {
                        continue;
                    }
                    for dig in [false, true] {
                        let before = r.wrapping_sub(dig as usize);
                        if before >= tape.holes.len() || x >> before & 1 == 0 {
                            continue;
                        }
                        let shape = &geom.shapes[lock];
                        let cap = a.cap(i);
                        for (form, &bits) in shape.forms.iter().zip(shape.landings(cap, tape.holes[before]).iter()) {
                            for at in (0..60).filter(|at| bits >> at & 1 != 0 && (*at < 10) == dig) {
                                let placed = if dig { cap | (form.mask >> 10) << at } else { cap | form.mask << (at - 10) };
                                if sift(placed) == a.cap(id) {
                                    path.push(Move { pos: at as i8 - 10, rot: form.rot, piece: lock as u8, swap });
                                    id = i;
                                    hand = hold;
                                    r = before;
                                    continue 'step;
                                }
                            }
                        }
                    }
                }
            }
        }
        unreachable!()
    }
    assert!(r == 0 && a.cap(id) == 0);
    path.reverse();
    path
}
/// Only the number of locks.
pub fn fewest(a: &Atlas, m: &Moves, tape: &limit::Tape, limit: usize) -> Option<usize> {
    fewest_path(a, m, tape, limit, false).map(|x| x.0)
}
/// The locks as well, so that the real game can check them. Needs 112 bytes per board and lock.
pub fn fewest_game(a: &Atlas, m: &Moves, tape: &limit::Tape, limit: usize) -> Option<limit::Found> {
    let (locks, path) = fewest_path(a, m, tape, limit, true)?;
    Some(limit::Found { locks, fair: locks as f32, path, paid: vec![], boards: 0 })
}
/// The boards that a player passes, one after every lock, and the rows it digs. With `block` pieces
/// it sees so many, plays them, then sees the next ones, as the solver assumes. Zero is ordinary play.
pub fn walk(net: &Net, seed: u64, locks: usize, width: usize, block: usize, holes: usize) -> (Vec<u64>, usize) {
    let mut race = Race::new(seed);
    let mut p = Planner::new(width, 0);
    let mut digs = 0;
    let all = (0..locks).map(|t| {
        let plan = if block == 0 {
            p.plan(net, race.cap, &race.q, race.bag, &race.holes[..holes.min(race.holes.len())], 0.52)
        } else {
            let see = 1 + block - t % block;
            // The bag as it is for someone who has not seen the later queue.
            let bag = race.q[see..].iter().rev().fold(race.bag, |b, p| if b == 127 { 1 << p } else { b | 1 << p });
            p.plan(net, race.cap, &race.q[..see], bag, &race.holes[..holes.min(race.holes.len())], 0.52)
        };
        match plan {
            Some((_, r, _)) => {
                digs += r.dig as usize;
                race.lock(&r)
            }
            None => race.reset(),
        }
        race.cap
    }).collect();
    (all, digs)
}
const FINE: f32 = 2048.;
impl Values {
    pub fn save(&self, a: &Atlas, path: &str) {
        let mut out = std::io::BufWriter::new(std::fs::File::create(path).unwrap());
        use std::io::Write;
        out.write_all(&(a.caps.len() as u64).to_le_bytes()).unwrap();
        a.caps.iter().for_each(|c| out.write_all(&c.to_le_bytes()).unwrap());
        self.v.iter().for_each(|x| out.write_all(&((x * FINE).round() as i16).to_le_bytes()).unwrap())
    }
    /// What a net that gives the whole value says about every state, the bag full.
    pub fn taught(&mut self, a: &Atlas, net: &Net) {
        assert!(net.dense.as_ref().map_or(false, |d| d.whole));
        self.set(|i, x| {
            let cap = a.cap(i);
            for (at, x) in x.iter_mut().enumerate() {
                let (h1, h2) = (at / 10 % 10, at % 10);
                *x = if h1 == h2 { 0. } else { net.extra(cap, (at / 100) as u8, 127, &[1 << h1, 1 << h2]) }
            }
        });
        let level = self.level(a);
        let old = self.v.clone();
        self.set(|i, x| x.iter_mut().zip(&old[i * SIZE..]).for_each(|(x, y)| *x = y - level))
    }
    /// Boards that the file does not hold start as stuck.
    pub fn load(&mut self, a: &Atlas, path: &str) {
        let (old, v) = read(path);
        self.set(|i, x| match old.find(a.cap(i)) {
            Some(j) => x.iter_mut().zip(&v[j as usize * SIZE..]).for_each(|(x, y)| *x = *y as f32 / FINE),
            None => x.fill(STUCK),
        })
    }
}
pub fn read(path: &str) -> (Atlas, Vec<i16>) {
    let v = std::fs::read(path).unwrap();
    let n = u64::from_le_bytes(v[..8].try_into().unwrap()) as usize;
    let caps = v[8..][..8 * n].chunks_exact(8).map(|b| u64::from_le_bytes(b.try_into().unwrap())).collect();
    let v: Vec<i16> = v[8 + 8 * n..].chunks_exact(2).map(|b| i16::from_le_bytes([b[0], b[1]])).collect();
    assert_eq!(v.len(), 2 * n * SIZE);
    (Atlas::new(caps), v)
}
/// A solved atlas for a player.
pub struct Solved {
    atlas: Atlas,
    v: Vec<i16>,
    /// What the empty board is worth on the scale of the network that judges all other boards.
    base: f32,
    /// How much of the value comes from here, the rest from that network. SHARE, all of it unless set.
    pub(super) share: f32,
    /// Add what that network makes of the bag and of holes past the second. MORE=1.
    pub(super) more: bool,
}
impl Solved {
    pub(super) fn read(path: &str, other: &dense::Dense) -> Self {
        assert!(other.whole);
        let (atlas, v) = read(path);
        // Over the most visited boards, both sides agree on average.
        let (mut d, mut w) = (0., 0.);
        for i in 0..atlas.caps.len().min(5000) {
            for t in 0..8 {
                let (k, h, g) = ((i + t) % 7, (i + 3 * t) % 10, (i / 10 + t) % 9);
                let h2 = (h + 1 + g) % 10;
                let c = 1. / (i + 20) as f32;
                d += c * (other.value(atlas.caps[i], k as u8, 127, &[1 << h, 1 << h2]) - v[2 * i * SIZE + k * 100 + h * 10 + h2] as f32 / FINE);
                w += c
            }
        }
        Self { atlas, v, base: d / w, share: std::env::var("SHARE").map_or(1., |x| x.parse().unwrap()), more: std::env::var("MORE").is_ok() }
    }
    #[inline]
    pub(super) fn value(&self, cap: u64, hand: u8, h: &[u64]) -> Option<f32> {
        if h.len() < 2 {
            return None;
        }
        let i = self.atlas.find(cap)? as usize;
        let at = hand as usize * 100 + h[0].trailing_zeros() as usize * 10 + h[1].trailing_zeros() as usize;
        Some(self.base + self.v[i * SIZE + at] as f32 / FINE)
    }
}
/// The third hole for every first two: where they are in a table of two holes after a dig.
pub fn third(rng: &mut u64) -> [usize; 100] {
    std::array::from_fn(|h| {
        // An edge column comes half as often as any other, and never the same again.
        let h2 = h % 10;
        h2 * 10 + loop {
            let x = (draw(rng, 18) + 1) / 2;
            if x != h2 { break x }
        }
    })
}
fn draw(rng: &mut u64, n: usize) -> usize {
    *rng = rng.wrapping_add(0x9e3779b97f4a7c15);
    let mut x = *rng;
    x = (x ^ (x >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94d049bb133111eb);
    (((x ^ (x >> 31)) >> 32) * n as u64 >> 32) as usize
}
/// `m` pieces as a bag game deals them, from a random place in the bag.
pub fn deal(rng: &mut u64, m: usize) -> Vec<usize> {
    let mut roll = |n: usize| draw(rng, n);
    let skip = roll(7);
    let mut out = vec![];
    while out.len() < skip + m {
        let mut bag = [0, 1, 2, 3, 4, 5, 6];
        for i in (1..7).rev() {
            bag.swap(i, roll(i + 1))
        }
        out.extend(bag)
    }
    out[skip..skip + m].to_vec()
}

/// One application of "see these pieces, play them, then `v`", averaged over the sequences.
pub struct Work {
    now: Values,
    next: Values,
    sum: Vec<f32>,
}
impl Work {
    pub fn new(boards: usize) -> Self {
        Self { now: Values::new(boards), next: Values::new(boards), sum: vec![0.; boards * SIZE] }
    }
    /// Moves `v` by `step` of the way to the result, with the empty board at zero. Returns the rows dug per lock and how far the
    /// values moved: the root mean square over the boards that `weight` counts.
    pub fn turn(&mut self, a: &Atlas, m: &Moves, v: &mut Values, plays: &[(Vec<usize>, Option<[usize; 100]>)], weight: &[f32], step: f32) -> (f64, f64) {
        self.sum.fill(0.);
        for (q, after) in plays {
            self.now.set(|i, x| x.copy_from_slice(&v.v[i * SIZE..][..SIZE]));
            for &piece in q.iter().rev() {
                self.now.back(a, m, piece, after.as_ref(), &mut self.next);
                std::mem::swap(&mut self.now, &mut self.next)
            }
            let now = &self.now.v;
            split(&mut self.sum, SIZE, |from, x| x.iter_mut().zip(&now[from * SIZE..]).for_each(|(a, b)| *a += b))
        }
        let sum = &self.sum;
        let k = 1. / plays.len() as f32;
        self.next.set(|i, x| x.iter_mut().zip(&sum[i * SIZE..]).for_each(|(a, b)| *a = b * k));
        let level = self.next.level(a);
        let old = &v.v;
        let (mut d, mut w) = (0., 0.);
        for (i, &c) in weight.iter().enumerate() {
            let (x, y) = (&self.next.v[i * SIZE..][..SIZE], &old[i * SIZE..][..SIZE]);
            let mut s = 0f64;
            for h in (0..SIZE).filter(|h| h / 10 % 10 != h % 10) {
                s += ((x[h] - level - y[h]) as f64).powi(2)
            }
            d += s * c as f64 / (SIZE - 70) as f64;
            w += c as f64
        }
        let next = &self.next.v;
        v.set(|i, x| x.iter_mut().zip(&next[i * SIZE..]).for_each(|(a, b)| *a += step * (b - level - *a)));
        (-level as f64 / plays[0].0.len() as f64, (d / w).sqrt())
    }
}
impl Work {
    /// How good the first `boards` boards are when these pieces and holes come next and `v` holds
    /// after them, for some Holds and first holes. One row per board.
    pub fn futures(&mut self, a: &Atlas, m: &Moves, v: &Values, pieces: &[usize], after: &[usize; 100], boards: usize, hands: &[usize]) -> Vec<f32> {
        self.now.set(|i, x| x.copy_from_slice(&v.v[i * SIZE..][..SIZE]));
        for &piece in pieces.iter().rev() {
            self.now.back(a, m, piece, Some(after), &mut self.next);
            std::mem::swap(&mut self.now, &mut self.next)
        }
        (0..boards).flat_map(|i| hands.iter().map(move |h| (i, *h))).map(|(i, h)| self.now.v[2 * i * SIZE + h]).collect()
    }
}
const SWAP: [usize; 7] = [0, 1, 2, 4, 3, 6, 5]; // I O T S Z J L in a mirror
impl Work {
    /// The value of a state when all later pieces are known and only two holes: one long dealt
    /// sequence, played backwards from `v`. Every step after the first `burn` is one sample. `v`
    /// becomes their mean, a board and its mirror image alike. Returns rows per lock, by quarter.
    /// With `known` steps the later holes are known too: two holes fix the third, in a way that is
    /// dealt anew after so many steps.
    pub fn film(&mut self, a: &Atlas, m: &Moves, v: &mut Values, pieces: &[usize], burn: usize, known: usize, rng: &mut u64) -> Vec<f64> {
        let mut after = [0; 100];
        self.sum.fill(0.);
        self.now.set(|i, x| x.copy_from_slice(&v.v[i * SIZE..][..SIZE]));
        let kept = pieces.len() - burn;
        let mut rates = vec![0.; 4];
        for (t, &piece) in pieces.iter().rev().enumerate() {
            if known > 0 && t % known == 0 {
                after = third(rng)
            }
            self.now.back(a, m, piece, if known > 0 { Some(&after) } else { None }, &mut self.next);
            let level = self.next.level(a);
            let next = &self.next.v;
            self.now.set(|i, x| x.iter_mut().zip(&next[i * SIZE..]).for_each(|(a, b)| *a = b - level));
            if t >= burn {
                rates[((t - burn) * 4 / kept).min(3)] -= level as f64 * 4. / kept as f64;
                let now = &self.now.v;
                split(&mut self.sum, SIZE, |from, x| x.iter_mut().zip(&now[from * SIZE..]).for_each(|(a, b)| *a += b))
            }
        }
        let sum = &self.sum;
        let k = 0.5 / kept as f32;
        v.set(|i, x| {
            // A board that is its own mirror image only has the first of the two places.
            let j = if i & 1 == 0 && a.caps[i / 2] == flip(a.caps[i / 2]) { i } else { i ^ 1 };
            let (p, q) = (&sum[i * SIZE..][..SIZE], &sum[j * SIZE..][..SIZE]);
            for hold in 0..7 {
                for h in 0..100 {
                    x[hold * 100 + h] = k * (p[hold * 100 + h] + q[SWAP[hold] * 100 + 99 - h])
                }
            }
        });
        rates
    }
}
/// Share of states from which no lock stays inside, by visits.
pub fn stuck(v: &Values, weight: &[f32]) -> f64 {
    let (mut s, mut w) = (0., 0.);
    for (i, &c) in weight.iter().enumerate() {
        let n = (0..SIZE).filter(|h| h / 10 % 10 != h % 10 && v.v[i * SIZE + h] > STUCK * 0.6).count();
        s += n as f64 / (SIZE - 70) as f64 * c as f64;
        w += c as f64
    }
    s / w
}

#[cfg(test)]
mod tests {
    use super::*;
    /// A small atlas: everything one or two locks from the empty board.
    fn small() -> Atlas {
        let mut geom = Search::new(&FastShapeTable::jstris_180());
        geom.enable_v2_landings();
        let mut all = std::collections::BTreeSet::from([0u64]);
        for _ in 0..2 {
            for cap in all.clone() {
                for shape in &geom.shapes {
                    for h in 0..10 {
                        for (form, &bits) in shape.forms.iter().zip(shape.landings(cap, 1 << h).iter()) {
                            for i in (0..60).filter(|i| bits >> i & 1 != 0) {
                                let a = sift(if i < 10 { cap | (form.mask >> 10) << i } else { cap | form.mask << (i - 10) });
                                all.insert(a.min(flip(a)));
                            }
                        }
                    }
                }
            }
        }
        Atlas::new(all.into_iter().collect())
    }
    /// One step back agrees with a plain search from single states, mirror images included.
    #[test]
    fn a_step_back_is_the_best_lock() {
        let a = small();
        let m = Moves::new(&a, None);
        let mut rng = 1u64;
        let n = a.len();
        let noise: Vec<f32> = (0..n * SIZE).map(|_| deal(&mut rng, 3).iter().fold(0., |s, x| s / 7. + *x as f32)).collect();
        let (mut v, mut out) = (Values::new(n), Values::new(n));
        v.set(|i, x| x.copy_from_slice(&noise[i * SIZE..][..SIZE]));
        let mut geom = Search::new(&FastShapeTable::jstris_180());
        geom.enable_v2_landings();
        let get = |cap: u64, k: usize, h1: usize, h2: usize| a.find(cap).map(|id| noise[id as usize * SIZE + k * 100 + h1 * 10 + h2]);
        let top = v.level(&a) + STUCK;
        for piece in 0..7 {
            v.back(&a, &m, piece, None, &mut out);
            for t in 0..4000 {
                let s = deal(&mut rng, 7);
                let i = (s[0] * 7 * 7 * 7 + s[1] * 49 + s[2] * 7 + s[3] + t * 13) % n;
                let (hold, h1) = (s[4], (s[5] + t) % 10);
                let h2 = (h1 + 1 + (s[6] + t / 10) % 9) % 10;
                let cap = a.cap(i);
                let mut best = top;
                for (lock, keep) in [(piece, hold), (hold, piece)] {
                    let shape = &geom.shapes[lock];
                    for (form, &bits) in shape.forms.iter().zip(shape.landings(cap, 1 << h1).iter()) {
                        for i in (0..60).filter(|i| bits >> i & 1 != 0) {
                            if i < 10 {
                                let c = sift(cap | (form.mask >> 10) << i);
                                if a.find(c).is_some() {
                                    let p = chances(h2);
                                    best = best.min((0..10).map(|h3| p[h3] * get(c, keep, h2, h3).unwrap()).sum::<f32>() - 1.)
                                }
                            } else if let Some(x) = get(sift(cap | form.mask << (i - 10)), keep, h1, h2) {
                                best = best.min(x)
                            }
                        }
                    }
                }
                let id = a.find(cap).unwrap();
                let got = out.v[id as usize * SIZE + hold * 100 + h1 * 10 + h2];
                assert!((got - best).abs() < 1e-4, "piece {} cap {:x} hold {} holes {} {}: {} {}", piece, cap, hold, h1, h2, got, best);
            }
        }
    }
}
