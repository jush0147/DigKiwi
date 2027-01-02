//! Takes its time in a promising 100L game, from studies #212, #271 and #285. V2 Wide 48 Net names up to six first locks. Each of
//! them is played on for four more locks in futures dealt from dice of our own, and the first lock with the best price in lucky
//! games is played: -ln(mean of exp(-tilt * rows)) / tilt, where the plain mean would be best for the average game.
//! It reads what a player may see and nothing else. A game counts as promising while the count expected in the end is low enough.
use super::{
    kite::Pilot,
    leaf::Leaf,
    net::{Board, Net, Room},
    *,
};
use crate::{ai::fast::idx_to_color, decision::Observation};
use std::{
    sync::{
        atomic::{AtomicU64, AtomicUsize, Ordering::Relaxed},
        Arc, Mutex,
    },
    time::{Duration, Instant},
};

/// The same for the average game.
pub mod steady;

/// Rows an average lock digs.
const PACE: f32 = 0.535;
/// A game that is lost costs so many rows.
const LOST: f32 = 20.;
/// Locks played on after the first one.
const LOCKS: usize = 4;
/// At most so many first locks, none more than a row behind the best.
const FAN: usize = 6;
/// Futures for one lock, futures in a round, plays in a decision, and rows a play must promise.
const MOST: usize = 48;
const STEP: usize = 6;
const PLAYS: usize = 150;
const LEAST: f64 = 1e-5;
/// Nothing was measured closer to the end than this.
const UNTIL: u16 = 18;
/// Expected locks to the end: an offset, by rows left and by the cost of the board. Fitted to 56 games.
const MORE: [f64; 3] = [-8.370, 1.8660, 1.363];

/// What the search knows about a lock from V2 Wide's word alone, how the two things measured in its futures go with the price it
/// would have in many futures, and how noisy they are. By that word: below 0.1 rows, below 0.4 and above. Slope and offset of the
/// price, of the mean cost with the luck taken off and of the price seen; what these two share with the price; their own variances
/// and what they share; the same three for the noise of one future.
type Prior = [[f64; 14]; 3];
/// For a tilt of 1.67 a row, which goes with 156 pieces.
const FAR: (f64, Prior) = (1.67, [
    [0.4764, -0.0014, 0.3700, -0.0009, 0.5102, 0.0000, 0.0074, 0.0093, 0.0101, 0.0125, 0.0094, 0.1635, 0.2197, 0.0417],
    [0.9008, -0.0608, 0.8661, -0.0494, 0.8492, -0.0477, 0.0188, 0.0246, 0.0261, 0.0314, 0.0233, 0.3199, 0.5420, 0.0873],
    [1.0819, -0.1670, 1.0856, -0.1551, 1.0894, -0.1760, 0.0380, 0.0460, 0.0453, 0.0640, 0.0453, 0.3844, 0.6087, 0.1022],
]);
/// For a tilt of 1.35 a row, which goes with 165 pieces.
const NEAR: (f64, Prior) = (1.35, [
    [0.4880, -0.0017, 0.3700, -0.0009, 0.5037, -0.0004, 0.0075, 0.0089, 0.0101, 0.0116, 0.0095, 0.1635, 0.1923, 0.0420],
    [0.8900, -0.0584, 0.8661, -0.0494, 0.8382, -0.0457, 0.0187, 0.0229, 0.0261, 0.0282, 0.0235, 0.3199, 0.4748, 0.0879],
    [1.0842, -0.1697, 1.0856, -0.1551, 1.0928, -0.1782, 0.0384, 0.0444, 0.0453, 0.0573, 0.0452, 0.3844, 0.5640, 0.1039],
]);
/// Refitted for CHEAP (lite.bin) trials, tilt 1.67, p[0..2] anchored to #285 FAR, p[2..14] fitted on 422 boards (24 dev seeds).
const CHEAP_FAR: (f64, Prior) = (1.67, [
    [0.4764, -0.0014, 0.3131, 0.0262, 0.6353, 0.0053, 0.0143, 0.0150, 0.0203, 0.0257, 0.0211, 0.1602, 0.2115, 0.0662],
    [0.9008, -0.0608, 0.7072, -0.0430, 0.6831, -0.0436, 0.0170, 0.0184, 0.0275, 0.0288, 0.0231, 0.3037, 0.4794, 0.1379],
    [1.0819, -0.1670, 1.1451, -0.2350, 1.1592, -0.2545, 0.0372, 0.0504, 0.0517, 0.0676, 0.0506, 0.4012, 0.6114, 0.1960],
]);
/// Refitted for CHEAP (lite.bin) trials, tilt 1.35, p[0..2] anchored to #285 NEAR, p[2..14] fitted on 422 boards (24 dev seeds).
const CHEAP_NEAR: (f64, Prior) = (1.35, [
    [0.4880, -0.0017, 0.3131, 0.0262, 0.6098, 0.0077, 0.0140, 0.0147, 0.0203, 0.0244, 0.0211, 0.1602, 0.1835, 0.0669],
    [0.8900, -0.0584, 0.7072, -0.0430, 0.6958, -0.0467, 0.0172, 0.0170, 0.0275, 0.0261, 0.0234, 0.3037, 0.4344, 0.1395],
    [1.0842, -0.1697, 1.1451, -0.2350, 1.1528, -0.2481, 0.0377, 0.0470, 0.0517, 0.0620, 0.0506, 0.4012, 0.5579, 0.1975],
]);

#[derive(Clone, Copy, Default)]
struct Pos {
    cap: u64,
    cost: f32,
    hand: u8,
    digs: u8,
    /// First locks that reach this board.
    roots: u128,
}
/// A lock and what it leads to.
#[derive(Clone, Copy)]
struct Lock {
    cap: u64,
    hand: u8,
    dig: bool,
    /// It cleared a row of any kind.
    lines: bool,
    mv: Move,
}
impl Lock {
    fn same(&self, x: &Self) -> bool {
        (self.cap, self.hand, self.dig) == (x.cap, x.hand, x.dig)
    }
}

/// The game as a player sees it, and its imagined continuation under the audited refill and draw rules.
#[derive(Clone)]
struct Race {
    dice: u64,
    /// Holes have dice of their own, so that two first locks meet the same garbage.
    hole_dice: u64,
    locks: u64,
    cap: u64,
    /// Hold, Current and Next.
    q: Vec<u8>,
    bag: u8,
    holes: Vec<u64>,
}
fn roll(dice: &mut u64, n: u32) -> u32 {
    *dice = dice.wrapping_add(0x9e3779b97f4a7c15);
    let mut x = *dice;
    x = (x ^ (x >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94d049bb133111eb);
    (((x ^ (x >> 31)) >> 32) * n as u64 >> 32) as u32
}
/// The unseen bag once `piece` has come out of it.
fn after(bag: u8, piece: u8) -> u8 {
    if bag == 1 << piece {
        127
    } else {
        bag ^ 1 << piece
    }
}
fn pieces(bag: u8) -> impl Iterator<Item = u8> {
    (0..7u8).filter(move |p| bag >> p & 1 != 0)
}
impl Race {
    /// None while Hold is empty and for a board that does not fit six rows.
    fn read(o: &Observation) -> Option<Self> {
        let g = o.garbage_rows as usize;
        let ordinary = &o.rows[g..];
        if g == 0 || o.hold.is_none() || ordinary[6..].iter().any(|&r| r != 0) {
            return None;
        }
        let id = |c: char| (0..7u8).find(|&p| idx_to_color(p as usize).as_char() == c).unwrap();
        Some(Self {
            dice: 0,
            hole_dice: 0,
            locks: o.locked as u64,
            cap: (0..6).map(|y| (ordinary[y] as u64) << (10 * y)).sum(),
            q: [o.hold.unwrap(), o.current].iter().chain(&o.next).map(|&c| id(c)).collect(),
            bag: o.bag_mask().ok()?,
            holes: (0..g).map(|d| ROW & !(o.rows[g - 1 - d] as u64)).collect(),
        })
    }
    /// The same public view the full engine gets, far from either end.
    fn observe(&self) -> Observation {
        let name = |p: u8| idx_to_color(p as usize).as_char();
        let g = self.holes.len();
        let mut rows = [0u16; 20];
        for (d, h) in self.holes.iter().enumerate() {
            rows[g - 1 - d] = (ROW & !h) as u16
        }
        for y in 0..6 {
            rows[g + y] = (self.cap >> (10 * y) & ROW) as u16
        }
        Observation {
            current: name(self.q[1]),
            next: std::array::from_fn(|i| name(self.q[i + 2])),
            hold: Some(name(self.q[0])),
            garbage_rows: g as u16,
            remaining: 60,
            locked: 42 + (self.locks % 7) as u16,
            rows,
        }
    }
    fn result(&self, geom: &Search, mv: Move) -> Lock {
        let (piece, hand) = if mv.swap { (self.q[0], self.q[1]) } else { (self.q[1], self.q[0]) };
        assert_eq!(piece, mv.piece);
        let form = geom.shapes[piece as usize].forms.iter().find(|x| x.rot == mv.rot).unwrap();
        let i = (mv.pos + 10) as u32;
        let dig = i < 10;
        let placed = if dig { self.cap | (form.mask >> 10) << i } else { self.cap | form.mask << (i - 10) };
        let cap = sift(placed);
        Lock { cap, hand, dig, lines: dig || cap != placed, mv }
    }
    fn draw(&mut self) {
        while self.q.len() < 7 {
            let mut p = self.bag;
            for _ in 0..roll(&mut self.dice, self.bag.count_ones()) {
                p &= p - 1
            }
            self.q.push(p.trailing_zeros() as u8);
            self.bag ^= p & p.wrapping_neg();
            if self.bag == 0 {
                self.bag = 127
            }
        }
    }
    fn garbage(&mut self, rows: usize) {
        while self.holes.len() < rows {
            let x = 1 << ((roll(&mut self.hole_dice, 18) + 1) / 2);
            if self.holes.last() != Some(&x) {
                self.holes.push(x)
            }
        }
    }
    fn lock(&mut self, x: &Lock) {
        self.locks += 1;
        self.cap = x.cap;
        self.q[0] = x.hand;
        self.q.remove(1);
        if x.dig {
            self.holes.remove(0);
            if self.holes.len() < 3 {
                self.garbage(self.holes.len() + 1)
            }
        } else if !x.lines {
            self.garbage(9)
        }
        self.draw()
    }
}

/// A small search that prices boards in rows still to pay.
struct Eye {
    geom: Search,
    leaf: Arc<Leaf>,
    net: Arc<Net>,
    /// The one that reads the luck. A bad one costs noise, never a bias.
    quick: Arc<Net>,
    room: Room,
    layer: Vec<Pos>,
    next: Vec<Pos>,
    /// Boards where the search stops, and after how many locks.
    ends: Vec<(Pos, u8)>,
    table: Vec<u64>,
    /// Beam of `look`, and boards per parent for the network in `replies`.
    narrow: usize,
    top: usize,
}
impl Eye {
    fn new(leaf: &Arc<Leaf>, net: &Arc<Net>) -> Self {
        let mut geom = Search::new(&FastShapeTable::jstris_180());
        geom.enable_v2_landings();
        let (leaf, net) = (leaf.clone(), net.clone());
        Self { geom, leaf, quick: net.clone(), net, room: Default::default(), layer: vec![], next: vec![], ends: vec![], table: vec![0; 4096], narrow: 8, top: 6 }
    }
    /// Without the network, which is too slow for every board.
    fn value(&self, cap: u64, hand: u8, bag: u8, holes: &[u64]) -> f32 {
        let mut h = [0; 4];
        h.iter_mut().zip(holes).for_each(|(x, y)| *x = *y);
        let base = predict(cap, hand, &h, &self.geom.weights) + 50 * (cap >> 30).count_ones() as i32 + 5 * cap.count_ones() as i32;
        (base + self.leaf.value_milli(cap, hand, bag, &h, 1000)) as f32 / 1000.
    }
    /// Every lock of `c` or the piece in Hold on the board `x`.
    fn each(&self, x: &Pos, c: u8, hole: u64, mut emit: impl FnMut(Lock)) {
        for (piece, hand, swap) in [(x.hand, c, true), (c, x.hand, false)] {
            if !swap && piece == hand {
                continue;
            }
            let shape = &self.geom.shapes[piece as usize];
            for (form, bits) in shape.forms.iter().zip(shape.landings(x.cap, hole)) {
                let mut spots = bits;
                while spots != 0 {
                    let i = spots.trailing_zeros();
                    spots &= spots - 1;
                    let dig = i < 10;
                    let placed = if dig { x.cap | (form.mask >> 10) << i } else { x.cap | form.mask << (i - 10) };
                    let cap = sift(placed);
                    let mv = Move { pos: i as i8 - 10, rot: form.rot, piece, swap };
                    emit(Lock { cap, hand, dig, lines: dig || cap != placed, mv })
                }
            }
        }
    }
    /// Best cost of each of `ends` after one more piece `c`, the locks before it not counted. The network has the last word.
    fn replies(&mut self, ends: &[Pos], c: u8, bag: u8, holes: &[u64]) -> Vec<f32> {
        let mut some: Vec<(f32, u64, u8, usize, usize)> = Vec::with_capacity(6 * ends.len());
        for (i, x) in ends.iter().enumerate() {
            let d = x.digs as usize;
            let mut top = [(f32::MAX, 0, 0, 0, i); 6];
            self.each(x, c, holes.get(d).copied().unwrap_or(0), |y| {
                let dd = d + y.dig as usize;
                let v = self.value(y.cap, y.hand, bag, &holes[dd..]) - dd as f32;
                if v < top[5].0 {
                    let mut k = 5;
                    while k > 0 && v < top[k - 1].0 {
                        top[k] = top[k - 1];
                        k -= 1
                    }
                    top[k] = (v, y.cap, y.hand, dd, i)
                }
            });
            some.extend(top[..self.top].iter().filter(|x| x.0 < f32::MAX))
        }
        let boards: Vec<Board> = some.iter().map(|x| (x.1, x.2, &holes[x.3..])).collect();
        let mut best = vec![f32::MAX; ends.len()];
        self.net.values(&mut self.room, &boards, bag, |k, v| {
            let x = &some[k];
            best[x.4] = best[x.4].min(x.0 + v)
        });
        best
    }
    /// Keep the best distinct boards, with every first lock that reaches them.
    fn merge(src: &[Pos], dst: &mut Vec<Pos>, table: &mut [u64], width: usize) {
        let slot = |x: &Pos| (Node { cap: x.cap, hand: x.hand, digs: x.digs, ..Default::default() }.key() >> 52) as usize;
        dst.clear();
        for x in src {
            let i = slot(x);
            if let Some(y) = (table[i] as usize).checked_sub(1).map(|k| &mut dst[k]) {
                if (y.cap, y.hand, y.digs) == (x.cap, x.hand, x.digs) {
                    y.roots |= x.roots;
                    continue;
                }
            }
            if dst.len() < width {
                dst.push(*x);
                table[i] = dst.len() as u64
            }
        }
        for x in dst.iter() {
            table[slot(x)] = 0
        }
    }
    /// Plays all of `q`, Hold first, with `width` boards at a time, which leaves the last ones in `self.layer`. Or, with `stop`, about
    /// that many of the last ones and of those that dug all visible garbage before the queue was out in `self.ends`.
    fn beam(&mut self, cap: u64, q: &[u8], bag: u8, holes: &[u64], pace: f32, width: usize, stop: Option<usize>) {
        let (mut layer, mut next, mut ends) = (std::mem::take(&mut self.layer), std::mem::take(&mut self.next), std::mem::take(&mut self.ends));
        layer.clear();
        layer.push(Pos { cap, hand: q[0], ..Default::default() });
        ends.clear();
        let last = q.len() - 1;
        let mut roots = 0;
        for depth in 1..=last {
            next.clear();
            let mut bound = f32::MAX;
            for x in &layer {
                let d = x.digs as usize;
                self.each(x, q[depth], holes.get(d).copied().unwrap_or(0), |y| {
                    let dd = d + y.dig as usize;
                    let cost = self.value(y.cap, y.hand, bag, &holes[dd..]) - dd as f32 + pace * depth as f32;
                    if cost >= bound || depth == 1 && roots == 128 {
                        return;
                    }
                    let mut node = Pos { cap: y.cap, cost, hand: y.hand, digs: dd as u8, roots: x.roots };
                    if depth == 1 {
                        node.roots = 1 << roots;
                        roots += 1
                    }
                    if let Some(keep) = stop.filter(|_| depth == last || dd == holes.len()) {
                        ends.push((node, depth as u8));
                        if ends.len() >= 2 * keep + 64 {
                            ends.select_nth_unstable_by(keep, |x, y| x.0.cost.total_cmp(&y.0.cost));
                            if depth == last {
                                bound = ends[keep].0.cost
                            }
                            ends.truncate(keep)
                        }
                        return;
                    }
                    next.push(node);
                    if depth > 1 && next.len() >= 3 * width {
                        next.select_nth_unstable_by(width, |x, y| x.cost.total_cmp(&y.cost));
                        bound = next[width].cost;
                        next.truncate(width)
                    }
                });
            }
            next.sort_unstable_by(|x, y| x.cost.total_cmp(&y.cost));
            Self::merge(&next, &mut layer, &mut self.table, width)
        }
        self.layer = layer;
        self.next = next;
        self.ends = ends
    }
    /// Rows still to pay under the best first lock, averaged over the piece after the queue. It is public right after that lock, and
    /// later locks may depend on it. `width` boards before it comes, and `wide` of them meet every such piece.
    fn plan(&mut self, race: &Race, pace: f32, width: usize, wide: usize) -> Option<f32> {
        let (mut q, mut bag) = (race.q.clone(), race.bag);
        if bag.count_ones() == 1 {
            // One unseen piece in the bag is not a guess.
            q.push(bag.trailing_zeros() as u8);
            bag = 127
        }
        let (holes, last) = (&race.holes, q.len() - 1);
        self.beam(race.cap, &q, bag, holes, pace, width, Some(4 * wide));
        let mut plans = [[LOST; 7]; 128];
        let mut seen = 0u128;
        // Boards that spent the queue, then those that ran out of visible rows. These still know their next piece.
        for early in [false, true] {
            let mut some: Vec<Pos> = vec![];
            some.extend(self.ends.iter().filter(|x| ((x.1 as usize) < last) == early).map(|x| Pos { hand: x.0.hand | x.1 << 3, ..x.0 }));
            some.sort_unstable_by(|x, y| x.cost.total_cmp(&y.cost));
            let mut layer = std::mem::take(&mut self.layer);
            Self::merge(&some, &mut layer, &mut self.table, wide);
            let mut depths = vec![];
            for x in &mut layer {
                seen |= x.roots;
                depths.push((x.hand >> 3) as usize);
                x.hand &= 7
            }
            let mut tell = |roots: u128, piece: u8, v: f32| {
                let mut roots = roots;
                while roots != 0 {
                    let slot = &mut plans[roots.trailing_zeros() as usize][piece as usize];
                    roots &= roots - 1;
                    *slot = slot.min(v)
                }
            };
            if early {
                for (x, depth) in layer.iter().zip(depths) {
                    let v = self.replies(&[*x], q[depth + 1], bag, holes)[0] + pace * (depth + 1) as f32;
                    pieces(bag).for_each(|p| tell(x.roots, p, v))
                }
            } else {
                for p in pieces(bag) {
                    for (x, v) in layer.iter().zip(self.replies(&layer, p, after(bag, p), holes)) {
                        tell(x.roots, p, v + pace * (last + 1) as f32)
                    }
                }
            }
            self.layer = layer
        }
        let mean = |i: &usize| pieces(bag).map(|p| plans[*i][p as usize]).sum::<f32>() / bag.count_ones() as f32;
        (0..128).filter(|i| seen >> i & 1 != 0).map(|i| mean(&i)).min_by(f32::total_cmp)
    }
    /// Best cost for every piece of `bag` that may follow `q`, by a narrow look, and their mean.
    fn look(&mut self, race: &Race, bag: u8, holes: &[u64]) -> ([f32; 7], f32) {
        let q = &race.q[..6];
        self.beam(race.cap, q, bag, holes, PACE, self.narrow, None);
        let layer = std::mem::take(&mut self.layer);
        let mut best = [LOST; 7];
        for p in pieces(bag) {
            std::mem::swap(&mut self.net, &mut self.quick);
            let told = self.replies(&layer, p, after(bag, p), holes);
            std::mem::swap(&mut self.net, &mut self.quick);
            for v in told {
                best[p as usize] = best[p as usize].min(v + PACE * q.len() as f32)
            }
        }
        self.layer = layer;
        (best, pieces(bag).map(|p| best[p as usize]).sum::<f32>() / bag.count_ones() as f32)
    }
    /// Rows won by luck in the reveal that made `race`, which showed `known` holes before it: what the last piece was worth more than
    /// the usual one, and the new garbage more than other garbage. Zero on average, however wrong the prices are.
    fn luck(&mut self, race: &Race, known: usize, dice: &mut u64, memo: &Memo) -> f64 {
        let last = race.q[6];
        let bag = if race.bag == 127 { 0 } else { race.bag } | 1 << last;
        let mut look = |holes: &[u64]| {
            let seen = Seen::new(race.cap, &race.q[..6], bag, holes);
            let known = memo.lock().unwrap().look.get(&seen).copied();
            known.unwrap_or_else(|| {
                let x = self.look(race, bag, holes);
                memo.lock().unwrap().look.insert(seen, x);
                x
            })
        };
        let (each, mean) = look(&race.holes);
        let mut won = (mean - each[last as usize]) as f64;
        if race.holes.len() > known {
            let mut other = race.clone();
            other.holes.truncate(known);
            other.hole_dice = (roll(dice, 1 << 31) as u64) << 32 | roll(dice, 1 << 31) as u64;
            other.garbage(race.holes.len());
            won += (look(&other.holes).1 - mean) as f64
        }
        won
    }
}

/// Everything a search reads of a board: ordinary rows, queue, unseen bag and visible holes.
#[derive(PartialEq, Eq, Hash, Clone, Copy)]
struct Seen {
    cap: u64,
    /// Three bits a piece, the bag above them.
    q: u32,
    /// Four bits a hole, bottom first, 15 where there is none.
    holes: u64,
}
impl Seen {
    fn new(cap: u64, q: &[u8], bag: u8, holes: &[u64]) -> Self {
        let q = q.iter().fold(1, |x, &p| x << 3 | p as u32);
        let holes = holes.iter().fold(1, |x, h| x << 4 | h.trailing_zeros() as u64);
        Self { cap, q: q << 7 | bag as u32, holes }
    }
}
/// Answers already worked out during a decision. Futures meet the same boards again and again, and an answer depends on what is seen only.
#[derive(Default)]
struct Notes {
    look: std::collections::HashMap<Seen, ([f32; 7], f32)>,
    plan: std::collections::HashMap<Seen, Option<f32>>,
    first: std::collections::HashMap<Seen, Option<Move>>,
}
type Memo = Mutex<Notes>;

/// What one thread needs to play futures on.
struct Seat {
    hand: Pilot,
    eye: Eye,
    form: Form,
}
/// How a future is played out: locks after the first one, the follower's beams before and after the reveal, its futures, locks looked ahead
/// and final boards for the network, the beam that reads the luck, final boards per parent for the network, and the beam that prices the end.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Form {
    pub locks: usize,
    pub beams: (usize, usize),
    pub worlds: usize,
    pub ahead: usize,
    pub last: usize,
    pub luck: usize,
    pub top: usize,
    pub end: (usize, usize),
    /// Where the small network answers: 1 for the luck, 2 for the follower, 4 for the price of the end.
    pub lite: u8,
}
/// The one of studies #212 and #285.
pub const USUAL: Form = Form { locks: LOCKS, beams: (128, 44), worlds: 12, ahead: 10, last: 64, luck: 8, top: 6, end: (64, 16), lite: 0 };
impl Seat {
    fn new(leaf: &Arc<Leaf>, net: &Arc<Net>, lite: &Arc<Net>, form: Form) -> Self {
        let which = |bit: u8| if form.lite & bit != 0 { lite } else { net };
        let mut hand = Pilot::follower(leaf, which(2), form.beams);
        hand.shrink((form.worlds, form.ahead, form.last));
        let mut eye = Eye::new(leaf, which(4));
        eye.quick = which(1).clone();
        (eye.narrow, eye.top) = (form.luck, form.top.clamp(1, 6));
        Self { hand, eye, form }
    }
    /// Rows paid for the first lock `x` in the future `s`, with the luck of the reveals taken off and left in.
    fn play(&mut self, race: &Race, x: &Lock, s: u64, memo: &Memo) -> [f64; 2] {
        let mut sim = Race { dice: s, hole_dice: !s, ..race.clone() };
        // The numbers that #285 dealt another opening with are passed over, so that it plays exactly like the player measured there.
        let mut dice = s ^ 0x5851f42d4c957f2d;
        let mut deal = Race { hole_dice: dice, holes: vec![], q: vec![], bag: 127, ..race.clone() };
        deal.garbage(9);
        deal.dice = deal.hole_dice;
        deal.draw();
        dice = deal.dice;
        let (mut x, mut paid) = (*x, [0.; 2]);
        for i in 0..=self.form.locks {
            let known = sim.holes.len() - x.dig as usize;
            sim.lock(&x);
            let own = PACE as f64 - x.dig as u8 as f64;
            let luck = self.eye.luck(&sim, known, &mut dice, memo);
            paid = [paid[0] + own + luck, paid[1] + own];
            if i == self.form.locks {
                let seen = Seen::new(sim.cap, &sim.q, sim.bag, &sim.holes);
                let known = memo.lock().unwrap().plan.get(&seen).copied();
                let v = known.unwrap_or_else(|| {
                    let v = self.eye.plan(&sim, PACE, self.form.end.0, self.form.end.1);
                    memo.lock().unwrap().plan.insert(seen, v);
                    v
                });
                let v = v.unwrap_or(LOST) as f64;
                return paid.map(|p| p + v);
            }
            let first = if sim.cap >> 60 != 0 { None } else { self.first(&sim, memo) };
            match first {
                Some(mv) => x = sim.result(&self.eye.geom, mv),
                None => break,
            }
        }
        paid.map(|p| p + LOST as f64)
    }
    fn first(&mut self, sim: &Race, memo: &Memo) -> Option<Move> {
        let seen = Seen::new(sim.cap, &sim.q, sim.bag, &sim.holes);
        if let Some(&x) = memo.lock().unwrap().first.get(&seen) {
            return x;
        }
        let o = sim.observe();
        let ctx = GameContext {
            garbage_rows: Some(o.garbage_rows),
            remaining_garbage: Some(o.remaining),
            next_bag_mask: Some(o.bag_mask().unwrap()),
        };
        let x = self.hand.first(&o.snapshot().unwrap(), ctx, o.locked as usize);
        memo.lock().unwrap().first.insert(seen, x);
        x
    }
}

/// What a normal of mean -z and spread one is worth above zero.
fn above(z: f64) -> f64 {
    let e = erfc(z / std::f64::consts::SQRT_2);
    ((-z * z / 2.).exp() / 2.5066282746 - z * 0.5 * e).max(0.)
}
/// x' (V + N / n)^-1 y for 2 x 2 matrices given by their two diagonal numbers and the other one.
fn form(x: [f64; 2], v: &[f64], noise: &[f64; 3], n: usize, y: [f64; 2]) -> f64 {
    let m: [f64; 3] = std::array::from_fn(|i| v[i] + noise[i] / n as f64);
    (x[0] * (m[1] * y[0] - m[2] * y[1]) + x[1] * (m[0] * y[1] - m[2] * y[0])) / (m[0] * m[1] - m[2] * m[2])
}

pub(crate) struct Patient {
    seats: Vec<Seat>,
    prior: &'static (f64, Prior),
    /// Thinks while the count expected in the end is at most this.
    line: f64,
    limit: Duration,
    step: usize,
    cap: usize,
    pub calls: u64,
    pub switches: u64,
    pub plays: u64,
}
impl Patient {
    /// None for a player without the learned scores. `target` is the count that would be a success.
    pub fn new(player: &Pilot, line: u16, target: u16, threads: usize, limit: Duration) -> Option<Self> {
        let (leaf, net) = player.learned()?;
        let seat = || Seat::new(leaf, net, net, USUAL);
        let prior = if target <= 160 { &FAR } else { &NEAR };
        Some(Self {
            seats: (0..threads.max(1)).map(|_| seat()).collect(),
            prior,
            line: line as f64,
            limit,
            step: STEP,
            cap: PLAYS,
            calls: 0,
            switches: 0,
            plays: 0,
        })
    }
    /// 15x faster Cheap Patient using lite.bin CHEAP trials with Patient's exponential-tilt objective.
    pub fn new_cheap(player: &Pilot, line: u16, target: u16, step: usize, cap: usize, threads: usize, limit: Duration) -> Option<Self> {
        let (leaf, net) = player.learned()?;
        let lite = Arc::new(Net::lite(steady::LITE));
        let seat = || Seat::new(leaf, net, &lite, steady::CHEAP);
        let prior = if target <= 160 { &FAR } else { &NEAR };
        Some(Self {
            seats: (0..threads.max(1)).map(|_| seat()).collect(),
            prior,
            line: line as f64,
            limit,
            step,
            cap,
            calls: 0,
            switches: 0,
            plays: 0,
        })
    }
    /// 15x faster Cheap Patient using lite.bin CHEAP trials with refitted CHEAP_NEAR / CHEAP_FAR priors.
    pub fn new_cheap_refit(player: &Pilot, line: u16, target: u16, step: usize, cap: usize, threads: usize, limit: Duration) -> Option<Self> {
        let (leaf, net) = player.learned()?;
        let lite = Arc::new(Net::lite(steady::LITE));
        let seat = || Seat::new(leaf, net, &lite, steady::CHEAP);
        let prior = if target <= 160 { &CHEAP_FAR } else { &CHEAP_NEAR };
        Some(Self {
            seats: (0..threads.max(1)).map(|_| seat()).collect(),
            prior,
            line: line as f64,
            limit,
            step,
            cap,
            calls: 0,
            switches: 0,
            plays: 0,
        })
    }
    /// Offline calibration helper: evaluates every candidate lock on `n_cheap` CHEAP futures and `n_usual` independent USUAL futures.
    pub fn probe_both(
        player: &Pilot,
        o: &Observation,
        ranked: &[(Move, f64)],
        n_cheap: usize,
        n_usual: usize,
        threads: usize,
    ) -> Option<Vec<(f64, Vec<[f64; 2]>, Vec<[f64; 2]>)>> {
        let (leaf, net) = player.learned()?;
        let race = Race::read(o)?;
        let lite = Arc::new(Net::lite(steady::LITE));
        let mut cheap_seats: Vec<Seat> = (0..threads.max(1)).map(|_| Seat::new(leaf, net, &lite, steady::CHEAP)).collect();
        let mut usual_seats: Vec<Seat> = (0..threads.max(1)).map(|_| Seat::new(leaf, net, net, USUAL)).collect();
        let best = ranked.first()?.1;
        let mut tried: Vec<(Lock, f64)> = vec![];
        for &(m, v) in ranked.iter().take_while(|x| x.1 <= best + 1.) {
            let x = race.result(&cheap_seats[0].eye.geom, m);
            if tried.len() < FAN && x.cap >> 60 == 0 && !tried.iter().any(|y| y.0.same(&x)) {
                tried.push((x, v - best))
            }
        }
        if tried.len() < 2 || !race.result(&cheap_seats[0].eye.geom, ranked[0].0).same(&tried[0].0) {
            return None;
        }
        let q = race.q.iter().fold(o.remaining as u64, |x, &p| x * 7 + p as u64);
        let salt = race.cap.wrapping_mul(0x9e3779b97f4a7c15) ^ q.wrapping_mul(0xd1342543de82ef95) ^ 0x6a09e667f3bcc909;
        let k = tried.len();
        let cheap_jobs: Vec<(usize, usize)> = (0..k).flat_map(|i| (0..n_cheap).map(move |f| (i, f))).collect();
        let cheap_flat = play(&mut cheap_seats, &race, &tried, &cheap_jobs, salt, &Memo::default());
        let usual_jobs: Vec<(usize, usize)> = (0..k).flat_map(|i| (0..n_usual).map(move |f| (i, f))).collect();
        let usual_flat = play(&mut usual_seats, &race, &tried, &usual_jobs, salt ^ 0xA5A5_5A5A_F0F0_0F0F, &Memo::default());
        Some(
            (0..k)
                .map(|i| {
                    let c = cheap_flat[i * n_cheap..(i + 1) * n_cheap].to_vec();
                    let u = usual_flat[i * n_usual..(i + 1) * n_usual].to_vec();
                    (tried[i].1, c, u)
                })
                .collect(),
        )
    }
    /// Whether the game is expected to end within the line, so that `other` is worth its time.
    pub fn near(&mut self, o: &Observation) -> bool {
        if o.remaining < UNTIL {
            return false;
        }
        if self.line >= 900.0 {
            return true;
        }
        Race::read(o).map_or(false, |race| {
            let cost = self.seats[0].eye.plan(&race, 0.525, 32, 32).unwrap_or(LOST) as f64;
            o.locked as f64 + MORE[0] + MORE[1] * o.remaining as f64 + MORE[2] * cost <= self.line
        })
    }
    /// A better first lock than the player's own, whose `ranked` locks these are.
    pub fn other(&mut self, o: &Observation, ranked: &[(Move, f64)]) -> Option<Move> {
        let start = Instant::now();
        if !self.near(o) {
            return None;
        }
        self.calls += 1;
        let race = Race::read(o)?;
        let eye = &mut self.seats[0].eye;
        let best = ranked.first()?.1;
        let mut tried: Vec<(Lock, f64)> = vec![];
        for &(m, v) in ranked.iter().take_while(|x| x.1 <= best + 1.) {
            let x = race.result(&eye.geom, m);
            // Two ways to the same board are one lock.
            if tried.len() < FAN && x.cap >> 60 == 0 && !tried.iter().any(|y| y.0.same(&x)) {
                tried.push((x, v - best))
            }
        }
        // The player's own lock is the first of them, unless it leaves the board they fit on.
        if tried.len() < 2 || !race.result(&eye.geom, ranked[0].0).same(&tried[0].0) {
            return None;
        }
        // The futures are numbered by what the player sees.
        let q = race.q.iter().fold(o.remaining as u64, |x, &p| x * 7 + p as u64);
        let salt = race.cap.wrapping_mul(0x9e3779b97f4a7c15) ^ q.wrapping_mul(0xd1342543de82ef95) ^ 0x6a09e667f3bcc909;
        let i = self.choose(&race, &tried, salt, start);
        if i > 0 {
            self.switches += 1;
            Some(tried[i].0.mv)
        } else {
            None
        }
    }
    /// Spends plays where they promise most, always on another lock and the first one in the same futures, and names the best.
    fn choose(&mut self, race: &Race, tried: &[(Lock, f64)], salt: u64, start: Instant) -> usize {
        let (k, (tilt, prior)) = (tried.len(), self.prior);
        let p = |i: usize| &prior[(tried[i].1 >= 0.1) as usize + (tried[i].1 >= 0.4) as usize];
        let memo = Memo::default();
        let mut cost: Vec<Vec<[f64; 2]>> = vec![vec![]; k];
        let mut mean: Vec<f64> = (0..k).map(|i| if i == 0 { 0. } else { p(i)[0] * tried[i].1 + p(i)[1] }).collect();
        let mut noise: Vec<[f64; 3]> = (0..k).map(|i| [p(i)[11], p(i)[12], p(i)[13]]).collect();
        let mut plays = 0;
        let step = self.step;
        let cap = self.cap;
        while self.limit.is_zero() || start.elapsed() < self.limit {
            let mut pick = (LEAST, 0, 0);
            for i in 1..k {
                let n = cost[i].len();
                let fresh = step + (n + step).saturating_sub(cost[0].len());
                if n + step > MOST || plays + fresh > cap {
                    continue;
                }
                let g = [p(i)[6], p(i)[7]];
                let told = |n: usize| if n == 0 { 0. } else { form(g, &p(i)[8..11], &noise[i], n, g) };
                let d = (told(n + step) - told(n)).max(1e-12).sqrt();
                let other = (0..k).filter(|&j| j != i).map(|j| mean[j]).fold(f64::MAX, f64::min);
                let worth = d * above((mean[i] - other).abs() / d) / fresh as f64;
                if worth > pick.0 {
                    pick = (worth, i, fresh)
                }
            }
            let (_, i, fresh) = pick;
            if i == 0 {
                break;
            }
            let n = cost[i].len();
            let jobs: Vec<(usize, usize)> = (cost[0].len()..(n + step).max(cost[0].len())).map(|f| (0, f)).chain((n..n + step).map(|f| (i, f))).collect();
            for (&(j, _), v) in jobs.iter().zip(play(&mut self.seats, race, tried, &jobs, salt, &memo)) {
                cost[j].push(v)
            }
            plays += fresh;
            // The mean difference, the price of the futures seen, and how far off one future of each may be.
            let n = cost[i].len() as f64;
            let low = cost[i].iter().zip(&cost[0]).map(|(x, y)| x[1].min(y[1])).fold(f64::MAX, f64::min);
            let grow = |c: f64| (-tilt * (c - low)).exp();
            let (mut m, mut a, mut b) = (0., 0., 0.);
            for (x, y) in cost[i].iter().zip(&cost[0]) {
                m += (x[0] - y[0]) / n;
                a += grow(x[1]) / n;
                b += grow(y[1]) / n
            }
            let seen = [m, -(a / b).ln() / tilt];
            let mut s = [0.; 3];
            for (x, y) in cost[i].iter().zip(&cost[0]) {
                let (d, q) = (x[0] - y[0] - m, (grow(y[1]) / b - grow(x[1]) / a) / tilt);
                s = [s[0] + d * d, s[1] + q * q, s[2] + d * q]
            }
            // The usual noise counts as twelve futures already seen.
            let (p, w) = (p(i), tried[i].1);
            noise[i] = std::array::from_fn(|j| (12. * p[11 + j] + s[j]) / (11. + n));
            let off = [seen[0] - p[2] * w - p[3], seen[1] - p[4] * w - p[5]];
            mean[i] = p[0] * w + p[1] + form([p[6], p[7]], &p[8..11], &noise[i], cost[i].len(), off)
        }
        self.plays += plays as u64;
        (0..k).min_by(|&a, &b| mean[a].total_cmp(&mean[b])).unwrap()
    }
}
/// Plays the given futures of the given locks, each thread one at a time. The numbers do not depend on the threads.
fn play(seats: &mut [Seat], race: &Race, tried: &[(Lock, f64)], jobs: &[(usize, usize)], salt: u64, memo: &Memo) -> Vec<[f64; 2]> {
    let next = AtomicUsize::new(0);
    let out: Vec<[AtomicU64; 2]> = jobs.iter().map(|_| Default::default()).collect();
    let run = &|seat: &mut Seat| {
        loop {
            let j = next.fetch_add(1, Relaxed);
            let Some(&(i, f)) = jobs.get(j) else { break };
            let s = !(salt ^ f as u64).wrapping_mul(0x9fb21c651e98df25);
            for (o, c) in out[j].iter().zip(seat.play(race, &tried[i].0, s, memo)) {
                o.store(c.to_bits(), Relaxed)
            }
        }
    };
    let (first, rest) = seats.split_first_mut().unwrap();
    std::thread::scope(|s| {
        for seat in rest {
            s.spawn(move || run(seat));
        }
        run(first)
    });
    out.into_iter().map(|x| x.map(|c| f64::from_bits(c.into_inner()))).collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::decision::Strategy;
    fn board() -> Observation {
        Observation {
            rows: [1021, 959, 1022, 895, 959, 1019, 991, 1021, 1015, 964, 512, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            current: 'Z',
            hold: Some('S'),
            next: ['J', 'S', 'Z', 'O', 'L'],
            garbage_rows: 9,
            remaining: 60,
            locked: 45,
        }
    }
    fn player() -> Pilot {
        let mut player = Pilot::study(Strategy::WideV2);
        player.learn();
        player
    }
    /// The same thresholds as rule.py of the study gives on a grid twice as fine.
    #[test]
    fn a_game_is_left_where_a_new_one_is_worth_more() {
        for (target, pps, every, want) in [
            (156, 4., 10., [181.4, 178.65, 173.9, 166.9]),
            (165, 4., 10., [182.5, 180.85, 178.05, 174.05]),
            (180, 4., 10., [184.6, 184.9, 185., 184.65]),
            (165, 3., 12., [182.45, 180.8, 178., 174.]),
        ] {
            let most = Leave::most(target, pps, every);
            assert_eq!(most.len(), target as usize);
            for (lock, want) in [32, 60, 100, 140].iter().zip(want) {
                assert!((most[*lock as usize] - want).abs() < 0.11, "{} at {}: {}", target, lock, most[*lock as usize])
            }
            // Until a new game may start, going on costs nothing.
            let free = ((every - Leave::START) * pps) as usize;
            assert!(most[..free].iter().all(|m| m.is_infinite()) && most[free..].iter().all(|m| m.is_finite()));
        }
        let mut leave = Leave::new(&player(), 165, 4., 10.).unwrap();
        let (expected, most) = leave.over(&Observation { locked: 80, ..board() }).unwrap();
        assert!(expected > most && most > 178. && expected < 200.);
        assert_eq!(leave.over(&Observation { locked: 45, ..board() }), None);
        assert_eq!(leave.over(&Observation { locked: 165, ..board() }), None);
    }
    #[test]
    fn threads_do_not_change_the_prices() {
        let (race, player) = (Race::read(&board()).unwrap(), player());
        let prices = |threads: usize| {
            let mut p = Patient::new(&player, 177, 165, threads, Duration::MAX).unwrap();
            let mut tried = vec![];
            let x = Pos { cap: race.cap, hand: race.q[0], ..Pos::default() };
            p.seats[0].eye.each(&x, race.q[1], race.holes[0], |x| tried.push((x, 0.)));
            assert!(tried.len() > 2 && !tried[0].0.same(&tried[1].0));
            let jobs = [(0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2)];
            play(&mut p.seats, &race, &tried, &jobs, 5, &Memo::default()).into_iter().flatten().map(f64::to_bits).collect::<Vec<_>>()
        };
        let one = prices(1);
        assert_eq!(one, prices(3));
        assert!(one.iter().any(|x| *x != one[0]));
    }
    #[test]
    fn hopeless_games_and_the_last_rows_are_left_to_the_player() {
        let (o, player) = (board(), player());
        let ranked = {
            let race = Race::read(&o).unwrap();
            let eye = Patient::new(&player, 1, 165, 1, Duration::MAX).unwrap().seats.remove(0).eye;
            let mut all = vec![];
            let x = Pos { cap: race.cap, hand: race.q[0], ..Pos::default() };
            eye.each(&x, race.q[1], race.holes[0], |x| all.push((x.mv, 0.)));
            all
        };
        let other = |line, o: &Observation| Patient::new(&player, line, 165, 1, Duration::MAX).unwrap().other(o, &ranked);
        assert!(other(100, &o).is_none());
        assert!(other(u16::MAX, &Observation { remaining: UNTIL - 1, ..o.clone() }).is_none());
        assert!(other(u16::MAX, &Observation { hold: None, ..o }).is_none());
    }
    #[test]
    fn a_player_without_the_learned_scores_has_no_patience() {
        assert!(Patient::new(&Pilot::study(Strategy::WideV2), 177, 165, 1, Duration::MAX).is_none());
    }
}

/// When it no longer pays to go on with a game that is unlikely to make its target, from the study in research/headroom/leave.
/// The count expected in the end is taken as a walk without drift: its variance falls with the rows left. A game is left once the
/// time it still needs would bring more hits in new games. Unlike Bound this gives up some games that would have made it.
pub(crate) struct Leave {
    eye: Eye,
    most: Vec<f64>,
}
impl Leave {
    /// Expected locks to the end, as `MORE`, and what they miss: a variance, and so much more a row. From 1,000 ordinary games.
    const MORE: [f64; 3] = [-8.126, 1.8588, 1.286];
    const MISS: [f64; 2] = [0.655, 0.2073];
    /// The count expected before the first lock, and the seconds from a restart to the first lock.
    const MEAN: f64 = 183.1;
    const START: f64 = 2.;
    /// None for a player without the learned scores. `pps` locks a second, and a new game at most every `every` seconds.
    pub fn new(player: &Pilot, target: u16, pps: f64, every: f64) -> Option<Self> {
        let (leaf, net) = player.learned()?;
        Some(Self { eye: Eye::new(leaf, net), most: Self::most(target, pps, every) })
    }
    /// The count expected in the end and the most it may be at this lock, if it is more.
    pub fn over(&mut self, o: &Observation) -> Option<(f64, f64)> {
        // While going on is free there is nothing to look for.
        let most = *self.most.get(o.locked as usize).filter(|m| m.is_finite())?;
        let cost = self.eye.plan(&Race::read(o)?, 0.525, 32, 32).unwrap_or(LOST) as f64;
        let more = Self::MORE;
        let expected = o.locked as f64 + more[0] + more[1] * o.remaining as f64 + more[2] * cost;
        (expected > most).then_some((expected, most))
    }
    /// For every lock, the highest expected count at which going on is worth its time. The hits an hour of the best such rule
    /// are found by halving: with the right price on time, a new game is worth just what it costs. No limit where none of the counts looked at is left.
    fn most(target: u16, pps: f64, every: f64) -> Vec<f64> {
        const STEP: f64 = 0.1;
        let x: Vec<f64> = (0..700).map(|i| 145. + STEP * i as f64).collect();
        let normal = |z: f64| 0.5 + (0.5 - 0.5 * erfc(z.abs() / std::f64::consts::SQRT_2)).copysign(z);
        let end: Vec<f64> = x.iter().map(|g| normal((target as f64 + 0.5 - g) / Self::MISS[0].sqrt())).collect();
        // A game that makes the target digs 100 rows in `target` locks.
        let s = (Self::MISS[1] * 100. / target as f64).sqrt();
        let reach = (5. * s / STEP) as isize;
        let mut step: Vec<f64> = (-reach..=reach).map(|i| (-(i as f64 * STEP / s).powi(2) / 2.).exp()).collect();
        let sum: f64 = step.iter().sum();
        step.iter_mut().for_each(|p| *p /= sum);
        let ahead = |v: &[f64]| -> Vec<f64> {
            let at = |i: isize| v[i.clamp(0, v.len() as isize - 1) as usize];
            (0..v.len() as isize).map(|i| step.iter().zip(-reach..).map(|(p, j)| p * at(i + j)).sum()).collect()
        };
        let start = ((Self::MEAN - x[0]) / STEP).round() as usize;
        let run = |price: f64| {
            let (mut hit, mut time, mut most) = (end.clone(), vec![0.; x.len()], vec![0.; target as usize]);
            for n in (0..target as usize).rev() {
                // Until the next game may start, time costs nothing.
                let free = (every - Self::START - n as f64 / pps).clamp(0., 1. / pps);
                (hit, time) = (ahead(&hit), ahead(&time));
                for i in 0..x.len() {
                    time[i] += 1. / pps - free;
                    if hit[i] >= price * time[i] {
                        most[n] = x[i]
                    } else {
                        (hit[i], time[i]) = (0., 0.)
                    }
                }
            }
            (hit[start], time[start] + every.max(Self::START), most)
        };
        let (mut low, mut high) = (0., 1.);
        while high > low * 1.001 + 1e-15 {
            let price = if low > 0. { f64::sqrt(low * high) } else { high / 4. };
            let (hit, time, _) = run(price);
            if hit > price * time {
                low = price
            } else {
                high = price
            }
        }
        let last = x[x.len() - 1];
        run(low).2.into_iter().map(|m| if m < last { m } else { f64::INFINITY }).collect()
    }
}
/// One minus the error function, for x of 0 and more: Abramowitz and Stegun 7.1.26, off by at most 1.5e-7.
fn erfc(x: f64) -> f64 {
    let t = 1. / (1. + 0.3275911 * x);
    t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429)))) * (-x * x).exp()
}

/// Offline-only guiding forecast for unbiased SMC importance sampling (#285 tail.rs).
/// Never seen by any player; its accuracy affects only weight variance, never unbiasedness.
pub struct Guide {
    leaf: Arc<Leaf>,
    net: Arc<Net>,
    eye: Eye,
    width: usize,
    wide: usize,
}
impl Guide {
    pub fn new(use_lite: bool, width: usize, wide: usize) -> Self {
        let leaf = Arc::new(Leaf::new());
        let net = Arc::new(if use_lite { Net::lite(steady::LITE) } else { Net::new() });
        let mut eye = Eye::new(&leaf, &net);
        eye.top = if use_lite { 2 } else { 6 };
        Self { leaf, net, eye, width, wide }
    }
    pub fn clone_seat(&self) -> Self {
        let mut eye = Eye::new(&self.leaf, &self.net);
        eye.top = self.eye.top;
        Self { leaf: self.leaf.clone(), net: self.net.clone(), eye, width: self.width, wide: self.wide }
    }
    fn race_for(o: &Observation) -> Option<Race> {
        let mut o = o.clone();
        let empty = o.hold.is_none();
        if empty {
            o.hold = Some(o.current);
            o.locked += 6;
        }
        let mut race = Race::read(&o)?;
        if empty {
            race.q.remove(0);
        }
        Some(race)
    }
    /// Cost of this single observation (shared 1-beam look for openings).
    pub fn cost(&mut self, o: &Observation) -> Option<f64> {
        let v = self.forecast(o)?;
        Some(v.iter().find(|x| x.0 == o.next[4]).unwrap().1)
    }
    /// Cost for every legal piece `x` that could have been revealed as `o.next[4]`, sharing one beam search across all `x`.
    pub fn forecast(&mut self, o: &Observation) -> Option<Vec<(char, f64)>> {
        let race = Self::race_for(o)?;
        let real = *race.q.last().unwrap();
        let could = if race.bag == 127 { 0 } else { race.bag } | (1 << real);
        let prefix_q = &race.q[..race.q.len() - 1];
        self.eye.beam(race.cap, prefix_q, could, &race.holes, 0.525, self.width, None);
        let mut layer = std::mem::take(&mut self.eye.layer);
        if layer.len() > self.wide {
            layer.truncate(self.wide);
        }
        let add = 0.525 * prefix_q.len() as f32;
        let out: Vec<(char, f64)> = (0..7u8)
            .filter(|x| could >> x & 1 != 0)
            .map(|x| {
                let best = self
                    .eye
                    .replies(&layer, x, after(could, x), &race.holes)
                    .into_iter()
                    .fold(LOST, f32::min);
                let c = if best < LOST { best + add } else { LOST };
                (idx_to_color(x as usize).as_char(), c as f64)
            })
            .collect();
        self.eye.layer = layer;
        Some(out)
    }
}

