//! The arena: short formulas, written to be read, that say how much work a board still is.
//! The search around them is the same for all. Rules and scores: research/arena/README.md.
use super::{sift, Net, Planner, Race, Search};
use std::sync::atomic::{AtomicU32, Ordering::Relaxed};

/// Expected cost of a board in garbage rows. Only differences count: lower is better, and digging one row is worth 1.
pub type Rule = fn(&View) -> f32;

mod mahjong;
mod neon_open16;
mod neon_open4;
mod neon_read;
mod neon_short;
mod opus_a;
mod plain;
/// Every formula by name. Add a file to `arena/` and a line here.
pub const ALL: &[(&str, Rule)] = &[
    ("zero", plain::zero),
    ("plain", plain::plain),
    ("mahjong", mahjong::mahjong),
    ("opus_a", opus_a::opus_a),
    ("neon_short", neon_short::neon_short),
    ("neon_read", neon_read::neon_read),
    ("neon_open4", neon_open4::neon_open4),
    ("neon_open16", neon_open16::neon_open16),
];

/// Constants under trial, NaN for those that a formula takes as written.
pub static TRIAL: [AtomicU32; 1024] = [const { AtomicU32::new(u32::MAX) }; 1024];
/// Constant number `i` of a formula. `arena tune` tries other values for it; the first 1,024 can be tried.
pub fn k(i: usize, written: f32) -> f32 {
    let x = f32::from_bits(TRIAL[i].load(Relaxed));
    if x.is_nan() { written } else { x }
}

pub const I: usize = 0;
pub const O: usize = 1;
pub const T: usize = 2;
pub const S: usize = 3;
pub const Z: usize = 4;
pub const J: usize = 5;
pub const L: usize = 6;

/// What a player sees after its plan: the ordinary rows above the garbage and what is known to come.
#[derive(Clone, Copy)]
pub struct View<'a> {
    geom: &'a Search,
    cap: u64,
    holes: [u64; 4],
    /// The piece in Hold.
    pub hold: usize,
    bag: u8,
}
impl<'a> View<'a> {
    pub(super) fn new(geom: &'a Search, cap: u64, hold: u8, bag: u8, h: &[u64]) -> Self {
        let mut holes = [0; 4];
        for (x, y) in holes.iter_mut().zip(h) {
            *x = *y
        }
        Self { geom, cap, holes, hold: hold as usize, bag }
    }
    /// The six rows above the garbage, lowest first. Bit `c` is column `c`, 0 to 9. No row is full.
    pub fn rows(&self) -> [u16; 6] {
        std::array::from_fn(|y| (self.cap >> (10 * y)) as u16 & 1023)
    }
    /// Is there a cell in column `c` of row `y`, counted from the garbage up?
    pub fn at(&self, c: usize, y: usize) -> bool {
        self.cap >> (10 * y + c) & 1 != 0
    }
    pub fn cells(&self) -> u32 {
        self.cap.count_ones()
    }
    /// Height of every column above the garbage.
    pub fn heights(&self) -> [usize; 10] {
        std::array::from_fn(|c| (0..6).rev().find(|&y| self.at(c, y)).map_or(0, |y| y + 1))
    }
    /// Column of the hole in the top garbage row, then in the rows below it. None is not shown yet.
    pub fn hole(&self, i: usize) -> Option<usize> {
        (self.holes[i] != 0).then(|| self.holes[i].trailing_zeros() as usize)
    }
    /// Can this piece be the next one that is not shown yet? What is left of the 7-bag.
    pub fn may_come(&self, piece: usize) -> bool {
        self.bag >> piece & 1 != 0
    }
    /// Every place this piece can really be moved to, spins included: does it dig the top garbage row, and what the
    /// board is then. Hold and the bag stay as they are. This is the slow part: a formula has a limited time.
    pub fn places(&self, piece: usize, mut each: impl FnMut(bool, View<'a>)) {
        self.put(piece, u64::MAX, &mut each)
    }
    /// The same, but only the places that dig.
    pub fn digging(&self, piece: usize, mut each: impl FnMut(View<'a>)) {
        self.put(piece, 1023, &mut |_, v| each(v))
    }
    fn put(&self, piece: usize, only: u64, each: &mut dyn FnMut(bool, View<'a>)) {
        let shape = &self.geom.shapes[piece];
        for (form, &bits) in shape.forms.iter().zip(shape.landings(self.cap, self.holes[0]).iter()) {
            let mut spots = bits & only;
            while spots != 0 {
                let i = spots.trailing_zeros();
                spots &= spots - 1;
                let dig = i < 10;
                let placed = if dig { self.cap | (form.mask >> 10) << i } else { self.cap | form.mask << (i - 10) };
                let mut holes = self.holes;
                if dig {
                    holes.rotate_left(1);
                    holes[3] = 0
                }
                each(dig, View { cap: sift(placed), holes, ..*self })
            }
        }
    }
    /// Can this piece dig the top garbage row right now?
    pub fn digs(&self, piece: usize) -> bool {
        self.holes[0] != 0 && self.geom.shapes[piece].landings(self.cap, self.holes[0]).iter().any(|x| x & 1023 != 0)
    }
}

/// Boards to learn from: wherever `net` goes in an endless game, every board one lock away, with what `net` says about it.
/// A board that is `d` rows worse than the best one there weighs `e^-d`: only good boards are ever compared.
pub struct Lessons {
    p: Planner,
    boards: Vec<(u64, u8, u8, [u64; 4])>,
    /// What the net says, and the weight.
    pub said: Vec<[f64; 2]>,
}
impl Lessons {
    pub fn new(net: &Net, seed: u64, locks: usize) -> Self {
        let mut l = Self { p: Planner::new(16, 0), boards: vec![], said: vec![] };
        let mut race = Race::new(seed);
        for t in 0..locks {
            let Some((_, root, _)) = race.plan(&mut l.p, net, 0.53) else {
                race.reset();
                continue;
            };
            if t >= 60 {
                let mut now = vec![];
                let v = View::new(&l.p.geom, race.cap, race.q[0], race.bag, &race.holes);
                v.places(race.q[1] as usize, |dig, w| now.push((dig, w.cap, w.holes)));
                now.sort_unstable();
                now.dedup();
                let q = race.q[0];
                let said: Vec<f64> = now.iter().map(|&(_, a, h)| {
                    let n = h.iter().filter(|x| **x != 0).count();
                    (l.p.value(net, a, q, race.bag, &h[..n]) + l.p.finish(net, a, q, race.bag, &h[..n])) as f64
                }).collect();
                let best = said.iter().zip(&now).map(|(x, y)| x - y.0 as u8 as f64).fold(99., f64::min);
                for (x, y) in said.iter().zip(&now) {
                    l.boards.push((y.1, q, race.bag, y.2));
                    l.said.push([*x, (best - (x - y.0 as u8 as f64)).exp()])
                }
            }
            race.lock(&root)
        }
        l
    }
    pub fn ask(&self, rule: Rule) -> Vec<f64> {
        self.boards.iter().map(|&(a, q, bag, h)| rule(&View { geom: &self.p.geom, cap: a, holes: h, hold: q as usize, bag }) as f64).collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    /// What a formula is told about a piece's places is what the search itself plays.
    #[test]
    fn places_match_the_search() {
        let net = Net::ruled(plain::plain);
        let (mut race, mut p, mut seen) = (Race::new(5), Planner::new(16, 0), 0);
        for _ in 0..300 {
            let Some((_, root, _)) = race.plan(&mut p, &net, 0.53) else {
                race.reset();
                continue;
            };
            let (hold, now) = (race.q[0], race.q[1]);
            let v = View::new(&p.geom, race.cap, hold, race.bag, &race.holes);
            let mut all = vec![];
            v.places(now as usize, |dig, w| all.push((dig, w.cap)));
            v.places(hold as usize, |dig, w| all.push((dig, w.cap)));
            for piece in 0..7 {
                let (mut some, mut same) = (0, 0);
                v.places(piece, |dig, _| some += dig as usize);
                v.digging(piece, |w| {
                    same += 1;
                    assert_eq!(w.holes[..3], v.holes[1..]);
                });
                assert_eq!(some, same);
                assert_eq!(v.digs(piece), some > 0);
            }
            race.lock(&root);
            if all.contains(&(root.dig, race.cap)) {
                seen += 1
            }
        }
        assert_eq!(seen, 300, "a move of the search is missing");
    }
}
