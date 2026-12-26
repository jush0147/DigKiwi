//! The arena: short formulas, written to be read, that say how much work a board still is.
//! The search around them is the same for all. Rules and scores: research/arena/README.md.
use super::{sift, Net, Planner, Race, Search};
use std::sync::atomic::{AtomicU32, Ordering::Relaxed};

/// Expected cost of a board in garbage rows. Only differences count: lower is better, and digging one row is worth 1.
pub type Rule = fn(&View) -> f32;

mod mahjong;
mod opus_a;
mod opus_b;
mod opus_c;
mod opus_d;
mod opus_e;
mod opus_mix;
mod opus_ten;
mod opus_words;
mod plain;
/// Every formula by name. Add a file to `arena/` and a line here.
pub const ALL: &[(&str, Rule)] = &[("zero", plain::zero), ("plain", plain::plain), ("mahjong", mahjong::mahjong), ("opus_a", opus_a::opus_a), ("opus_b", opus_b::opus_b), ("opus_c", opus_c::opus_c), ("opus_d", opus_d::opus_d), ("opus_e", opus_e::opus_e), ("opus_mix", opus_mix::opus_mix), ("opus_ten", opus_ten::opus_ten), ("opus_words", opus_words::opus_words), ("opus_short", opus_words::opus_short)];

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
    /// The same, but the formula plays, and the boards at the end of its plans that it likes best come first: a search
    /// goes where a formula is too kind, so that is where it has most to learn.
    pub fn own(net: &Net, rule: Rule, seed: u64, locks: usize) -> Self {
        Self::play(net, &Net { big: true, ..Net::ruled(rule) }, seed, locks)
    }
    pub fn new(net: &Net, seed: u64, locks: usize) -> Self {
        Self::play(net, net, seed, locks)
    }
    fn play(net: &Net, who: &Net, seed: u64, locks: usize) -> Self {
        let mut l = Self { p: Planner::new(16, 0), boards: vec![], said: vec![] };
        let mut race = Race::new(seed);
        for t in 0..locks {
            let Some((_, root, _)) = race.plan(&mut l.p, who, 0.53) else {
                race.reset();
                continue;
            };
            if t >= 60 {
                let mut now = vec![];
                let v = View::new(&l.p.geom, race.cap, race.q[0], race.bag, &race.holes);
                v.places(race.q[1] as usize, |dig, w| now.push((dig as u8, w.cap, w.holes, race.q[0])));
                now.sort_unstable();
                now.dedup();
                l.add(net, race.bag, &now);
                if who.rule.is_some() {
                    let now: Vec<_> = l.p.ends.iter().map(|(x, _)| {
                        let mut h = [0; 4];
                        h.iter_mut().zip(&race.holes[x.digs as usize..]).for_each(|(h, y)| *h = *y);
                        (x.digs, x.cap, h, x.hand)
                    }).collect();
                    l.add(net, race.left(), &now)
                }
            }
            race.lock(&root)
        }
        l
    }
    /// Boards of one decision, and what the net says. `digs` rows are dug on the way.
    fn add(&mut self, net: &Net, bag: u8, now: &[(u8, u64, [u64; 4], u8)]) {
        let said: Vec<f64> = now.iter().map(|&(_, a, h, q)| {
            let n = h.iter().filter(|x| **x != 0).count();
            (self.p.value(net, a, q, bag, &h[..n]) + self.p.finish(net, a, q, bag, &h[..n])) as f64
        }).collect();
        let best = said.iter().zip(now).map(|(x, y)| x - y.0 as f64).fold(99., f64::min);
        for (x, y) in said.iter().zip(now) {
            self.boards.push((y.1, y.3, bag, y.2));
            self.said.push([*x, (best - (x - y.0 as f64)).exp()])
        }
    }
    /// One line a board: cells, Hold, bag, columns of the holes shown (10 for none), pieces that dig now as bits, what the net says, weight.
    /// Or for the tables of an entry: 184 places of the numbers
    /// that it adds up, filled up with the number of places.
    /// The last one is the bag, which is the same for all boards that a search compares. Little-endian, 32 and 16 bits.
    pub fn print(&self, out: &mut dyn std::io::Write, tables: &str) -> std::io::Result<()> {
        for (&(cap, q, bag, holes), said) in self.boards.iter().zip(&self.said) {
            let v = View { geom: &self.p.geom, cap, holes, hold: q as usize, bag };
            let c = |i: usize| v.hole(i).unwrap_or(10);
            let digs = (0..7).filter(|&p| v.digs(p)).fold(0, |b, p| b | 1 << p);
            if let Some((index, n0)) = match tables {
                "opus_b" => Some((opus_b::index as fn(&View, &mut dyn FnMut(usize)), opus_b::N)),
                "opus_c" => Some((opus_c::index as fn(&View, &mut dyn FnMut(usize)), opus_c::N)),
                "opus_d" => Some((opus_d::index as fn(&View, &mut dyn FnMut(usize)), opus_d::N)),
                "opus_e" => Some((opus_e::index as fn(&View, &mut dyn FnMut(usize)), opus_e::N)),
                _ => None,
            } {
                let mut line = [n0 as u16; 184];
                let mut n = 0;
                index(&v, &mut |i| { line[n] = i as u16; n += 1 });
                line[183] = (n0 + 1 + bag as usize) as u16;
                out.write_all(&(said[0] as f32).to_le_bytes())?;
                out.write_all(&(said[1] as f32).to_le_bytes())?;
                line.iter().try_for_each(|x| out.write_all(&x.to_le_bytes()))?;
                continue;
            }
            writeln!(out, "{cap} {q} {bag} {} {} {} {} {digs} {:.4} {:.4}", c(0), c(1), c(2), c(3), said[0], said[1])?
        }
        Ok(())
    }
    pub fn ask(&self, rule: Rule) -> Vec<f64> {
        self.boards.iter().map(|&(a, q, bag, h)| rule(&View { geom: &self.p.geom, cap: a, holes: h, hold: q as usize, bag }) as f64).collect()
    }
}

/// The correction in the file MEND, if there is one: how much to stretch the network, then a weight for each of `counted`.
pub(super) fn mended() -> Option<&'static [f32]> {
    static M: std::sync::OnceLock<Option<Vec<f32>>> = std::sync::OnceLock::new();
    M.get_or_init(|| std::env::var("MEND").ok().map(|f| {
        let m: Vec<f32> = std::fs::read_to_string(f).unwrap().split_whitespace().map(|x| x.parse().unwrap()).collect();
        assert_eq!(m.len(), 1 + COUNTED);
        m
    })).as_deref()
}
pub const COUNTED: usize = 46;
pub(super) fn mend(m: &[f32], cap: u64, hand: u8, holes: [u64; 4]) -> f32 {
    counted(cap, hand, holes).iter().zip(&m[1..]).map(|(x, w)| x * w).sum()
}
/// What `research/arena/opus/mistakes.py` counts on a board, in the same order.
pub fn counted(cap: u64, hold: u8, holes: [u64; 4]) -> [f32; COUNTED] {
    const FULL: u64 = 1023;
    let r: [u64; 6] = std::array::from_fn(|y| cap >> 10 * y & FULL);
    let n = |x: u64| x.count_ones() as f32;
    let h: [i32; 10] = std::array::from_fn(|x| (0..6).rev().find(|&y| r[y] >> x & 1 != 0).map_or(0, |y| y as i32 + 1));
    let (mut cave, mut roof) = ([0u64; 6], 0);
    for y in (0..6).rev() {
        cave[y] = !r[y] & FULL & roof;
        roof |= r[y];
    }
    let sides = |y: usize| ((r[y] << 1 | 1) & FULL, r[y] >> 1 | 512);
    let c: [usize; 4] = std::array::from_fn(|i| holes[i].trailing_zeros().min(10) as usize);
    let work = c.map(|x| if x < 10 { (0..6).filter(|&y| r[y] >> x & 1 != 0).map(|y| 10. - n(r[y])).sum() } else { 0. });
    let over = c.map(|x| if x < 10 { h[x] as f32 } else { 0. });
    let mut load = 0.;
    for y in 0..6 {
        let under = cave[..y].iter().fold(0, |a, b| a | b);
        load += n(r[y] & under)
    }
    let top = *h.iter().max().unwrap() as f32;
    let mut f = [0f32; COUNTED];
    let head = [
        n(cap), cave.iter().map(|&x| n(x)).sum(), cave.iter().filter(|x| **x != 0).count() as f32, load,
        (0..6).map(|y| n(!r[y] & sides(y).0 & sides(y).1 & FULL)).sum(),
        (0..4).map(|y| n(!r[y] & (sides(y).0 ^ sides(y).1) & FULL)).sum::<f32>() / 2.,
        top, (top - 3.).max(0.), h.windows(2).map(|x| (x[0] - x[1]).abs() as f32).sum(), over[0].max(over[1]),
    ];
    f[..10].copy_from_slice(&head);
    for i in 0..4 {
        f[10 + 3 * i..13 + 3 * i].copy_from_slice(&[work[i], over[i], (over[i] > 0.) as u8 as f32])
    }
    for y in 0..3 {
        f[22 + 2 * y] = n(r[y]);
        f[23 + 2 * y] = (n(r[y]) >= 8.) as u8 as f32
    }
    f[28 + 2 * hold as usize] = 1.;
    f[29 + 2 * hold as usize] = (over[0] > 0.) as u8 as f32;
    let tail = [over[0] > 0. && over[1] > 0., over[0] == 0. && over[1] == 0.].map(|x| x as u8 as f32);
    f[42..44].copy_from_slice(&tail);
    f[44] = work[0] * work[1] / 10.;
    f[45] = (n(r[0]) <= 3.) as u8 as f32;
    f
}

/// The first and the second choice of the plain player, wherever they are less than a row apart, every third lock. Both first
/// locks are played on through the same `futures`. Emits the locks walked so far, then second less first: the cost said, rows dug
/// by the plan and `counted` of the boards that the plans lead to, and how many rows more the second gained in each half of the futures.
/// Without futures it only names the same duels: what bag is left, then for the second and for the first cells in two halves, Hold and
/// columns of the holes of the board that the plan leads to. Last, for the second and for the first, how far the eight best
/// ends of its own are behind the best of all, 9 where there are fewer.
pub fn duels(net: &Net, seed: u64, futures: usize, locks: usize, mut emit: impl FnMut(usize, &[f64], [f64; 2])) {
    const PACE: f32 = 0.53;
    let (mut race, mut p, mut t) = (Race::new(seed), Planner::new(16, 0), 0);
    p.plain = true;
    loop {
        t += 1;
        let Some((_, a, _)) = race.plan(&mut p, net, PACE) else {
            race.reset();
            continue;
        };
        if t > 60 && t % 3 == 0 {
            let far = |x: &super::Pos| {
                let holes = &race.holes[x.digs as usize..];
                let mut four = [0; 4];
                four.iter_mut().zip(holes).for_each(|(a, b)| *a = *b);
                (x.cost + p.finish(net, x.cap, x.hand, race.left(), holes), x.digs as f32, counted(x.cap, x.hand, four), x.roots, (x.cap, x.hand, four))
            };
            let all: Vec<_> = p.ends.iter().map(|x| far(&x.0)).collect();
            let best = all.iter().min_by(|x, y| x.0.total_cmp(&y.0)).unwrap();
            let i = best.3.trailing_zeros();
            let next = all.iter().filter(|x| x.3 >> i & 1 == 0).min_by(|x, y| x.0.total_cmp(&y.0));
            if let Some(y) = next.filter(|y| y.0 - best.0 < 1.) {
                let b = p.roots[y.3.trailing_zeros() as usize];
                assert_eq!((a.cap, a.hand), (p.roots[i as usize].cap, p.roots[i as usize].hand));
                let mut d = vec![(y.0 - best.0) as f64, (y.1 - best.1) as f64];
                if futures == 0 {
                    d.push(race.left() as f64);
                    for (cap, hand, holes) in [y.4, best.4] {
                        d.extend([(cap & 0x3fff_ffff) as f64, (cap >> 30) as f64, hand as f64]);
                        d.extend(holes.map(|h| h.trailing_zeros().min(10) as f64))
                    }
                    for r in [y.3.trailing_zeros(), i] {
                        let mut ways: Vec<f64> = all.iter().filter(|x| x.3 >> r & 1 != 0).map(|x| (x.0 - best.0) as f64).collect();
                        ways.sort_unstable_by(f64::total_cmp);
                        ways.resize(8, 9.);
                        d.extend(ways)
                    }
                } else {
                    d.extend(y.2.iter().zip(&best.2).map(|(x, y)| (x - y) as f64));
                }
                let mut more = [0.; 2];
                for f in 0..futures {
                    let s = (seed ^ (t as u64) << 24 ^ f as u64).wrapping_mul(0x9fb21c651e98df25);
                    more[f % 2] += (race.gains(&b, &mut p, net, s, locks) - race.gains(&a, &mut p, net, s, locks)) / (futures / 2) as f64
                }
                emit(t, &d, more)
            }
        }
        race.lock(&a)
    }
}
/// What other searches (network, width, chance) say about the same duels as `duels`: the lock, the plain gap, then for every search how much
/// more the second choice costs than the first, NaN where a search has lost sight of one of them.
pub fn duel_judges(net: &Net, judges: &[(&Net, usize, usize)], seed: u64, most: usize, only: &dyn Fn(usize) -> bool, mut emit: impl FnMut(usize, &[f64])) {
    const PACE: f32 = 0.53;
    let (mut race, mut p, mut t) = (Race::new(seed), Planner::new(16, 0), 0);
    p.plain = true;
    let mut others: Vec<(&Net, Planner)> = judges.iter().map(|&(n, w, c)| (n, Planner::new(w, c))).collect();
    while t < most {
        t += 1;
        let Some((_, a, _)) = race.plan(&mut p, net, PACE) else {
            race.reset();
            continue;
        };
        if t > 60 && t % 3 == 0 && only(t) {
            let all: Vec<_> = p.ends.iter().map(|x| (x.0.cost + p.finish(net, x.0.cap, x.0.hand, race.left(), &race.holes[x.0.digs as usize..]), x.0.roots)).collect();
            let best = all.iter().min_by(|x, y| x.0.total_cmp(&y.0)).unwrap();
            let i = best.1.trailing_zeros();
            let next = all.iter().filter(|x| x.1 >> i & 1 == 0).min_by(|x, y| x.0.total_cmp(&y.0));
            if let Some(y) = next.filter(|y| y.0 - best.0 < 1.) {
                let b = p.roots[y.1.trailing_zeros() as usize];
                let mut d = vec![(y.0 - best.0) as f64];
                for (net, q) in &mut others {
                    race.plan(q, net, PACE);
                    let mut of = |r: &super::Root| -> f64 {
                        let Some(k) = q.roots.iter().position(|x| (x.cap, x.hand, x.dig) == (r.cap, r.hand, r.dig)) else { return f64::NAN };
                        if q.chance > 0 {
                            let mv = q.roots[k].mv;
                            q.ranked.iter().find(|x| x.1 == mv).map_or(f64::NAN, |x| x.0 as f64)
                        } else {
                            q.ends.iter().filter(|x| x.0.roots >> k & 1 != 0).map(|x| (x.0.cost + q.finish(net, x.0.cap, x.0.hand, race.left(), &race.holes[x.0.digs as usize..])) as f64).fold(f64::NAN, f64::min)
                        }
                    };
                    d.push(of(&b) - of(&a))
                }
                emit(t, &d)
            }
        }
        race.lock(&a)
    }
}
/// The same duels as `duels`, played on without luck: the lock, the plain gap, then for each half of the futures how much more the
/// second choice costs than the first, read after 0, 1, .. `locks` - 1 more locks.
pub fn duel_calm(net: &Net, seed: u64, most: usize, only: &dyn Fn(usize) -> bool, futures: usize, locks: usize, mut emit: impl FnMut(usize, &[f64])) {
    const PACE: f32 = 0.53;
    let (mut race, mut p, mut t) = (Race::new(seed), Planner::new(16, 0), 0);
    let mut calm = super::limit::Calm::new(16, PACE);
    p.plain = true;
    while t < most {
        t += 1;
        let Some((_, a, _)) = race.plan(&mut p, net, PACE) else {
            race.reset();
            continue;
        };
        if t > 60 && t % 3 == 0 && only(t) {
            let all: Vec<_> = p.ends.iter().map(|x| (x.0.cost + p.finish(net, x.0.cap, x.0.hand, race.left(), &race.holes[x.0.digs as usize..]), x.0.roots)).collect();
            let best = all.iter().min_by(|x, y| x.0.total_cmp(&y.0)).unwrap();
            let i = best.1.trailing_zeros();
            let next = all.iter().filter(|x| x.1 >> i & 1 == 0).min_by(|x, y| x.0.total_cmp(&y.0));
            if let Some(y) = next.filter(|y| y.0 - best.0 < 1.) {
                let b = p.roots[y.1.trailing_zeros() as usize];
                let mut d = vec![0.; 1 + 2 * locks];
                d[0] = (y.0 - best.0) as f64;
                let mut one = [vec![0.; locks], vec![0.; locks]];
                for f in 0..futures {
                    let s = (!seed ^ (t as u64) << 24 ^ f as u64).wrapping_mul(0x9fb21c651e98df25);
                    calm.run(&race, &a, net, s, &mut one[0]);
                    calm.run(&race, &b, net, s, &mut one[1]);
                    for j in 0..locks {
                        d[1 + f % 2 * locks + j] += (one[1][j] - one[0][j]) / (futures / 2) as f64
                    }
                }
                emit(t, &d)
            }
        }
        race.lock(&a)
    }
}
/// What V2 Wide says about duels: those of the plain player of width 16 (`base` with chance 0, as in `duels`) or those of `strong`.
/// `more` times 12 imagined futures for every player asked. Emits the lock, then how much more the second costs for each.
pub fn wide(net: &std::sync::Arc<Net>, base: (usize, usize), more: &[usize], seed: u64, most: usize, only: &dyn Fn(usize) -> bool, mut emit: impl FnMut(usize, &[f64])) {
    const PACE: f32 = 0.53;
    let (mut race, mut p) = (Race::new(seed), Planner::new(base.0, base.1));
    p.plain = base.1 == 0;
    let mut engines: Vec<_> = more.iter().map(|&w| {
        let mut e = crate::decision::Engine::new(crate::decision::Strategy::WideV2).unwrap();
        e.set_exit(net.clone(), None);
        e.set_knobs(crate::ai::kite::Knobs { worlds: w, refine: 999, ..Default::default() });
        e
    }).collect();
    for t in 1..=most {
        let Some((_, a, _)) = race.plan(&mut p, net, PACE) else {
            race.reset();
            continue;
        };
        if t > 60 && t % 3 == 0 && only(t) {
            let same = |x: &super::Root, y: &super::Root| (x.cap, x.hand, x.dig) == (y.cap, y.hand, y.dig);
            let b = if base.1 == 0 {
                let all: Vec<_> = p.ends.iter().map(|x| (x.0.cost + p.finish(net, x.0.cap, x.0.hand, race.left(), &race.holes[x.0.digs as usize..]), x.0.roots)).collect();
                let i = all.iter().min_by(|x, y| x.0.total_cmp(&y.0)).unwrap().1.trailing_zeros();
                all.iter().filter(|x| x.1 >> i & 1 == 0).min_by(|x, y| x.0.total_cmp(&y.0)).map(|y| p.roots[y.1.trailing_zeros() as usize])
            } else {
                p.ranked.iter().map(|r| *p.roots.iter().find(|y| y.mv == r.1).unwrap()).find(|r| !same(r, &a))
            };
            if let Some(b) = b {
                let d: Vec<f64> = engines.iter_mut().map(|e| {
                    if e.decide(&race.observe(), None).is_err() {
                        return f64::NAN;
                    }
                    // The same board can be reached in two ways, and only one of them may have the credit.
                    let of = |r: &super::Root| e.ranked().iter().zip(e.said()).filter(|(m, _)| same(&race.result(&p.geom, **m), r)).map(|x| *x.1).fold(f64::NAN, f64::min);
                    of(&b) - of(&a)
                }).collect();
                emit(t, &d)
            }
        }
        race.lock(&a)
    }
}
/// Where `strong` reads a playout: after so many more locks.
pub const READ: [usize; 9] = [0, 1, 2, 3, 4, 6, 8, 12, 16];
/// Duels of a stronger player, `base` = (width, chance), who also plays both of them on. Its first two choices, wherever they are
/// less than a row apart, every third lock, in the same `futures`, the luck of the reveals taken off. Emits the lock, then how much more
/// the second costs than the first: said by the player, by every other search, by eight short playouts of width 16 (0 to 3 more
/// locks, two halves), and by its own playouts at every `READ`, two halves, last the plain outcomes with their luck, two halves.
pub fn strong(net: &Net, base: (usize, usize), judges: &[(usize, usize)], seed: u64, futures: usize, most: usize, mut emit: impl FnMut(usize, &[f64])) {
    const PACE: f32 = 0.53;
    let (mut race, mut p, mut t, mut done) = (Race::new(seed), Planner::new(base.0, base.1), 0, 0);
    let mut others: Vec<Planner> = judges.iter().map(|&(w, c)| Planner::new(w, c)).collect();
    let mut calm = super::limit::Calm::new(16, PACE);
    let last = READ[READ.len() - 1];
    while done < most {
        t += 1;
        let Some((_, a, _)) = race.plan(&mut p, net, PACE) else {
            race.reset();
            continue;
        };
        if t > 60 && t % 3 == 0 {
            let of = |p: &Planner, m| *p.roots.iter().find(|y| y.mv == m).unwrap();
            let same = |x: &super::Root, y: &super::Root| (x.cap, x.hand, x.dig) == (y.cap, y.hand, y.dig);
            let first = p.ranked[0].0;
            let next = p.ranked.iter().map(|r| (r.0, of(&p, r.1))).find(|r| !same(&r.1, &a));
            if let Some((_, b)) = next.filter(|y| y.0 - first < 1.) {
                let mut d = vec![(next.unwrap().0 - first) as f64];
                for q in &mut others {
                    race.plan(q, net, PACE);
                    let word = |r: &super::Root| q.ranked.iter().find(|x| same(&of(q, x.1), r)).map_or(f64::NAN, |x| x.0 as f64);
                    d.push(word(&b) - word(&a))
                }
                let mut short = [[0.; 4]; 2];
                for f in 0..8 {
                    let s = (!seed ^ (t as u64) << 24 ^ f as u64).wrapping_mul(0x9fb21c651e98df25);
                    let mut out = [[0.; 4]; 2];
                    calm.run(&race, &a, net, s, &mut out[0]);
                    calm.run(&race, &b, net, s, &mut out[1]);
                    (0..4).for_each(|j| short[f % 2][j] += (out[1][j] - out[0][j]) / 4.)
                }
                d.extend(short.concat());
                let (mut long, mut raw) = ([[0.; READ.len()]; 2], [0.; 2]);
                for f in 0..futures {
                    let s = (seed ^ (t as u64) << 24 ^ f as u64).wrapping_mul(0x9fb21c651e98df25);
                    for (sign, r) in [(-1., &a), (1., &b)] {
                        let sign = sign / (futures / 2) as f64;
                        let mut sim = Race { rng: s, hole_rng: Some(!s), ..race.clone() };
                        let mut dice = Race::new(s ^ 0x5851f42d4c957f2d);
                        let (mut paid, mut won, mut r) = (0., 0., *r);
                        let mut j = 0;
                        for i in 0..=last {
                            paid -= r.dig as u8 as f64;
                            let known = sim.holes.len() - r.dig as usize;
                            sim.lock(&r);
                            won += calm.luck(&sim, known, net, &mut dice);
                            let (cost, go) = sim.plan(&mut p, net, PACE).map_or((20., None), |x| (x.0 as f64, Some(x.1)));
                            if READ[j] == i {
                                long[f % 2][j] += sign * (paid + won + cost);
                                j += 1
                            }
                            if i == last {
                                raw[f % 2] += sign * (paid + cost)
                            }
                            match go {
                                Some(x) => r = x,
                                None => {
                                    (j..READ.len()).for_each(|j| long[f % 2][j] += sign * (paid + won + cost));
                                    if i < last {
                                        raw[f % 2] += sign * (paid + cost)
                                    }
                                    break;
                                }
                            }
                        }
                    }
                }
                d.extend(long.concat());
                d.extend(raw);
                emit(t, &d);
                done += 1
            }
        }
        race.lock(&a)
    }
}
/// Every last board of the plans that begin with the first or the second choice of the same duels as `duels`: the lock, whether it
/// belongs to the first choice, the cost said, then cells in two halves, Hold, bag and columns of the next holes.
pub fn duel_ends(net: &Net, seed: u64, mut emit: impl FnMut(usize, &[f64])) {
    const PACE: f32 = 0.53;
    let (mut race, mut p, mut t) = (Race::new(seed), Planner::new(16, 0), 0);
    p.plain = true;
    loop {
        t += 1;
        let Some((_, a, _)) = race.plan(&mut p, net, PACE) else {
            race.reset();
            continue;
        };
        if t > 60 && t % 3 == 0 {
            let all: Vec<_> = p.ends.iter().map(|x| (x.0.cost + p.finish(net, x.0.cap, x.0.hand, race.left(), &race.holes[x.0.digs as usize..]), x.0)).collect();
            let best = all.iter().min_by(|x, y| x.0.total_cmp(&y.0)).unwrap();
            let i = best.1.roots.trailing_zeros();
            let next = all.iter().filter(|x| x.1.roots >> i & 1 == 0).min_by(|x, y| x.0.total_cmp(&y.0));
            if let Some(y) = next.filter(|y| y.0 - best.0 < 1.) {
                for (first, r) in [(0., y.1.roots.trailing_zeros()), (1., i)] {
                    for x in all.iter().filter(|x| x.1.roots >> r & 1 != 0) {
                        let mut d = vec![first, x.0 as f64, (x.1.cap & 0x3fff_ffff) as f64, (x.1.cap >> 30) as f64, x.1.hand as f64, race.left() as f64];
                        d.extend((0..4).map(|j| race.holes.get(x.1.digs as usize + j).map_or(10., |h| h.trailing_zeros().min(10) as f64)));
                        emit(t, &d)
                    }
                }
            }
        }
        race.lock(&a)
    }
}
impl Race {
    /// The bag after every piece that `plan` counts as known: the last piece of a bag is no guess.
    fn left(&self) -> u8 {
        if self.bag.count_ones() == 1 { 127 } else { self.bag }
    }
    /// Rows gained by this first lock and `locks` more of the player through one future, less what the board then costs.
    fn gains(&self, first: &super::Root, p: &mut Planner, net: &Net, s: u64, locks: usize) -> f64 {
        const PACE: f32 = 0.53;
        let mut sim = Race { rng: s, hole_rng: Some(!s), ..self.clone() };
        let mut got = first.dig as u8 as f64;
        sim.lock(first);
        for i in 0..=locks {
            let Some((cost, r, _)) = sim.plan(p, net, PACE) else { return got - 20. };
            if i == locks {
                return got - cost as f64;
            }
            got += r.dig as u8 as f64;
            sim.lock(&r)
        }
        got
    }
}

/// Is the correction in MEND right where it changes a move? The plain player walks. Wherever the two would lock differently,
/// both locks are played on by the plain player through the same `futures`. Emits the locks walked so far, whether each lock
/// digs, and how many rows more the correction's lock gained in each half of the futures.
pub fn swaps(net: &Net, seed: u64, swaps: usize, futures: usize, locks: usize, mut emit: impl FnMut(usize, [bool; 2], [f64; 2])) {
    const PACE: f32 = 0.53;
    let (mut race, mut p, mut done, mut t) = (Race::new(seed), Planner::new(16, 0), 0, 0);
    while done < swaps {
        t += 1;
        p.plain = false;
        let other = race.plan(&mut p, net, PACE);
        p.plain = true;
        let (Some((_, a, _)), Some((_, b, _))) = (race.plan(&mut p, net, PACE), other) else {
            race.reset();
            continue;
        };
        if (a.cap, a.hand, a.dig) != (b.cap, b.hand, b.dig) {
            let mut more = [0.; 2];
            for f in 0..futures {
                let s = (seed ^ (done as u64) << 24 ^ f as u64).wrapping_mul(0x9fb21c651e98df25);
                more[f % 2] += (race.gains(&b, &mut p, net, s, locks) - race.gains(&a, &mut p, net, s, locks)) / (futures / 2) as f64
            }
            emit(t, [a.dig, b.dig], more);
            done += 1
        }
        race.lock(&a)
    }
}

/// How wrong is a value? Wherever the player with `net` goes, four of the boards that its search chooses from in the end,
/// all with the same rows dug. Each is played on by the same player through the same `futures`, `locks` more locks. Emits per board:
/// the number of the decision, what `net` and each of `rules` say of it in rows, and the cost paid on average in each half of the futures.
/// Without futures it only names the boards, the same ones and in the same order: cells, Hold, bag, columns of the holes shown, two zeros, then `counted`.
pub fn errors(net: &Net, rules: &[Rule], seed: u64, boards: usize, futures: usize, locks: usize, mut emit: impl FnMut(usize, &[f64], [f64; 2])) {
    const PACE: f32 = 0.53;
    let (mut race, mut p, mut dice, mut out) = (Race::new(seed), Planner::new(16, 0), Race::new(seed ^ 0x5851f42d4c957f2d), 0);
    let mut t = 0;
    while out < boards {
        t += 1;
        let Some((_, root, _)) = race.plan(&mut p, net, PACE) else {
            race.reset();
            continue;
        };
        if t > 60 && t % 8 == 0 {
            let last = p.ends.iter().map(|x| x.1).max().unwrap();
            let ends: Vec<_> = p.ends.iter().filter(|x| x.1 == last).map(|x| x.0).collect();
            let most = (0..10).max_by_key(|&d| ends.iter().filter(|x| x.digs == d).count()).unwrap();
            let mut some: Vec<_> = ends.into_iter().filter(|x| x.digs == most).collect();
            if some.len() >= 4 {
                for i in 0..4 {
                    let j = i + dice.roll((some.len() - i) as u32) as usize;
                    some.swap(i, j)
                }
                for x in &some[..4] {
                    let holes = &race.holes[most as usize..];
                    let mut said = vec![(p.value(net, x.cap, x.hand, race.left(), holes) + p.finish(net, x.cap, x.hand, race.left(), holes)) as f64];
                    let mut four = [0; 4];
                    four.iter_mut().zip(holes).for_each(|(a, b)| *a = *b);
                    said.extend(rules.iter().map(|r| r(&View { geom: &p.geom, cap: x.cap, holes: four, hold: x.hand as usize, bag: race.left() }) as f64));
                    if futures == 0 {
                        let c = |i: usize| four[i].trailing_zeros().min(10) as f64;
                        let mut all = vec![(x.cap & 0x3fff_ffff) as f64, (x.cap >> 30) as f64, x.hand as f64, race.left() as f64, c(0), c(1), c(2), c(3), 0., 0.];
                        all.extend(counted(x.cap, x.hand, four).iter().map(|&x| x as f64));
                        emit(out, &all, [0.; 2]);
                        continue;
                    }
                    let mut paid = [0.; 2];
                    for f in 0..futures {
                        let s = (seed ^ (out as u64) << 24 ^ f as u64).wrapping_mul(0x9fb21c651e98df25);
                        let mut sim = Race { rng: s, hole_rng: Some(!s), locks: 0, cap: x.cap, q: vec![x.hand], bag: race.left(), holes: holes.to_vec() };
                        sim.garbage(9);
                        sim.pieces();
                        let mut cost = 0f64;
                        for i in 0..=locks {
                            let Some((c, r, _)) = sim.plan(&mut p, net, PACE) else {
                                cost += 20.;
                                break;
                            };
                            if i == locks {
                                cost += c as f64
                            } else {
                                cost += PACE as f64 - r.dig as u8 as f64;
                                sim.lock(&r)
                            }
                        }
                        paid[f % 2] += cost / (futures / 2) as f64
                    }
                    emit(out, &said, paid)
                }
                out += 1
            }
        }
        race.lock(&root)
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
