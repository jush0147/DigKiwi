//! Prefix sharing for a finite lock budget. The planner has no access to
//! Stacker, the environment RNG, game IDs or the benchmark's draw stream.
#[cfg(feature = "convert-study")]
mod convert;
#[cfg(feature = "convert-study")]
mod reach;
#[cfg(feature = "pivotal-study")]
mod pivotal;
#[cfg(feature = "slack-study")]
mod shield;
#[cfg(feature = "tail-study")]
pub mod tail;
use super::*;
use crate::ai::fast::FastPlaceGen;
#[cfg(feature = "slack-study")]
use crate::decision::Strategy;
use crate::{ai::FastAI, Input};

#[derive(Clone, Copy, Default)]
struct Item {
    roots: u128,
    cap: u64,
    cost: i32,
    hand: u8,
    d: u8,
    /// What the taste of `Knobs::taste` has added to `cost` on the way.
    #[cfg(feature = "exit-study")]
    liking: i32,
}

// A bit identifies a first placement, not a continuation. All states
// at the same depth see the same next piece. Equal (cap, hand, digs)
// therefore have the same suffix problem in one sampled world.
struct Scratch {
    buf: Vec<Item>,
    table: Vec<usize>,
    nodes: usize,
    #[cfg(feature = "exit-study")]
    taste: Option<(Taste, f32)>,
}
impl Scratch {
    fn layer(
        &mut self,
        geom: &Search,
        layer: &[Item],
        dst: &mut Vec<Item>,
        h: &[u64; 20],
        c: u8,
        rem: usize,
        depth: usize,
        w: usize,
        first: &mut Vec<Move>,
        held: bool,
        final_layer: bool,
    ) {
        self.buf.clear();
        let mut bound = i32::MAX;
        for parent in layer {
            let a = parent.cap;
            let d = parent.d as usize;
            let old = parent.hand;
            for (piece, hand, swap) in [(old, c, true), (c, old, false)] {
                if !swap && c == old {
                    continue;
                }
                let p = &geom.shapes[piece as usize];
                let land = p.landings(a, h[d]);
                for (shape, &bits) in p.forms.iter().zip(land.iter()) {
                    let mut spots = bits;
                    while spots != 0 {
                        let i = spots.trailing_zeros();
                        spots &= spots - 1;
                        let (placed, dd) = if i < 10 {
                            (a | ((shape.mask >> 10) << i), d + 1)
                        } else {
                            (a | (shape.mask << (i - 10)), d)
                        };
                        self.nodes += 1;
                        let cap = sift(placed);
                        #[cfg(feature = "exit-study")]
                        let mut liking = 0;
                        let cost = if dd == rem {
                            GOAL
                        } else {
                            #[cfg(feature = "v2-eval-study")]
                            let base_pred = if rem > 12 {
                                let w_ref = geom
                                    .v2_weights
                                    .as_deref()
                                    .unwrap_or(&geom.weights);
                                let extra_delta = if let Some(ref extra) = geom.v2_extra {
                                    v2_eval::predict_extra_only(cap, hand, &h[dd..], extra)
                                } else if final_layer {
                                    if let Some(ref delta) = geom.v2_delta {
                                        (v2_eval::predict_v2_residual(cap, hand, &h[dd..], delta)
                                            * geom.v2_scale_pct)
                                            / 100
                                    } else {
                                        0
                                    }
                                } else {
                                    0
                                };
                                predict(cap, hand, &h[dd..], w_ref) + extra_delta
                            } else {
                                predict(cap, hand, &h[dd..], &geom.weights)
                            };
                            #[cfg(not(feature = "v2-eval-study"))]
                            let base_pred = predict(cap, hand, &h[dd..], &geom.weights);
                            let penalty = base_pred
                                + 50 * (cap >> 30).count_ones() as i32
                                + 5 * cap.count_ones() as i32;
                            #[cfg(feature = "exit-study")]
                            let penalty = match self.taste {
                                Some((taste, pull)) => {
                                    liking = parent.liking + (1000. * pull * taste.of(cap)) as i32;
                                    penalty + liking
                                }
                                None => penalty,
                            };
                            let factor = if final_layer { 1000 } else { 920 };
                            let tail = match rem - dd {
                                1 => 24,
                                2 => 16,
                                3 => 8,
                                _ => 0,
                            };
                            let cost = penalty - factor * dd as i32 - tail * cap.count_ones() as i32;
                            #[cfg(feature = "exit-study")]
                            let cost = match &geom.exit {
                                // As the shipped player: a board more than a row behind is dropped before the slow tables are read (#110).
                                Some((_, bag)) if geom.quick.is_some() => {
                                    let cost = cost + (factor - 1000) * dd as i32;
                                    if cost > bound.saturating_add(1000) {
                                        continue;
                                    }
                                    let fade = ((rem - dd).min(10) as i64) * 100;
                                    cost + geom.quick.as_ref().unwrap().0.value_milli(cap, hand, *bag, &h[dd..dd + 4], fade)
                                }
                                // Trained without an end in sight, so fade out near it.
                                Some((net, bag)) => {
                                    let fade = ((rem - dd) as f32 / 10.).min(1.);
                                    let v = net.residual(cap, hand, *bag, &h[dd..dd + 4]);
                                    cost + (factor - 1000) * dd as i32 + (1000. * fade * v) as i32
                                }
                                None => cost,
                            };
                            cost
                        };
                        if cost > bound {
                            continue;
                        }
                        let roots = if depth == 1 {
                            if first.len() == 128 {
                                continue;
                            }
                            let bit = 1 << first.len();
                            first.push(Move {
                                pos: i as i8 - 10,
                                piece,
                                rot: shape.rot,
                                swap: swap == held,
                            });
                            bit
                        } else {
                            parent.roots
                        };
                        self.buf.push(Item {
                            cap,
                            d: dd as u8,
                            hand,
                            cost,
                            roots,
                            #[cfg(feature = "exit-study")]
                            liking,
                        });
                        #[cfg(feature = "exit-study")]
                        let full = if geom.quick.is_some() { w * 2 + w / 2 } else { w * 4 };
                        #[cfg(not(feature = "exit-study"))]
                        let full = w * 4;
                        if self.buf.len() >= full && depth != 1 {
                            self.buf.select_nth_unstable_by_key(w * 2, |x| x.cost);
                            bound = self.buf[w * 2].cost;
                            self.buf.truncate(w * 2);
                        }
                    }
                }
            }
        }
        self.buf.sort_unstable_by_key(|x| x.cost);
        dst.clear();
        // Retain the union of first moves reaching the same position.
        // Check the full state, including number of holes consumed.
        let mut cutoff = i32::MAX;
        for x in &self.buf {
            if x.cost > cutoff {
                break;
            }
            let hash = (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
            let slot = &mut self.table[(hash >> 50) as usize];
            if let Some(y) = dst.get_mut(*slot) {
                if y.cap == x.cap && y.hand == x.hand && y.d == x.d {
                    y.roots |= x.roots;
                    continue;
                }
            }
            if dst.len() < w {
                *slot = dst.len();
                dst.push(*x);
                if dst.len() == w || x.cost == GOAL {
                    cutoff = x.cost
                }
            }
        }
        for x in dst.iter() {
            let hash = (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
            self.table[(hash >> 50) as usize] = usize::MAX;
        }
    }
}

/// Offline study only: what a study may change about the sampled vote. Zero or one is stock.
#[cfg(feature = "exit-study")]
#[derive(Clone, Copy, Debug)]
pub struct Knobs {
    /// Times as many sampled worlds.
    pub worlds: usize,
    /// Times as wide beams, before and after the reveal.
    pub beams: usize,
    /// More locks looked ahead while more than twelve rows remain.
    pub deeper: usize,
    /// A continuation this far behind the best of its world, in thousandths of a row, gets no credit.
    pub margin: i32,
    /// Weigh worlds so that every first unseen piece counts the same.
    pub even: bool,
    /// Other dice for the sampled worlds.
    pub salt: u64,
    /// Best final boards of each world that the second part of a large net scores again.
    /// The others get no credit.
    pub refine: usize,
    /// Beams of just this width before and after the reveal while more than twelve rows remain. Zeros keep the usual ones.
    pub narrow: (usize, usize),
    /// Let the beam of each future narrow evenly to this width at its last lock while more than twelve rows remain (Neon's funnel, #246). Zero: no.
    pub funnel: usize,
    /// The end of the game as the shipped V2 Wide 48 Net has searched it since #233: 48 futures and beams of 768 in the last twelve rows.
    pub light: bool,
    /// Step twelve of study #212, while at least eighteen rows remain and Hold is taken: 96 futures in Neon's funnel (#246), and among the locks within a
    /// row of its best the one that its own futures find cheapest in lucky games. The tilt, and for locks said less than 0.1, less than 0.4 and more rows
    /// behind: the weights of the word, of one, of the mean of the futures and of their price.
    pub soft: Option<(f64, [[f64; 4]; 3])>,
    /// A liking for some boards on the way through every plan, in rows a lock and unit: study of boards V2 Wide would not come to by itself. Offline only.
    pub taste: Option<(Taste, f32)>,
}
#[cfg(feature = "exit-study")]
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Taste { Plain, Tall, Low, Left, Rough, Smooth, Buried, Edges, Middle, Nine }
#[cfg(feature = "exit-study")]
impl Taste {
    pub const ALL: [Taste; 10] = [Taste::Plain, Taste::Tall, Taste::Low, Taste::Left, Taste::Rough, Taste::Smooth, Taste::Buried, Taste::Edges, Taste::Middle, Taste::Nine];
    /// What it dislikes about a board of ordinary cells, six rows of ten.
    pub fn of(self, cap: u64) -> f32 {
        let col = |c: usize| (0..6).filter(move |r| cap >> (10 * r + c) & 1 != 0);
        let top = |c: usize| col(c).max().map_or(0., |r| r as f32 + 1.);
        let n = |c: usize| col(c).count() as f32;
        let all = |f: &dyn Fn(usize) -> f32| (0..10).map(f).sum::<f32>();
        let steps = || (0..9).map(|c| (top(c) - top(c + 1)).abs()).sum::<f32>();
        match self {
            // Nine: no taste for boards. `strange_walk` tells it that the garbage in sight is all there is.
            Taste::Plain | Taste::Nine => 0.,
            Taste::Tall => -(cap.count_ones() as f32) / 10.,
            Taste::Low => cap.count_ones() as f32 / 10.,
            Taste::Left => all(&|c| n(c) * (c as f32 - 4.5)) / 10.,
            Taste::Rough => -steps() / 10.,
            Taste::Smooth => steps() / 10.,
            Taste::Buried => -all(&|c| top(c) - n(c)) / 10.,
            Taste::Edges => -all(&|c| n(c) * ((c as f32 - 4.5).abs() - 2.5)) / 10.,
            Taste::Middle => all(&|c| n(c) * ((c as f32 - 4.5).abs() - 2.5)) / 10.,
        }
    }
}
#[cfg(feature = "exit-study")]
impl Default for Knobs {
    fn default() -> Self {
        let get = |name| std::env::var(name).ok().and_then(|x: String| x.parse::<usize>().ok());
        Self { worlds: get("WORLDS").unwrap_or(1), beams: 1, deeper: 0, margin: 1100, even: get("EVEN") == Some(1), salt: 0, refine: 0, narrow: (0, 0), funnel: 0, light: false, soft: None, taste: None }
    }
}

/// Where the best plan of one imagined future ends: see `Pilot::apart`.
#[cfg(feature = "exit-study")]
#[derive(Clone, Debug)]
pub(crate) struct End {
    pub cost: i32,
    pub cap: u64,
    pub hand: u8,
    pub digs: u8,
    pub bag: u8,
    /// The garbage left in that future, from the lowest row up to the twentieth.
    pub holes: Vec<u64>,
}

/// `Knobs::soft` from its tilt and twelve numbers with commas between them.
#[cfg(feature = "exit-study")]
pub fn soft(tilt: &str, rule: &str) -> (f64, [[f64; 4]; 3]) {
    let v: Vec<f64> = rule.split(',').map(|x| x.parse().unwrap()).collect();
    assert_eq!(v.len(), 12);
    (tilt.parse().unwrap(), std::array::from_fn(|c| std::array::from_fn(|i| v[4 * c + i])))
}

#[cfg(feature = "exit-study")]
/// Which of the locks `order`, best first, is best in lucky games by the rule `soft`. `said` goes with `order`; `wishes` holds, for every future, the cost
/// of every lock in thousandths of a row.
fn lucky((tilt, rule): &(f64, [[f64; 4]; 3]), order: &[usize], said: &[f64], wishes: &[Vec<i32>]) -> usize {
    let n = wishes.len() as f64;
    // The mean of a lock's futures, and their price: -ln(mean of exp(-tilt * rows)) / tilt.
    let of = |i: usize| {
        let mean = wishes.iter().map(|w| w[i] as f64).sum::<f64>() / n / 1000.;
        let grown = wishes.iter().map(|w| (-tilt * (w[i] as f64 / 1000. - mean)).exp()).sum::<f64>() / n;
        (mean, mean - grown.ln() / tilt)
    };
    let (mut best, own) = ((0., 0), of(order[0]));
    for (i, (&idx, x)) in order.iter().zip(said).enumerate().skip(1) {
        let gap = x - said[0];
        if gap > 1. {
            break;
        }
        let (r, x) = (&rule[(gap >= 0.1) as usize + (gap >= 0.4) as usize], of(idx));
        let price = r[0] * gap + r[1] + r[2] * (x.0 - own.0) + r[3] * (x.1 - own.1);
        if price < best.0 {
            best = (price, i)
        }
    }
    best.1
}

/// The policy only sees a snapshot, a public context and the lock count.
/// All state retained between calls is scratch space or read-only geometry.
pub struct Pilot {
    #[cfg(feature = "exit-study")]
    solo: Option<super::exit::Planner>,
    #[cfg(feature = "exit-study")]
    pub(crate) knobs: Knobs,
    #[cfg(feature = "exit-study")]
    room: super::net::Room,
    /// First locks of the last sampled vote, best first. Diagnostics only.
    #[cfg(feature = "exit-study")]
    pub(crate) ranked: Vec<Move>,
    /// Their mean loss against the best plan of each world, in rows, all less the margin.
    #[cfg(feature = "exit-study")]
    pub(crate) said: Vec<f64>,
    flux: Search,
    fst: FastShapeTable,
    work: Scratch,
    tilted: bool,
    #[cfg(feature = "slack-study")]
    study: Option<Strategy>,
    #[cfg(feature = "pivotal-study")]
    pub(crate) allocation: [i32; 8],
    #[cfg(feature = "pivotal-audit")]
    pub(crate) alternative: Option<Vec<Input>>,
}
impl Pilot {
    pub fn new(tilted: bool) -> Self {
        let fst = FastShapeTable::jstris_180();
        Self {
            #[cfg(feature = "exit-study")]
            solo: None,
            #[cfg(feature = "exit-study")]
            knobs: Knobs::default(),
            #[cfg(feature = "exit-study")]
            room: Default::default(),
            #[cfg(feature = "exit-study")]
            ranked: vec![],
            #[cfg(feature = "exit-study")]
            said: vec![],
            flux: Search::new(&fst),
            fst,
            tilted,
            #[cfg(feature = "slack-study")]
            study: None,
            #[cfg(feature = "pivotal-study")]
            allocation: [0; 8],
            #[cfg(feature = "pivotal-audit")]
            alternative: None,
            work: Scratch {
                buf: vec![],
                table: vec![usize::MAX; 16384],
                nodes: 0,
                #[cfg(feature = "exit-study")]
                taste: None,
            },
        }
    }
    /// Search as the shipped player does: its fast tables and network in place of the same ones read from files, 64 last boards of every future
    /// scored by the network, and hopeless boards dropped early.
    #[cfg(feature = "exit-study")]
    pub(crate) fn hurry(&mut self, parts: std::sync::Arc<(super::leaf::Leaf, super::net::Net)>) {
        self.flux.quick = Some(parts);
        self.knobs.refine = 64
    }
    /// Add a learned exit value. A solo width replaces sampled futures
    /// with a known-queue search until twelve rows remain.
    #[cfg(feature = "exit-study")]
    pub(crate) fn set_exit(&mut self, net: std::sync::Arc<super::exit::Net>, solo: Option<(usize, usize)>) {
        self.flux.exit = Some((net, 127));
        self.solo = solo.map(|(w, c)| super::exit::Planner::new(w, c));
    }
    #[cfg(feature = "slack-study")]
    pub(crate) fn study(strategy: Strategy) -> Self {
        let mut pilot = Self::new(false);
        #[cfg(feature = "convert-study")]
        if strategy.v2_landings() {
            pilot.flux.enable_v2_landings();
        }
        pilot.study = Some(strategy);
        pilot
    }
    #[cfg(feature = "v2-eval-study")]
    pub(crate) fn set_v2_delta(
        &mut self,
        delta: Box<[i16; v2_eval::V2_TOTAL_SIZE]>,
        scale_pct: i32,
        final_only: bool,
    ) {
        self.flux.set_v2_delta(delta, scale_pct, final_only);
    }
    pub fn decide(
        &mut self,
        ai: &mut FastAI,
        s: &Snapshot,
        ctx: GameContext,
        locks: usize,
    ) -> Option<(FastPlace, Vec<Input>, i32, usize)> {
        if let Some(result) = self.plan(ai, s, ctx, locks) {
            #[cfg(feature = "convert-study")]
            if self.study == Some(Strategy::Convert) {
                return Some(self.convert(ai, s, ctx, locks, result));
            }
            return Some(result);
        }
        // The compact representation can run out of space. Try the original
        // Flux ordering first, then use the full-height placement generator.
        let moves = self.flux.plan(&self.fst, s, ctx, &mut vec![]);
        moves
            .into_iter()
            .find_map(|(m, c)| {
                ai.inputs_for_place(&s.matrix, m)
                    .map(|p| (m, p, c, self.flux.nodes))
            })
            .or_else(|| {
                // Never require an unrealizable compact-board placement.
                let b = FastBoard::from_basic_matrix(&s.matrix, ctx.garbage_rows.unwrap());
                let mut legal = vec![];
                FastPlaceGen::new().generate_for_state(
                    &self.fst,
                    &b,
                    Some(color_to_idx(s.queue[0]) as u8),
                    Some(color_to_idx(s.hold.unwrap_or(s.queue[1])) as u8),
                    &mut legal,
                );
                legal.sort_by_key(|m| {
                    let mut board = b;
                    let (_, dug, _) = board.place_and_sift(
                        &self.fst.shapes[m.color_idx as usize].orients[m.tf.2 as usize],
                        m.norm_i,
                        m.norm_j,
                    );
                    let volume = board.col_heights().iter().map(|h| *h as i32).sum::<i32>();
                    volume + board.rows as i32 * 6 - dug as i32 * 12
                });
                legal.into_iter().find_map(|m| {
                    ai.inputs_for_place(&s.matrix, m)
                        .map(|p| (m, p, 6000, self.flux.nodes))
                })
            })
    }
    fn plan(
        &mut self,
        ai: &mut FastAI,
        s: &Snapshot,
        ctx: GameContext,
        locks: usize,
    ) -> Option<(FastPlace, Vec<Input>, i32, usize)> {
        #[cfg(feature = "exit-study")]
        {
            // Or a board without a plan would leave the list of the one before.
            self.ranked.clear();
            self.said.clear()
        }
        let g = ctx.garbage_rows? as usize;
        let rem = ctx.remaining_garbage? as usize;
        let b = FastBoard::from_basic_matrix(&s.matrix, g as u16);
        if b.rows as usize > g + 6 {
            return None;
        }
        let mut cap = 0;
        for y in (g..b.rows as usize).rev() {
            cap = cap << 10 | (b.data[y] as u64 & ROW)
        }
        let mut holes = [0u64; 20];
        for d in 0..g {
            holes[d] = (!b.data[g - 1 - d]) as u64 & ROW
        }
        assert_eq!(s.queue.len(), 6);
        let mut q = [0u8; 16];
        let mut n = 0;
        for &c in s.hold.iter().chain(s.queue.iter()) {
            q[n] = color_to_idx(c) as u8;
            n += 1
        }
        let mut mask = ctx.next_bag_mask?;
        if mask.count_ones() == 1 {
            q[n] = mask.trailing_zeros() as u8;
            n += 1;
            mask = 127
        }
        // Commit only to this lock. All comparisons use the same sampled
        // suffix for a given world. The executable need not know any test key.
        let left = 161usize.saturating_sub(locks);
        let mut w = 256;
        let mut worlds = 12;
        let mut width = 88;
        let mut horizon = 10;
        const MARGIN: i32 = 1100;
        const PRIOR: i64 = 15;
        if rem <= 12 {
            #[cfg(feature = "exit-study")]
            let light = self.knobs.light;
            #[cfg(not(feature = "exit-study"))]
            let light = false;
            w = w.max(if light { 768 } else { 1152 });
            worlds = worlds.max(if light { 12 } else { 28 });
            width = width.max(192);
            horizon = 12;
        }
        #[cfg(feature = "slack-study")]
        match self.study.map(|strategy| {
            #[cfg(feature = "convert-study")]
            if strategy.v2_landings() {
                return Strategy::Wide;
            }
            strategy
        }) {
            #[cfg(feature = "tail-study")]
            Some(Strategy::Span) => {
                w = w.max(1152);
                width = width.max(384);
            }
            #[cfg(feature = "tail-study")]
            Some(Strategy::Surge) => {
                w = w.max(768);
                width = width.max(256);
            }
            #[cfg(feature = "pivotal-study")]
            Some(Strategy::Blend | Strategy::Pivot | Strategy::Haste) => {
                w = w.max(768);
                width = width.max(256);
            }
            Some(Strategy::Sail) if rem > 12 => {
                worlds = 36;
            }
            Some(Strategy::Wide | Strategy::Tempo) => {
                w = w.max(768);
                width = width.max(256);
            }
            Some(Strategy::Stride) if rem > 12 => {
                w = 512;
                width = 192;
                horizon = 9;
                // Equal representation of each possible first reveal.
                let bucket = mask.count_ones() as usize;
                worlds = 12usize.div_ceil(bucket) * bucket;
            }
            Some(Strategy::Deep) => {
                w = w.max(512);
                width = width.max(128);
                horizon = 14;
            }
            _ => (),
        }
        #[cfg(feature = "exit-study")]
        let Knobs { even, salt, margin, .. } = self.knobs;
        #[cfg(feature = "exit-study")]
        let soft = self.knobs.soft.filter(|_| rem >= 18 && s.hold.is_some());
        #[cfg(not(feature = "exit-study"))]
        let margin = MARGIN;
        #[cfg(feature = "exit-study")]
        {
            worlds *= if soft.is_some() { 8 } else { self.knobs.worlds };
            w *= self.knobs.beams;
            width *= self.knobs.beams;
            if rem > 12 {
                horizon += self.knobs.deeper;
                if self.knobs.narrow.0 > 0 {
                    (w, width) = self.knobs.narrow
                }
            }
        }
        let target = left <= horizon && rem <= left;
        if target {
            horizon = left
        }

        // Every prefix placement can be made without knowing another
        // piece or a hidden hole. The residual hand stays available.
        let shared = (n - 1).min(if g == rem { n } else { g }).min(horizon);
        #[cfg(feature = "exit-study")]
        if let Some(x) = &mut self.flux.exit {
            x.1 = mask;
            let net = x.0.clone();
            if let (Some(planner), true) = (&mut self.solo, rem > 12) {
                let r = planner.root(&net, cap, &q[..n], mask, &holes[..g], s.hold.is_some());
                if let Some((m, cost)) = r {
                    let fp = self.placement(m, g);
                    if let Some(keys) = ai.inputs_for_place(&s.matrix, fp) {
                        return Some((fp, keys, cost, 0));
                    }
                }
            }
        }
        let mut first = Vec::new();
        let mut prefix = vec![Item {
            cap,
            hand: q[0],
            ..Default::default()
        }];
        let mut tmp = vec![];
        self.work.nodes = 0;
        #[cfg(feature = "exit-study")]
        {
            self.work.taste = self.knobs.taste
        }
        for depth in 1..=shared {
            self.work.layer(
                &self.flux,
                &prefix,
                &mut tmp,
                &holes,
                q[depth],
                rem,
                depth,
                w,
                &mut first,
                s.hold.is_some(),
                depth == shared,
            );
            std::mem::swap(&mut prefix, &mut tmp);
            if prefix.first()?.cost == GOAL {
                break;
            }
        }
        let mut scores = [0i64; 128];
        let mut available = 0u128;
        for x in &prefix {
            available |= x.roots
        }
        let mut rng = 0x519633d25dcd4e1u64 ^ cap.wrapping_mul(0x9e3779b97f4a7c15) ^ (rem as u64);
        #[cfg(feature = "exit-study")]
        {
            rng ^= salt
        }
        #[cfg(feature = "pivotal-study")]
        if rem > 18
            && !prefix.is_empty()
            && matches!(
                self.study,
                Some(Strategy::Pivot | Strategy::Blend | Strategy::Haste)
            )
        {
            return self.pivotal(
                ai,
                s,
                cap,
                g,
                rem,
                &prefix,
                &first,
                shared,
                &q[..n],
                mask,
                &holes,
                rng,
            );
        }
        let mut layer = vec![];
        let mut samples = 0;
        let mut finishes = [0i64; 128];
        let mut has_success = false;
        #[cfg(feature = "exit-study")]
        let mut wishes: Vec<Vec<i32>> = vec![];
        let mut outcomes = Vec::with_capacity(worlds);
        if available.count_ones() > 1 && prefix[0].cost != GOAL {
            for i in 0..worlds {
                let mut roll = || {
                    rng ^= rng << 13;
                    rng ^= rng >> 7;
                    rng ^= rng << 17;
                    (rng >> 32) as u32
                };
                let mut m = mask;
                for j in n..=horizon {
                    if m == 0 {
                        m = 127
                    }
                    let mut p = m;
                    let idx = if j == n {
                        i as u32 % m.count_ones()
                    } else {
                        roll() % m.count_ones()
                    };
                    for _ in 0..idx {
                        p &= p - 1
                    }
                    q[j] = p.trailing_zeros() as u8;
                    m ^= 1 << q[j]
                }
                // Jstris rounded ten-column weights, rejecting adjacent repeats.
                for j in g..20 {
                    loop {
                        let x = (roll() % 18 + 1) / 2;
                        let col = 1u64 << x;
                        if holes[j - 1] != col {
                            holes[j] = col;
                            break;
                        }
                    }
                }
                #[cfg(feature = "exit-study")]
                if let Some(x) = &mut self.flux.exit {
                    x.1 = if m == 0 { 127 } else { m }
                }
                layer.clear();
                #[cfg(feature = "exit-study")]
                let width = if soft.is_some() { 192 } else { width };
                layer.extend_from_slice(&prefix[..prefix.len().min(width)]);
                #[cfg(feature = "exit-study")]
                let funnel = if rem > 12 { self.knobs.funnel } else { 0 };
                for depth in shared + 1..=horizon {
                    #[cfg(feature = "exit-study")]
                    let width = if soft.is_some() { [192, 128, 96, 64, 48][(depth - shared - 1).min(4)] } else if funnel == 0 { width } else { width - (width - funnel) * (depth - shared - 1) / (horizon - shared - 1).max(1) };
                    self.work.layer(
                        &self.flux,
                        &layer,
                        &mut tmp,
                        &holes,
                        q[depth],
                        rem,
                        depth,
                        width,
                        &mut first,
                        true,
                        depth == horizon,
                    );
                    if tmp.is_empty() {
                        break;
                    }
                    std::mem::swap(&mut tmp, &mut layer);
                    if layer[0].cost == GOAL {
                        break;
                    }
                    #[cfg(feature = "tail-study")]
                    if depth == horizon
                        && rem > 18
                        && matches!(
                            self.study,
                            Some(
                                Strategy::Mean | Strategy::Lift | Strategy::Crest | Strategy::Surge
                            )
                        )
                    {
                        tail::rerank(
                            &self.flux,
                            &mut layer,
                            &holes,
                            m,
                            self.study == Some(Strategy::Mean),
                        );
                    }
                }
                #[cfg(feature = "exit-study")]
                if let (Some((net, bag)), true) = (&self.flux.exit, self.knobs.refine > 0 && layer[0].cost != GOAL) {
                    layer.truncate(if soft.is_some() { 24 } else { self.knobs.refine });
                    if let Some(quick) = &self.flux.quick {
                        // Where every board that counts begins with the same locks, the order cannot change the vote.
                        if layer.iter().any(|x| x.roots != layer[0].roots) {
                            let boards: Vec<_> = layer.iter().map(|x| (x.cap, x.hand, &holes[x.d as usize..x.d as usize + 4])).collect();
                            quick.1.values(&mut self.room, &boards, *bag, |i, v| {
                                let fade = ((rem - layer[i].d as usize) as f32 / 10.).min(1.);
                                layer[i].cost += (1000. * fade * v) as i32
                            })
                        }
                    } else { for x in &mut layer {
                        let d = x.d as usize;
                        let fade = ((rem - d) as f32 / 10.).min(1.);
                        x.cost += (1000. * fade * net.extra(x.cap, x.hand, *bag, &holes[d..d + 4])) as i32
                    } }
                    layer.sort_unstable_by_key(|x| x.cost)
                }
                let best = layer[0].cost;
                outcomes.push((
                    best,
                    layer
                        .iter()
                        .take_while(|x| x.cost < best + margin)
                        .map(|x| (x.cost, x.roots))
                        .collect::<Vec<_>>(),
                ));
                // If at least nine of the first twelve sampled best
                // continuations agree, keep the stock Kite vote.
                #[cfg(feature = "slack-study")]
                if self.study == Some(Strategy::Sail) && worlds == 36 && i == 11 {
                    let mut votes = [0u8; 128];
                    for (_, moves) in &outcomes {
                        let mut roots = moves[0].1;
                        while roots != 0 {
                            votes[roots.trailing_zeros() as usize] += 1;
                            roots &= roots - 1;
                        }
                    }
                    if votes.iter().any(|&n| n >= 9) {
                        break;
                    }
                }
            }
            let anchor = outcomes.iter().map(|(c, _)| *c).min()?;
            #[cfg(feature = "exit-study")]
            let mut world = 0;
            for (top, moves) in outcomes {
                #[cfg(feature = "exit-study")]
                if soft.is_some() {
                    // A lock that the search dropped in this future is at least this far behind there.
                    let mut row = vec![top + margin; first.len()];
                    for (cost, roots) in moves.iter().rev() {
                        (0..first.len()).filter(|i| roots >> i & 1 != 0).for_each(|i| row[i] = *cost)
                    }
                    wishes.push(row)
                }
                // Approximate the value of an extra dig in a rare favorable
                // continuation. Center before exponentiating. Never tilt votes
                // across terminal and nonterminal scores.
                #[cfg(feature = "tail-study")]
                let tilted = self.tilted
                    || (rem > 18 && matches!(self.study, Some(Strategy::Crest | Strategy::Surge)));
                #[cfg(not(feature = "tail-study"))]
                let tilted = self.tilted;
                let weight = if tilted && anchor != GOAL {
                    (1000.0 * (-1.1 * (top - anchor) as f64 / 1000.0).exp())
                        .round()
                        .max(1.0) as i64
                } else {
                    1000
                };
                // The beam may miss attainable finishes. If a world reaches
                // the target in time, credit its earliest discovered completions.
                // Otherwise accumulate truncated regret against that world's best.
                #[cfg(feature = "exit-study")]
                let weight = {
                    let kinds = if mask == 0 { 7 } else { mask.count_ones() as usize };
                    let times = worlds / kinds + (world % kinds < worlds % kinds) as usize;
                    world += 1;
                    if even { (weight as f64 * worlds as f64 / (kinds * times) as f64).round() as i64 } else { weight }
                };
                samples += weight;
                let success = target && top == GOAL;
                has_success |= success;
                let mut seen = 0u128;
                for (cost, roots) in moves {
                    let credit = margin - (cost - top);
                    let mut fresh = roots & !seen;
                    while fresh != 0 {
                        let idx = fresh.trailing_zeros() as usize;
                        fresh &= fresh - 1;
                        scores[idx] += weight * i64::from(credit);
                        if success {
                            finishes[idx] += 1
                        }
                    }
                    seen |= roots;
                }
            }
        }
        let mut order = Vec::new();
        let mut seen = 0;
        for x in &prefix {
            let mut fresh = x.roots & !seen;
            while fresh != 0 {
                let idx = fresh.trailing_zeros() as usize;
                fresh &= fresh - 1;
                let bonus = (i64::from(MARGIN) - (x.cost - prefix[0].cost) as i64).max(0);
                // A deadline hit takes precedence over every tie-break.
                let score = scores[idx] * 100 + bonus * (1 + samples * PRIOR);
                let wins = if has_success { finishes[idx] } else { 0 };
                order.push(((wins, score), idx));
            }
            seen |= x.roots;
        }
        order.sort_by_key(|x| std::cmp::Reverse(x.0));
        #[cfg(feature = "exit-study")]
        {
            self.ranked = order.iter().map(|x| first[x.1]).collect();
            self.said = order.iter().map(|x| -(x.0 .1 as f64) / (samples.max(1) as f64 * 1e5)).collect();
            if let (Some(soft), false) = (soft, wishes.is_empty()) {
                let i = lucky(&soft, &order.iter().map(|x| x.1).collect::<Vec<_>>(), &self.said, &wishes);
                order[..=i].rotate_right(1);
                self.ranked[..=i].rotate_right(1);
                self.said[..=i].rotate_right(1)
            }
        }
        #[cfg(feature = "slack-study")]
        if matches!(
            self.study,
            Some(Strategy::Tempo | Strategy::Swift | Strategy::Stride)
        ) {
            // One input costs ~57 ms outside the search window. Price it
            // at 0.03 or 0.06 of a dig, but never trade a deadline vote for speed.
            let unit = 1 + samples * (100 + PRIOR);
            let price = if self.study == Some(Strategy::Tempo) {
                60
            } else {
                30
            };
            let mut chosen = None;
            for ((wins, score), idx) in order {
                if let Some(((prev, value), _)) = chosen {
                    if (wins, score) <= (prev, value) {
                        break;
                    }
                }
                let mut fp = self.placement(first[idx], g);
                if self.study != Some(Strategy::Tempo) && s.hold == Some(s.queue[0]) {
                    fp.did_hold = false;
                }
                if let Some(keys) = ai.inputs_for_place(&s.matrix, fp) {
                    // Reserve a margin against the 350 ms contact guard.
                    let tail = keys
                        .iter()
                        .position(|k| *k == Input::SD)
                        .map_or(0, |i| keys.len() - i - 2);
                    let risky = price == 30 && tail >= 5;
                    let value = score
                        - unit * (price * (keys.len() as i64 - 1) + if risky { 1200 } else { 0 });
                    if chosen
                        .as_ref()
                        .map_or(true, |(best, _)| (wins, value) > *best)
                    {
                        chosen = Some(((wins, value), (fp, keys, prefix[0].cost, self.work.nodes)));
                    }
                }
            }
            return chosen.map(|(_, out)| out);
        }
        // Preserve the stock order except for routes with six or more
        // non-HD keys after first SD. Only substitute within the same
        // deadline vote count. Keep the original if no substitute exists.
        #[cfg(feature = "slack-study")]
        let mut reserve = None;
        #[cfg(feature = "slack-study")]
        let upper = if self.study == Some(Strategy::Shield) {
            crate::decision::supply(
                left,
                s.hold.iter().chain(s.queue.iter()).map(|c| c.as_char()),
                ctx.next_bag_mask?,
            )
        } else {
            0
        };
        for ((_wins, _), idx) in order {
            #[cfg(feature = "slack-study")]
            if let Some((wins, _)) = reserve {
                if _wins < wins && self.study == Some(Strategy::Dart) {
                    break;
                }
            }
            let fp = self.placement(first[idx], g);
            if let Some(keys) = ai.inputs_for_place(&s.matrix, fp) {
                let choice = (fp, keys, prefix[0].cost, self.work.nodes);
                #[cfg(feature = "slack-study")]
                if self.study == Some(Strategy::Dart)
                    && choice
                        .1
                        .iter()
                        .position(|k| *k == Input::SD)
                        .is_some_and(|i| choice.1.len() >= i + 8)
                {
                    reserve.get_or_insert((_wins, choice));
                    continue;
                }
                #[cfg(feature = "slack-study")]
                if upper > 0
                    && shield::rejects(
                        &self.flux,
                        first[idx],
                        s.hold.is_some(),
                        cap,
                        &holes[..g],
                        &q[..n],
                        left,
                        rem,
                        upper,
                    )
                {
                    reserve.get_or_insert((_wins, choice));
                    continue;
                }
                return Some(choice);
            }
        }
        #[cfg(feature = "slack-study")]
        if let Some((_, choice)) = reserve {
            return Some(choice);
        }
        None
    }
    /// Offline study only: every one of `roots` (ordinary board, Hold, dig) planned by itself in `worlds` imagined futures, far from the end, by the
    /// search and the scoring of the vote. The vote cuts a lock's loss at `margin` and drops one whose boards leave the beam; here nothing is cut.
    /// `q` starts with Hold. For each root and future: the best plan's cost in thousandths of a row and the board where it ends.
    #[cfg(feature = "exit-study")]
    pub(crate) fn apart(&mut self, cap: u64, queue: &[u8], mut mask: u8, seen: &[u64], roots: &[(u64, u8, bool)], worlds: usize, salt: u64) -> Vec<Vec<Option<End>>> {
        const REM: usize = 60;
        const DEEP: usize = 10;
        let (mut q, mut n, g) = ([0u8; 16], queue.len(), seen.len());
        q[..n].copy_from_slice(queue);
        if mask.count_ones() == 1 {
            q[n] = mask.trailing_zeros() as u8;
            n += 1;
            mask = 127
        }
        let mut holes = [0u64; 20];
        holes[..g].copy_from_slice(seen);
        let shared = (n - 1).min(g).min(DEEP);
        if let Some(x) = &mut self.flux.exit {
            x.1 = mask
        }
        let (mut first, mut tmp) = (vec![], vec![]);
        let start = [Item { cap, hand: q[0], ..Default::default() }];
        self.work.layer(&self.flux, &start, &mut tmp, &holes, q[1], REM, 1, 768, &mut first, true, shared == 1);
        let starts: Vec<Vec<Item>> = roots.iter().map(|r| {
            let mut layer: Vec<Item> = tmp.iter().filter(|x| (x.cap, x.hand, x.d) == (r.0, r.1, r.2 as u8)).copied().collect();
            let mut next = vec![];
            for depth in 2..=shared {
                self.work.layer(&self.flux, &layer, &mut next, &holes, q[depth], REM, depth, 768, &mut first, true, depth == shared);
                std::mem::swap(&mut layer, &mut next)
            }
            layer.truncate(256);
            layer
        }).collect();
        let mut rng = 0x519633d25dcd4e1u64 ^ cap.wrapping_mul(0x9e3779b97f4a7c15) ^ REM as u64 ^ salt;
        let mut out = vec![vec![]; roots.len()];
        for i in 0..worlds {
            let mut roll = || {
                rng ^= rng << 13;
                rng ^= rng >> 7;
                rng ^= rng << 17;
                (rng >> 32) as u32
            };
            let mut m = mask;
            for j in n..=DEEP {
                if m == 0 {
                    m = 127
                }
                let mut p = m;
                let idx = if j == n { i as u32 % m.count_ones() } else { roll() % m.count_ones() };
                for _ in 0..idx {
                    p &= p - 1
                }
                q[j] = p.trailing_zeros() as u8;
                m ^= 1 << q[j]
            }
            for j in g..20 {
                loop {
                    let col = 1u64 << ((roll() % 18 + 1) / 2);
                    if holes[j - 1] != col {
                        holes[j] = col;
                        break;
                    }
                }
            }
            let bag = if m == 0 { 127 } else { m };
            if let Some(x) = &mut self.flux.exit {
                x.1 = bag
            }
            for (start, out) in starts.iter().zip(&mut out) {
                let mut layer = start.clone();
                for depth in shared + 1..=DEEP {
                    self.work.layer(&self.flux, &layer, &mut tmp, &holes, q[depth], REM, depth, 256, &mut first, true, depth == DEEP);
                    std::mem::swap(&mut tmp, &mut layer)
                }
                if let (Some((net, _)), true) = (&self.flux.exit, self.knobs.refine > 0) {
                    layer.truncate(self.knobs.refine);
                    if let Some(quick) = &self.flux.quick {
                        let boards: Vec<_> = layer.iter().map(|x| (x.cap, x.hand, &holes[x.d as usize..x.d as usize + 4])).collect();
                        quick.1.values(&mut self.room, &boards, bag, |i, v| layer[i].cost += (1000. * v) as i32)
                    } else { for x in &mut layer {
                        let d = x.d as usize;
                        x.cost += (1000. * net.extra(x.cap, x.hand, bag, &holes[d..d + 4])) as i32
                    } }
                }
                out.push(layer.iter().min_by_key(|x| x.cost).map(|x| {
                    let d = x.d as usize;
                    End { cost: x.cost, cap: x.cap, hand: x.hand, digs: x.d, bag, holes: holes[d..].to_vec() }
                }))
            }
        }
        out
    }
    pub(crate) fn placement(&self, m: Move, g: usize) -> FastPlace {
        let o = &self.fst.shapes[m.piece as usize].orients[m.rot as usize];
        let y = (m.pos + 10) as i16 / 10 + g as i16 - 1;
        let x = (m.pos + 10) as i16 % 10;
        FastPlace {
            norm_i: y,
            norm_j: x,
            color_idx: m.piece,
            did_hold: m.swap,
            tf: (
                y - o.offset.0,
                x - o.offset.1,
                Orientation::from_u8(m.rot).unwrap(),
            ),
        }
    }
}

// Public, identical progress measure for both policies. This estimate is
// never a proof of failure. The score is in approximate lines of progress.
impl Pilot {
    #[cfg(feature = "split-study")]
    pub fn progress(&mut self, s: &Snapshot, ctx: GameContext) -> f64 {
        let g = ctx.garbage_rows.unwrap() as usize;
        let rem = ctx.remaining_garbage.unwrap() as usize;
        let b = FastBoard::from_basic_matrix(&s.matrix, g as u16);
        if b.rows as usize > g + 6 {
            return 100. - rem as f64 - 3.;
        }
        let mut cap = 0;
        for y in (g..b.rows as usize).rev() {
            cap = cap << 10 | (b.data[y] as u64 & ROW)
        }
        let mut holes = [0u64; 16];
        for d in 0..g {
            holes[d] = (!b.data[g - 1 - d]) as u64 & ROW
        }
        let mut q = vec![];
        for &c in s.hold.iter().chain(s.queue.iter()) {
            q.push(color_to_idx(c) as u8);
        }
        let mask = ctx.next_bag_mask.unwrap();
        if mask.count_ones() == 1 {
            q.push(mask.trailing_zeros() as u8)
        }
        let result = self
            .flux
            .run(cap, &holes, &q, rem, g, s.hold.is_some(), 56, true);
        let cost = result.first().map_or(4000, |x| x.cost);
        if cost < GOAL / 2 {
            return 100. + 0.53 * (6 - (cost - GOAL)) as f64;
        }
        101. - rem as f64 - cost as f64 / 1000. - 0.53 * (q.len() as f64 - 7.)
    }
}
