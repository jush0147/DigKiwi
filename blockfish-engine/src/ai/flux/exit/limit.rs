//! How few pieces could any player who only sees Next-5 average?
//!
//! The search knows the whole game. Every time it moves, the luck of the reveal is measured
//! against all reveals that were possible and taken off again. That luck averages zero for a
//! player who cannot see ahead, whatever they do, so the cheapest path of the penalized game
//! averages at most their best possible mean. The width cap makes this an estimate, not a proof.
use super::*;
use std::collections::HashMap;

/// Everything a game will reveal.
pub struct Tape {
    pub pieces: Vec<u8>,
    pub holes: Vec<u64>,
}
#[derive(Clone, Copy, Debug)]
pub struct Knobs {
    /// Boards kept per lock.
    pub width: usize,
    /// First locks followed from each board, best first.
    pub fan: usize,
    /// Boards kept by the value search behind the penalty. Zero switches the penalty off.
    pub eye: usize,
    /// Sampled futures per unseen piece, locks into each and boards kept there. The same
    /// draws serve every board and every alternative, so their noise mostly cancels.
    pub worlds: usize,
    pub ahead: usize,
    pub thin: usize,
    /// Hidden rows whose reveal is priced: those among this many visible ones.
    pub deep: usize,
    /// Rows charged per row of luck, for pieces and for garbage.
    pub fee: [f32; 2],
    /// Weight of the board value when boards are compared.
    pub trust: f32,
    pub pace: f32,
    /// Cost of an empty finish on the scale of the board value.
    pub end: f32,
    /// Rows by which later reveals may reorder two plans. A board with many plans about as good as
    /// the best one is worth more than that plan alone, because the player can still switch.
    /// First over whole plans, then over first locks. Zero counts only the best.
    pub soft: [f32; 2],
    /// Outcomes of one reveal are kept within this many rows of their median, so that a board the
    /// value misjudges badly cannot earn a fortune. Zero keeps them as they are.
    pub cap: f32,
}
#[derive(Clone, Copy)]
struct At {
    cap: u64,
    hand: u8,
    digs: u8,
    seen: u8,
    /// Luck charged so far, in rows.
    paid: f32,
    score: f32,
    from: u32,
    mv: Move,
}
pub struct Found {
    pub locks: usize,
    /// Pieces after taking the luck off.
    pub fair: f32,
    pub(super) path: Vec<Move>,
    /// Rows charged up to each lock.
    pub paid: Vec<f32>,
    pub boards: u64,
}
/// Values of the locks that follow a public position, by the one piece not seen yet.
struct Eye {
    p: Planner,
    roots: Vec<Root>,
    plans: Vec<[f32; 7]>,
    ends: Vec<Pos>,
    /// The leaf behind the best plan for each last piece, without lookahead past it.
    tips: [(f32, Leaf); 7],
    /// Sums of `exp(-cost / soft)` over the plans of the last look.
    many: [f32; 7],
    /// Rows of garbage still to come: imagined futures end there. Zero for an endless race.
    left: usize,
    /// Whether sampled futures keep the first locks they crowd out, and how many those were.
    fill: bool,
    gone: [u64; 2],
    soft: [f32; 2],
    cap: f32,
}
impl Eye {
    fn new(width: usize) -> Self {
        Self { p: Planner::new(width, 0), roots: vec![], plans: vec![], ends: vec![], tips: Default::default(), many: [0.; 7], soft: [0.; 2], cap: 0., left: 0, fill: false, gone: [0; 2] }
    }
    /// `q` is Hold, Current, then the known pieces. `last` means no garbage is still hidden.
    fn look(&mut self, net: &Net, k: &Knobs, dice: u64, cap: u64, q: &[u8], bag: u8, holes: &[u64], last: bool) {
        self.many = [0.; 7];
        self.soft = k.soft;
        self.cap = k.cap;
        let p = &mut self.p;
        let w = p.width;
        self.roots.clear();
        self.plans.clear();
        let mut layer = std::mem::take(&mut p.layer);
        let mut next = std::mem::take(&mut p.next);
        layer.clear();
        layer.push(Pos { cap, hand: q[0], ..Default::default() });
        for depth in 1..q.len() {
            next.clear();
            let mut bound = f32::MAX;
            for x in &layer {
                let d = x.digs as usize;
                for (piece, hand, swap) in [(x.hand, q[depth], true), (q[depth], x.hand, false)] {
                    if !swap && piece == hand {
                        continue;
                    }
                    let shape = &p.geom.shapes[piece as usize];
                    let land = shape.landings(x.cap, holes.get(d).copied().unwrap_or(0));
                    for (form, &bits) in shape.forms.iter().zip(land.iter()) {
                        let mut spots = bits;
                        while spots != 0 {
                            let i = spots.trailing_zeros();
                            spots &= spots - 1;
                            let dig = i < 10;
                            let placed = if dig { x.cap | (form.mask >> 10) << i } else { x.cap | form.mask << (i - 10) };
                            let a = sift(placed);
                            let dd = d + dig as usize;
                            let spent = k.pace * depth as f32 - dd as f32;
                            let done = last && dd == holes.len();
                            let cost = spent + if done { k.end } else { p.value(net, a, hand, bag, &holes[dd..]) };
                            if cost >= bound && depth > 1 {
                                continue;
                            }
                            let mut node = Pos { cap: a, cost, hand, digs: dd as u8, roots: x.roots };
                            if depth == 1 {
                                if self.roots.len() == 128 {
                                    continue;
                                }
                                node.roots = 1 << self.roots.len();
                                let mv = Move { pos: i as i8 - 10, rot: form.rot, piece, swap };
                                self.roots.push(Root { cap: a, hand, dig, lines: dig || a != placed, mv });
                                self.plans.push([20.; 7]);
                            }
                            if done {
                                let mut r = node.roots;
                                while r != 0 {
                                    let i = r.trailing_zeros() as usize;
                                    r &= r - 1;
                                    for v in &mut self.plans[i] {
                                        *v = v.min(cost)
                                    }
                                }
                                continue;
                            }
                            next.push(node);
                            if depth > 1 && next.len() >= 3 * w {
                                next.select_nth_unstable_by(w, |x, y| x.cost.total_cmp(&y.cost));
                                bound = next[w].cost;
                                next.truncate(w);
                            }
                        }
                    }
                }
            }
            layer.clear();
            next.sort_unstable_by(|x, y| x.cost.total_cmp(&y.cost));
            merge(&next, &mut layer, &mut p.table, w);
        }
        self.ends.clear();
        self.ends.extend_from_slice(&layer);
        p.layer = layer;
        p.next = next;
        let spent = k.pace * q.len() as f32;
        if k.worlds == 0 && k.ahead > 1 {
            let ends = std::mem::take(&mut self.ends);
            for piece in (0..7u8).filter(|c| bag >> c & 1 != 0) {
                let rest = if bag == 1 << piece { 127 } else { bag ^ 1 << piece };
                let v = self.honest(net, k, &ends, piece, rest, holes, last, q.len(), k.ahead - 1);
                for (p, v) in self.plans.iter_mut().zip(v) {
                    p[piece as usize] = p[piece as usize].min(v)
                }
            }
            self.ends = ends;
            return;
        }
        self.tips = [(20., Leaf::default()); 7];
        if k.worlds == 0 {
            for x in &self.ends {
                for piece in (0..7u8).filter(|c| bag >> c & 1 != 0) {
                    let rest = if bag == 1 << piece { 127 } else { bag ^ 1 << piece };
                    if let Some((v, leaf)) = self.p.answer(net, k, x, piece, rest, holes, last) {
                        lower(&mut self.plans, x.roots, piece as usize, v + spent);
                        if k.soft[0] > 0. {
                            self.many[piece as usize] += (-(v + spent) / k.soft[0]).exp()
                        }
                        if v + spent < self.tips[piece as usize].0 {
                            self.tips[piece as usize] = (v + spent, leaf)
                        }
                    }
                }
            }
            return;
        }
        let known = self.plans.clone();
        let mut base = vec![20f32; known.len()];
        for x in &self.ends {
            let mut r = x.roots;
            while r != 0 {
                let slot = &mut base[r.trailing_zeros() as usize];
                r &= r - 1;
                *slot = slot.min(x.cost)
            }
        }
        let mut sum = vec![[0f32; 7]; self.plans.len()];
        for w in 0..k.worlds {
            // Seven futures share a shuffle and rotate it, so each piece leads equally often.
            let mut r = Race::new(dice ^ (w as u64 / 7 + 1).wrapping_mul(0x9fb21c651e98df25));
            let order: Vec<Vec<u8>> = (0..3).map(|_| {
                let mut o: Vec<u8> = (0..7).collect();
                for i in (1..7).rev() {
                    o.swap(i, r.roll(i as u32 + 1) as usize)
                }
                o.rotate_left(w % 7);
                o
            }).collect();
            let mut r = Race::new(dice ^ (w as u64 + 1).wrapping_mul(0xe7037ed1a0b428db));
            let mut far = holes.to_vec();
            let end = if self.left > 0 { self.left } else { usize::MAX };
            while !last && far.len() < (holes.len() + k.ahead).min(end) {
                let x = 1 << ((r.roll(18) + 1) / 2);
                if far.last() != Some(&x) {
                    far.push(x)
                }
            }
            let last = last || far.len() == end;
            let mut plans = known.clone();
            for piece in (0..7u8).filter(|c| bag >> c & 1 != 0) {
                let (mut rest, mut turn) = (bag, 0);
                let mut line = std::mem::take(&mut self.p.layer);
                let mut next = std::mem::take(&mut self.p.next);
                line.clear();
                line.extend_from_slice(&self.ends);
                let mut c = piece;
                for step in 0..k.ahead {
                    rest ^= 1 << c;
                    let mut n = 0;
                    if rest == 0 {
                        rest = 127;
                        turn += 1;
                    }
                    next.clear();
                    let depth = q.len() + step;
                    let end = step + 1 == k.ahead;
                    for x in &line {
                        self.p.spread(net, k, x, c, rest, &far, last, depth, |y, done| {
                            if done || end && !net.big {
                                lower(&mut plans, y.roots, piece as usize, y.cost)
                            } else {
                                next.push(y)
                            }
                        });
                    }
                    if end {
                        if next.len() > last_boards() {
                            next.select_nth_unstable_by(last_boards(), |x, y| x.cost.total_cmp(&y.cost));
                            next.truncate(last_boards())
                        }
                        for y in &next {
                            let v = y.cost + net.extra(y.cap, y.hand, rest, &far[y.digs as usize..]);
                            lower(&mut plans, y.roots, piece as usize, v)
                        }
                        break;
                    }
                    if next.len() > 4 * k.thin {
                        next.select_nth_unstable_by(4 * k.thin, |x, y| x.cost.total_cmp(&y.cost));
                        next.truncate(4 * k.thin);
                    }
                    next.sort_unstable_by(|x, y| x.cost.total_cmp(&y.cost));
                    line.clear();
                    merge(&next, &mut line, &mut self.p.table, k.thin);
                    // The next piece is the first of the shared order that the bag still holds.
                    while rest >> order[turn][n] & 1 == 0 {
                        n += 1
                    }
                    c = order[turn][n];
                }
                self.p.layer = line;
                self.p.next = next;
            }
            if self.fill {
                // A first lock whose boards were all crowded out of this future keeps what it was worth
                // when the known pieces ran out. Otherwise having many good locks would look bad.
                for (p, b) in plans.iter_mut().zip(&base).filter(|x| *x.1 < 20.) {
                    for c in (0..7).filter(|c| bag >> c & 1 != 0) {
                        self.gone[1] += 1;
                        if p[c] >= 20. {
                            self.gone[0] += 1;
                            p[c] = *b
                        }
                    }
                }
            }
            for (a, b) in sum.iter_mut().zip(&plans) {
                for (a, b) in a.iter_mut().zip(b) {
                    *a += b / k.worlds as f32
                }
            }
        }
        self.plans = sum;
    }
    /// Cost of every first lock when `c` comes after `depth` locks and `more` pieces after it are
    /// averaged. Later locks may answer each of them, the first lock may not.
    #[allow(clippy::too_many_arguments)]
    fn honest(&mut self, net: &Net, k: &Knobs, line: &[Pos], c: u8, bag: u8, holes: &[u64], last: bool, depth: usize, more: usize) -> Vec<f32> {
        let mut out = vec![20f32; self.plans.len()];
        let mut put = |mut r: u128, v: f32| {
            while r != 0 {
                let slot: &mut f32 = &mut out[r.trailing_zeros() as usize];
                r &= r - 1;
                *slot = slot.min(v)
            }
        };
        if more == 0 {
            for x in line {
                if let Some((v, _)) = self.p.answer(net, k, x, c, bag, holes, last) {
                    put(x.roots, v + k.pace * depth as f32)
                }
            }
            return out;
        }
        let mut next = vec![];
        for x in line {
            self.p.spread(net, k, x, c, bag, holes, last, depth, |y, done| if done { put(y.roots, y.cost) } else { next.push(y) });
        }
        if next.len() > 4 * k.thin {
            next.select_nth_unstable_by(4 * k.thin, |x, y| x.cost.total_cmp(&y.cost));
            next.truncate(4 * k.thin);
        }
        next.sort_unstable_by(|x, y| x.cost.total_cmp(&y.cost));
        let mut line = vec![];
        merge(&next, &mut line, &mut self.p.table, k.thin);
        // A first lock that the cap drops later keeps its value from before the drop.
        let mut base = vec![20f32; out.len()];
        for x in &line {
            let mut r = x.roots;
            while r != 0 {
                let slot = &mut base[r.trailing_zeros() as usize];
                r &= r - 1;
                *slot = slot.min(x.cost)
            }
        }
        let mut mean = vec![0f32; out.len()];
        for piece in (0..7u8).filter(|p| bag >> p & 1 != 0) {
            let rest = if bag == 1 << piece { 127 } else { bag ^ 1 << piece };
            let v = self.honest(net, k, &line, piece, rest, holes, last, depth + 1, more - 1);
            for ((m, v), b) in mean.iter_mut().zip(v).zip(&base) {
                *m += if v < 20. { v } else { *b } / bag.count_ones() as f32
            }
        }
        for (o, m) in out.iter_mut().zip(mean) {
            *o = o.min(m)
        }
        out
    }
    /// Luck of the piece and of the garbage shown after lock `t`, in rows, and the cost to go.
    /// `at` is ordinary rows, Hold, rows dug and rows shown so far. `before` were shown earlier.
    fn price(&mut self, net: &Net, k: &Knobs, tape: &Tape, t: usize, at: (u64, u8, usize, usize), before: usize) -> ([f32; 2], f32) {
        let (cap, hand, d, now) = at;
        let total = tape.holes.len();
        let mut six = vec![hand];
        six.extend(&tape.pieces[t + 1..t + 6]);
        let bag = tape.bag(t + 6);
        let dice = (t as u64 + 1).wrapping_mul(0xd1342543de82ef95);
        let mut luck = [0f32; 2];
        // Any judge may price any reveal. Garbage matters less and has more outcomes.
        let cheap = &if k.worlds == 0 { Knobs { ahead: 0, soft: [0.; 2], ..*k } } else { *k };
        for j in before..now {
            if j - d >= k.deep {
                break;
            }
            let mut h = tape.holes[d..=j].to_vec();
            let real = tape.holes[j].trailing_zeros() as usize;
            let w = odds(tape.holes[j - 1]);
            let mut v = [0f32; 10];
            for c in (0..10).filter(|&c| w[c] > 0.) {
                h[j - d] = 1 << c;
                self.look(net, cheap, dice, cap, &six, bag, &h, j + 1 == total);
                v[c] = self.read(bag).1;
            }
            if k.cap > 0. {
                let mut o: Vec<f32> = (0..10).filter(|&c| w[c] > 0.).map(|c| v[c]).collect();
                o.sort_unstable_by(f32::total_cmp);
                let mid = o[(o.len() - 1) / 2];
                v.iter_mut().for_each(|x| *x = x.max(mid - k.cap).min(mid + k.cap))
            }
            for c in (0..10).filter(|&c| w[c] > 0.) {
                luck[1] += (w[c] - (c == real) as u8 as f32) * v[c]
            }
        }
        self.look(net, k, dice, cap, &six, bag, &tape.holes[d..now], now == total);
        let (each, mean) = self.read(bag);
        let got = each[tape.pieces[t + 6] as usize];
        luck[0] = mean - got;
        (luck, got)
    }
    /// First locks by their mean cost over the piece not known yet, best first.
    fn firsts(&self, bag: u8) -> Vec<(f32, Root)> {
        let mean = |v: &[f32; 7]| (0..7).filter(|c| bag >> c & 1 != 0).map(|c| v[c]).sum::<f32>() / bag.count_ones() as f32;
        let mut v: Vec<_> = self.plans.iter().map(mean).zip(self.roots.iter().copied()).collect();
        v.sort_by(|a, b| a.0.total_cmp(&b.0));
        v
    }
    /// First locks and their costs once the last piece is known.
    fn kids(&self, piece: u8) -> Vec<(f32, Root)> {
        self.plans.iter().map(|v| v[piece as usize]).zip(self.roots.iter().copied()).collect()
    }
    /// Best cost for every piece that may come, and their mean.
    fn read(&self, bag: u8) -> ([f32; 7], f32) {
        let mut best = [20f32; 7];
        for x in &self.plans {
            for (b, v) in best.iter_mut().zip(x) {
                *b = b.min(*v)
            }
        }
        if self.soft[1] > 0. {
            for (i, b) in best.iter_mut().enumerate() {
                let sum: f32 = self.plans.iter().map(|x| ((*b - x[i]) / self.soft[1]).exp()).sum();
                *b -= self.soft[1] * sum.ln()
            }
        }
        for (b, m) in best.iter_mut().zip(self.many).filter(|x| x.1 > 0.) {
            *b = -self.soft[0] * m.ln()
        }
        let set = (0..7).filter(|p| bag >> p & 1 != 0);
        if self.cap > 0. {
            let mut v: Vec<f32> = set.clone().map(|p| best[p]).collect();
            v.sort_unstable_by(f32::total_cmp);
            let mid = v[(v.len() - 1) / 2];
            for b in &mut best {
                *b = b.max(mid - self.cap).min(mid + self.cap)
            }
        }
        (best, set.map(|p| best[p]).sum::<f32>() / bag.count_ones() as f32)
    }
}
/// Lower the cost of every first lock in `roots` for one unseen piece.
fn lower(plans: &mut [[f32; 7]], mut roots: u128, piece: usize, v: f32) {
    while roots != 0 {
        let slot = &mut plans[roots.trailing_zeros() as usize][piece];
        roots &= roots - 1;
        *slot = slot.min(v)
    }
}
impl Planner {
    /// Every board one lock after `x`. `depth` locks will have been made by then.
    fn spread(&self, net: &Net, k: &Knobs, x: &Pos, c: u8, bag: u8, holes: &[u64], last: bool, depth: usize, mut emit: impl FnMut(Pos, bool)) {
        let d = x.digs as usize;
        for (piece, hand) in [(x.hand, c), (c, x.hand)] {
            let shape = &self.geom.shapes[piece as usize];
            let land = shape.landings(x.cap, holes.get(d).copied().unwrap_or(0));
            for (form, &bits) in shape.forms.iter().zip(land.iter()) {
                let mut spots = bits;
                while spots != 0 {
                    let i = spots.trailing_zeros();
                    spots &= spots - 1;
                    let dd = d + (i < 10) as usize;
                    let a = sift(if i < 10 { x.cap | (form.mask >> 10) << i } else { x.cap | form.mask << (i - 10) });
                    let done = last && dd == holes.len();
                    let v = if done { k.end } else { self.value(net, a, hand, bag, &holes[dd..]) };
                    emit(Pos { cap: a, cost: v - dd as f32 + k.pace * depth as f32, hand, digs: dd as u8, roots: x.roots }, done)
                }
            }
            if piece == hand {
                break;
            }
        }
    }
    fn answer(&self, net: &Net, k: &Knobs, x: &Pos, c: u8, bag: u8, holes: &[u64], last: bool) -> Option<(f32, Leaf)> {
        let d = x.digs as usize;
        let rest = &holes[d..];
        let mut best = (f32::MAX, Leaf::default());
        // Replies that a big net looks at again, best first.
        let mut top = [(f32::MAX, 0u64, 0u8, 0usize); 6];
        for (piece, hand) in [(x.hand, c), (c, x.hand)] {
            let shape = &self.geom.shapes[piece as usize];
            let land = shape.landings(x.cap, rest.first().copied().unwrap_or(0));
            for (form, &bits) in shape.forms.iter().zip(land.iter()) {
                let mut spots = bits;
                while spots != 0 {
                    let i = spots.trailing_zeros();
                    spots &= spots - 1;
                    let dig = (i < 10) as usize;
                    let a = sift(if dig == 1 { x.cap | (form.mask >> 10) << i } else { x.cap | form.mask << (i - 10) });
                    if last && dig == rest.len() {
                        let v = k.end - (d + dig) as f32;
                        if v < best.0 {
                            best.0 = v
                        }
                        continue;
                    }
                    let v = self.value(net, a, hand, bag, &rest[dig..]) - (d + dig) as f32;
                    if !net.big {
                        if v < best.0 {
                            best = (v, Leaf::new(a, hand, bag, &rest[dig..]))
                        }
                    } else if v < top[5].0 {
                        let mut i = 5;
                        while i > 0 && v < top[i - 1].0 {
                            top[i] = top[i - 1];
                            i -= 1
                        }
                        top[i] = (v, a, hand, dig)
                    }
                }
            }
            if piece == hand {
                break;
            }
        }
        let n = top.iter().filter(|x| x.0 < f32::MAX).count();
        let boards: [super::super::net::Board; 6] = std::array::from_fn(|i| (top[i].1, top[i].2, &rest[top[i].3.min(rest.len())..]));
        let more = net.extras(&boards[..n], bag);
        for (&(v, a, hand, dig), x) in top[..n].iter().zip(more) {
            let v = v + x;
            if v < best.0 {
                best = (v, Leaf::new(a, hand, bag, &rest[dig..]))
            }
        }
        (best.0 < f32::MAX).then_some(best)
    }
}
/// Chance of every next hole after `x`: rounding makes the edge columns half as likely.
fn odds(x: u64) -> [f32; 10] {
    let w = |i: usize| if 1 << i == x { 0. } else if i % 9 == 0 { 1. } else { 2. };
    let sum: f32 = (0..10).map(w).sum();
    std::array::from_fn(|i| w(i) / sum)
}
impl Tape {
    /// Pieces the bag may still hold once `n` of them are known.
    fn bag(&self, n: usize) -> u8 {
        127 ^ self.pieces[n / 7 * 7..n].iter().fold(0, |m, p| m | 1 << p)
    }
}
/// The cheapest penalized game found.
pub fn search(net: &Net, tape: &Tape, k: &Knobs) -> Option<Found> {
    let total = tape.holes.len();
    let mut eye = Eye::new(k.eye.max(1));
    let stay = Move { pos: 0, rot: 0, piece: 0, swap: false };
    let mut layer = vec![At { cap: 0, hand: tape.pieces[0], digs: 0, seen: total.min(9) as u8, paid: 0., score: 0., from: 0, mv: stay }];
    let mut trail: Vec<Vec<(u32, Move, f32)>> = vec![];
    let mut best: Option<(f32, usize, u32, Move)> = None;
    let mut boards = 0;
    let mut plans: Vec<Vec<(f32, Root)>> = vec![];
    for t in 0..tape.pieces.len() - 8 {
        // Position after t locks: Hold and u[t+1..=t+6] are public, u[t+6] only just now.
        let q: Vec<u8> = tape.pieces[t + 1..t + 7].to_vec();
        let mut found: HashMap<(u64, u8, u8, u8), At> = HashMap::new();
        for (from, x) in layer.iter().enumerate() {
            boards += 1;
            let mut kids: Vec<(f32, Root)> = vec![];
            let d = x.digs as usize;
            let holes = &tape.holes[d..x.seen as usize];
            let last = x.seen as usize == total;
            if t > 0 && k.eye > 0 {
                kids = std::mem::take(&mut plans[from]);
            } else if k.eye > 0 {
                // The first bag has no other last piece, so the opening shows no luck.
                let mut six = vec![x.hand];
                six.extend(&q[..5]);
                eye.look(net, k, 0, x.cap, &six, 1 << q[5], holes, last);
                kids = eye.kids(q[5]);
            } else {
                let bag = tape.bag(t + 2);
                for (piece, hand, swap) in [(x.hand, q[0], true), (q[0], x.hand, false)] {
                    if !swap && piece == hand {
                        continue;
                    }
                    let shape = &eye.p.geom.shapes[piece as usize];
                    let land = shape.landings(x.cap, tape.holes[d]);
                    for (form, &bits) in shape.forms.iter().zip(land.iter()) {
                        let mut spots = bits;
                        while spots != 0 {
                            let i = spots.trailing_zeros();
                            spots &= spots - 1;
                            let dig = i < 10;
                            let placed = if dig { x.cap | (form.mask >> 10) << i } else { x.cap | form.mask << (i - 10) };
                            let a = sift(placed);
                            let rest = &tape.holes[d + dig as usize..];
                            let v = if rest.is_empty() { k.end } else { eye.p.value(net, a, hand, bag, rest) };
                            let mv = Move { pos: i as i8 - 10, rot: form.rot, piece, swap };
                            kids.push((v - dig as u8 as f32, Root { cap: a, hand, dig, lines: dig || a != placed, mv }))
                        }
                    }
                }
            }
            if kids.len() > k.fan {
                kids.select_nth_unstable_by(k.fan, |a, b| a.0.total_cmp(&b.0));
                kids.truncate(k.fan);
            }
            for (v, r) in kids {
                let digs = x.digs + r.dig as u8;
                if digs as usize == total {
                    let cost = (t + 1) as f32 * k.pace + x.paid;
                    if best.map_or(true, |b| cost < b.0) {
                        best = Some((cost, t + 1, from as u32, r.mv))
                    }
                    continue;
                }
                let mut seen = x.seen;
                if r.dig {
                    if seen - digs < 3 && (seen as usize) < total {
                        seen += 1
                    }
                } else if !r.lines {
                    seen = (digs as usize + 9).min(total) as u8
                }
                let score = t as f32 * k.pace + x.paid - x.digs as f32 + k.trust * v;
                let y = At { cap: r.cap, hand: r.hand, digs, seen, paid: x.paid, score, from: from as u32, mv: r.mv };
                let old = found.entry((r.cap, r.hand, digs, seen)).or_insert(y);
                // Equal boards at equal times differ only in what they have paid.
                if (y.paid, y.score) < (old.paid, old.score) {
                    *old = y
                }
            }
        }
        let mut next: Vec<At> = found.into_values().collect();
        // Ties break by content, so that a run is reproducible.
        let order = |a: &At, b: &At| a.score.total_cmp(&b.score).then((a.cap, a.hand, a.digs, a.seen).cmp(&(b.cap, b.hand, b.digs, b.seen)));
        if let Some(b) = best {
            next.retain(|x| x.score + 100. < b.0 + 2.)
        }
        if next.len() > k.width {
            next.select_nth_unstable_by(k.width, order);
            next.truncate(k.width);
        }
        next.sort_unstable_by(order);
        if k.eye > 0 {
            plans.clear();
            for y in &mut next {
                let before = layer[y.from as usize].seen as usize;
                let (luck, got) = eye.price(net, k, tape, t + 1, (y.cap, y.hand, y.digs as usize, y.seen as usize), before);
                y.paid += k.fee[0] * luck[0] + k.fee[1] * luck[1];
                y.score = (t + 1) as f32 * k.pace + y.paid - y.digs as f32 + k.trust * got;
                plans.push(eye.kids(tape.pieces[t + 7]));
            }
        }
        trail.push(next.iter().map(|x| (x.from, x.mv, x.paid)).collect());
        layer = next;
        if layer.is_empty() {
            break;
        }
    }
    let (cost, locks, mut at, mv) = best?;
    let mut path = vec![mv];
    let mut paid = vec![];
    for row in trail[..locks - 1].iter().rev() {
        let (from, mv, sum) = row[at as usize];
        path.push(mv);
        paid.push(sum);
        at = from;
    }
    path.reverse();
    paid.reverse();
    Some(Found { locks, fair: cost / k.pace, path, paid, boards })
}

/// Plays a whole game that knows its next `ahead` pieces besides Hold, and at least the next `deep`
/// rows of garbage, but nothing later. Before every lock it searches all it knows afresh, `k.eye` boards
/// a piece, and averages over the first piece it does not know, or over `k.worlds` imagined futures. Six pieces and no extra rows are what
/// a player may see. Only the knowledge changes with `ahead` and `deep`.
///
/// With `nest` above zero, that many of the best first locks are judged once more without foresight: for
/// each piece that may appear after the lock, the whole search runs again from there, and the second
/// lock has to be the same whatever comes later.
pub fn glimpse(net: &Net, tape: &Tape, ahead: usize, deep: usize, k: &Knobs, nest: usize) -> Option<Found> {
    let total = tape.holes.len();
    let forgets = std::env::var("NOBAG").is_ok();
    let mut eye = Eye::new(k.eye);
    eye.fill = std::env::var("FILL").is_ok();
    let (mut cap, mut hand, mut dug, mut shown) = (0u64, tape.pieces[0], 0usize, total.min(9));
    let mut path: Vec<Move> = vec![];
    while dug < total && path.len() + ahead + 8 < tape.pieces.len() {
        let t = path.len();
        let seen = shown.max(dug + deep).min(total);
        let mut q = vec![hand];
        q.extend(&tape.pieces[t + 1..t + 1 + ahead]);
        // NOBAG=1: a player that never heard of the seven-bag, for comparison.
        let bag = if forgets { 127 } else { tape.bag(t + 1 + ahead) };
        eye.left = total - dug;
        let dice = (t as u64 + 1).wrapping_mul(0xd1342543de82ef95);
        eye.look(net, k, dice, cap, &q, bag, &tape.holes[dug..seen], seen == total);
        let mut first = eye.firsts(bag);
        if nest > 0 && first.len() > 1 {
            first.truncate(nest);
            for (v, r) in &mut first {
                let d = dug + r.dig as usize;
                *v = k.pace - r.dig as u8 as f32;
                if d == total {
                    *v += k.end;
                    continue;
                }
                let left: Vec<u8> = (0..7).filter(|c| bag >> c & 1 != 0).collect();
                for &c in &left {
                    let mut q = vec![r.hand];
                    q.extend(&tape.pieces[t + 2..t + 1 + ahead]);
                    q.push(c);
                    let rest = if bag == 1 << c { 127 } else { bag ^ 1 << c };
                    eye.left = total - d;
                    eye.look(net, k, dice, r.cap, &q, rest, &tape.holes[d..seen.max(d)], seen == total);
                    *v += eye.firsts(rest).first().map_or(20., |x| x.0) / left.len() as f32
                }
            }
            first.sort_by(|a, b| a.0.total_cmp(&b.0))
        }
        let r = first.first()?.1;
        path.push(r.mv);
        cap = r.cap;
        hand = r.hand;
        dug += r.dig as usize;
        if r.dig {
            if shown - dug < 3 && shown < total {
                shown += 1
            }
        } else if !r.lines {
            shown = (dug + 9).min(total)
        }
    }
    if eye.fill {
        eprintln!("crowded out: {} of {}", eye.gone[0], eye.gone[1])
    }
    (dug == total).then(|| Found { locks: path.len(), fair: path.len() as f32, path, paid: vec![], boards: 0 })
}

impl Found {
    /// The board above the garbage after every lock.
    pub fn caps(&self) -> Vec<u64> {
        let geom = Search::new(&FastShapeTable::jstris_180());
        let mut cap = 0;
        self.path.iter().map(|mv| {
            let form = geom.shapes[mv.piece as usize].forms.iter().find(|f| f.rot == mv.rot).unwrap();
            let i = mv.pos + 10;
            cap = sift(if i < 10 { cap | (form.mask >> 10) << i } else { cap | form.mask << (i - 10) });
            cap
        }).collect()
    }
    /// The inputs for lock `i` of the path, so that the real game can check it.
    pub fn inputs(&self, i: usize, engine: &mut crate::decision::Engine, o: &crate::decision::Observation) -> Option<crate::decision::Decision> {
        let mv = self.path[i];
        engine.realize(o, Move { swap: mv.swap == o.hold.is_some(), ..mv })
    }
}

/// A place in an endless race: rows above the garbage, Hold, rows dug and rows shown so far.
#[derive(Clone, Copy)]
struct Spot {
    cap: u64,
    hand: u8,
    dug: usize,
    shown: usize,
}
impl Tape {
    /// Deals on at random until `pieces` pieces and `holes` holes are known, from full bags on.
    fn deal(&mut self, r: &mut Race, pieces: usize, holes: usize) {
        while self.pieces.len() < pieces {
            let mut p = self.bag(self.pieces.len());
            for _ in 0..r.roll(p.count_ones()) {
                p &= p - 1
            }
            self.pieces.push(p.trailing_zeros() as u8)
        }
        while self.holes.len() < holes {
            let x = 1 << ((r.roll(18) + 1) / 2);
            if self.holes.last() != Some(&x) {
                self.holes.push(x)
            }
        }
    }
}
impl Spot {
    /// Cost to go and the first lock, for a player that knows `ahead` pieces besides Hold.
    fn judge(&self, eye: &mut Eye, net: &Net, k: &Knobs, tape: &Tape, t: usize, ahead: usize) -> Option<(f32, Root)> {
        let mut q = vec![self.hand];
        q.extend(&tape.pieces[t + 1..t + 1 + ahead]);
        let bag = tape.bag(t + 1 + ahead);
        let seen = if ahead > 6 { self.shown.max(self.dug + ahead + 3) } else { self.shown };
        eye.look(net, k, 0, self.cap, &q, bag, &tape.holes[self.dug..seen], false);
        eye.firsts(bag).first().copied().filter(|x| x.0 < 20.)
    }
    fn play(&mut self, r: &Root) {
        self.cap = r.cap;
        self.hand = r.hand;
        self.dug += r.dig as usize;
        if r.dig {
            self.shown = self.shown.max(self.dug + 3)
        } else if !r.lines {
            self.shown = self.dug + 9
        }
    }
}
/// Does the net misjudge the boards that a player sees who knows more? Two players walk the same endless
/// race, one knowing six pieces, one `ahead`. Every eighth lock everything not public is dealt anew, and
/// the player that knows six goes on from there for `locks` locks. Prints who walked, the board, Hold and
/// the next three holes, what it was said to cost, and what it did cost. Rows; the last board is priced by the same judge.
pub fn regions(net: &Net, k: &Knobs, seed: u64, ahead: usize, boards: usize, locks: usize, mut emit: impl FnMut(usize, u64, [u32; 4], f32, f32)) {
    let mut r = Race::new(seed);
    let mut tape = Tape { pieces: vec![], holes: vec![] };
    let length = 60 + 8 * boards;
    tape.deal(&mut r, length + ahead + 20, length + ahead + 20);
    let mut eye = Eye::new(k.eye);
    for sight in [6, ahead] {
        let mut x = Spot { cap: 0, hand: tape.pieces[0], dug: 0, shown: 9 };
        for t in 0..length {
            if t >= 60 && t % 8 == 4 {
                let mut new = Tape { pieces: tape.pieces[..t + 7].to_vec(), holes: tape.holes[..x.shown].to_vec() };
                new.deal(&mut Race::new(seed ^ (t as u64) << 32), t + locks + 20, x.shown + locks + 20);
                if let Some((said, _)) = x.judge(&mut eye, net, k, &new, t, 6) {
                    let mut y = x;
                    let mut cost = f32::MAX;
                    for i in 0..=locks {
                        let Some((v, r)) = y.judge(&mut eye, net, k, &new, t + i, 6) else { break };
                        if i == locks {
                            cost = locks as f32 * k.pace - (y.dug - x.dug) as f32 + v
                        }
                        y.play(&r)
                    }
                    let h = |i: usize| tape.holes[x.dug + i].trailing_zeros();
                    emit(sight, x.cap, [x.hand as u32, h(0), h(1), h(2)], said, if cost == f32::MAX { 99. } else { cost })
                }
            }
            match x.judge(&mut eye, net, k, &tape, t, sight) {
                Some((_, r)) => x.play(&r),
                None => break,
            }
        }
    }
}

/// Reads the luck of a game somebody else plays.
pub struct Gauge {
    eye: Eye,
    k: Knobs,
}
impl Gauge {
    pub fn new(k: Knobs) -> Self {
        Self { eye: Eye::new(k.eye), k }
    }
    /// Luck in rows of the piece and garbage first shown after lock `t`.
    pub fn read(&mut self, net: &Net, tape: &Tape, t: usize, o: &crate::decision::Observation, before: usize) -> Option<[f32; 2]> {
        let g = o.garbage_rows as usize;
        let ordinary = &o.rows[g..];
        if ordinary[6..].iter().any(|&r| r != 0) {
            return None;
        }
        let cap = (0..6).map(|y| (ordinary[y] as u64) << (10 * y)).sum();
        let c = o.hold.unwrap_or(o.current);
        let hand = (0..7u8).find(|&p| crate::ai::fast::idx_to_color(p as usize).as_char() == c).unwrap();
        let d = 100 - o.remaining as usize;
        Some(self.eye.price(net, &self.k, tape, t, (cap, hand, d, d + g), before).0)
    }
}

/// An endless race read by several judges on the same path. One row per lock and judge: how much
/// the judge contradicts itself once the luck is off, then the luck of the piece and the garbage.
/// The exact value would contradict itself only where the player errs. A player of width zero
/// follows the last judge. Also returns the rows dug.
pub fn doubts(player: (&Net, usize, usize), judges: &[(&Net, Knobs)], seed: u64, locks: usize) -> (Vec<Vec<[f32; 3]>>, usize) {
    let mut r = Race::new(seed);
    let mut tape = Tape { pieces: vec![], holes: vec![] };
    while tape.pieces.len() < locks + 80 {
        let mut o: Vec<u8> = (0..7).collect();
        for i in (1..7).rev() {
            o.swap(i, r.roll(i as u32 + 1) as usize)
        }
        tape.pieces.extend(o)
    }
    while tape.holes.len() < locks + 80 {
        let x = 1 << ((r.roll(18) + 1) / 2);
        if tape.holes.last() != Some(&x) {
            tape.holes.push(x)
        }
    }
    let mut eyes: Vec<Eye> = judges.iter().map(|j| Eye::new(j.1.eye)).collect();
    let mut p = Planner::new(player.1.max(16), player.2);
    let (mut dug, mut told) = (0, None);
    let (mut cap, mut hand, mut d, mut seen) = (0u64, tape.pieces[0], 0usize, 9usize);
    let mut owed = vec![0f32; judges.len()];
    let mut out = vec![];
    for t in 0..locks + 60 {
        let mut q = vec![hand];
        q.extend(&tape.pieces[t + 1..t + 7]);
        let before = seen;
        let r: Root = match told.take() {
            Some(r) => r,
            None => match p.plan(player.0, cap, &q, tape.bag(t + 7), &tape.holes[d..seen], 0.525) {
                Some((_, r, _)) => r,
                None => break,
            },
        };
        cap = r.cap;
        hand = r.hand;
        d += r.dig as usize;
        if r.dig {
            seen = seen.max(d + 3)
        } else if !r.lines {
            seen = d + 9
        }
        let mut row = vec![];
        for ((eye, (net, k)), o) in eyes.iter_mut().zip(judges).zip(&mut owed) {
            let (luck, got) = eye.price(net, k, &tape, t + 1, (cap, hand, d, seen), before);
            row.push([got + luck[0] + luck[1] + k.pace - r.dig as u8 as f32 - *o, luck[0], luck[1]]);
            *o = got;
        }
        if player.1 == 0 {
            let kids = eyes.last().unwrap().kids(tape.pieces[t + 7]);
            told = kids.into_iter().min_by(|x, y| x.0.total_cmp(&y.0)).filter(|x| x.0 < 20.).map(|x| x.1)
        }
        if t >= 60 {
            dug += r.dig as usize;
            out.push(row)
        }
    }
    (out, dug)
}
/// Self-play like `log`, with the luck of each reveal taken off the surprise.
/// `emit` gets the board steered toward and the surprise, which is NaN when the player got stuck.
fn clean(net: &Net, seed: u64, locks: usize, width: usize, pace: &AtomicU32, mut emit: impl FnMut(Leaf, f32)) -> Tally {
    let mut k = Knobs { width: 0, fan: 0, eye: width, worlds: 0, ahead: 0, thin: 0, deep: 9, fee: [1.; 2], trust: 1., pace: get(pace), end: 0., soft: [0.; 2], cap: 0. };
    let mut race = Race::new(seed);
    let mut dice = Race::new(!seed);
    let mut eye = Eye::new(width);
    let mut t = Tally { locks: locks as u64, digs: 0, resets: 0 };
    let mut before: Option<(f32, Leaf, f32, usize)> = None;
    for _ in 0..locks {
        let last = race.q[6];
        let bag = if race.bag == 127 { 0 } else { race.bag } | 1 << last;
        eye.look(net, &k, 0, race.cap, &race.q[..6], bag, &race.holes, false);
        let (each, mean) = eye.read(bag);
        let (_, leaf) = eye.tips[last as usize];
        let now = each[last as usize];
        let pick = eye.kids(last).into_iter().min_by(|x, y| x.0.total_cmp(&y.0));
        if let Some((old, leaf, dug, known)) = before.take() {
            let mut luck = mean - now;
            if race.holes.len() > known && now < 20. {
                let mut other = race.clone();
                other.holes.truncate(known);
                other.rng = (dice.roll(1 << 31) as u64) << 32 | dice.roll(1 << 31) as u64;
                other.garbage(race.holes.len());
                eye.look(net, &k, 0, race.cap, &race.q[..6], bag, &other.holes, false);
                luck += eye.read(bag).1 - mean
            }
            let delta = if now < 20. { k.pace - dug + now + luck - old } else { f32::NAN };
            emit(leaf, delta)
        }
        k.pace = get(pace);
        match pick.filter(|_| now < 20.) {
            Some((_, r)) => {
                before = Some((now, leaf, r.dig as u8 as f32, race.holes.len() - r.dig as usize));
                t.digs += r.dig as u64;
                race.lock(&r)
            }
            None => {
                t.resets += 1;
                race.reset()
            }
        }
    }
    t
}
/// `clean` play, written down.
pub fn clean_log(net: &Net, seed: u64, locks: usize, width: usize, pace: f32) -> Vec<Rec> {
    let mut out = vec![];
    clean(net, seed, locks, width, &AtomicU32::new(pace.to_bits()), |leaf, delta| out.push(Rec::new(&leaf, delta)));
    if let Some(x) = out.last_mut() {
        x.delta = f32::NAN
    }
    out
}
impl Eye {
    /// From the board `leaf`, which `x` stands at with nothing in its queue, the pieces come one by one. Tells the board steered
    /// toward before each and what the piece, whichever it is, should change about its value.
    fn reveal(&mut self, net: &Net, k: &Knobs, x: &mut Race, mut leaf: Leaf, reveals: usize, mut tell: impl FnMut(Leaf, f32)) {
        let mut old = self.p.value(net, x.cap, leaf.hand, leaf.bag, &x.holes) + self.p.finish(net, x.cap, leaf.hand, leaf.bag, &x.holes);
        for _ in 0..reveals {
            self.look(net, k, 0, x.cap, &x.q, x.bag, &x.holes, false);
            let could: Vec<usize> = (0..7).filter(|p| x.bag >> p & 1 != 0).collect();
            let mean = could.iter().map(|&p| self.tips[p].0).sum::<f32>() / could.len() as f32;
            tell(leaf, mean - old);
            let c = could[x.roll(could.len() as u32) as usize];
            (old, leaf) = self.tips[c];
            if old >= 20. {
                break;
            }
            x.q.push(c as u8);
            x.bag ^= 1 << c;
            if x.bag == 0 {
                x.bag = 127
            }
        }
    }
}
/// Plays on after a first lock with a narrow search, the luck of every reveal taken off.
pub struct Calm {
    eye: Eye,
    k: Knobs,
}
impl Calm {
    pub fn new(width: usize, pace: f32) -> Self {
        Self { eye: Eye::new(width), k: Knobs { width: 0, fan: 0, eye: width, worlds: 0, ahead: 0, thin: 0, deep: 9, fee: [1.; 2], trust: 1., pace, end: 0., soft: [0.; 2], cap: 0. } }
    }
    /// Rows won by luck in the reveal that made `race`, which showed `known` holes before it: what the last piece was worth more
    /// than the usual one, and the new garbage more than other garbage. Zero on average, however wrong the network is.
    pub(super) fn luck(&mut self, race: &Race, known: usize, net: &Net, dice: &mut Race) -> f64 {
        let last = race.q[6];
        let bag = if race.bag == 127 { 0 } else { race.bag } | 1 << last;
        self.eye.look(net, &self.k, 0, race.cap, &race.q[..6], bag, &race.holes, false);
        let (each, mean) = self.eye.read(bag);
        let mut won = (mean - each[last as usize]) as f64;
        if race.holes.len() > known {
            let mut other = race.clone();
            other.hole_rng = None;
            other.holes.truncate(known);
            other.rng = (dice.roll(1 << 31) as u64) << 32 | dice.roll(1 << 31) as u64;
            other.garbage(race.holes.len());
            self.eye.look(net, &self.k, 0, race.cap, &race.q[..6], bag, &other.holes, false);
            won += (self.eye.read(bag).1 - mean) as f64
        }
        won
    }
    /// The same as `run` with the planner `p` playing on, read once after `locks` more locks.
    fn own(&mut self, race: &Race, r: &Root, p: &mut Planner, net: &Net, s: u64, locks: usize) -> f64 {
        let mut sim = Race { rng: s, hole_rng: Some(!s), ..race.clone() };
        let mut dice = Race::new(s ^ 0x5851f42d4c957f2d);
        let (mut r, mut paid) = (*r, 0.);
        for i in 0..=locks {
            paid += self.k.pace as f64 - r.dig as u8 as f64;
            let known = sim.holes.len() - r.dig as usize;
            sim.lock(&r);
            paid += self.luck(&sim, known, net, &mut dice);
            match sim.plan(p, net, self.k.pace) {
                Some((cost, _, _)) if i == locks => paid += cost as f64,
                Some((_, a, _)) => r = a,
                None => return paid + 20.,
            }
        }
        paid
    }
    /// What the first lock `r` costs in the future `s`, read after the first reveal and after every lock that follows, so that
    /// `out[i]` has followed `i` more locks. Locks that share `s` share their pieces and garbage.
    pub(super) fn run(&mut self, race: &Race, r: &Root, net: &Net, s: u64, out: &mut [f64]) {
        let mut sim = Race { rng: s, hole_rng: Some(!s), ..race.clone() };
        let mut dice = Race::new(s ^ 0x5851f42d4c957f2d);
        let mut paid = self.k.pace as f64 - r.dig as u8 as f64;
        let mut known = sim.holes.len() - r.dig as usize;
        sim.lock(r);
        for i in 0..out.len() {
            let last = sim.q[6];
            let bag = if sim.bag == 127 { 0 } else { sim.bag } | 1 << last;
            self.eye.look(net, &self.k, 0, sim.cap, &sim.q[..6], bag, &sim.holes, false);
            let (each, mean) = self.eye.read(bag);
            let now = each[last as usize];
            let pick = self.eye.kids(last).into_iter().min_by(|x, y| x.0.total_cmp(&y.0));
            let Some((_, a)) = pick.filter(|_| now < 20.) else {
                out[i..].iter_mut().for_each(|x| *x = paid + 20.);
                return;
            };
            paid += (mean - now) as f64;
            if sim.holes.len() > known {
                let mut other = sim.clone();
                other.hole_rng = None;
                other.holes.truncate(known);
                other.rng = (dice.roll(1 << 31) as u64) << 32 | dice.roll(1 << 31) as u64;
                other.garbage(sim.holes.len());
                self.eye.look(net, &self.k, 0, sim.cap, &sim.q[..6], bag, &other.holes, false);
                paid += (self.eye.read(bag).1 - mean) as f64
            }
            out[i] = paid + now as f64;
            paid += self.k.pace as f64 - a.dig as u8 as f64;
            known = sim.holes.len() - a.dig as usize;
            sim.lock(&a)
        }
    }
}
/// How the player `pilot` plays: `base` searches (width, chance) for candidates, at most `fan` of them and at most `gap` rows behind
/// the best. Each is tried in up to `most` dealt futures for `locks` more locks by a search of width `eye`, the luck taken off, and
/// the word of the base counts as one future. After every second future those that trail by more than `sure` standard errors go.
#[derive(Clone, Copy)]
pub struct Pilot {
    pub base: (usize, usize),
    /// 0 plays on with the base itself.
    pub eye: usize,
    pub most: usize,
    pub locks: usize,
    pub fan: usize,
    pub gap: f32,
    pub sure: f64,
}
/// The player: see `Pilot`.
pub struct Tryer {
    x: Pilot,
    p: Planner,
    calm: Calm,
    read: Vec<f64>,
    /// Playouts so far.
    pub runs: u64,
}
impl Tryer {
    const PACE: f32 = 0.535;
    pub fn new(x: &Pilot) -> Self {
        let calm = Calm::new(if x.eye > 0 { x.eye } else { 16 }, Self::PACE);
        Self { x: *x, p: Planner::new(x.base.0, x.base.1), calm, read: vec![0.; x.locks + 1], runs: 0 }
    }
    /// The base's own lock and the one chosen. `dice` numbers the dealt futures.
    fn choose(&mut self, net: &Net, race: &Race, dice: impl Fn(u64) -> u64) -> Option<(Root, Root)> {
        let (x, p, calm) = (self.x, &mut self.p, &mut self.calm);
        let own = race.plan(p, net, Self::PACE)?.1;
        let best = p.ranked.first().map_or(0., |r| r.0);
        // Root, its cost by the base and the sum over its playouts.
        let mut left: Vec<(Root, f64)> = p.ranked.iter().take(x.fan).filter(|r| r.0 <= best + x.gap)
            .map(|r| (*p.roots.iter().find(|y| y.mv == r.1).unwrap(), r.0 as f64)).collect();
        // Two ways to the same board are one lock.
        let mut k = 0;
        while k < left.len() {
            let a = left[k].0;
            let mut i = 0;
            left.retain(|y| {
                i += 1;
                i <= k + 1 || (y.0.cap, y.0.hand, y.0.dig) != (a.cap, a.hand, a.dig)
            });
            k += 1
        }
        let mut f = 0;
        while left.len() > 1 && f < x.most {
            let s = dice(f as u64);
            for y in &mut left {
                if x.eye > 0 {
                    calm.run(race, &y.0, net, !s, &mut self.read);
                    y.1 += self.read[x.locks]
                } else {
                    y.1 += calm.own(race, &y.0, p, net, !s, x.locks)
                }
                self.runs += 1
            }
            f += 1;
            if f % 2 == 0 {
                // The difference of two locks in one future is off by 0.4 rows (`duel_calm`).
                let far = x.sure * 0.4 * (f as f64).sqrt();
                let low = left.iter().map(|y| y.1).fold(f64::MAX, f64::min);
                left.retain(|y| y.1 <= low + far)
            }
        }
        Some((own, left.iter().min_by(|a, b| a.1.total_cmp(&b.1)).map_or(own, |y| y.0)))
    }
    /// The first lock in a real game, from what a player may see: the futures are numbered by the board and the queue. None when the
    /// board does not fit the search.
    pub fn first(&mut self, net: &Net, engine: &mut crate::decision::Engine, o: &crate::decision::Observation) -> Option<crate::decision::Decision> {
        let race = Race::read(o)?;
        let q = race.q.iter().fold(o.remaining as u64, |x, &p| x * 7 + p as u64);
        let salt = race.cap.wrapping_mul(0x9e3779b97f4a7c15) ^ q.wrapping_mul(0xd1342543de82ef95);
        let r = self.choose(net, &race, |f| (salt ^ f).wrapping_mul(0x9fb21c651e98df25))?.1;
        engine.realize(o, r.mv)
    }
}
/// An endless race of `pilot`. The first 40 locks are not counted. Returns locks, rows dug, times boxed in, playouts and locks that
/// differ from the base's, then the rows won by luck.
pub fn pilot(net: &Net, seed: u64, x: &Pilot, count: usize) -> ([u64; 5], f64) {
    let mut player = Tryer::new(x);
    let mut race = Race::new(seed);
    let mut out = [0u64; 5];
    let (mut won, mut dice) = (0., Race::new(!seed));
    for t in 0..40 + count as u64 {
        if t == 40 {
            out = [0; 5];
            won = 0.;
            player.runs = 0
        }
        out[0] += 1;
        let Some((own, r)) = player.choose(net, &race, |f| seed.wrapping_mul(0xd1342543de82ef95) ^ (t << 24 | f).wrapping_mul(0x9fb21c651e98df25)) else {
            out[2] += 1;
            race.reset();
            continue;
        };
        out[4] += ((r.cap, r.hand, r.dig) != (own.cap, own.hand, own.dig)) as u64;
        out[1] += r.dig as u64;
        let known = race.holes.len() - r.dig as usize;
        race.lock(&r);
        won += player.calm.luck(&race, known, net, &mut dice)
    }
    out[3] = player.runs;
    (out, won)
}
/// What `rejected` would teach about given boards (cells, Hold, bag, columns of the next holes, ten for none): the sums of the
/// surprises after each reveal, on average over the even and over the odd ones of `chains` runs. The same runs for all `boards`.
pub fn backup(net: &Net, boards: &[(u64, u8, u8, [u8; 4])], seed: u64, chains: usize, width: usize, pace: f32, reveals: usize) -> Vec<[Vec<f64>; 2]> {
    let k = Knobs { width: 0, fan: 0, eye: width, worlds: 0, ahead: 0, thin: 0, deep: 9, fee: [1.; 2], trust: 1., pace, end: 0., soft: [0.; 2], cap: 0. };
    let mut eye = Eye::new(width);
    boards.iter().map(|&(cap, hand, bag, cols)| {
        let holes: Vec<u64> = cols.iter().filter(|&&c| c < 10).map(|&c| 1 << c).collect();
        let leaf = Leaf::new(cap, hand, bag, &holes);
        let mut out = [vec![0f64; reveals], vec![0f64; reveals]];
        for c in 0..chains {
            let s = (seed ^ c as u64).wrapping_mul(0x9fb21c651e98df25);
            let mut x = Race { rng: s, hole_rng: Some(!s), locks: 0, cap, q: vec![hand], bag, holes: holes.clone() };
            x.garbage(9);
            let (mut at, mut sum) = (0, 0.);
            let mine = &mut out[c % 2];
            eye.reveal(net, &k, &mut x, leaf, reveals, |_, d| {
                sum += d as f64;
                mine[at] += sum;
                at += 1
            });
            for y in &mut mine[at..] {
                *y += sum
            }
        }
        for y in out.iter_mut().flatten() {
            *y /= (chains / 2) as f64
        }
        out
    }).collect()
}
/// Boards that a search compares, also those that it turns down. The player `net` walks along. At every second lock one of
/// the last boards of its search is picked: the chosen one, one of the eight best or any of them. From there the pieces come
/// one by one, `reveals` of them, with the luck of each taken off. Every start and every board steered toward after it is
/// written down with its surprise, and an unknown one ends each chain. `pace` must be what the player really digs a lock.
/// With `own` the start is always the chosen board.
pub fn rejected(net: &Net, seed: u64, locks: usize, width: usize, pace: f32, reveals: usize, own: bool) -> Vec<Rec> {
    let k = Knobs { width: 0, fan: 0, eye: width, worlds: 0, ahead: 0, thin: 0, deep: 9, fee: [1.; 2], trust: 1., pace, end: 0., soft: [0.; 2], cap: 0. };
    let mut race = Race::new(seed);
    let mut dice = Race::new(!seed);
    let mut p = Planner::new(width, 0);
    let mut eye = Eye::new(width);
    let mut out: Vec<Rec> = vec![];
    for t in 0..locks {
        let Some((_, r, _)) = race.plan(&mut p, net, pace) else {
            race.reset();
            continue;
        };
        if t >= 40 && t % 2 == 0 {
            let bag = if race.bag.count_ones() == 1 { 127 } else { race.bag };
            let last = p.ends.iter().map(|x| x.1).max().unwrap();
            let mut ends: Vec<(f32, Pos)> = p.ends.iter().filter(|x| x.1 == last).map(|x| (x.0.cost + p.finish(net, x.0.cap, x.0.hand, bag, &race.holes[x.0.digs as usize..]), x.0)).collect();
            ends.sort_by(|x, y| x.0.total_cmp(&y.0));
            let few = match dice.roll(8) {
                _ if own => 1,
                0 | 1 => 1,
                2..=4 => ends.len().min(8),
                _ => ends.len(),
            };
            let start = ends[dice.roll(few as u32) as usize].1;
            let mut leaf = Leaf::new(start.cap, start.hand, bag, &race.holes[start.digs as usize..]);
            let mut x = Race { rng: (dice.roll(1 << 31) as u64) << 32 | dice.roll(1 << 31) as u64, hole_rng: None, locks: 0, cap: leaf.cap, q: vec![leaf.hand], bag, holes: leaf.holes[..leaf.seen].to_vec() };
            x.garbage(9);
            eye.reveal(net, &k, &mut x, leaf, reveals, |l, d| {
                leaf = l;
                out.push(Rec::new(&l, d.max(-4.).min(4.)))
            });
            out.push(Rec::new(&leaf, f32::NAN))
        }
        race.lock(&r)
    }
    out
}
/// Learns from `clean` play while it plays. Same rule as `train`, without the luck in its targets.
pub fn clean_train(net: &Net, pace: &AtomicU32, seed: u64, locks: usize, width: usize, rate: f32, lambda: f32) -> Tally {
    const SPAN: usize = 12;
    let mut trail: std::collections::VecDeque<(Leaf, f32)> = Default::default();
    clean(net, seed, locks, width, pace, |leaf, delta| {
        if delta.is_nan() {
            return trail.clear();
        }
        // On average the surprise shows how far the pace is off.
        add(pace, -1e-5 * delta);
        trail.push_back((leaf, 0.));
        let mut k = 1.;
        for x in trail.iter_mut().rev() {
            x.1 += k * delta.max(-4.).min(4.);
            k *= lambda;
        }
        if trail.len() == SPAN {
            let (leaf, d) = trail.pop_front().unwrap();
            net.update(&leaf, d, rate)
        }
    })
}

/// How wrong is the board value where a search asks for it? The endless player `net` walks along.
/// Every eighth lock it looks through the Next-5 and `more[i]` further draws, as V2 Wide does in
/// each sampled future, and stops at the final board of the best plan. From there two independent
/// futures reveal six pieces one by one, and the value contradicts itself by `row[i][future]` rows
/// once the luck is off. What both futures agree on is the error of the value on that board.
/// Contradictions count by `lambda` to the power of the reveals before them.
pub fn shift(net: &Net, seed: u64, boards: usize, more: &[usize], width: usize, eye: usize, lambda: &[f32]) -> Vec<Vec<[f32; 2]>> {
    let k = Knobs { width: 0, fan: 0, eye, worlds: 0, ahead: 0, thin: 0, deep: 9, fee: [1.; 2], trust: 1., pace: 0.525, end: 0., soft: [0.; 2], cap: 0. };
    let mut race = Race::new(seed);
    let mut p = Planner::new(16, 0);
    let mut far = Planner::new(width, 0);
    let mut eye = Eye::new(eye);
    let mut out = vec![];
    let mut locks = 0u64;
    while out.len() < boards {
        let Some((_, r, _)) = race.plan(&mut p, net, k.pace) else {
            race.reset();
            continue;
        };
        race.lock(&r);
        locks += 1;
        if locks < 60 || locks % 8 != 0 {
            continue;
        }
        let mut row = vec![];
        for (i, &m) in more.iter().enumerate() {
            let mut sim = Race { rng: seed ^ (locks << 8 | i as u64).wrapping_mul(0xd1342543de82ef95), ..race.clone() };
            while sim.q.len() < 7 + m {
                let n = sim.roll(sim.bag.count_ones());
                let mut b = sim.bag;
                for _ in 0..n {
                    b &= b - 1
                }
                sim.q.push(b.trailing_zeros() as u8);
                sim.bag ^= b & b.wrapping_neg();
                if sim.bag == 0 {
                    sim.bag = 127
                }
            }
            if m > 0 {
                sim.garbage(20)
            }
            let Some((_, _, leaf)) = far.plan(net, sim.cap, &sim.q, sim.bag, &sim.holes, k.pace) else { continue };
            let leaf = leaf[0];
            for l in lambda {
                let mut both = [0f32; 2];
                for (f, sum) in both.iter_mut().enumerate() {
                    let mut x = Race { rng: seed ^ (locks << 16 | (i as u64) << 8 | 1 + f as u64).wrapping_mul(0x9fb21c651e98df25), ..race.clone() };
                    x.cap = leaf.cap;
                    x.holes = leaf.holes[..leaf.seen].to_vec();
                    x.garbage(9);
                    x.bag = leaf.bag;
                    x.q = vec![leaf.hand];
                    let mut old = far.value(net, x.cap, leaf.hand, leaf.bag, &x.holes) + net.extra(x.cap, leaf.hand, leaf.bag, &x.holes);
                    let mut weight = 1.;
                    for _ in 0..6 {
                        eye.look(net, &k, 0, x.cap, &x.q, x.bag, &x.holes, false);
                        let could: Vec<usize> = (0..7).filter(|p| x.bag >> p & 1 != 0).collect();
                        let mean = could.iter().map(|&p| eye.tips[p].0).sum::<f32>() / could.len() as f32;
                        *sum += weight * (mean - old);
                        weight *= l;
                        let c = could[x.roll(could.len() as u32) as usize];
                        old = eye.tips[c].0;
                        x.q.push(c as u8);
                        x.bag ^= 1 << c;
                        if x.bag == 0 {
                            x.bag = 127
                        }
                    }
                }
                row.push(both)
            }
        }
        if row.len() == more.len() * lambda.len() {
            out.push(row)
        }
    }
    out
}

impl Race {
    /// `future` for one first lock, as is and with luck taken off: first that of every piece, read
    /// from the search that chose the lock before it, then that of the garbage as well, which
    /// costs one more search per reveal of garbage.
    fn calm(&self, r: &Root, p: &mut Planner, net: &Net, locks: usize, s: u64) -> [f64; 3] {
        let mut sim = Race { rng: s, hole_rng: Some(!s), ..self.clone() };
        let mut dice = Race::new(s ^ 0x5851f42d4c957f2d);
        let mut v = r.dig as u8 as f64;
        let (mut piece, mut garbage) = (0., 0.);
        let known = sim.holes.len() - r.dig as usize;
        sim.lock(r);
        let mut fresh = (sim.holes.len() > known).then_some(known);
        let mut told: Option<(f64, [f32; 7])> = None;
        let mut left = locks;
        loop {
            if let Some((mean, each)) = told.take() {
                piece += mean - each[*sim.q.last().unwrap() as usize] as f64
            }
            let now = sim.plan(p, net, 0.525);
            let each = p.told;
            if let (Some((cost, ..)), Some(known)) = (&now, fresh) {
                let mut other = sim.clone();
                other.hole_rng = None;
                other.holes.truncate(known);
                other.rng = (dice.roll(1 << 31) as u64) << 32 | dice.roll(1 << 31) as u64;
                other.garbage(sim.holes.len());
                garbage += other.plan(p, net, 0.525).map_or(20., |x| x.0 as f64) - *cost as f64
            }
            match now {
                None => break v -= 20.,
                Some((cost, ..)) if left == 0 => break v -= cost as f64,
                Some((cost, r, _)) => {
                    v += r.dig as u8 as f64;
                    if sim.bag.count_ones() > 1 {
                        told = Some((cost as f64, each))
                    }
                    let known = sim.holes.len() - r.dig as usize;
                    sim.lock(&r);
                    fresh = (sim.holes.len() > known).then_some(known);
                    left -= 1
                }
            }
        }
        [v, v - piece, v - piece - garbage]
    }
}
impl Race {
    /// The same race after a first lock, before anything new is shown.
    fn past(&self, r: &Root) -> Self {
        let mut x = self.clone();
        x.cap = r.cap;
        x.q[0] = r.hand;
        x.q.remove(1);
        if r.dig {
            x.holes.remove(0);
        }
        x
    }
}
/// How fast does E[e^(theta * rows)] grow per lock for an endless player? `n` copies play side by side, and every
/// `every` locks the lucky ones are copied and the others dropped. The search's own cost, times `trust`, steadies the weights and cancels in the long run.
/// Returns that growth, the rows per lock along the surviving line, the mean share of useful copies and the number boxed in, after `skip` locks.
pub fn lucky(net: &Net, seed: u64, (width, chance): (usize, usize), theta: f64, (n, every, trust): (usize, usize, f64), (skip, locks): (usize, usize)) -> [f64; 4] {
    const PACE: f32 = 0.535;
    let mut p = Planner::new(width, chance);
    let mut dice = Race::new(seed ^ 0x5851f42d4c957f2d);
    let mut fresh = move || (dice.roll(1 << 31) as u64) << 32 | dice.roll(1 << 31) as u64;
    // A race, its rows since the last draw and after `skip`, and what its last board was said to cost.
    let mut all: Vec<(Race, f64, f64, f64)> = (0..n).map(|_| (Race::new(fresh()), 0., 0., 0.)).collect();
    let (mut growth, mut useful, mut draws, mut boxed) = (0., 0., 0., 0.);
    for t in 0..=skip + locks {
        let plans: Vec<Option<(f64, Root)>> = all.iter().map(|x| x.0.plan(&mut p, net, PACE).map(|x| (x.0 as f64, x.1))).collect();
        let mut from: Vec<usize> = (0..n).collect();
        if t % every == 0 {
            // A copy that is boxed in never dug again.
            let w: Vec<f64> = all.iter().zip(&plans).map(|(x, p)| p.as_ref().map_or(0., |p| (theta * (x.1 - trust * (p.0 - x.3))).exp())).collect();
            let sum: f64 = w.iter().sum();
            if t > skip {
                growth += (sum / n as f64).ln();
                useful += sum * sum / w.iter().map(|x| x * x).sum::<f64>() / n as f64;
                draws += 1.;
                boxed += plans.iter().filter(|x| x.is_none()).count() as f64
            }
            let (mut at, mut left) = (0, fresh() as f64 / 2f64.powi(63) * sum / n as f64);
            for x in from.iter_mut() {
                while left >= w[at] && at + 1 < n {
                    left -= w[at];
                    at += 1
                }
                *x = at;
                left += sum / n as f64
            }
        }
        all = from.iter().map(|&i| {
            let (mut race, mut since, mut rows, mut cost) = all[i].clone();
            race.rng = fresh();
            if t % every == 0 {
                since = 0.;
                cost = plans[i].as_ref().map_or(0., |x| x.0);
                if t == skip {
                    rows = 0.
                }
            }
            match &plans[i] {
                Some((_, r)) if t < skip + locks => {
                    since += r.dig as u8 as f64;
                    rows += r.dig as u8 as f64;
                    race.lock(r)
                }
                Some(_) => {}
                None => race.reset(),
            }
            (race, since, rows, cost)
        }).collect()
    }
    [growth / locks as f64, all.iter().map(|x| x.2).sum::<f64>() / n as f64 / locks as f64, useful / draws, boxed]
}
/// Boards of the games that go well, and what their first locks cost there. `n` copies of the cheap follower of `Slowly` play endless garbage as in `lucky`; after
/// `skip` locks, every `gap` locks one of them is stopped and the first locks V2 Wide 48 Net thinks within a row of its best are played on through `worlds`
/// futures: by that same follower for four locks, then through other futures by V2 Wide with twelve futures for eight.
/// `emit` gets the lock number and, for each first lock, its word and the two sets of costs, each with the luck taken off and left in.
#[allow(clippy::type_complexity)]
pub fn lucky_boards(net: &std::sync::Arc<Net>, quick: &crate::ai::Quick, seed: u64, theta: f64, (n, every, trust): (usize, usize, f64), (skip, gap): (usize, usize), worlds: u64, mut emit: impl FnMut(usize, f64, Vec<(f64, [Vec<[f64; 2]>; 2])>) -> bool) {
    lucky_walk(net, quick, seed, theta, (n, every, trust), (skip, gap), worlds, |t, useful, _, _, costs| emit(t, useful, costs))
}
/// The boards of `lucky_boards` again, without playing anything out, as `headroom_boards` gives them.
pub fn lucky_look(net: &std::sync::Arc<Net>, quick: &crate::ai::Quick, seed: u64, theta: f64, copies: (usize, usize, f64), at: (usize, usize), mut emit: impl FnMut(usize, crate::decision::Observation, Vec<(u64, u8, bool, f64)>) -> bool) {
    lucky_walk(net, quick, seed, theta, copies, at, 0, |t, _, race, tried, _| emit(t, race.observe(), tried.iter().map(|x| (x.0.cap, x.0.hand as u8, x.0.dig, x.1)).collect()))
}
fn lucky_walk(net: &std::sync::Arc<Net>, quick: &crate::ai::Quick, seed: u64, theta: f64, (n, every, trust): (usize, usize, f64), (skip, gap): (usize, usize), worlds: u64, mut emit: impl FnMut(usize, f64, &Race, &[(Root, f64, Vec<f64>)], Vec<(f64, [Vec<[f64; 2]>; 2])>) -> bool) {
    let x = Trial2 { worlds: 4, lean: 1, value: (64, 32), most: 0, locks: 8, fan: 6, gap: 1., trust: 0., sure: 2.5 };
    let mut e = Elder::new(net, &x);
    // The narrowing beam of #246 and #245: the same choices for four sevenths of the time.
    let fast = crate::ai::kite::Knobs { worlds: 1, refine: 24, narrow: (768, 192), funnel: 48, ..Default::default() };
    e.root.set_knobs(crate::ai::kite::Knobs { worlds: 4, ..fast });
    e.hand.set_knobs(fast);
    let mut cheap = Elder::new(net, &Trial2 { locks: 4, ..x });
    cheap.slim(Slowly::FOLLOWER);
    e.hurry(quick);
    cheap.hurry(quick);
    let mut dice = Race::new(seed ^ 0x5851f42d4c957f2d);
    let mut fresh = move || (dice.roll(1 << 31) as u64) << 32 | dice.roll(1 << 31) as u64;
    // A race, its rows since the last draw and what its last board was said to cost.
    let mut all: Vec<(Race, f64, f64)> = (0..n).map(|_| (Race::new(fresh()), 0., 0.)).collect();
    let mut useful = 0.;
    for t in 0.. {
        if t % every == 0 {
            let cost: Vec<Option<f64>> = all.iter().map(|x| x.0.plan(&mut e.p, net, Elder::PACE).map(|x| x.0 as f64)).collect();
            // A copy that is boxed in never dug again.
            let w: Vec<f64> = all.iter().zip(&cost).map(|(x, c)| c.map_or(0., |c| (theta * (x.1 - trust * (c - x.2))).exp())).collect();
            let sum: f64 = w.iter().sum();
            useful = sum * sum / w.iter().map(|x| x * x).sum::<f64>() / n as f64;
            let (mut at, mut left) = (0, fresh() as f64 / 2f64.powi(63) * sum / n as f64);
            all = (0..n).map(|_| {
                while left >= w[at] && at + 1 < n {
                    left -= w[at];
                    at += 1
                }
                left += sum / n as f64;
                let mut race = all[at].0.clone();
                race.rng = fresh();
                (race, 0., cost[at].unwrap_or(0.))
            }).collect()
        }
        if t > skip && t % gap == 0 {
            let race = all[fresh() as usize % n].0.clone();
            let tried = if e.root.decide(&race.observe(), None).is_ok() && !e.root.ranked().is_empty() { e.tried(net, &race, 0) } else { vec![] };
            let salt = fresh();
            let mut costs: Vec<(f64, [Vec<[f64; 2]>; 2])> = tried.iter().map(|x| (x.1, [vec![], vec![]])).collect();
            if tried.len() > 1 {
                for (k, e) in [&mut cheap, &mut e].iter_mut().enumerate() {
                    for f in 0..worlds {
                        for i in 0..tried.len() {
                            // A hopeless lock gets twelve futures of each kind only: 0.35 rows and three errors behind V2 Wide's own.
                            if f >= 12 && i > 0 {
                                let d: Vec<f64> = costs[i].1[k].iter().zip(&costs[0].1[k]).take(12).map(|(a, b)| a[0] - b[0]).collect();
                                let m = d.iter().sum::<f64>() / 12.;
                                if m > 0.35 && m > 3. * (d.iter().map(|x| (x - m).powi(2)).sum::<f64>() / 11. / 12.).sqrt() {
                                    continue;
                                }
                            }
                            let c = e.play_two(&race, &tried[i].0, net, !(salt ^ f ^ (k as u64) << 40).wrapping_mul(0x9fb21c651e98df25));
                            costs[i].1[k].push(c)
                        }
                    }
                }
            }
            if !emit(t, useful, &race, &tried, costs) {
                return;
            }
        }
        for x in &mut all {
            if cheap.hand.decide(&x.0.observe(), None).is_err() || cheap.hand.ranked().is_empty() {
                x.0.reset();
                continue;
            }
            let r = x.0.result(&e.p.geom, cheap.hand.ranked()[0]);
            x.1 += r.dig as u8 as f64;
            x.0.lock(&r)
        }
    }
}
/// What does a player lose by its own next lock, if it plays every later lock itself? The endless player
/// (`width`, `chance`) walks, or `walker` if its width is not zero. Every eighth lock its choice and the `fan` - 1 other first locks that look
/// best to it, within `gap` rows, are played on by itself through the same futures.
/// `emit` gets the board, its number among them, the cost it is said to have beyond the choice, and per
/// block of futures the mean rows gained after a half and after all of `locks` locks, less what the last board costs.
pub fn slips(net: &Net, seed: u64, (width, chance): (usize, usize), walker: (usize, usize), boards: usize, (blocks, futures, locks): (usize, usize, usize), (fan, gap): (usize, f32), mut emit: impl FnMut(usize, usize, f32, &[[f64; 2]])) {
    const PACE: f32 = 0.535;
    let mut p = Planner::new(width, chance);
    let mut guide = Planner::new(walker.0.max(1), walker.1);
    let mut race = Race::new(seed);
    let (mut board, mut t) = (0, 0u64);
    while board < boards {
        let Some((_, own, _)) = race.plan(&mut p, net, PACE) else {
            race.reset();
            continue;
        };
        t += 1;
        if t >= 60 && t % 8 == 0 {
            let same = |a: &Root, b: &Root| (a.cap, a.hand, a.dig) == (b.cap, b.hand, b.dig);
            let mut all: Vec<Root> = vec![own];
            for r in p.roots.clone() {
                if !all.iter().any(|x| same(x, &r)) {
                    all.push(r)
                }
            }
            let mut said: Vec<(f32, Root)> = all.iter().map(|r| (race.past(r).plan(&mut p, net, PACE).map_or(99., |x| x.0) - r.dig as u8 as f32, *r)).collect();
            let base = said[0].0;
            said[1..].sort_by(|x, y| x.0.total_cmp(&y.0));
            said.truncate(fan);
            said = said.iter().enumerate().filter(|x| x.1 .0 <= base + gap || x.0 == 0).map(|x| *x.1).collect();
            let mut out = vec![vec![[0f64; 2]; blocks]; said.len()];
            // With nothing to compare there is nothing to lose.
            for f in 0..if said.len() > 1 { blocks * futures } else { 0 } {
                let s = seed.wrapping_mul(0xd1342543de82ef95) ^ (t << 24 | f as u64).wrapping_mul(0x9fb21c651e98df25);
                // Once two first locks have led to the same board, the rest is the same.
                let mut paths: Vec<(Vec<((u64, u8, i32, usize), f64)>, [f64; 2])> = vec![];
                for (_, r) in &said {
                    let mut sim = Race { rng: s, hole_rng: Some(!s), ..race.clone() };
                    let (mut got, mut end, mut path) = (0f64, [f64::NAN; 2], vec![]);
                    let mut next = Some(*r);
                    for i in 0..=locks {
                        let r = next.unwrap();
                        got += r.dig as u8 as f64;
                        sim.lock(&r);
                        let here = (sim.cap, sim.q[0], got as i32, sim.holes.len());
                        if let Some((old, e)) = paths.iter().find(|x| x.0.get(i).map_or(false, |x| x.0 == here)) {
                            path.extend_from_slice(&old[i..]);
                            for k in 0..2 {
                                if end[k].is_nan() {
                                    end[k] = e[k]
                                }
                            }
                            break;
                        }
                        path.push((here, got));
                        let Some((cost, r, _)) = sim.plan(&mut p, net, PACE) else {
                            for x in &mut end {
                                if x.is_nan() {
                                    *x = got - 20.
                                }
                            }
                            break;
                        };
                        if i == locks / 2 {
                            end[0] = got - cost as f64
                        }
                        if i == locks {
                            end[1] = got - cost as f64
                        }
                        next = Some(r)
                    }
                    paths.push((path, end))
                }
                for (x, y) in out.iter_mut().zip(&paths) {
                    for k in 0..2 {
                        x[f / futures][k] += y.1[k] / futures as f64
                    }
                }
            }
            for (i, x) in out.iter().enumerate() {
                emit(board, i, said[i].0 - base, x)
            }
            board += 1
        }
        match race.plan(&mut guide, net, PACE) {
            Some((_, r, _)) if walker.0 > 0 => race.lock(&r),
            _ => race.lock(&own),
        }
    }
}
/// How noisy are paired rollouts of the first locks V2 Wide likes best? One row per board and
/// other lock: for every way to take luck off, the mean gain over V2 Wide's lock and its variance
/// from one future to the next.
pub fn noise(net: &Net, seed: u64, boards: usize, futures: usize, locks: usize, width: usize, candidates: usize) -> Vec<[[f64; 2]; 3]> {
    let mut engine = crate::decision::Engine::new(crate::decision::Strategy::WideV2).unwrap();
    let mut p = Planner::new(width, width);
    let mut race = Race::new(seed);
    let mut out = vec![];
    for board in 0..60 + 6 * boards as u64 {
        if engine.decide(&race.observe(), None).is_err() {
            race.reset();
            continue;
        }
        let roots: Vec<Root> = engine.ranked().iter().take(candidates).map(|&m| race.result(&p.geom, m)).collect();
        if board >= 60 && board % 6 == 0 {
            let runs: Vec<Vec<[f64; 3]>> = (0..futures).map(|f| {
                let s = seed.wrapping_mul(0xd1342543de82ef95) ^ (board << 20 | f as u64).wrapping_mul(0x9fb21c651e98df25);
                roots.iter().map(|r| race.calm(r, &mut p, net, locks, s)).collect()
            }).collect();
            for i in 1..roots.len() {
                out.push(std::array::from_fn(|k| {
                    let d: Vec<f64> = runs.iter().map(|x| x[i][k] - x[0][k]).collect();
                    let m = d.iter().sum::<f64>() / d.len() as f64;
                    [m, d.iter().map(|x| (x - m).powi(2)).sum::<f64>() / (d.len() - 1) as f64]
                }))
            }
        }
        race.lock(&roots[0])
    }
    out
}

/// Betting on luck from the first lock. V2 Wide 48 Net walks `locks` locks of endless garbage from a fresh start. At every lock each of `rules` (`Knobs::soft`) is asked too; where one takes another lock,
/// both locks are played on through the same `futures` as `Judge` does. `emit`: lock, and for every rule nothing, or for V2 Wide's lock and the rule's the rows of every future, luck off and on.
pub fn early_walk(net: &std::sync::Arc<Net>, quick: &crate::ai::Quick, rules: &[(f64, [[f64; 4]; 3])], seed: u64, locks: u64, futures: u64, mut emit: impl FnMut(u64, Vec<Option<[Vec<[f64; 2]>; 2]>>) -> bool) -> bool {
    let mut judge = Judge::new(net, quick, futures);
    let mut player = |soft| {
        let mut e = Elder::new(net, &Judge::TRIAL);
        e.root.set_knobs(crate::ai::kite::Knobs { worlds: 4, refine: 999, light: true, soft, ..Default::default() });
        e.hurry(quick);
        e
    };
    let (mut own, mut bold) = (player(None), rules.iter().map(|r| player(Some(*r))).collect::<Vec<_>>());
    let mut race = Race::new(seed);
    for t in 1..=locks {
        let mut ask = |e: &mut Elder| e.root.decide(&race.observe(), None).ok().and_then(|_| e.root.ranked().first().map(|m| race.result(&e.p.geom, *m)));
        let Some(a) = ask(&mut own) else { return true };
        let picks: Vec<_> = bold.iter_mut().map(|e| ask(e).filter(|b| (b.cap, b.hand, b.dig) != (a.cap, a.hand, a.dig))).collect();
        let salt = (seed ^ t << 40).wrapping_mul(0xd1342543de82ef95);
        let mut play = |r: &Root| -> Vec<[f64; 2]> { (0..futures).map(|f| judge.e.play_two(&race, r, net, !(salt ^ f).wrapping_mul(0x9fb21c651e98df25))).collect() };
        let base = if picks.iter().any(|p| p.is_some()) { play(&a) } else { vec![] };
        if !emit(t, picks.iter().map(|p| p.as_ref().map(|b| [base.clone(), play(b)])).collect()) {
            return false;
        }
        race.lock(&a);
        if race.cap >> 60 != 0 {
            return true;
        }
    }
    true
}
/// The boards V2 Wide with 12 futures leaves behind in endless garbage, for counting how often they come back: `emit` gets the lock, whether it dug, and the board. Only what a player may see is used.
pub fn plain_boards(net: &std::sync::Arc<Net>, quick: &crate::ai::Quick, seed: u64, locks: u64, mut emit: impl FnMut(u64, bool, u64)) {
    let mut walker = Elder::new(net, &Judge::TRIAL);
    walker.root.set_knobs(Judge::fast());
    walker.hurry(quick);
    let mut race = Race::new(seed);
    for t in 1..=locks {
        if walker.root.decide(&race.observe(), None).is_err() || walker.root.ranked().is_empty() {
            race.reset();
            continue;
        }
        let pick = race.result(&walker.p.geom, walker.root.ranked()[0]);
        race.lock(&pick);
        emit(t, pick.dig as u8 == 1, race.cap as u64);
    }
}
/// How V2 Wide tries its own first locks: it searches with 12 x `worlds` futures, then plays at most `fan` of its first locks, at most
/// `gap` rows behind the best, on by itself with 12 x `lean` futures for `locks` more locks in up to `most` shared dealt futures, the
/// luck taken off. A search of `value` = (width, chance) prices the last board. V2 Wide's own word counts as `trust` futures.
#[derive(Clone, Copy)]
pub struct Trial2 {
    pub worlds: usize,
    pub lean: usize,
    pub value: (usize, usize),
    pub most: usize,
    pub locks: usize,
    pub fan: usize,
    pub gap: f64,
    pub trust: f64,
    pub sure: f64,
}
/// The player: see `Trial2`.
pub struct Elder {
    x: Trial2,
    root: crate::decision::Engine,
    hand: crate::decision::Engine,
    p: Planner,
    calm: Calm,
    /// Playouts, first locks other than V2 Wide's own, and decisions so far.
    pub count: [u64; 3],
    /// Plays on in `play` in place of `hand`.
    other: Option<(Eye, Knobs)>,
}
/// The locks of a player of our own against V2 Wide's, as `Elder::versus` does for a recorded game: a check with a gap that is known.
pub fn versus_walk(net: &std::sync::Arc<Net>, x: &Trial2, base: (usize, usize), seed: u64, locks: u64, mut emit: impl FnMut(u64, Option<[f64; 6]>)) {
    let (mut race, mut p) = (Race::new(seed), Planner::new(base.0, base.1));
    p.plain = base.1 == 0;
    for t in 0..locks {
        let Some((_, a, _)) = race.plan(&mut p, net, Elder::PACE) else {
            race.reset();
            continue;
        };
        if t >= 40 {
            emit(t, Elder::new(net, x).versus(net, &race.observe(), a.cap, a.dig, (seed ^ t << 40).wrapping_mul(0xd1342543de82ef95)))
        }
        race.lock(&a)
    }
}
/// How much V2 Wide could win by a better next lock alone, on its own boards in endless garbage: every `every`-th lock of its own walk, `boards` times.
/// The dealt futures never touch the walk. Emits the board's number and, for each first lock, V2 Wide's own lock first, its word and its costs.
pub fn headroom(net: &std::sync::Arc<Net>, x: &Trial2, seed: u64, every: u64, boards: u64, mut emit: impl FnMut(u64, Vec<(f64, Vec<f64>)>)) {
    let (mut race, mut e) = (Race::new(seed), Elder::new(net, x));
    let (mut t, mut n) = (0, 0);
    while n < boards {
        t += 1;
        if e.root.decide(&race.observe(), None).is_err() || e.root.ranked().is_empty() {
            race.reset();
            continue;
        }
        let own = race.result(&e.p.geom, e.root.ranked()[0]);
        if t > 60 && t % every == 0 {
            emit(t, e.tried(net, &race, (seed ^ t << 40).wrapping_mul(0xd1342543de82ef95)).into_iter().map(|x| (x.1, x.2)).collect());
            n += 1
        }
        race.lock(&own)
    }
}
/// The boards of `headroom` again, without playing anything out: what the player sees, and the first locks that were tried, in the same order, as the
/// ordinary board, the piece left in Hold and whether it digs, with V2 Wide's word.
pub fn headroom_boards(net: &std::sync::Arc<Net>, x: &Trial2, seed: u64, every: u64, boards: u64, mut emit: impl FnMut(u64, crate::decision::Observation, Vec<(u64, u8, bool, f64)>)) {
    let (mut race, mut e) = (Race::new(seed), Elder::new(net, &Trial2 { most: 0, ..*x }));
    let (mut t, mut n) = (0, 0);
    while n < boards {
        t += 1;
        if e.root.decide(&race.observe(), None).is_err() || e.root.ranked().is_empty() {
            race.reset();
            continue;
        }
        let own = race.result(&e.p.geom, e.root.ranked()[0]);
        if t > 60 && t % every == 0 {
            emit(t, race.observe(), e.tried(net, &race, 0).into_iter().map(|x| (x.0.cap, x.0.hand as u8, x.0.dig, x.1)).collect());
            n += 1
        }
        race.lock(&own)
    }
}
/// V2 Wide's word under other settings about the first locks `tried` (ordinary board, Hold, dig) of a measured board, NAN for a lock it dropped.
pub struct Words {
    engines: Vec<crate::decision::Engine>,
    geom: Planner,
}
impl Words {
    pub fn new(net: &std::sync::Arc<Net>, settings: &[crate::ai::kite::Knobs]) -> Self {
        let make = |k: &crate::ai::kite::Knobs| {
            let mut e = crate::decision::Engine::new(crate::decision::Strategy::WideV2).unwrap();
            e.set_exit(net.clone(), None);
            e.set_knobs(*k);
            e
        };
        Self { engines: settings.iter().map(make).collect(), geom: Planner::new(16, 0) }
    }
    /// The same settings with the shipped player's fast code.
    pub fn hurry(&mut self, quick: &crate::ai::Quick, settings: &[crate::ai::kite::Knobs]) {
        for (e, k) in self.engines.iter_mut().zip(settings) {
            e.hurry(quick);
            e.set_knobs(*k)
        }
    }
    pub fn ask(&mut self, i: usize, o: &crate::decision::Observation, tried: &[(u64, u8, bool)]) -> Vec<f64> {
        let (race, e, geom) = (Race::read(o).unwrap(), &mut self.engines[i], &self.geom.geom);
        e.decide(o, None).unwrap();
        let all: Vec<(Root, f64)> = e.ranked().iter().zip(e.said()).map(|(m, v)| (race.result(geom, *m), *v)).collect();
        tried.iter().map(|t| all.iter().find(|x| (x.0.cap, x.0.hand, x.0.dig) == *t).map_or(f64::NAN, |x| x.1)).collect()
    }
    /// Each lock planned by itself in `worlds` futures, nothing cut: its cost in rows in every one of them.
    pub fn apart(&mut self, i: usize, o: &crate::decision::Observation, tried: &[(u64, u8, bool)], worlds: usize, salt: u64) -> Vec<Vec<f64>> {
        let race = Race::read(o).unwrap();
        let ends = self.engines[i].pilot().unwrap().apart(race.cap, &race.q, race.bag, &race.holes, tried, worlds, salt);
        ends.iter().map(|v| v.iter().map(|x| x.as_ref().map_or(20., |x| x.cost as f64 / 1000.)).collect()).collect()
    }
}
/// What a player says about the first locks `tried` that never plans as if it saw ahead: the six known pieces searched `width` wide, then every
/// combination of the next `ahead` pieces, `thin` wide each; hidden holes are left to the net. Rows, NAN for a lock it dropped.
pub fn honest_words(net: &Net, (width, ahead, thin): (usize, usize, usize), o: &crate::decision::Observation, tried: &[(u64, u8, bool)]) -> Vec<f64> {
    let race = Race::read(o).unwrap();
    let mut eye = Eye::new(width);
    let k = Knobs { width: 0, fan: 0, eye: width, worlds: 0, ahead, thin, deep: 9, fee: [1.; 2], trust: 1., pace: Elder::PACE, end: 0., soft: [0.; 2], cap: 0. };
    eye.look(net, &k, 0, race.cap, &race.q, race.bag, &race.holes, false);
    let all = eye.firsts(race.bag);
    tried.iter().map(|t| all.iter().filter(|x| (x.1.cap, x.1.hand, x.1.dig) == *t && x.0 < 19.).map(|x| x.0 as f64).fold(f64::NAN, f64::min)).collect()
}
/// A first lock priced without seeing ahead for free: in every imagined future the best plan of `locks` more locks is searched `beam` boards wide,
/// but the luck of each reveal, against all pieces and `other` other deals of garbage that could have come, is taken off on the way (#112). For a plan
/// that does not use what it cannot know the charges average zero, so what remains cheap is not cheap by foresight. Boards are read by a look `eye` wide.
pub struct Priced {
    eye: Eye,
    k: Knobs,
    pub beam: usize,
    pub fan: usize,
    pub locks: usize,
    pub other: usize,
    /// Boards looked at.
    pub looks: u64,
}
struct Node {
    race: Race,
    paid: f64,
    score: f64,
    kids: Vec<(f32, Root)>,
}
impl Priced {
    pub fn new(eye: usize, beam: usize, fan: usize, locks: usize, other: usize, cap: f32) -> Self {
        let k = Knobs { width: 0, fan: 0, eye, worlds: 0, ahead: 0, thin: 0, deep: 9, fee: [1.; 2], trust: 1., pace: Elder::PACE, end: 0., soft: [0.; 2], cap };
        Self { eye: Eye::new(eye), k, beam, fan, locks, other, looks: 0 }
    }
    /// The board after `r`, what the reveal cost in luck taken off, and the first locks that follow. `t` numbers the reveal for the other deals.
    fn step(&mut self, net: &Net, from: &Race, paid: f64, r: &Root, s: u64, t: usize) -> Node {
        let mut race = from.clone();
        let known = race.holes.len() - r.dig as usize;
        race.lock(r);
        let last = race.q[6];
        let bag = if race.bag == 127 { 0 } else { race.bag } | 1 << last;
        let mut paid = paid + self.k.pace as f64 - r.dig as u8 as f64;
        let mut others = 0.;
        let more = race.holes.len() > known && self.other > 0;
        if more {
            for i in 0..self.other as u64 {
                let mut x = race.clone();
                x.holes.truncate(known);
                x.hole_rng = None;
                // The same other deals for every board with this many locks and holes.
                x.rng = (s ^ (t as u64) << 48 ^ (known as u64) << 40 ^ i << 32).wrapping_mul(0xe7037ed1a0b428db);
                x.garbage(race.holes.len());
                self.eye.look(net, &self.k, 0, race.cap, &race.q[..6], bag, &x.holes, false);
                others += self.eye.read(bag).1 as f64 / self.other as f64;
                self.looks += 1
            }
        }
        self.eye.look(net, &self.k, 0, race.cap, &race.q[..6], bag, &race.holes, false);
        self.looks += 1;
        let (each, mean) = self.eye.read(bag);
        let got = each[last as usize] as f64;
        paid += mean as f64 - got;
        if more {
            paid += others - mean as f64
        }
        let mut kids = self.eye.kids(last);
        kids.retain(|x| x.0 < 19.);
        kids.sort_by(|a, b| a.0.total_cmp(&b.0));
        kids.truncate(self.fan);
        Node { race, paid, score: paid + got, kids }
    }
    /// Rows, for the first lock `r` in the future `s`: the cheapest priced plan after every depth from 0 to `locks`.
    pub fn cost(&mut self, net: &Net, race: &Race, r: &Root, s: u64) -> Vec<f64> {
        let start = Race { rng: s, hole_rng: Some(!s), ..race.clone() };
        let mut layer = vec![self.step(net, &start, 0., r, s, 0)];
        let mut out = vec![layer[0].score];
        for t in 1..=self.locks {
            let mut kids: Vec<(f64, usize, Root)> = layer.iter().enumerate().flat_map(|(i, x)| x.kids.iter().map(move |k| (x.paid + k.0 as f64, i, k.1))).collect();
            kids.sort_by(|a, b| a.0.total_cmp(&b.0).then((a.2.cap, a.2.hand, a.2.dig).cmp(&(b.2.cap, b.2.hand, b.2.dig))));
            let mut seen = std::collections::HashSet::new();
            let mut next: Vec<Node> = vec![];
            for (_, i, r) in kids {
                if next.len() == self.beam {
                    break;
                }
                let x = &layer[i];
                let known = x.race.holes.len() - r.dig as usize;
                if r.cap >> 60 == 0 && seen.insert((r.cap, r.hand, known, r.lines, x.race.holes.len())) {
                    next.push(self.step(net, &x.race, x.paid, &r, s, t))
                }
            }
            if next.is_empty() {
                out.resize(self.locks + 1, 20.);
                break;
            }
            out.push(next.iter().map(|x| x.score).fold(f64::MAX, f64::min));
            layer = next
        }
        out
    }
    /// Every one of `tried` in `worlds` futures they share: `[lock][future][depth]`.
    pub fn words(&mut self, net: &Net, o: &crate::decision::Observation, tried: &[(u64, u8, bool)], worlds: usize, salt: u64) -> Vec<Vec<Vec<f64>>> {
        let race = Race::read(o).unwrap();
        self.eye.look(net, &self.k, 0, race.cap, &race.q[..6], 1 << race.q[6], &race.holes, false);
        let mut p = Planner::new(16, 0);
        race.plan(&mut p, net, Elder::PACE);
        tried.iter().map(|t| {
            let Some(r) = self.eye.roots.iter().chain(&p.roots).copied().find(|r| (r.cap, r.hand, r.dig) == *t) else {
                return vec![vec![f64::NAN; self.locks + 1]; worlds];
            };
            (0..worlds as u64).map(|f| self.cost(net, &race, &r, !(salt ^ f).wrapping_mul(0x9fb21c651e98df25))).collect()
        }).collect()
    }
}
/// A first lock of a lesson: ordinary board, Hold, dig, V2 Wide's word, its mean plan in the futures of `apart`, and what legal play cost.
pub struct Said {
    pub cap: u64,
    pub hand: u8,
    pub dig: bool,
    pub said: f64,
    pub apart: f64,
    /// By future, then after two, four, .. more locks.
    pub cost: Vec<Vec<f64>>,
}
/// Lessons about seeing ahead: V2 Wide walks an endless race, and every `every` locks the first locks it puts within `gap` rows of its best, `fan` at
/// most, are priced twice: by its plans in `worlds` futures, each lock by itself, and by cheap legal play in `futures` other ones they share.
#[allow(clippy::too_many_arguments)]
pub fn lessons(net: &std::sync::Arc<Net>, seed: u64, every: u64, boards: u64, (gap, fan): (f64, usize), worlds: usize, futures: u64, play: &mut Priced, mut emit: impl FnMut(u64, &[u8], u8, &[u64], Vec<Said>)) {
    let x = Trial2 { worlds: 4, lean: 1, value: (16, 0), most: 0, locks: 0, fan, gap, trust: 0., sure: 0. };
    let (mut race, mut e) = (Race::new(seed), Elder::new(net, &x));
    let (mut t, mut n) = (0, 0);
    while n < boards {
        t += 1;
        if e.root.decide(&race.observe(), None).is_err() || e.root.ranked().is_empty() {
            race.reset();
            continue;
        }
        let own = race.result(&e.p.geom, e.root.ranked()[0]);
        if t > 60 && t % every == 0 {
            let tried = e.tried(net, &race, 0);
            n += 1;
            if tried.len() > 1 {
                let salt = (seed ^ t << 40).wrapping_mul(0xd1342543de82ef95);
                let key: Vec<(u64, u8, bool)> = tried.iter().map(|x| (x.0.cap, x.0.hand, x.0.dig)).collect();
                let plans = e.root.pilot().unwrap().apart(race.cap, &race.q, race.bag, &race.holes, &key, worlds, !salt);
                let out = tried.iter().zip(plans).map(|((r, said, _), p)| Said {
                    cap: r.cap,
                    hand: r.hand,
                    dig: r.dig,
                    said: *said,
                    apart: p.iter().map(|x| x.as_ref().map_or(20., |x| x.cost as f64 / 1000.)).sum::<f64>() / worlds as f64,
                    cost: (0..futures).map(|f| play.cost(net, &race, r, !(salt ^ f).wrapping_mul(0x9fb21c651e98df25)).into_iter().skip(2).step_by(2).collect()).collect(),
                }).collect();
                emit(t, &race.q, race.bag, &race.holes, out)
            }
        }
        race.lock(&own)
    }
}
/// One lock of an ordinary walk: what the player knew right after it, what it had said about it, and the luck of the reveal that followed.
pub struct Step {
    /// The first lock after a lost game or after the warm-up.
    pub fresh: bool,
    pub cap: u64,
    pub hand: u8,
    pub dig: bool,
    pub lines: u8,
    /// Pieces still to come that were in sight, then the rest of the bag behind them.
    pub q: Vec<u8>,
    pub bag: u8,
    pub holes: Vec<u64>,
    /// The lock planned by itself in `worlds` futures that had no part in choosing it, in rows.
    pub said: f64,
    /// Rows won or lost by the reveal, zero on average.
    pub luck: f64,
}
/// V2 Wide of twelve futures walks an endless race for `locks` locks after a warm-up of sixty. No lock is ever tried out: what a lock really cost is
/// what the walk paid later, so `said` of one lock can be checked against `said` of a later one plus the rows between them.
pub fn headroom_walk(net: &std::sync::Arc<Net>, quick: Option<&crate::ai::Quick>, seed: u64, locks: u64, worlds: usize, mut emit: impl FnMut(Step)) {
    let mut e = Elder::new(net, &Trial2 { worlds: 1, lean: 1, value: (16, 0), most: 0, locks: 0, fan: 1, gap: 0., trust: 0., sure: 0. });
    if let Some(q) = quick {
        e.hurry(q)
    }
    let (mut race, mut dice, mut fresh) = (Race::new(seed), Race::new(seed ^ 0x5851f42d4c957f2d), true);
    for t in 0..locks + 60 {
        if e.hand.decide(&race.observe(), None).is_err() || e.hand.ranked().is_empty() {
            race.reset();
            fresh = true;
            continue;
        }
        let own = race.result(&e.p.geom, e.hand.ranked()[0]);
        if t < 60 {
            race.lock(&own);
            continue;
        }
        let salt = !(seed ^ t << 40).wrapping_mul(0xd1342543de82ef95);
        let plans = e.hand.pilot().unwrap().apart(race.cap, &race.q, race.bag, &race.holes, &[(own.cap, own.hand, own.dig)], worlds, salt);
        let said = plans[0].iter().map(|x| x.as_ref().map_or(20., |x| x.cost as f64 / 1000.)).sum::<f64>() / worlds as f64;
        let mut x = race.past(&own);
        let lines = if own.dig { 0 } else { (race.cap.count_ones() + 4 - own.cap.count_ones()) / 10 };
        let known = x.holes.len();
        race.lock(&own);
        let luck = if race.cap >> 60 == 0 { e.calm.luck(&race, known, net, &mut dice) } else { 0. };
        emit(Step { fresh, cap: own.cap, hand: own.hand, dig: own.dig, lines: lines as u8, q: x.q.split_off(1), bag: x.bag, holes: x.holes.iter().map(|h| h.trailing_zeros() as u64).collect(), said, luck });
        fresh = false
    }
}
/// How far off V2 Wide's word about a first lock is, in rows, learned from ordinary walks by `research/headroom/walk.py`: a line in thirty plain
/// features and small networks on top. It reads only what the player sees. Little endian: four u32 (features, raw inputs, networks, zero), then f32: means,
/// scales and slopes of the features, and for every network two hidden layers of 256 and 64 and one output, weights before offsets.
pub struct Fix {
    sizes: [usize; 3],
    w: Vec<f32>,
}
impl Fix {
    pub fn open(path: &str) -> Self {
        use std::convert::TryInto;
        let b = std::fs::read(path).unwrap();
        let sizes = [0, 1, 2].map(|i| u32::from_le_bytes(b[4 * i..4 * i + 4].try_into().unwrap()) as usize);
        let w: Vec<f32> = b[16..].chunks(4).map(|x| f32::from_le_bytes(x.try_into().unwrap())).collect();
        let n = sizes[0] + sizes[1];
        assert_eq!(w.len(), 3 * sizes[0] + sizes[2] * (n * 256 + 256 + 256 * 64 + 64 + 64 + 1));
        assert_eq!(sizes[..2], [30, 192]);
        Self { sizes, w }
    }
    /// The inputs of `parts` in `walk.py`: `x` is the race right after the lock, before anything new is shown.
    fn inputs(cap: u64, hand: u8, dig: bool, lines: u32, x: &Race) -> Vec<f32> {
        let bit = |r: usize, c: usize| (cap >> (10 * r + c) & 1) as f32;
        let top: Vec<f32> = (0..10).map(|c| (0..6).filter(|&r| bit(r, c) > 0.).map(|r| r as f32 + 1.).fold(0., f32::max)).collect();
        let cells = cap.count_ones() as f32;
        let (max, sum) = (top.iter().copied().fold(0., f32::max), top.iter().sum::<f32>());
        let above = |r: usize| (cap >> (10 * r)).count_ones() as f32;
        let holes: Vec<usize> = x.holes.iter().map(|h| h.trailing_zeros() as usize).collect();
        let (rows, d) = (holes.len(), dig as u8 as f32);
        let before = rows + dig as usize;
        let sight = if dig { 3.max(before - 1) } else if lines > 0 { before } else { 9 };
        let hid = 8usize.saturating_sub(sight) as f32;
        let mut v = vec![d, cells, max, sum - cells, top.windows(2).map(|t| (t[0] - t[1]).abs()).sum(), above(1), above(2)];
        for i in 0..3 {
            match holes.get(i) {
                Some(&h) => v.extend([top[h], (0..6).map(|r| bit(r, h)).sum()]),
                None => v.extend([0., 0.]),
            }
        }
        v.push((0..10).map(|c| {
            let l = if c > 0 { top[c - 1] } else { 6. };
            let r = if c < 9 { top[c + 1] } else { 6. };
            (l.min(r) - top[c]).max(0.)
        }).sum());
        v.extend((0..7).map(|p| (hand == p) as u8 as f32));
        v.extend([rows as f32, hid, hid * hid, lines as f32, d * (cells - 10.), cells * cells / 50., (sum - cells).powi(2) / 5., max * max / 5., hid * cells / 10.]);
        v.extend((0..60).map(|i| (cap >> i & 1) as f32));
        for i in 0..9 {
            v.extend((0..10).map(|c| (holes.get(i) == Some(&c)) as u8 as f32))
        }
        for i in 0..5 {
            v.extend((0..7).map(|p| (x.q[1 + i] == p) as u8 as f32))
        }
        v.extend((0..7).map(|p| (x.bag >> p & 1) as f32));
        v
    }
    /// What to add to the word about the first lock `r`. `line`: without the networks.
    fn read(&self, race: &Race, r: &Root, line: bool) -> f64 {
        let lines = if r.dig { 0 } else { (race.cap.count_ones() + 4 - r.cap.count_ones()) / 10 };
        let mut v = Self::inputs(r.cap, r.hand, r.dig, lines, &race.past(r));
        let [n, raw, nets] = self.sizes;
        let mut out = 0.;
        for i in 0..n {
            v[i] = (v[i] - self.w[i]) / self.w[n + i];
            out += v[i] * self.w[2 * n + i]
        }
        if line {
            return out as f64;
        }
        let mut w = &self.w[3 * n..];
        let mut sum = 0.;
        for _ in 0..nets {
            let mut x = v.clone();
            for (a, b) in [(n + raw, 256), (256, 64), (64, 1)] {
                let (m, rest) = w.split_at(a * b);
                let (o, rest) = rest.split_at(b);
                x = m.chunks(a).zip(o).map(|(m, o)| m.iter().zip(&x).map(|(a, b)| a * b).sum::<f32>() + o).map(|y| if b > 1 { y.max(0.) } else { y }).collect();
                w = rest
            }
            sum += x[0]
        }
        (out + sum / nets.max(1) as f32) as f64
    }
}
/// The corrections of `Fix` for the first locks `tried` of a measured board, by the line alone and with the networks.
pub fn fixes(fix: &Fix, o: &crate::decision::Observation, tried: &[(u64, u8, bool)]) -> Vec<[f64; 2]> {
    let mut race = Race::read(o).unwrap();
    race.locks = o.locked as u64;
    let bag = race.bag;
    tried.iter().map(|&(cap, hand, dig)| {
        let r = Root { cap, hand, dig, ..Default::default() };
        assert_eq!(race.bag, bag);
        [fix.read(&race, &r, true), fix.read(&race, &r, false)]
    }).collect()
}
/// V2 Wide of 12 x `worlds` futures in an endless race, by its own word or by the corrected one, which picks among at most six locks within a row of the
/// best word as on the measured boards. Emits, for every hundred locks after a warm-up of sixty: rows dug, rows won by luck, locks that differ from
/// V2 Wide's own, and games lost.
pub fn fixed_race(net: &std::sync::Arc<Net>, quick: Option<&crate::ai::Quick>, fix: Option<(&Fix, bool)>, worlds: usize, seed: u64, blocks: usize, mut emit: impl FnMut([f64; 4])) {
    let mut e = Elder::new(net, &Trial2 { worlds, lean: 1, value: (16, 0), most: 0, locks: 0, fan: 6, gap: 1., trust: 0., sure: 0. });
    if let Some(q) = quick {
        e.hurry(q)
    }
    let (mut race, mut dice) = (Race::new(seed), Race::new(seed ^ 0x5851f42d4c957f2d));
    let mut out = [0.; 4];
    for t in 0..60 + 100 * blocks {
        if t >= 60 && (t - 60) % 100 == 0 {
            if t > 60 {
                emit(out)
            }
            out = [0.; 4]
        }
        if e.root.decide(&race.observe(), None).is_err() || e.root.ranked().is_empty() {
            race.reset();
            out[3] += 1.;
            continue;
        }
        let mut r = race.result(&e.p.geom, e.root.ranked()[0]);
        if let Some((fix, line)) = fix {
            let tried = e.tried(net, &race, 0);
            let best = tried.iter().map(|x| x.1 + fix.read(&race, &x.0, line)).enumerate().min_by(|a, b| a.1.total_cmp(&b.1));
            if let Some((i, _)) = best.filter(|x| x.0 > 0) {
                r = tried[i].0;
                out[2] += 1.
            }
        }
        let known = race.holes.len() - r.dig as usize;
        race.lock(&r);
        out[0] += r.dig as u8 as f64;
        if race.cap >> 60 == 0 {
            out[1] += e.calm.luck(&race, known, net, &mut dice)
        }
    }
    emit(out)
}
/// How a player tries locks out before it chooses: V2 Wide of twelve futures plays on for four locks in `step` more shared futures at a time, `most` at
/// the utmost, and a lock goes once another is ahead of it by `sure` errors.
#[derive(Clone, Copy)]
pub struct Slow {
    pub most: usize,
    pub step: usize,
    pub sure: f64,
}
impl Slow {
    /// By how far V2 Wide's word puts a lock behind its best (under 0.1, under 0.4, up to 1 row): the usual true gap (slope, offset) and its spread, the usual
    /// gap after four locks played on, how the two go together, the spread of the latter, and the noise of one future. From `research/headroom/slow4.py`.
    const PRIOR: [[f64; 8]; 3] = [
        [0.3013, 0.0016, 0.0070, 0.3881, 0.0048, 0.0072, 0.0085, 0.1388],
        [0.7060, -0.0200, 0.0181, 0.7863, -0.0418, 0.0166, 0.0188, 0.2524],
        [0.7421, -0.0455, 0.0206, 0.8343, -0.0727, 0.0233, 0.0287, 0.3205],
    ];
    /// The likely gap of a lock and its error, after the futures whose gaps to V2 Wide's own lock are `d`.
    fn gap(said: f64, d: &[f64]) -> (f64, f64) {
        let [a, o, t, a4, o4, c, v, one] = Self::PRIOR[(said >= 0.1) as usize + (said >= 0.4) as usize];
        let (n, line) = (d.len() as f64, a * said + o);
        if d.is_empty() {
            return (line, t.sqrt());
        }
        // The noise of one future counts as six futures already seen.
        let m = d.iter().sum::<f64>() / n;
        let noise = (6. * one + d.iter().map(|x| (x - m).powi(2)).sum::<f64>()) / (5. + n) / n;
        (line + c / (v + noise) * (m - a4 * said - o4), (t - c * c / (v + noise)).max(1e-6).sqrt())
    }
}
/// Players in an endless race: `slow` None plays V2 Wide's own locks, otherwise it tries locks out first. The same report as
/// `fixed_race` for every ten locks after the warm-up, and the plays so far.
pub fn slow_race(net: &std::sync::Arc<Net>, quick: &crate::ai::Quick, slow: Option<Slow>, seed: u64, locks: usize, mut emit: impl FnMut([f64; 4], u64)) {
    let mut e = Elder::new(net, &Trial2 { worlds: 4, lean: 1, value: (64, 32), most: 0, locks: 4, fan: 6, gap: 1., trust: 0., sure: 0. });
    e.hurry(quick);
    let (mut race, mut dice) = (Race::new(seed), Race::new(seed ^ 0x5851f42d4c957f2d));
    let mut out = [0.; 4];
    for t in 0..60 + locks {
        if t >= 60 && t % 10 == 0 {
            if t > 60 {
                emit(out, e.count[0])
            }
            out = [0.; 4]
        }
        if e.root.decide(&race.observe(), None).is_err() || e.root.ranked().is_empty() {
            race.reset();
            out[3] += 1.;
            continue;
        }
        let mut r = race.result(&e.p.geom, e.root.ranked()[0]);
        // The warm-up is V2 Wide's own.
        if let Some(slow) = slow.filter(|_| t >= 60) {
            let tried = e.tried(net, &race, 0);
            // The futures imagined have nothing to do with the dice of the race.
            let salt = race.cap.wrapping_mul(0x9e3779b97f4a7c15) ^ (seed << 32 ^ t as u64).wrapping_mul(0xd1342543de82ef95) ^ 0x6a09e667f3bcc909;
            let i = e.sift(net, &race, &tried, &slow, salt);
            if i > 0 {
                r = tried[i].0;
                out[2] += 1.
            }
        }
        let known = race.holes.len() - r.dig as usize;
        race.lock(&r);
        out[0] += r.dig as u8 as f64;
        if race.cap >> 60 == 0 {
            out[1] += e.calm.luck(&race, known, net, &mut dice)
        }
    }
    emit(out, e.count[0])
}
/// The choice of a slow player on a measured board (see `headroom_boards`): its place in the list and the plays it took.
pub fn slow_choice(net: &std::sync::Arc<Net>, quick: &crate::ai::Quick, slow: &Slow, boards: &mut dyn Iterator<Item = (crate::decision::Observation, Vec<(u64, u8, bool, f64)>)>, mut emit: impl FnMut(usize, u64)) {
    let mut e = Elder::new(net, &Trial2 { worlds: 4, lean: 1, value: (64, 32), most: 0, locks: 4, fan: 6, gap: 1., trust: 0., sure: 0. });
    e.hurry(quick);
    for (n, (o, list)) in boards.enumerate() {
        let mut race = Race::read(&o).unwrap();
        race.locks = o.locked as u64;
        race.plan(&mut e.p, net, Elder::PACE);
        let roots = e.p.roots.clone();
        let tried: Vec<(Root, f64, Vec<f64>)> = list.iter().map(|t| (*roots.iter().find(|r| (r.cap, r.hand, r.dig) == (t.0, t.1, t.2)).unwrap(), t.3, vec![])).collect();
        let before = e.count[0];
        let i = if tried.len() > 1 { e.sift(net, &race, &tried, slow, 0x6a09e667f3bcc909 ^ (n as u64) << 32) } else { 0 };
        emit(i, e.count[0] - before)
    }
}
/// How the slow player for real games spends its thinking: each round tries `step` more futures of the lock whose next futures are the most likely to
/// change the choice, up to `most` futures a lock and `cap` plays, and stops when no play is worth `least` rows or after `ms` milliseconds (0: no clock).
/// It plays on with the cheapest follower measured, on `threads` threads, while at least `until` rows remain. See `research/headroom/spend.py`.
#[derive(Clone, Copy)]
pub struct Spend {
    pub most: usize,
    pub step: usize,
    pub cap: usize,
    pub least: f64,
    pub ms: u64,
    pub threads: usize,
    pub until: u16,
}
pub struct Slowly {
    x: Spend,
    /// Not zero: choose by the price of lucky games at this tilt, per row (see `research/headroom/price_race.py`).
    tilt: f64,
    seats: Vec<Elder>,
    /// Plays, locks other than V2 Wide's own, decisions with more than one lock to try, and all decisions so far.
    pub count: [u64; 4],
}
impl Slowly {
    pub const FOLLOWER: Follower = Follower::Slim((128, 44), 8, (64, 16));
    /// As `Slow::PRIOR`, for that follower.
    const PRIOR: [[f64; 8]; 3] = [
        [0.3011, 0.0016, 0.0070, 0.4002, -0.0017, 0.0069, 0.0101, 0.1637],
        [0.7064, -0.0201, 0.0181, 0.7552, -0.0352, 0.0161, 0.0209, 0.3003],
        [0.7421, -0.0455, 0.0206, 0.8279, -0.0751, 0.0225, 0.0298, 0.3792],
    ];
    /// By the price of lucky games at a tilt of 1.67 a row, which goes with 156 pieces. For V2 Wide's word below 0.1, below 0.4 and above: slope and offset of
    /// the line of the price, of the mean cost with the luck off and of the seen price; what these two share with the price; their own variances and what
    /// they share; the same three for the noise of one future.
    const LUCKY: [[f64; 14]; 3] = [
        [0.4764, -0.0014, 0.3700, -0.0009, 0.5102, 0.0000, 0.0074, 0.0093, 0.0101, 0.0125, 0.0094, 0.1635, 0.2197, 0.0417],
        [0.9008, -0.0608, 0.8661, -0.0494, 0.8492, -0.0477, 0.0188, 0.0246, 0.0261, 0.0314, 0.0233, 0.3199, 0.5420, 0.0873],
        [1.0819, -0.1670, 1.0856, -0.1551, 1.0894, -0.1760, 0.0380, 0.0460, 0.0453, 0.0640, 0.0453, 0.3844, 0.6087, 0.1022],
    ];
    /// The same at a tilt of 1.35, which goes with 165 pieces.
    const LUCKY_NEAR: [[f64; 14]; 3] = [
        [0.4880, -0.0017, 0.3700, -0.0009, 0.5037, -0.0004, 0.0075, 0.0089, 0.0101, 0.0116, 0.0095, 0.1635, 0.1923, 0.0420],
        [0.8900, -0.0584, 0.8661, -0.0494, 0.8382, -0.0457, 0.0187, 0.0229, 0.0261, 0.0282, 0.0235, 0.3199, 0.4748, 0.0879],
        [1.0842, -0.1697, 1.0856, -0.1551, 1.0928, -0.1782, 0.0384, 0.0444, 0.0453, 0.0573, 0.0452, 0.3844, 0.5640, 0.1039],
    ];
    /// The slow player that chooses by the price of lucky games, at a tilt of 1.67 (156 pieces) or 1.35 (165).
    pub fn lucky(net: &std::sync::Arc<Net>, quick: &crate::ai::Quick, x: Spend, tilt: f64) -> Self {
        assert!(tilt == 1.67 || tilt == 1.35);
        Self { tilt, ..Self::new(net, quick, x) }
    }
    /// `net` should be hurried too.
    pub fn new(net: &std::sync::Arc<Net>, quick: &crate::ai::Quick, x: Spend) -> Self {
        let seats = (0..x.threads).map(|_| {
            let mut e = Elder::new(net, &Trial2 { worlds: 4, lean: 1, value: (64, 32), most: 0, locks: 4, fan: 6, gap: 1., trust: 0., sure: 0. });
            e.slim(Self::FOLLOWER);
            e.root.set_knobs(crate::ai::kite::Knobs { worlds: 4, refine: 999, light: true, ..Default::default() });
            e.hurry(quick);
            e
        }).collect();
        Self { x, tilt: 0., seats, count: [0; 4] }
    }
    /// What V2 Wide 48 Net plays, or another lock if trying them out says so.
    pub fn decide(&mut self, net: &Net, o: &crate::decision::Observation) -> Result<crate::decision::Decision, &'static str> {
        let t0 = std::time::Instant::now();
        let own = self.seats[0].root.decide(o, None)?;
        self.count[3] += 1;
        let Some(mut race) = Race::read(o).filter(|_| o.remaining >= self.x.until && !self.seats[0].root.ranked().is_empty()) else { return Ok(own) };
        race.locks = o.locked as u64;
        let tried = self.seats[0].tried(net, &race, 0);
        // V2 Wide's own lock is the first of them, unless it leaves the board they fit on.
        let r = race.result(&self.seats[0].p.geom, self.seats[0].root.ranked()[0]);
        if tried.len() < 2 || (r.cap, r.hand, r.dig) != (tried[0].0.cap, tried[0].0.hand, tried[0].0.dig) {
            return Ok(own);
        }
        self.count[2] += 1;
        // The futures are numbered by what the player sees.
        let q = race.q.iter().fold(o.remaining as u64, |x, &p| x * 7 + p as u64);
        let salt = race.cap.wrapping_mul(0x9e3779b97f4a7c15) ^ q.wrapping_mul(0xd1342543de82ef95) ^ 0x6a09e667f3bcc909;
        let i = self.spend(net, &race, &tried, salt, t0);
        if i == 0 {
            return Ok(own);
        }
        let g = &self.seats[0].p.geom;
        let same = |m: crate::ai::Move| {
            let r = race.result(g, m);
            (r.cap, r.hand, r.dig) == (tried[i].0.cap, tried[i].0.hand, tried[i].0.dig)
        };
        let mv = self.seats[0].root.ranked().iter().copied().find(|&m| same(m)).unwrap();
        Ok(match self.seats[0].root.realize(o, mv) {
            Some(d) => {
                self.count[1] += 1;
                d
            }
            None => own,
        })
    }
    /// The choice on a measured board (see `headroom_boards`), as `slow_choice`: its place in the list and the plays it took.
    pub fn choice(&mut self, net: &Net, o: &crate::decision::Observation, list: &[(u64, u8, bool, f64)], salt: u64) -> (usize, u64) {
        let mut race = Race::read(o).unwrap();
        race.locks = o.locked as u64;
        let p = &mut self.seats[0].p;
        race.plan(p, net, Elder::PACE);
        let tried: Vec<(Root, f64, Vec<f64>)> = list.iter().map(|t| (*p.roots.iter().find(|r| (r.cap, r.hand, r.dig) == (t.0, t.1, t.2)).unwrap(), t.3, vec![])).collect();
        let before = self.count[0];
        let i = if tried.len() > 1 { self.spend(net, &race, &tried, salt, std::time::Instant::now()) } else { 0 };
        (i, self.count[0] - before)
    }
    fn spend(&mut self, net: &Net, race: &Race, tried: &[(Root, f64, Vec<f64>)], salt: u64, t0: std::time::Instant) -> usize {
        if self.tilt > 0. {
            return self.spend_lucky(net, race, tried, salt, t0);
        }
        let k = tried.len();
        let prior = |i: usize| &Self::PRIOR[(tried[i].1 >= 0.1) as usize + (tried[i].1 >= 0.4) as usize];
        let mut cost = vec![vec![]; k];
        let mut mean: Vec<f64> = (0..k).map(|i| if i == 0 { 0. } else { prior(i)[0] * tried[i].1 + prior(i)[1] }).collect();
        // The noise of one future counts as six futures already seen.
        let mut noise: Vec<f64> = (0..k).map(|i| 1.2 * prior(i)[7]).collect();
        let mut plays = 0;
        loop {
            let mut pick = (self.x.least, 0, 0);
            for i in 1..k {
                let n = cost[i].len();
                let fresh = self.x.step + (n + self.x.step).saturating_sub(cost[0].len());
                if n + self.x.step > self.x.most || plays + fresh > self.x.cap {
                    continue;
                }
                let [.., c, v, _] = *prior(i);
                let told = |n: usize| if n == 0 { 0. } else { c * c / (v + noise[i] / n as f64) };
                let d = (told(n + self.x.step) - told(n)).max(1e-12).sqrt();
                let other = (0..k).filter(|&j| j != i).map(|j| mean[j]).fold(f64::MAX, f64::min);
                let worth = d * tail((mean[i] - other).abs() / d) / fresh as f64;
                if worth > pick.0 {
                    pick = (worth, i, fresh)
                }
            }
            let (_, i, fresh) = pick;
            if i == 0 || self.x.ms > 0 && t0.elapsed().as_millis() as u64 >= self.x.ms {
                break;
            }
            let n = cost[i].len();
            let jobs: Vec<(usize, usize)> = (cost[0].len()..(n + self.x.step).max(cost[0].len())).map(|f| (0, f)).chain((n..n + self.x.step).map(|f| (i, f))).collect();
            let got = self.play(net, race, tried, &jobs, salt);
            for (&(j, _), v) in jobs.iter().zip(got) {
                cost[j].push(v[0])
            }
            plays += fresh;
            let [a, o, _, a4, o4, c, v, one] = *prior(i);
            let gap: Vec<f64> = cost[i].iter().zip(&cost[0]).map(|(x, y): (&f64, &f64)| x - y).collect();
            let n = gap.len() as f64;
            let m = gap.iter().sum::<f64>() / n;
            noise[i] = (6. * one + gap.iter().map(|x| (x - m).powi(2)).sum::<f64>()) / (5. + n);
            mean[i] = a * tried[i].1 + o + c / (v + noise[i] / n) * (m - a4 * tried[i].1 - o4)
        }
        self.count[0] += plays as u64;
        (0..k).min_by(|&a, &b| mean[a].total_cmp(&mean[b])).unwrap()
    }
    /// `spend` with two signals for the price of a lock in lucky games: its mean cost with the luck off, and the price of the futures seen.
    fn spend_lucky(&mut self, net: &Net, race: &Race, tried: &[(Root, f64, Vec<f64>)], salt: u64, t0: std::time::Instant) -> usize {
        let (k, tilt) = (tried.len(), self.tilt);
        let table = if tilt == 1.35 { &Self::LUCKY_NEAR } else { &Self::LUCKY };
        let prior = |i: usize| &table[(tried[i].1 >= 0.1) as usize + (tried[i].1 >= 0.4) as usize];
        // x' (V + N / n)^-1 y for 2 x 2 matrices given by their two diagonal numbers and the other one.
        let form = |x: [f64; 2], v: &[f64], noise: &[f64; 3], n: usize, y: [f64; 2]| {
            let m: Vec<f64> = (0..3).map(|i| v[i] + noise[i] / n as f64).collect();
            (x[0] * (m[1] * y[0] - m[2] * y[1]) + x[1] * (m[0] * y[1] - m[2] * y[0])) / (m[0] * m[1] - m[2] * m[2])
        };
        let mut cost: Vec<Vec<[f64; 2]>> = vec![vec![]; k];
        let mut mean: Vec<f64> = (0..k).map(|i| if i == 0 { 0. } else { prior(i)[0] * tried[i].1 + prior(i)[1] }).collect();
        let mut noise: Vec<[f64; 3]> = (0..k).map(|i| [prior(i)[11], prior(i)[12], prior(i)[13]]).collect();
        let mut plays = 0;
        loop {
            let mut pick = (self.x.least, 0, 0);
            for i in 1..k {
                let n = cost[i].len();
                let fresh = self.x.step + (n + self.x.step).saturating_sub(cost[0].len());
                if n + self.x.step > self.x.most || plays + fresh > self.x.cap {
                    continue;
                }
                let g = [prior(i)[6], prior(i)[7]];
                let told = |n: usize| if n == 0 { 0. } else { form(g, &prior(i)[8..11], &noise[i], n, g) };
                let d = (told(n + self.x.step) - told(n)).max(1e-12).sqrt();
                let other = (0..k).filter(|&j| j != i).map(|j| mean[j]).fold(f64::MAX, f64::min);
                let worth = d * tail((mean[i] - other).abs() / d) / fresh as f64;
                if worth > pick.0 {
                    pick = (worth, i, fresh)
                }
            }
            let (_, i, fresh) = pick;
            if i == 0 || self.x.ms > 0 && t0.elapsed().as_millis() as u64 >= self.x.ms {
                break;
            }
            let n = cost[i].len();
            let jobs: Vec<(usize, usize)> = (cost[0].len()..(n + self.x.step).max(cost[0].len())).map(|f| (0, f)).chain((n..n + self.x.step).map(|f| (i, f))).collect();
            let got = self.play(net, race, tried, &jobs, salt);
            for (&(j, _), v) in jobs.iter().zip(got) {
                cost[j].push(v)
            }
            plays += fresh;
            let pairs: Vec<([f64; 2], [f64; 2])> = cost[i].iter().copied().zip(cost[0].iter().copied()).collect();
            let n = pairs.len() as f64;
            // The mean difference, the price of the futures seen and the linear part of each future in it.
            let low = pairs.iter().map(|x| x.0[1].min(x.1[1])).fold(f64::MAX, f64::min);
            let grow = |c: f64| (-tilt * (c - low)).exp();
            let (a, b) = (pairs.iter().map(|x| grow(x.0[1])).sum::<f64>() / n, pairs.iter().map(|x| grow(x.1[1])).sum::<f64>() / n);
            let m = [pairs.iter().map(|x| x.0[0] - x.1[0]).sum::<f64>() / n, -(a / b).ln() / tilt];
            let mut s = [0.; 3];
            for x in &pairs {
                let (d, q) = (x.0[0] - x.1[0] - m[0], (grow(x.1[1]) / b - grow(x.0[1]) / a) / tilt);
                s[0] += d * d;
                s[1] += q * q;
                s[2] += d * q
            }
            // The noise of one future counts as twelve futures already seen.
            for (j, s) in s.iter().enumerate() {
                noise[i][j] = (12. * prior(i)[11 + j] + s) / (11. + n)
            }
            let (p, w) = (prior(i), tried[i].1);
            mean[i] = p[0] * w + p[1] + form([p[6], p[7]], &p[8..11], &noise[i], pairs.len(), [m[0] - p[2] * w - p[3], m[1] - p[4] * w - p[5]])
        }
        self.count[0] += plays as u64;
        (0..k).min_by(|&a, &b| mean[a].total_cmp(&mean[b])).unwrap()
    }
    /// Play the given futures of the given locks out, each seat a job at a time. The numbers do not depend on the number of seats.
    /// Each cost with the luck taken off and left in.
    fn play(&mut self, net: &Net, race: &Race, tried: &[(Root, f64, Vec<f64>)], jobs: &[(usize, usize)], salt: u64) -> Vec<[f64; 2]> {
        let next = std::sync::atomic::AtomicUsize::new(0);
        let out: Vec<[std::sync::atomic::AtomicU64; 2]> = jobs.iter().map(|_| Default::default()).collect();
        let run = &|e: &mut Elder| loop {
            let j = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
            let Some(&(i, f)) = jobs.get(j) else { break };
            let s = !(salt ^ f as u64).wrapping_mul(0x9fb21c651e98df25);
            for (o, c) in out[j].iter().zip(e.play_two(race, &tried[i].0, net, s)) {
                o.store(c.to_bits(), std::sync::atomic::Ordering::Relaxed)
            }
        };
        let (first, rest) = self.seats.split_first_mut().unwrap();
        std::thread::scope(|s| {
            for e in rest {
                s.spawn(move || run(e));
            }
            run(first)
        });
        out.into_iter().map(|[a, b]| [f64::from_bits(a.into_inner()), f64::from_bits(b.into_inner())]).collect()
    }
}
/// What a normal of mean -z and spread one is worth above zero.
fn tail(z: f64) -> f64 {
    // Abramowitz and Stegun 7.1.26 for the error function, off by at most 1.5e-7.
    let x = z / std::f64::consts::SQRT_2;
    let t = 1. / (1. + 0.3275911 * x);
    let e = t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429)))) * (-x * x).exp();
    ((-z * z / 2.).exp() / 2.5066282746 - z * 0.5 * e).max(0.)
}
/// Who plays on after a first lock: V2 Wide of twelve futures a unit, or the honest search of `honest_words`.
#[derive(Clone, Copy)]
pub enum Follower {
    Wide(usize),
    Honest(usize, usize, usize),
    /// V2 Wide of twelve futures with beams so wide before and after the reveal, the luck read so wide, and the last board priced by a look of (width, chance).
    Slim((usize, usize), usize, (usize, usize)),
}
/// `followed` for V2 Wide's own kind with the shipped player's fast code. `net` should be hurried too.
pub fn followed_fast(net: &std::sync::Arc<Net>, quick: &crate::ai::Quick, who: Follower, locks: usize, o: &crate::decision::Observation, tried: &[(u64, u8, bool)], worlds: u64, salt: u64) -> Vec<Vec<Vec<f64>>> {
    let mut e = Elder::new(net, &Trial2 { worlds: 1, lean: 1, value: (64, 32), most: 0, locks, fan: 6, gap: 1., trust: 0., sure: 2.5 });
    let mut race = Race::read(o).unwrap();
    // The bag follows from the number of locks.
    race.locks = o.locked as u64;
    race.plan(&mut e.p, net, Elder::PACE);
    let roots = e.p.roots.clone();
    e.slim(who);
    e.hurry(quick);
    tried.iter().map(|t| match roots.iter().find(|r| (r.cap, r.hand, r.dig) == *t) {
        Some(r) => (0..worlds).map(|f| e.play_out(&race, r, net, !(salt ^ f).wrapping_mul(0x9fb21c651e98df25))).collect(),
        None => vec![vec![f64::NAN; locks + 1]; worlds as usize],
    }).collect()
}
/// What the first locks `tried` cost in `worlds` futures they share when `who` plays on for `locks` more locks, the luck taken off: `[lock][future][locks played on]`.
pub fn followed(net: &std::sync::Arc<Net>, who: Follower, locks: usize, o: &crate::decision::Observation, tried: &[(u64, u8, bool)], worlds: u64, salt: u64) -> Vec<Vec<Vec<f64>>> {
    let lean = if let Follower::Wide(n) = who { n } else { 1 };
    let mut e = Elder::new(net, &Trial2 { worlds: 1, lean, value: (64, 32), most: 0, locks, fan: 6, gap: 1., trust: 0., sure: 2.5 });
    if let Follower::Honest(width, ahead, thin) = who {
        let k = Knobs { width: 0, fan: 0, eye: width, worlds: 0, ahead, thin, deep: 9, fee: [1.; 2], trust: 1., pace: Elder::PACE, end: 0., soft: [0.; 2], cap: 0. };
        e.other = Some((Eye::new(width), k))
    }
    let mut race = Race::read(o).unwrap();
    // The bag follows from the number of locks.
    race.locks = o.locked as u64;
    race.plan(&mut e.p, net, Elder::PACE);
    let roots = e.p.roots.clone();
    tried.iter().map(|t| match roots.iter().find(|r| (r.cap, r.hand, r.dig) == *t) {
        Some(r) => (0..worlds).map(|f| e.play_out(&race, r, net, !(salt ^ f).wrapping_mul(0x9fb21c651e98df25))).collect(),
        None => vec![vec![f64::NAN; locks + 1]; worlds as usize],
    }).collect()
}
/// `followed` with two ways to price where the play stops, see `play_seen`.
#[allow(clippy::too_many_arguments)]
pub fn followed_seen(net: &std::sync::Arc<Net>, who: Follower, locks: usize, o: &crate::decision::Observation, tried: &[(u64, u8, bool)], worlds: u64, salt: u64) -> Vec<Vec<Vec<[f64; 3]>>> {
    let lean = if let Follower::Wide(n) = who { n } else { 1 };
    let mut e = Elder::new(net, &Trial2 { worlds: 1, lean, value: (64, 32), most: 0, locks, fan: 6, gap: 1., trust: 0., sure: 2.5 });
    if let Follower::Honest(width, ahead, thin) = who {
        let k = Knobs { width: 0, fan: 0, eye: width, worlds: 0, ahead, thin, deep: 9, fee: [1.; 2], trust: 1., pace: Elder::PACE, end: 0., soft: [0.; 2], cap: 0. };
        e.other = Some((Eye::new(width), k))
    }
    let mut race = Race::read(o).unwrap();
    // The bag follows from the number of locks.
    race.locks = o.locked as u64;
    race.plan(&mut e.p, net, Elder::PACE);
    let roots = e.p.roots.clone();
    tried.iter().map(|t| match roots.iter().find(|r| (r.cap, r.hand, r.dig) == *t) {
        Some(r) => (0..worlds).map(|f| e.play_seen(&race, r, net, !(salt ^ f).wrapping_mul(0x9fb21c651e98df25))).collect(),
        None => vec![vec![[f64::NAN; 3]; locks + 1]; worlds as usize],
    }).collect()
}
/// A check of `headroom` with room that is there for sure: the walk and the word are those of a weaker player, V2 Wide of `worlds` times twelve
/// futures without a net, and everything after the first lock is unchanged. Emits also the lock V2 Wide with the net would take, which the weaker
/// player's list may lack: its place in the list (one past the end if absent) and its cost in all futures, empty if it is the walker's own.
pub fn headroom_check(net: &std::sync::Arc<Net>, x: &Trial2, worlds: usize, seed: u64, every: u64, boards: u64, mut emit: impl FnMut(u64, Vec<(f64, Vec<f64>)>, usize, Vec<f64>)) {
    let (mut race, mut e) = (Race::new(seed), Elder::new(net, x));
    let mut weak = crate::decision::Engine::new(crate::decision::Strategy::WideV2).unwrap();
    weak.set_knobs(crate::ai::kite::Knobs { worlds, refine: 0, ..Default::default() });
    let mut strong = std::mem::replace(&mut e.root, weak);
    let (mut t, mut n) = (0, 0);
    while n < boards {
        t += 1;
        if e.root.decide(&race.observe(), None).is_err() || e.root.ranked().is_empty() {
            race.reset();
            continue;
        }
        let own = race.result(&e.p.geom, e.root.ranked()[0]);
        if t > 60 && t % every == 0 && strong.decide(&race.observe(), None).is_ok() && !strong.ranked().is_empty() {
            let key = |r: &Root| (r.cap, r.hand, r.dig);
            let (best, salt) = (race.result(&e.p.geom, strong.ranked()[0]), (seed ^ t << 40).wrapping_mul(0xd1342543de82ef95));
            let mut list = e.tried(net, &race, salt);
            let at = list.iter().position(|y| key(&y.0) == key(&best)).unwrap_or(list.len());
            let mut cost = vec![];
            if at > 0 {
                cost = list.get(at).map_or(vec![], |y| y.2.clone());
                // Every future counts here, also for a lock that `tried` gave up; the walker's own is played if nothing was tried.
                for f in 0..x.most as u64 {
                    let s = !(salt ^ f).wrapping_mul(0x9fb21c651e98df25);
                    if cost.len() == f as usize {
                        cost.push(e.play(&race, &best, net, s))
                    }
                    if list[0].2.len() == f as usize {
                        let c = e.play(&race, &list[0].0.clone(), net, s);
                        list[0].2.push(c)
                    }
                }
            }
            emit(t, list.into_iter().map(|x| (x.1, x.2)).collect(), at, cost);
            n += 1
        }
        race.lock(&own)
    }
}
/// The boards of `headroom_check` again, without playing anything out, as `headroom_boards` gives those of `headroom`.
pub fn headroom_check_boards(net: &std::sync::Arc<Net>, x: &Trial2, worlds: usize, seed: u64, every: u64, boards: u64, mut emit: impl FnMut(u64, crate::decision::Observation, Vec<(u64, u8, bool, f64)>)) {
    let (mut race, mut e) = (Race::new(seed), Elder::new(net, &Trial2 { most: 0, ..*x }));
    let mut weak = crate::decision::Engine::new(crate::decision::Strategy::WideV2).unwrap();
    weak.set_knobs(crate::ai::kite::Knobs { worlds, refine: 0, ..Default::default() });
    e.root = weak;
    let (mut t, mut n) = (0, 0);
    while n < boards {
        t += 1;
        if e.root.decide(&race.observe(), None).is_err() || e.root.ranked().is_empty() {
            race.reset();
            continue;
        }
        let own = race.result(&e.p.geom, e.root.ranked()[0]);
        if t > 60 && t % every == 0 {
            emit(t, race.observe(), e.tried(net, &race, 0).into_iter().map(|x| (x.0.cap, x.0.hand as u8, x.0.dig, x.1)).collect());
            n += 1
        }
        race.lock(&own)
    }
}
impl Elder {
    /// Let a cheaper player play on.
    fn slim(&mut self, who: Follower) {
        if let Follower::Slim(narrow, luck, value) = who {
            self.hand.set_knobs(crate::ai::kite::Knobs { worlds: 1, refine: 999, narrow, ..Default::default() });
            self.calm = Calm::new(luck, Self::PACE);
            self.p = Planner::new(value.0, value.1)
        }
    }
    /// Decide as the shipped player does, several times as fast.
    pub fn hurry(&mut self, quick: &crate::ai::Quick) {
        self.root.hurry(quick);
        self.hand.hurry(quick)
    }
    const PACE: f32 = 0.535;
    pub fn new(net: &std::sync::Arc<Net>, x: &Trial2) -> Self {
        let make = |w| {
            let mut e = crate::decision::Engine::new(crate::decision::Strategy::WideV2).unwrap();
            e.set_exit(net.clone(), None);
            e.set_knobs(crate::ai::kite::Knobs { worlds: w, refine: 999, ..Default::default() });
            e
        };
        Self { x: *x, root: make(x.worlds), hand: make(x.lean), p: Planner::new(x.value.0, x.value.1), calm: Calm::new(16, Self::PACE), count: [0; 3], other: None }
    }
    /// The ends that `follow` prices with the same `salt`: ordinary board, Hold, rows dug on the way, the bag and the garbage from the lowest row up,
    /// each row by its hole column.
    pub fn ends(&mut self, o: &crate::decision::Observation, tried: &[(u64, u8, bool)], worlds: usize, salt: u64) -> Vec<Vec<Option<(u64, u8, u8, u8, Vec<u32>)>>> {
        let race = Race::read(o).unwrap();
        let ends = self.root.pilot().unwrap().apart(race.cap, &race.q, race.bag, &race.holes, tried, worlds, salt);
        ends.into_iter().map(|row| row.into_iter().map(|e| e.map(|e| (e.cap, e.hand, e.digs, e.bag, e.holes.iter().map(|h| h.trailing_zeros()).collect()))).collect()).collect()
    }
    /// Every one of `tried` followed to the end of V2 Wide's best plan, ten locks on, in `worlds` imagined futures, and that end priced in three ways, in rows:
    /// by the net, as the vote does; by a look of `value` with a fresh queue, the mean of `draws` queues; and by V2 Wide playing on for `locks` more
    /// locks with fresh pieces, as a player who does not see ahead. The rows dug on the way count the same in all three.
    /// Locks share the futures, the queues and what follows. The spread of the first queue is taken off with the look.
    pub fn follow(&mut self, net: &Net, o: &crate::decision::Observation, tried: &[(u64, u8, bool)], worlds: usize, draws: usize, salt: u64) -> Vec<Vec<[f64; 3]>> {
        let race = Race::read(o).unwrap();
        let ends = self.root.pilot().unwrap().apart(race.cap, &race.q, race.bag, &race.holes, tried, worlds, salt);
        ends.iter().map(|row| row.iter().enumerate().map(|(f, e)| {
            let Some(e) = e.as_ref().filter(|e| e.cap >> 60 == 0) else {
                return [f64::NAN; 3];
            };
            let mut looks = vec![];
            let mut start = None;
            for i in 0..draws as u64 {
                let s = !(salt ^ (f as u64) << 32 ^ i).wrapping_mul(0x9fb21c651e98df25);
                let mut sim = Race { rng: s, hole_rng: Some(!s), locks: o.locked as u64 + 10, cap: e.cap, q: vec![e.hand], bag: e.bag, holes: e.holes[..9].to_vec() };
                sim.pieces();
                looks.push(sim.plan(&mut self.p, net, Self::PACE).map_or(20., |x| x.0 as f64));
                start.get_or_insert((sim, s));
            }
            let (dug, look) = (e.digs as f64, looks.iter().sum::<f64>() / draws as f64);
            let (mut sim, s) = start.unwrap();
            let mut dice = Race::new(s ^ 0x5851f42d4c957f2d);
            let mut paid = 0.;
            for i in 0..=self.x.locks {
                if i == self.x.locks {
                    paid += sim.plan(&mut self.p, net, Self::PACE).map_or(20., |x| x.0 as f64);
                    break;
                }
                self.hand.decide(&sim.observe(), None).unwrap();
                if self.hand.ranked().is_empty() {
                    paid += 20.;
                    break;
                }
                let r = sim.result(&self.p.geom, self.hand.ranked()[0]);
                paid += Self::PACE as f64 - r.dig as u8 as f64;
                let known = sim.holes.len() - r.dig as usize;
                sim.lock(&r);
                paid += self.calm.luck(&sim, known, net, &mut dice);
                if sim.cap >> 60 != 0 {
                    paid += 20.;
                    break;
                }
            }
            [e.cost as f64 / 1000., look - dug, look - dug + paid - looks[0]]
        }).collect()).collect()
    }
    /// What the first lock `r` costs in the future `s` when V2 Wide plays on.
    fn play(&mut self, race: &Race, r: &Root, net: &Net, s: u64) -> f64 {
        self.play_two(race, r, net, s)[0]
    }
    /// `play`, and the same with the luck left in.
    fn play_two(&mut self, race: &Race, r: &Root, net: &Net, s: u64) -> [f64; 2] {
        let mut sim = Race { rng: s, hole_rng: Some(!s), ..race.clone() };
        let mut dice = Race::new(s ^ 0x5851f42d4c957f2d);
        let (mut r, mut paid, mut bare) = (*r, 0., 0.);
        for i in 0..=self.x.locks {
            paid += Self::PACE as f64 - r.dig as u8 as f64;
            bare += Self::PACE as f64 - r.dig as u8 as f64;
            let known = sim.holes.len() - r.dig as usize;
            sim.lock(&r);
            paid += self.calm.luck(&sim, known, net, &mut dice);
            if i == self.x.locks {
                let v = sim.plan(&mut self.p, net, Self::PACE).map_or(20., |x| x.0 as f64);
                return [paid + v, bare + v];
            }
            if sim.cap >> 60 != 0 {
                return [paid + 20., bare + 20.];
            }
            if let Some((eye, k)) = &mut self.other {
                eye.look(net, k, 0, sim.cap, &sim.q, sim.bag, &sim.holes, false);
                match eye.firsts(sim.bag).first() {
                    Some(x) if x.0 < 19. => r = x.1,
                    _ => return [paid + 20., bare + 20.],
                }
                continue;
            }
            // A refusal is a mistake in the caller, not a lost game.
            self.hand.decide(&sim.observe(), None).unwrap();
            if self.hand.ranked().is_empty() {
                return [paid + 20., bare + 20.];
            }
            r = sim.result(&self.p.geom, self.hand.ranked()[0])
        }
        unreachable!()
    }
    /// `play` read after every lock: `out[i]` is what `play` gives for `i` more locks. A game that is lost costs 20 rows from there on.
    fn play_out(&mut self, race: &Race, r: &Root, net: &Net, s: u64) -> Vec<f64> {
        let mut sim = Race { rng: s, hole_rng: Some(!s), ..race.clone() };
        let mut dice = Race::new(s ^ 0x5851f42d4c957f2d);
        let (mut r, mut paid) = (*r, 0.);
        let mut out = vec![];
        let lost = |mut out: Vec<f64>, paid: f64, n: usize| {
            out.resize(n + 1, paid + 20.);
            out
        };
        for i in 0..=self.x.locks {
            paid += Self::PACE as f64 - r.dig as u8 as f64;
            let known = sim.holes.len() - r.dig as usize;
            sim.lock(&r);
            paid += self.calm.luck(&sim, known, net, &mut dice);
            if sim.cap >> 60 != 0 && i < self.x.locks {
                return lost(out, paid, self.x.locks);
            }
            out.push(paid + sim.plan(&mut self.p, net, Self::PACE).map_or(20., |x| x.0 as f64));
            if i == self.x.locks {
                return out;
            }
            if let Some((eye, k)) = &mut self.other {
                eye.look(net, k, 0, sim.cap, &sim.q, sim.bag, &sim.holes, false);
                match eye.firsts(sim.bag).first() {
                    Some(x) if x.0 < 19. => r = x.1,
                    _ => return lost(out, paid, self.x.locks),
                }
                continue;
            }
            // A refusal is a mistake in the caller, not a lost game.
            self.hand.decide(&sim.observe(), None).unwrap();
            if self.hand.ranked().is_empty() {
                return lost(out, paid, self.x.locks);
            }
            r = sim.result(&self.p.geom, self.hand.ranked()[0])
        }
        unreachable!()
    }
    /// `play_out` with two ways to price where it stops: by the rows in sight, as `play` does, and with garbage dealt on to nine rows that the look may
    /// use, so that no plan runs out of rows to dig. Then the rows that were in sight.
    fn play_seen(&mut self, race: &Race, r: &Root, net: &Net, s: u64) -> Vec<[f64; 3]> {
        let mut sim = Race { rng: s, hole_rng: Some(!s), ..race.clone() };
        let mut dice = Race::new(s ^ 0x5851f42d4c957f2d);
        let (mut r, mut paid) = (*r, 0.);
        let mut out = vec![];
        let lost = |mut out: Vec<[f64; 3]>, paid: f64, n: usize| {
            out.resize(n + 1, [paid + 20., paid + 20., 9.]);
            out
        };
        for i in 0..=self.x.locks {
            paid += Self::PACE as f64 - r.dig as u8 as f64;
            let known = sim.holes.len() - r.dig as usize;
            sim.lock(&r);
            paid += self.calm.luck(&sim, known, net, &mut dice);
            if sim.cap >> 60 != 0 && i < self.x.locks {
                return lost(out, paid, self.x.locks);
            }
            let seen = paid + sim.plan(&mut self.p, net, Self::PACE).map_or(20., |x| x.0 as f64);
            let mut full = sim.clone();
            full.garbage(9);
            let full = if sim.holes.len() == 9 { seen } else { paid + full.plan(&mut self.p, net, Self::PACE).map_or(20., |x| x.0 as f64) };
            out.push([seen, full, sim.holes.len() as f64]);
            if i == self.x.locks {
                return out;
            }
            if let Some((eye, k)) = &mut self.other {
                eye.look(net, k, 0, sim.cap, &sim.q, sim.bag, &sim.holes, false);
                match eye.firsts(sim.bag).first() {
                    Some(x) if x.0 < 19. => r = x.1,
                    _ => return lost(out, paid, self.x.locks),
                }
                continue;
            }
            // A refusal is a mistake in the caller, not a lost game.
            self.hand.decide(&sim.observe(), None).unwrap();
            if self.hand.ranked().is_empty() {
                return lost(out, paid, self.x.locks);
            }
            r = sim.result(&self.p.geom, self.hand.ranked()[0])
        }
        unreachable!()
    }
    /// Another player's lock in a real game, known by the ordinary board it left and whether it dug, against V2 Wide's own. None when the
    /// board cannot be read. Otherwise whether they agree, how much worse V2 Wide says the other is beforehand (NAN if it never scored it),
    /// and, where they differ, how many rows more it really costs when V2 Wide plays on in `most` fresh futures, with the error of that mean
    /// and the means of the two halves of the futures.
    /// The futures come from `salt`, never from the game.
    pub fn versus(&mut self, net: &Net, o: &crate::decision::Observation, cap: u64, dig: bool, salt: u64) -> Option<[f64; 6]> {
        let mut race = Race::read(o)?;
        // The bag follows from the number of locks; without it V2 Wide refuses every later board.
        race.locks = o.locked as u64;
        self.root.decide(o, None).ok()?;
        let all: Vec<(Root, f64)> = self.root.ranked().iter().zip(self.root.said()).map(|(m, v)| (race.result(&self.p.geom, *m), *v)).collect();
        let own = *all.first()?;
        let is = |r: &Root| (r.cap, r.dig) == (cap, dig);
        if is(&own.0) {
            return Some([1., 0., 0., 0., 0., 0.]);
        }
        let said = all.iter().filter(|x| is(&x.0)).map(|x| x.1 - own.1).fold(f64::NAN, f64::min);
        // The lock itself, from every one the geometry allows: V2 Wide drops some before it scores them.
        let other = all.iter().map(|x| x.0).find(|r| is(r)).or_else(|| {
            race.plan(&mut self.p, net, Self::PACE)?;
            self.p.roots.iter().copied().find(|r| is(r))
        })?;
        let d: Vec<f64> = (0..self.x.most as u64).map(|f| {
            let s = !(salt ^ f).wrapping_mul(0x9fb21c651e98df25);
            self.play(&race, &other, net, s) - self.play(&race, &own.0, net, s)
        }).collect();
        let n = d.len() as f64;
        let m = d.iter().sum::<f64>() / n;
        let half = |x: &[f64]| x.iter().sum::<f64>() / x.len() as f64;
        let (a, b) = d.split_at(d.len() / 2);
        Some([0., said, m, (d.iter().map(|x| (x - m).powi(2)).sum::<f64>() / n / (n - 1.)).sqrt(), half(a), half(b)])
    }
    /// What each of the first locks V2 Wide likes best costs when V2 Wide plays on: its own word and the cost in every one of `most` shared futures.
    fn tried(&mut self, net: &Net, race: &Race, salt: u64) -> Vec<(Root, f64, Vec<f64>)> {
        let said: Vec<(crate::ai::Move, f64)> = self.root.ranked().iter().copied().zip(self.root.said().iter().copied()).collect();
        let mut left: Vec<(Root, f64, Vec<f64>)> = vec![];
        for (m, v) in said.iter().filter(|x| x.1 <= said[0].1 + self.x.gap) {
            let r = race.result(&self.p.geom, *m);
            if left.len() < self.x.fan && r.cap >> 60 == 0 && !left.iter().any(|y| (y.0.cap, y.0.hand, y.0.dig) == (r.cap, r.hand, r.dig)) {
                left.push((r, v - said[0].1, vec![]))
            }
        }
        if left.len() > 1 {
            for f in 0..self.x.most as u64 {
                let s = !(salt ^ f).wrapping_mul(0x9fb21c651e98df25);
                for i in 0..left.len() {
                    // A hopeless lock gets twelve futures only: 0.35 rows and three errors behind V2 Wide's own.
                    if f >= 12 && i > 0 {
                        let d: Vec<f64> = left[i].2.iter().zip(&left[0].2).take(12).map(|(a, b)| a - b).collect();
                        let m = d.iter().sum::<f64>() / 12.;
                        let e = (d.iter().map(|x| (x - m).powi(2)).sum::<f64>() / 11. / 12.).sqrt();
                        if m > 0.35 && m > 3. * e {
                            continue;
                        }
                    }
                    let c = self.play(race, &left[i].0, net, s);
                    left[i].2.push(c)
                }
            }
        }
        left
    }
    /// Which of `tried` a slow player takes. All locks share the futures, and V2 Wide's own is played in every one of them.
    fn sift(&mut self, net: &Net, race: &Race, tried: &[(Root, f64, Vec<f64>)], x: &Slow, salt: u64) -> usize {
        let mut gaps = vec![vec![]; tried.len()];
        let mut now: Vec<(f64, f64)> = tried.iter().enumerate().map(|(i, y)| if i == 0 { (0., 0.) } else { Slow::gap(y.1, &[]) }).collect();
        let mut live: Vec<usize> = (1..tried.len()).collect();
        let mut f = 0;
        while !live.is_empty() && f < x.most as u64 {
            for _ in 0..x.step {
                let s = !(salt ^ f).wrapping_mul(0x9fb21c651e98df25);
                let own = self.play(race, &tried[0].0, net, s);
                for &i in &live {
                    let c = self.play(race, &tried[i].0, net, s);
                    gaps[i].push(c - own)
                }
                self.count[0] += 1 + live.len() as u64;
                f += 1
            }
            for &i in &live {
                now[i] = Slow::gap(tried[i].1, &gaps[i])
            }
            let best = live.iter().copied().chain(Some(0)).min_by(|&a, &b| now[a].0.total_cmp(&now[b].0)).unwrap();
            let far = |i: usize| now[i].0 - now[best].0 > x.sure * now[i].1.hypot(now[best].1);
            live.retain(|&i| i == best || !far(i));
            if best > 0 && live.len() == 1 && far(0) {
                break;
            }
        }
        live.into_iter().chain(Some(0)).min_by(|&a, &b| now[a].0.total_cmp(&now[b].0)).unwrap()
    }
    /// The first lock in a real game, from what a player may see: the futures are numbered by the board and the queue. None leaves the
    /// lock to V2 Wide, as when the board does not fit six rows.
    pub fn first(&mut self, net: &Net, o: &crate::decision::Observation) -> Option<crate::decision::Decision> {
        let mut race = Race::read(o)?;
        race.locks = o.locked as u64;
        self.root.decide(o, None).ok()?;
        let said: Vec<(crate::ai::Move, f64)> = self.root.ranked().iter().copied().zip(self.root.said().iter().copied()).collect();
        let best = said.first()?.1;
        let mut left: Vec<(Root, f64)> = vec![];
        for (m, v) in said.into_iter().filter(|x| x.1 <= best + self.x.gap) {
            let r = race.result(&self.p.geom, m);
            // Two ways to the same board are one lock.
            if left.len() < self.x.fan && r.cap >> 60 == 0 && !left.iter().any(|y| (y.0.cap, y.0.hand, y.0.dig) == (r.cap, r.hand, r.dig)) {
                left.push((r, v * self.x.trust))
            }
        }
        let own = left.first()?.0;
        let q = race.q.iter().fold(o.remaining as u64, |x, &p| x * 7 + p as u64);
        let salt = race.cap.wrapping_mul(0x9e3779b97f4a7c15) ^ q.wrapping_mul(0xd1342543de82ef95);
        let mut f = 0;
        while left.len() > 1 && f < self.x.most {
            let s = !(salt ^ f as u64).wrapping_mul(0x9fb21c651e98df25);
            for y in &mut left {
                y.1 += self.play(&race, &y.0, net, s)
            }
            self.count[0] += left.len() as u64;
            f += 1;
            if f % 2 == 0 {
                // The difference of two locks in one future is off by 0.4 rows.
                let far = self.x.sure * 0.4 * (f as f64).sqrt();
                let low = left.iter().map(|y| y.1).fold(f64::MAX, f64::min);
                left.retain(|y| y.1 <= low + far)
            }
        }
        let r = left.iter().min_by(|a, b| a.1.total_cmp(&b.1))?.0;
        self.count[1] += (r.mv != own.mv) as u64;
        self.count[2] += 1;
        self.root.realize(o, r.mv)
    }
}
/// One measured board of `strange_walk`: locks since the walk began, rows dug and the same with the luck taken off, the board, and the first locks, V2 Wide's own first; `pick` is the walker's, if known.
pub struct Strange { pub locks: u64, pub dug: f64, pub fair: f64, pub cap: u64, pub hand: u8, pub holes: Vec<u32>, pub pick: Option<usize>, pub tried: Vec<(u64, u8, bool, f64, Vec<f64>)> }
/// V2 Wide 48 Net asked about boards that others came to: its own next lock and up to five others within a row of it, each played on by V2 Wide through the same `futures`, luck taken off, as `headroom` does.
pub struct Judge { e: Elder, futures: u64 }
impl Judge {
    const TRIAL: Trial2 = Trial2 { worlds: 4, lean: 1, value: (64, 32), most: 0, locks: 8, fan: 6, gap: 1., trust: 0., sure: 2.5 };
    /// The narrowing beam of #246 and #245.
    fn fast() -> crate::ai::kite::Knobs { crate::ai::kite::Knobs { worlds: 1, refine: 24, narrow: (768, 192), funnel: 48, ..Default::default() } }
    pub fn new(net: &std::sync::Arc<Net>, quick: &crate::ai::Quick, futures: u64) -> Self {
        let mut e = Elder::new(net, &Self::TRIAL);
        e.root.set_knobs(crate::ai::kite::Knobs { worlds: 4, ..Self::fast() });
        e.hand.set_knobs(Self::fast());
        e.hurry(quick);
        Self { e, futures }
    }
    /// Play on for `locks` locks in place of eight before the network's word.
    pub fn longer(mut self, locks: usize) -> Self {
        self.e.x.locks = locks;
        self
    }
    /// `pick`, the lock the other player took, is played in every future too.
    fn ask(&mut self, net: &Net, race: &Race, pick: impl Fn(&[(Root, f64)]) -> Option<Root>, salt: u64) -> Option<(Option<usize>, Vec<(Root, f64, Vec<f64>)>)> {
        let e = &mut self.e;
        if e.root.decide(&race.observe(), None).is_err() || e.root.ranked().is_empty() {
            return None;
        }
        let said: Vec<(Root, f64)> = e.root.ranked().iter().zip(e.root.said()).map(|(m, v)| (race.result(&e.p.geom, *m), v - e.root.said()[0])).collect();
        let mut tried = e.tried(net, race, 0);
        let at = pick(&said).map(|p| {
            let same = |x: &Root| (x.cap, x.hand, x.dig) == (p.cap, p.hand, p.dig);
            tried.iter().position(|x| same(&x.0)).unwrap_or_else(|| {
                // More than a row behind, not among the first six, or (9) dropped by V2 Wide.
                tried.push((p, said.iter().find(|x| same(&x.0)).map_or(9., |x| x.1), vec![]));
                tried.len() - 1
            })
        });
        if tried.len() > 1 {
            for f in 0..self.futures {
                for i in 0..tried.len() {
                    // A hopeless lock gets twelve futures only: 0.35 rows and three errors behind V2 Wide's own.
                    if f >= 12 && i > 0 && Some(i) != at {
                        let d: Vec<f64> = tried[i].2.iter().zip(&tried[0].2).take(12).map(|(a, b)| a - b).collect();
                        let m = d.iter().sum::<f64>() / 12.;
                        if m > 0.35 && m > 3. * (d.iter().map(|x| (x - m).powi(2)).sum::<f64>() / 11. / 12.).sqrt() {
                            continue;
                        }
                    }
                    let c = e.play(race, &tried[i].0.clone(), net, !(salt ^ f).wrapping_mul(0x9fb21c651e98df25));
                    tried[i].2.push(c)
                }
            }
        }
        Some((at, tried))
    }
    fn strange(race: &Race, (locks, dug, fair): (u64, f64, f64), (pick, tried): (Option<usize>, Vec<(Root, f64, Vec<f64>)>)) -> Strange {
        Strange { locks, dug, fair, cap: race.cap, hand: race.q[0] as u8, holes: race.holes.iter().map(|h| h.trailing_zeros()).collect(), pick, tried: tried.into_iter().map(|x| (x.0.cap, x.0.hand as u8, x.0.dig, x.1, x.2)).collect() }
    }
    /// What a board far from the end costs, in rows: V2 Wide takes the next lock, its hand the eight after it, then the network's word. The same with the luck left in.
    pub fn price(&mut self, net: &Net, o: &crate::decision::Observation, salt: u64) -> Option<Vec<[f64; 2]>> {
        let mut race = Race::read(o)?;
        race.locks = o.locked as u64;
        let e = &mut self.e;
        e.root.decide(&race.observe(), None).ok()?;
        let r = race.result(&e.p.geom, *e.root.ranked().first()?);
        Some((0..self.futures).map(|f| e.play_two(&race, &r, net, !(salt ^ f).wrapping_mul(0x9fb21c651e98df25))).collect())
    }
    /// A board of a recorded game, and the ordinary board and dig that its player made of it.
    pub fn board(&mut self, net: &Net, o: &crate::decision::Observation, (cap, dig): (u64, bool), salt: u64) -> Option<Strange> {
        let mut race = Race::read(o)?;
        // The bag follows from the number of locks.
        race.locks = o.locked as u64;
        let found = self.ask(net, &race, |said| said.iter().find(|x| (x.0.cap, x.0.dig) == (cap, dig)).map(|x| x.0), salt)?;
        Some(Self::strange(&race, (0, 0., 0.), found))
    }
}
/// V2 Wide 48 Net walks endless garbage with a taste for some boards all along its plans, and `Judge` is asked about V2 Wide without that taste on the boards it comes to. No future touches the walk.
pub fn strange_walk(net: &std::sync::Arc<Net>, quick: &crate::ai::Quick, taste: (crate::ai::kite::Taste, f32), seed: u64, (skip, every): (u64, u64), boards: usize, futures: u64, mut emit: impl FnMut(u64, Strange) -> bool) -> bool {
    let (mut judge, mut walker) = (Judge::new(net, quick, futures), Elder::new(net, &Judge::TRIAL));
    // More ends to choose from by taste.
    walker.root.set_knobs(crate::ai::kite::Knobs { worlds: 4, refine: 192, funnel: 0, taste: Some(taste), ..Judge::fast() });
    walker.hurry(quick);
    let (mut race, mut luck) = (Race::new(seed), Race::new(seed ^ 0x14057b7ef767814f));
    let (mut t, mut n, mut locks, mut dug, mut fair, mut dropped) = (0, 0, 0, 0., 0., 0);
    while n < boards {
        t += 1;
        let mut seen = race.observe();
        if matches!(taste.0, crate::ai::kite::Taste::Nine) {
            seen.remaining = seen.garbage_rows;
            // Whole bags later, or the counters would not fit.
            seen.locked += 56
        }
        if walker.root.decide(&seen, None).is_err() || walker.root.ranked().is_empty() {
            dropped += 1;
            assert!(dropped < 100, "no lock on {dropped} boards");
            race.reset();
            continue;
        }
        let pick = race.result(&walker.p.geom, walker.root.ranked()[0]);
        if t > skip && t % every == 0 {
            if let Some(found) = judge.ask(net, &race, |_| Some(pick), (seed ^ t << 40).wrapping_mul(0xd1342543de82ef95)) {
                n += 1;
                if !emit(t, Judge::strange(&race, (locks, dug, fair), found)) {
                    return false;
                }
            }
        }
        let known = race.holes.len() - pick.dig as usize;
        race.lock(&pick);
        if t > skip {
            locks += 1;
            dug += pick.dig as u8 as f64;
            fair += pick.dig as u8 as f64 - if race.cap >> 60 == 0 { walker.calm.luck(&race, known, net, &mut luck) } else { 0. }
        }
    }
    true
}
