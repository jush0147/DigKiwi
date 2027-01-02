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
pub mod selective;
use super::*;
use crate::ai::fast::FastPlaceGen;
#[cfg(feature = "slack-study")]
use crate::decision::Strategy;
use crate::{ai::FastAI, Input};
use std::sync::{
    atomic::{AtomicUsize, Ordering},
    Arc,
};

/// Final boards of every sampled future that the learned network orders again.
const FINAL: usize = 64;

#[derive(Clone, Copy, Default)]
struct Item {
    roots: u128,
    cap: u64,
    cost: i32,
    hand: u8,
    d: u8,
}

/// Rows that the best lock which clears nothing is worth more than its word says, with three to five rows of garbage in view, six and seven
/// (study #410). It fills the garbage up to nine rows at once, so new holes are seen one lock earlier; the imagined futures, where every
/// hole is known, cannot value that.
const FILL: [f64; 3] = [0.07, 0.04, 0.01];

/// Spreads the imagined futures evenly (study #400): the pieces after the first unseen one within the worlds that share it, which
/// the usual draw deals evenly already, and the first two hidden holes over all worlds. Every single future is as likely as before.
struct Even {
    worlds: usize,
    /// First unseen pieces, dealt in turn.
    firsts: usize,
    /// The place of each world for each of the two holes.
    spots: [Vec<usize>; 2],
}
impl Even {
    fn new(worlds: usize, firsts: usize, roll: &mut impl FnMut() -> u32) -> Self {
        let mut spots = [(); 2].map(|_| (0..worlds).collect::<Vec<_>>());
        for spot in &mut spots {
            for i in (1..worlds).rev() {
                spot.swap(i, roll() as usize % (i + 1))
            }
        }
        Self { worlds, firsts, spots }
    }
    /// A number from 0 to 1 for the order of the pieces in world `i`.
    fn order(&self, i: usize, roll: &mut impl FnMut() -> u32) -> f64 {
        let group = (self.worlds - i % self.firsts).div_ceil(self.firsts);
        ((i / self.firsts) as f64 + roll() as f64 / 4294967296.) / group as f64
    }
    /// The next piece of `n` by that number, which goes on within the piece.
    fn piece(order: &mut f64, n: u32) -> u32 {
        *order *= n as f64;
        let k = (*order as u32).min(n - 1);
        *order -= k as f64;
        k
    }
    /// Hidden hole `j` (0 or 1) of world `i`: Jstris weights 1, 2, .., 2, 1 without the hole before it.
    fn hole(&self, j: usize, i: usize, before: u64, roll: &mut impl FnMut() -> u32) -> u64 {
        let weight = |x: u32| if before == 1 << x { 0. } else if x == 0 || x == 9 { 1. } else { 2. };
        let all: f64 = (0..10).map(weight).sum();
        let mut at = (self.spots[j][i] as f64 + roll() as f64 / 4294967296.) / self.worlds as f64 * all;
        let mut last = 0;
        for x in (0..10).filter(|&x| weight(x) > 0.) {
            last = x;
            if at < weight(x) {
                break;
            }
            at -= weight(x)
        }
        1 << last
    }
}

// A bit identifies a first placement, not a continuation. All states
// at the same depth see the same next piece. Equal (cap, hand, digs)
// therefore have the same suffix problem in one sampled world.
struct Scratch {
    buf: Vec<Item>,
    table: Vec<usize>,
    layer: Vec<Item>,
    next: Vec<Item>,
    nodes: usize,
    /// Pieces not seen yet after the queue being searched. Only the learned score reads it.
    bag: u8,
    /// Working space of the learned score.
    room: super::net::Room,
}
/// One sampled future: the queue, the holes and what is left of its last bag.
struct World {
    q: [u8; 16],
    holes: [u64; 20],
    bag: u8,
}
/// Searches every world and keeps their order. The number of helpers changes
/// the time a decision takes, never the decision.
fn spread<T: Sync, R: Send>(
    work: &mut Scratch,
    crew: &mut [Scratch],
    worlds: &[T],
    search: impl Fn(&mut Scratch, &T) -> R + Sync,
) -> Vec<R> {
    if crew.is_empty() {
        return worlds.iter().map(|x| search(work, x)).collect();
    }
    let next = AtomicUsize::new(0);
    let run = |work: &mut Scratch| {
        let mut done = vec![];
        loop {
            let i = next.fetch_add(1, Ordering::Relaxed);
            match worlds.get(i) {
                Some(x) => done.push((i, search(work, x))),
                None => break done,
            }
        }
    };
    let mut all = std::thread::scope(|s| {
        let run = &run;
        let crew: Vec<_> = crew.iter_mut().map(|x| s.spawn(move || run(x))).collect();
        let mut all = run(work);
        for x in crew {
            all.extend(x.join().unwrap())
        }
        all
    });
    all.sort_unstable_by_key(|x| x.0);
    all.into_iter().map(|x| x.1).collect()
}
impl Scratch {
    fn new() -> Self {
        Self {
            buf: vec![],
            table: vec![usize::MAX; 16384],
            layer: vec![],
            next: vec![],
            nodes: 0,
            bag: 127,
            room: Default::default(),
        }
    }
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
        self.layer_inner(
            geom,
            layer,
            dst,
            h,
            c,
            rem,
            depth,
            w,
            first,
            None,
            held,
            final_layer,
        );
    }

    fn layer_with_after(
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
        first_after: &mut Vec<(u64, u8, u8)>,
        held: bool,
        final_layer: bool,
    ) {
        self.layer_inner(
            geom,
            layer,
            dst,
            h,
            c,
            rem,
            depth,
            w,
            first,
            Some(first_after),
            held,
            final_layer,
        );
    }

    fn layer_inner(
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
        mut first_after: Option<&mut Vec<(u64, u8, u8)>>,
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
                        let cost = if dd == rem {
                            GOAL
                        } else {
                            let penalty = predict(cap, hand, &h[dd..], &geom.weights)
                                + 50 * (cap >> 30).count_ones() as i32
                                + 5 * cap.count_ones() as i32;
                            let factor = if final_layer { 1000 } else { 920 };
                            let tail = match rem - dd {
                                1 => 24,
                                2 => 16,
                                3 => 8,
                                _ => 0,
                            };
                            let cost = penalty - factor * dd as i32 - tail * cap.count_ones() as i32;
                            match &geom.leaf {
                                // Learned far from the end of a game, so it fades out there.
                                Some(leaf) => {
                                    let cost = cost + (factor - 1000) * dd as i32;
                                    // The tables are slow and hardly ever take off a whole row.
                                    // Skipping them this far behind is from study #110.
                                    if cost > bound.saturating_add(1000) {
                                        continue;
                                    }
                                    let fade_milli = ((rem - dd).min(10) as i64) * 100;
                                    cost + leaf.value_milli(cap, hand, self.bag, &h[dd..dd + 4], fade_milli)
                                }
                                None => cost,
                            }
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
                            if let Some(after) = first_after.as_deref_mut() {
                                after.push((cap, hand, dd as u8));
                            }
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
                        });
                        if self.buf.len() >= w * 2 + w / 2 && depth != 1 {
                            self.buf.select_nth_unstable_by_key(w * 2, |x| x.cost);
                            bound = self.buf[w * 2].cost;
                            self.buf.truncate(w * 2);
                        }
                    }
                }
            }
        }
        self.dedup_into(dst, w);
    }

    fn dedup_into(&mut self, dst: &mut Vec<Item>, w: usize) {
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

/// The policy only sees a snapshot, a public context and the lock count.
/// All state retained between calls is scratch space or read-only geometry.
pub struct Pilot {
    flux: Search,
    fst: FastShapeTable,
    work: Scratch,
    /// One more thread for each of these.
    crew: Vec<Scratch>,
    /// Times as many sampled futures as the strategy asks for.
    times: usize,
    /// See `Even`.
    even: bool,
    /// See `FILL`.
    fill: bool,
    /// Beams before and after the reveal while more than twelve rows remain, in place of the usual ones.
    narrow: Option<(usize, usize)>,
    /// Times as wide are the beams once at most twelve rows remain (study #416).
    wide: usize,
    /// Then also: futures, locks looked ahead and final boards for the network.
    small: (usize, usize, usize),
    /// First locks of the last decision, best first, and how many rows each of them loses against the best plan
    /// of the imagined futures, up to a constant.
    ranked: Vec<(Move, f64)>,
    tilted: bool,
    /// See `aim`.
    goal: u16,
    #[cfg(feature = "slack-study")]
    study: Option<Strategy>,
    #[cfg(feature = "pivotal-study")]
    pub(crate) allocation: [i32; 8],
    #[cfg(feature = "pivotal-audit")]
    pub(crate) alternative: Option<Vec<Input>>,
    funnel: bool,
    selective_v2: bool,
    sel_triggers: usize,
    sel_switches: usize,
    last_top2: Option<selective::Top2Context>,
    /// Optional per-call override `(times, funnel)` for recording per-world full-net wishes (#285/5ebffe45 SOFT).
    soft_override: Option<(usize, bool)>,
    /// Aligned 1-to-1 with `ranked` (for candidates within 1.05 rows of best): per-world milli-row cost in each sampled future.
    ranked_wishes: Vec<Vec<i32>>,
}
impl Pilot {
    /// The count to finish within. In the last twelve locks before it, first locks are ranked by the imagined futures that
    /// finish in time.
    pub fn aim(&mut self, goal: u16) {
        self.goal = goal
    }
    pub fn new(tilted: bool) -> Self {
        let fst = FastShapeTable::jstris_180();
        Self {
            flux: Search::new(&fst),
            fst,
            tilted,
            goal: 161,
            #[cfg(feature = "slack-study")]
            study: None,
            #[cfg(feature = "pivotal-study")]
            allocation: [0; 8],
            #[cfg(feature = "pivotal-audit")]
            alternative: None,
            funnel: false,
            selective_v2: false,
            sel_triggers: 0,
            sel_switches: 0,
            last_top2: None,
            soft_override: None,
            ranked_wishes: vec![],
            work: Scratch::new(),
            crew: vec![],
            times: 1,
            even: false,
            fill: false,
            narrow: None,
            wide: 1,
            small: (12, 10, FINAL),
            ranked: vec![],
        }
    }
    /// The quick player that plays an imagined future on: V2 Wide with twelve futures of its own and narrow beams.
    #[cfg(feature = "convert-study")]
    pub(super) fn follower(leaf: &Arc<super::leaf::Leaf>, net: &Arc<super::net::Net>, narrow: (usize, usize)) -> Self {
        let mut pilot = Self::study(Strategy::WideV2);
        pilot.flux.leaf = Some(leaf.clone());
        pilot.flux.net = Some(net.clone());
        pilot.narrow = Some(narrow);
        pilot
    }
    #[cfg(feature = "convert-study")]
    pub(super) fn shrink(&mut self, small: (usize, usize, usize)) {
        self.small = small
    }
    /// The learned scores, if this player has them.
    #[cfg(feature = "convert-study")]
    pub(super) fn learned(&self) -> Option<(&Arc<super::leaf::Leaf>, &Arc<super::net::Net>)> {
        self.flux.leaf.as_ref().zip(self.flux.net.as_ref())
    }
    #[cfg(feature = "convert-study")]
    pub(crate) fn ranked(&self) -> &[(Move, f64)] {
        &self.ranked
    }
    #[cfg(feature = "convert-study")]
    pub(crate) fn ranked_wishes(&self) -> &[Vec<i32>] {
        &self.ranked_wishes
    }
    #[cfg(feature = "convert-study")]
    pub(crate) fn set_soft_override(&mut self, cfg: Option<(usize, bool)>) {
        self.soft_override = cfg;
    }
    /// The first lock it would play, without the keys for it.
    #[cfg(feature = "convert-study")]
    pub(super) fn first(&mut self, s: &Snapshot, ctx: GameContext, locks: usize) -> Option<Move> {
        self.plan(None, s, ctx, locks);
        self.ranked.first().map(|x| x.0)
    }
    /// Spreads the sampled futures evenly, see `Even`.
    pub(crate) fn even(&mut self) {
        self.even = true
    }
    /// Beams `times` as wide once at most twelve rows remain.
    pub(crate) fn widen(&mut self, times: usize) {
        self.wide = times
    }
    /// Likes to fill the garbage up before it digs, see `FILL`.
    pub(crate) fn fill(&mut self) {
        self.fill = true
    }
    pub(crate) fn set_funnel(&mut self, on: bool) {
        self.funnel = on;
    }
    pub(crate) fn set_selective_v2(&mut self, on: bool) {
        self.selective_v2 = on;
    }
    pub(crate) fn selective_stats(&self) -> (usize, usize) {
        (self.sel_triggers, self.sel_switches)
    }
    pub(crate) fn last_top2(&self) -> Option<selective::Top2Context> {
        self.last_top2
    }
    pub(crate) fn sample(&mut self, times: usize, threads: usize) {
        self.times = times.max(1);
        self.crew = (1..threads).map(|_| Scratch::new()).collect();
    }
    /// Adds the learned correction of study #113: tables for every board, a network for final boards.
    pub(crate) fn learn(&mut self) {
        self.flux.leaf = Some(Arc::new(super::leaf::Leaf::new()));
        self.flux.net = Some(Arc::new(super::net::Net::new()));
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
    pub fn decide(
        &mut self,
        ai: &mut FastAI,
        s: &Snapshot,
        ctx: GameContext,
        locks: usize,
    ) -> Option<(FastPlace, Vec<Input>, i32, usize)> {
        if let Some(result) = self.plan(Some(&mut *ai), s, ctx, locks) {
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
    /// Without `ai` it only ranks the first locks.
    fn plan(
        &mut self,
        ai: Option<&mut FastAI>,
        s: &Snapshot,
        ctx: GameContext,
        locks: usize,
    ) -> Option<(FastPlace, Vec<Input>, i32, usize)> {
        self.ranked.clear();
        self.ranked_wishes.clear();
        self.last_top2 = None;
        let plan_t0 = std::time::Instant::now();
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
        let mut holes_vis = [0u64; 10];
        holes_vis[..g.min(10)].copy_from_slice(&holes[..g.min(10)]);
        assert_eq!(s.queue.len(), 6);
        let mut q = [0u8; 16];
        let mut n = 0;
        for &c in s.hold.iter().chain(s.queue.iter()) {
            q[n] = color_to_idx(c) as u8;
            n += 1
        }
        let mut q_vis = [0u8; 7];
        q_vis[..n.min(7)].copy_from_slice(&q[..n.min(7)]);
        let raw_mask = ctx.next_bag_mask?;
        let mut mask = raw_mask;
        if mask.count_ones() == 1 {
            q[n] = mask.trailing_zeros() as u8;
            n += 1;
            mask = 127
        }
        self.work.bag = mask;
        // Commit only to this lock. All comparisons use the same sampled
        // suffix for a given world. The executable need not know any test key.
        let left = (self.goal as usize).saturating_sub(locks);
        let mut w = 256;
        let mut worlds = 12;
        let mut width = 88;
        let mut horizon = 10;
        const MARGIN: i32 = 1100;
        const PRIOR: i64 = 15;
        if rem <= 12 {
            // With the network and 48 futures a deeper look is enough. The wider search and 112 futures
            // cost most of the decisions over 250 ms and saved no pieces (Neon, study #233).
            let light = self.flux.net.is_some() && self.times >= 4;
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
        let soft_active = self.soft_override.filter(|_| rem >= 18 && s.hold.is_some());
        worlds *= soft_active.map_or(self.times, |(t, _)| t);
        if let (Some(narrow), true) = (self.narrow, rem > 12) {
            (w, width) = narrow;
            (worlds, horizon) = (self.small.0, self.small.1)
        }
        // The usual width is not enough there to find every fast finish.
        if rem <= 12 {
            (w, width) = (w * self.wide, width * self.wide)
        }
        let target = left <= horizon && rem <= left;
        if target {
            horizon = left
        }

        // Every prefix placement can be made without knowing another
        // piece or a hidden hole. The residual hand stays available.
        let shared = (n - 1).min(if g == rem { n } else { g }).min(horizon);
        let mut first = Vec::new();
        let mut first_after = Vec::new();
        let mut prefix = vec![Item {
            cap,
            hand: q[0],
            ..Default::default()
        }];
        let mut tmp = vec![];
        self.work.nodes = 0;
        for depth in 1..=shared {
            if depth == 1 || prefix.len() < 128 {
                if depth == 1 {
                    self.work.layer_with_after(
                        &self.flux,
                        &prefix,
                        &mut tmp,
                        &holes,
                        q[depth],
                        rem,
                        depth,
                        w,
                        &mut first,
                        &mut first_after,
                        s.hold.is_some(),
                        depth == shared,
                    );
                } else {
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
                }
                std::mem::swap(&mut prefix, &mut tmp);
            } else {
                // Fixed 4-bucket round-robin parallel expansion (balances cost-sorted parents;
                // 100% identical for threads = 1, 3, 4, 8).
                let mut buckets: [Vec<Item>; 4] = Default::default();
                let cap_b = (prefix.len() + 3) / 4;
                for b in &mut buckets {
                    b.reserve(cap_b);
                }
                for (idx, &item) in prefix.iter().enumerate() {
                    buckets[idx & 3].push(item);
                }
                let flux = &self.flux;
                let held = s.hold.is_some();
                let final_layer = depth == shared;
                let c = q[depth];
                let parts = spread(&mut self.work, &mut self.crew, &buckets, |work, chunk| {
                    work.bag = mask;
                    let mut out = Vec::new();
                    work.layer(
                        flux,
                        chunk,
                        &mut out,
                        &holes,
                        c,
                        rem,
                        depth,
                        w,
                        &mut vec![],
                        held,
                        final_layer,
                    );
                    out
                });
                for other in &mut self.crew {
                    self.work.nodes += std::mem::take(&mut other.nodes);
                }
                self.work.buf.clear();
                for part in parts {
                    self.work.buf.extend_from_slice(&part);
                }
                self.work.dedup_into(&mut tmp, w);
                std::mem::swap(&mut prefix, &mut tmp);
            }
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
        #[cfg(feature = "pivotal-study")]
        if rem > 18
            && !prefix.is_empty()
            && matches!(
                self.study,
                Some(Strategy::Pivot | Strategy::Blend | Strategy::Haste)
            )
        {
            return self.pivotal(
                ai?,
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
        let mut samples = 0;
        let mut finishes = [0i64; 128];
        let mut has_success = false;
        let record_wishes = soft_active.is_some();
        let mut wishes: Vec<Vec<i32>> = if record_wishes { Vec::with_capacity(worlds) } else { Vec::new() };
        let mut outcomes = Vec::with_capacity(worlds);
        if available.count_ones() > 1 && prefix[0].cost != GOAL {
            // Deal every world before searching any, so that the order of the
            // dice does not depend on the number of threads.
            let mut dealt = Vec::with_capacity(worlds);
            let mut roll = || {
                rng ^= rng << 13;
                rng ^= rng >> 7;
                rng ^= rng << 17;
                (rng >> 32) as u32
            };
            let firsts = if mask == 0 { 7 } else { mask.count_ones() as usize };
            let even = self.even.then(|| Even::new(worlds, firsts, &mut roll));
            for i in 0..worlds {
                let mut order = even.as_ref().map(|e| e.order(i, &mut roll));
                let mut m = mask;
                for j in n..=horizon {
                    if m == 0 {
                        m = 127
                    }
                    let mut p = m;
                    let idx = if j == n {
                        i as u32 % m.count_ones()
                    } else if let Some(order) = &mut order {
                        Even::piece(order, m.count_ones())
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
                    if let Some(even) = even.as_ref().filter(|_| j < g + 2) {
                        holes[j] = even.hole(j - g, i, holes[j - 1], &mut roll);
                        continue;
                    }
                    loop {
                        let x = (roll() % 18 + 1) / 2;
                        let col = 1u64 << x;
                        if holes[j - 1] != col {
                            holes[j] = col;
                            break;
                        }
                    }
                }
                dealt.push(World { q, holes, bag: m })
            }
            let flux = &self.flux;
            #[cfg(feature = "tail-study")]
            let study = self.study;
            #[cfg(feature = "tail-study")]
            let tilted_world = self.tilted
                || (rem > 18 && matches!(self.study, Some(Strategy::Crest | Strategy::Surge)));
            #[cfg(not(feature = "tail-study"))]
            let tilted_world = self.tilted;
            let use_funnel = soft_active.map_or(self.funnel, |(_, f)| f) && rem > 12;
            let last = if self.narrow.is_some() && rem > 12 { self.small.2 } else { FINAL };
            let search = |work: &mut Scratch, world: &World| {
                work.bag = if world.bag == 0 { 127 } else { world.bag };
                let mut layer = std::mem::take(&mut work.layer);
                let mut tmp = std::mem::take(&mut work.next);
                layer.clear();
                let start_w = if use_funnel { 192 } else { width };
                layer.extend_from_slice(&prefix[..prefix.len().min(start_w)]);
                let funnel_widths = [192usize, 128, 96, 64, 48];
                for (step_idx, depth) in (shared + 1..=horizon).enumerate() {
                    let cur_w = if use_funnel {
                        funnel_widths[step_idx.min(funnel_widths.len() - 1)]
                    } else {
                        width
                    };
                    work.layer(
                        flux,
                        &layer,
                        &mut tmp,
                        &world.holes,
                        world.q[depth],
                        rem,
                        depth,
                        cur_w,
                        // Only the first lock adds moves, and it is always shared.
                        &mut vec![],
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
                            study,
                            Some(
                                Strategy::Mean | Strategy::Lift | Strategy::Crest | Strategy::Surge
                            )
                        )
                    {
                        tail::rerank(
                            flux,
                            &mut layer,
                            &world.holes,
                            world.bag,
                            study == Some(Strategy::Mean),
                        );
                    }
                }
                if let (Some(net), true) = (&flux.net, layer[0].cost != GOAL) {
                    // Too slow for every board, so it only orders the best ones. The rest get no vote.
                    layer.truncate(if use_funnel { 24 } else { last });
                    let r0 = layer[0].roots;
                    let same_roots = !tilted_world && !record_wishes && layer.iter().all(|x| x.roots == r0);
                    if !same_roots {
                        let boards: Vec<_> = layer
                            .iter()
                            .map(|x| (x.cap, x.hand, &world.holes[x.d as usize..x.d as usize + 4]))
                            .collect();
                        net.values(&mut work.room, &boards, work.bag, |i, v| {
                            let x = &mut layer[i];
                            let fade = ((rem - x.d as usize) as f32 / 10.).min(1.);
                            x.cost += (1000. * fade * v) as i32
                        });
                        layer.sort_unstable_by_key(|x| x.cost);
                    }
                }
                let best = layer[0].cost;
                let near = layer
                    .iter()
                    .take_while(|x| x.cost < best + MARGIN)
                    .map(|x| (x.cost, x.roots))
                    .collect::<Vec<_>>();
                work.layer = layer;
                work.next = tmp;
                (best, near)
            };
            #[allow(unused_mut)]
            let mut start = 0;
            // If at least nine of the first twelve sampled best
            // continuations agree, keep the stock Kite vote.
            #[cfg(feature = "slack-study")]
            if self.study == Some(Strategy::Sail) && worlds == 36 {
                start = 12;
                outcomes = spread(&mut self.work, &mut self.crew, &dealt[..start], search);
                let mut votes = [0u8; 128];
                for (_, moves) in &outcomes {
                    let mut roots = moves[0].1;
                    while roots != 0 {
                        votes[roots.trailing_zeros() as usize] += 1;
                        roots &= roots - 1;
                    }
                }
                if votes.iter().any(|&n| n >= 9) {
                    start = worlds
                }
            }
            outcomes.extend(spread(&mut self.work, &mut self.crew, &dealt[start..], search));
            for other in &mut self.crew {
                self.work.nodes += std::mem::take(&mut other.nodes)
            }
            let anchor = outcomes.iter().map(|(c, _)| *c).min()?;
            for (top, moves) in outcomes {
                if record_wishes {
                    // A lock that the search dropped in this future is at least MARGIN behind top.
                    let mut row = vec![top + MARGIN; first.len()];
                    for &(cost, roots) in moves.iter().rev() {
                        let mut r = roots;
                        while r != 0 {
                            let idx = r.trailing_zeros() as usize;
                            r &= r - 1;
                            row[idx] = cost;
                        }
                    }
                    wishes.push(row);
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
                samples += weight;
                let success = target && top == GOAL;
                has_success |= success;
                let mut seen = 0u128;
                for (cost, roots) in moves {
                    let credit = MARGIN - (cost - top);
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
        if s.hold.is_some()
            && rem > 14
            && g <= 10
            && order.len() >= 2
            && samples > 0
            && !has_success
        {
            let i1 = order[0].1;
            let i2 = order[1].1;
            if let (Some(&m1_after), Some(&m2_after)) = (first_after.get(i1), first_after.get(i2)) {
                let gap_milli =
                    (order[0].0 .1 - order[1].0 .1) as f64 / (samples as f64 * (100.0 + PRIOR as f64));
                let ctx = selective::Top2Context {
                    rem,
                    g,
                    q_vis,
                    raw_mask,
                    holes_vis,
                    m1_after,
                    m2_after,
                    gap_milli,
                    base_ms: plan_t0.elapsed().as_secs_f64() * 1000.0,
                };
                self.last_top2 = Some(ctx);
                if self.selective_v2 && ctx.gap_milli <= 250.0 && ctx.m1_after != ctx.m2_after {
                    self.sel_triggers += 1;
                    let res = self.eval_rollout_pair(&ctx, &selective::FROZEN_V2_SPEC);
                    if res.mean_diff_milli + 0.5 * ctx.gap_milli < 0.0 {
                        self.sel_switches += 1;
                        order.swap(0, 1);
                    }
                }
            }
        }
        let unit = samples.max(1) as f64 * 1e5;
        // Far from the end only: there the futures stop before the last row, and filling up always gives nine rows.
        if self.fill && (3..=7).contains(&g) && rem > 12 && samples > 0 && !has_success {
            let puts = |i: usize| first_after.get(i).is_some_and(|x| x.2 == 0 && x.0.count_ones() == cap.count_ones() + 4);
            if let Some(i) = order.iter().position(|x| puts(x.1)) {
                order[i].0 .1 += (FILL[g.max(5) - 5] * unit) as i64;
                // It goes first among equals.
                order[..=i].rotate_right(1);
                order.sort_by_key(|x| std::cmp::Reverse(x.0))
            }
        }
        self.ranked.extend(order.iter().map(|x| (first[x.1], -(x.0 .1 as f64) / unit)));
        if !wishes.is_empty() && !has_success {
            self.ranked_wishes.reserve(order.len());
            for &(_, idx) in &order {
                self.ranked_wishes.push(wishes.iter().map(|row| row[idx]).collect());
            }
        }
        let ai = ai?;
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

#[cfg(test)]
mod even_tests {
    use super::Even;
    #[test]
    fn evenly_spread_futures_follow_the_law() {
        let mut x = 1u64;
        let mut roll = || {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            (x >> 32) as u32
        };
        // 48 worlds, four pieces left in the bag: each of the 12 ordered pairs four times, each of the 24 orders of the
        // first three twice, whatever the dice.
        for _ in 0..200 {
            let even = Even::new(48, 4, &mut roll);
            let (mut pairs, mut orders) = ([0; 12], [0; 24]);
            for i in 0..48 {
                let mut order = even.order(i, &mut roll);
                let pair = i % 4 * 3 + Even::piece(&mut order, 3) as usize;
                pairs[pair] += 1;
                orders[pair * 2 + Even::piece(&mut order, 2) as usize] += 1;
            }
            assert_eq!((pairs, orders), ([4; 12], [2; 24]));
            // A hole never repeats the one before it, and each comes within two of its share.
            for before in 0..10u32 {
                let mut seen = [0; 10];
                for i in 0..48 {
                    seen[even.hole(0, i, 1 << before, &mut roll).trailing_zeros() as usize] += 1
                }
                let weight = |c: u32| if c == before { 0. } else if c % 9 == 0 { 1. } else { 2. };
                let all: f64 = (0..10).map(weight).sum();
                assert_eq!(seen[before as usize], 0);
                for c in 0..10 {
                    assert!((seen[c as usize] as f64 - 48. * weight(c) / all).abs() < 2., "{} {:?}", before, seen)
                }
            }
        }
    }
}
