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
    path: Vec<Move>,
    /// Ordinary rows, Hold, rows dug and rows shown after each lock but the last.
    pub states: Vec<(u64, u8, usize, usize)>,
    /// Rows charged up to each lock.
    pub paid: Vec<f32>,
    pub boards: u64,
}
/// Values of the locks that follow a public position, by the one piece not seen yet.
pub struct Eye {
    p: Planner,
    roots: Vec<Root>,
    plans: Vec<[f32; 7]>,
    ends: Vec<Pos>,
    /// The leaf behind the best plan for each last piece, without lookahead past it.
    tips: [(f32, Leaf); 7],
    /// Sums of `exp(-cost / soft)` over the plans of the last look.
    many: [f32; 7],
    soft: [f32; 2],
    cap: f32,
}
impl Eye {
    pub fn new(width: usize) -> Self {
        Self { p: Planner::new(width, 0), roots: vec![], plans: vec![], ends: vec![], tips: Default::default(), many: [0.; 7], soft: [0.; 2], cap: 0. }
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
            while !last && far.len() < holes.len() + k.ahead {
                let x = 1 << ((r.roll(18) + 1) / 2);
                if far.last() != Some(&x) {
                    far.push(x)
                }
            }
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
        for &(v, a, hand, dig) in top.iter().filter(|x| x.0 < f32::MAX) {
            let v = v + self.recall(net, a, hand, bag, &rest[dig..]);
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
    search_with(net, tape, k, &mut Eye::new(k.eye.max(1)), None)
}
/// `eye` sets the prices. With `rank`, that one ranks the boards instead.
pub fn search_with(net: &Net, tape: &Tape, k: &Knobs, eye: &mut Eye, mut rank: Option<&mut Eye>) -> Option<Found> {
    let total = tape.holes.len();
    let stay = Move { pos: 0, rot: 0, piece: 0, swap: false };
    let mut layer = vec![At { cap: 0, hand: tape.pieces[0], digs: 0, seen: total.min(9) as u8, paid: 0., score: 0., from: 0, mv: stay }];
    let mut trail: Vec<Vec<(u32, Move, f32, (u64, u8, usize, usize))>> = vec![];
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
                let eye = match &mut rank { Some(r) => &mut **r, None => &mut *eye };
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
                let at = (y.cap, y.hand, y.digs as usize, y.seen as usize);
                let (luck, mut got) = eye.price(net, k, tape, t + 1, at, before);
                y.paid += k.fee[0] * luck[0] + k.fee[1] * luck[1];
                if let Some(r) = &mut rank {
                    got = r.view(net, k, tape, t + 1, at)
                }
                y.score = (t + 1) as f32 * k.pace + y.paid - y.digs as f32 + k.trust * got;
                plans.push(match &rank { Some(r) => r.kids(tape.pieces[t + 7]), None => eye.kids(tape.pieces[t + 7]) });
            }
        }
        trail.push(next.iter().map(|x| (x.from, x.mv, x.paid, (x.cap, x.hand, x.digs as usize, x.seen as usize))).collect());
        layer = next;
        if layer.is_empty() {
            break;
        }
    }
    let (cost, locks, mut at, mv) = best?;
    let mut path = vec![mv];
    let mut paid = vec![];
    let mut states = vec![];
    for row in trail[..locks - 1].iter().rev() {
        let (from, mv, sum, state) = row[at as usize];
        states.push(state);
        path.push(mv);
        paid.push(sum);
        at = from;
    }
    path.reverse();
    paid.reverse();
    states.reverse();
    Some(Found { locks, fair: cost / k.pace, path, states, paid, boards })
}

impl Found {
    /// The inputs for lock `i` of the path, so that the real game can check it.
    pub fn inputs(&self, i: usize, engine: &mut crate::decision::Engine, o: &crate::decision::Observation) -> Option<crate::decision::Decision> {
        let mv = self.path[i];
        engine.realize(o, Move { swap: mv.swap == o.hold.is_some(), ..mv })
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

/// Slots of the memory for the second part of a net, a power of two.
const SLOTS: usize = 1 << 25;
thread_local! {
    static KEPT: std::cell::RefCell<Vec<[u64; 2]>> = std::cell::RefCell::new(vec![]);
}
impl Planner {
    /// `Net::extra`, kept from earlier looks. One thread may only ever ask one net.
    fn recall(&self, net: &Net, a: u64, hand: u8, bag: u8, h: &[u64]) -> f32 {
        let mut far = bag as u64;
        for i in 0..4 {
            far = far << 4 | h.get(i).filter(|x| **x != 0).map_or(10, |x| x.trailing_zeros() as u64)
        }
        let near = a << 3 | hand as u64;
        let i = ((near ^ far.wrapping_mul(0x9fb21c651e98df25)).wrapping_mul(0xd1342543de82ef95) >> 24) as usize % SLOTS;
        KEPT.with(|kept| {
            let kept = &mut *kept.borrow_mut();
            if kept.is_empty() {
                // No board has sixty filled cells, so this key never occurs.
                kept.resize(SLOTS, [u64::MAX; 2])
            }
            let [x, y] = kept[i];
            if x == near && y >> 32 == far {
                return f32::from_bits(y as u32);
            }
            let v = net.extra(a, hand, bag, h);
            kept[i] = [near, far << 32 | v.to_bits() as u64];
            v
        })
    }
}
/// The lookup values of `flux.txt`, in thousandths of a row.
pub type Table = [i16; SIZE];
pub const ENTRIES: usize = SIZE;
impl Eye {
    /// A judge that uses these lookup values.
    pub fn with(width: usize, table: &Table) -> Self {
        let mut eye = Self::new(width);
        eye.set(table);
        eye
    }
    pub fn set(&mut self, table: &Table) {
        self.p.geom.weights = *table
    }
    pub fn table(&self) -> Table {
        self.p.geom.weights
    }
    /// Cost to go of a public position whose last piece is out, without any price.
    fn view(&mut self, net: &Net, k: &Knobs, tape: &Tape, t: usize, (cap, hand, d, now): (u64, u8, usize, usize)) -> f32 {
        let mut six = vec![hand];
        six.extend(&tape.pieces[t + 1..t + 6]);
        let bag = tape.bag(t + 6);
        self.look(net, k, (t as u64 + 1).wrapping_mul(0xd1342543de82ef95), cap, &six, bag, &tape.holes[d..now], now == tape.holes.len());
        self.read(bag).0[tape.pieces[t + 6] as usize]
    }
    /// Pieces of a path under the prices of this judge.
    pub fn fair(&mut self, net: &Net, k: &Knobs, tape: &Tape, x: &Found) -> f32 {
        let mut before = tape.holes.len().min(9);
        let mut paid = 0.;
        for (t, &at) in x.states.iter().enumerate() {
            let luck = self.price(net, k, tape, t + 1, at, before).0;
            paid += k.fee[0] * luck[0] + k.fee[1] * luck[1];
            before = at.3
        }
        x.locks as f32 + paid / k.pace
    }
    /// Values of the last look for every unseen piece and the leaf behind each.
    fn leaves(&self, bag: u8) -> Vec<(f32, Option<Leaf>)> {
        let mut out: Vec<(f32, Option<Leaf>)> = (0..7).filter(|p| bag >> p & 1 != 0).map(|p| {
            let best = self.plans.iter().map(|x| x[p]).fold(20., f32::min);
            let (v, leaf) = self.tips[p];
            (best, if v <= best { Some(leaf) } else { None })
        }).collect();
        clip(self.cap, &mut out);
        out
    }
    /// Pieces of a path as `fair` gives them, and their slope in every lookup value.
    /// Only for a judge that averages one piece.
    pub fn slope(&mut self, net: &Net, k: &Knobs, tape: &Tape, x: &Found, grad: &mut [f64]) -> f32 {
        assert!(k.worlds == 0 && k.ahead <= 1 && k.soft == [0.; 2] && k.fee == [1.; 2]);
        let total = tape.holes.len();
        let mut before = total.min(9);
        let mut paid = 0f64;
        let mut put = |value: f32, leaf: &Option<Leaf>, w: f32| {
            paid += (w * value) as f64;
            if let Some(l) = leaf {
                features(l.cap, l.hand, &l.holes, |i| grad[i] += (w / k.pace / 1000.) as f64);
            }
        };
        for (t, &(cap, hand, d, now)) in x.states.iter().enumerate() {
            let t = t + 1;
            let mut six = vec![hand];
            six.extend(&tape.pieces[t + 1..t + 6]);
            let bag = tape.bag(t + 6);
            let n = bag.count_ones() as f32;
            for j in before..now {
                if j - d >= k.deep {
                    break;
                }
                let mut h = tape.holes[d..=j].to_vec();
                let real = tape.holes[j].trailing_zeros() as usize;
                let w = odds(tape.holes[j - 1]);
                // Outcome by outcome: its mean, then what that mean is made of.
                let mut all: Vec<(f32, Option<usize>)> = vec![];
                let mut parts = vec![];
                let cols: Vec<usize> = (0..10).filter(|&c| w[c] > 0.).collect();
                for &c in &cols {
                    h[j - d] = 1 << c;
                    self.look(net, k, 0, cap, &six, bag, &h, j + 1 == total);
                    let v = self.leaves(bag);
                    all.push((v.iter().map(|x| x.0).sum::<f32>() / n, Some(all.len())));
                    parts.push(v)
                }
                let raw: Vec<f32> = all.iter().map(|x| x.0).collect();
                clip(k.cap, &mut all);
                for (&c, (v, from)) in cols.iter().zip(&all) {
                    let g = w[c] - (c == real) as u8 as f32;
                    let from = from.unwrap();
                    put(v - raw[from], &None, g);
                    for (y, leaf) in &parts[from] {
                        put(*y, leaf, g / n)
                    }
                }
            }
            self.look(net, k, 0, cap, &six, bag, &tape.holes[d..now], now == total);
            let real = tape.pieces[t + 6] as usize;
            for (p, (v, leaf)) in (0..7).filter(|p| bag >> p & 1 != 0).zip(self.leaves(bag)) {
                put(v, &leaf, 1. / n - (p == real) as u8 as f32)
            }
            before = now
        }
        x.locks as f32 + paid as f32 / k.pace
    }
    /// The largest mean, over all outcomes with their chances, of the price of any one reveal
    /// on the path. It must be zero up to rounding.
    pub fn bias(&mut self, net: &Net, k: &Knobs, tape: &Tape, x: &Found) -> f32 {
        let mut before = tape.holes.len().min(9);
        let mut worst = 0f32;
        for (t, &at) in x.states.iter().enumerate() {
            let t = t + 1;
            let bag = tape.bag(t + 6);
            let mut other = Tape { pieces: tape.pieces.clone(), holes: tape.holes.clone() };
            let mut sum = 0.;
            for p in (0..7u8).filter(|p| bag >> p & 1 != 0) {
                other.pieces[t + 6] = p;
                sum += self.price(net, k, &other, t, at, before).0[0] / bag.count_ones() as f32
            }
            worst = worst.max(sum.abs());
            // Only the last new row varies: the ones before it are public by then.
            if at.3 > before {
                other.pieces[t + 6] = tape.pieces[t + 6];
                let w = odds(tape.holes[at.3 - 2]);
                let mut sum = 0.;
                for c in (0..10).filter(|&c| w[c] > 0.) {
                    other.holes[at.3 - 1] = 1 << c;
                    sum += w[c] * self.price(net, k, &other, t, at, at.3 - 1).0[1]
                }
                worst = worst.max(sum.abs())
            }
            before = at.3
        }
        worst
    }
}
/// Keeps values within `cap` rows of their median. What a clipped one is made of is then the median's.
fn clip<T: Clone>(cap: f32, v: &mut [(f32, T)]) {
    if cap > 0. {
        let mut o: Vec<usize> = (0..v.len()).collect();
        o.sort_by(|&a, &b| v[a].0.total_cmp(&v[b].0));
        let mid = v[o[(o.len() - 1) / 2]].clone();
        for x in v {
            if (x.0 - mid.0).abs() > cap {
                *x = (mid.0 + cap * (x.0 - mid.0).signum(), mid.1.clone())
            }
        }
    }
}
