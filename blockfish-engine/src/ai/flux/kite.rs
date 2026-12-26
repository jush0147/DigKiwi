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
use std::sync::atomic::{AtomicUsize, Ordering};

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
            flux: Search::new(&fst),
            fst,
            tilted,
            #[cfg(feature = "slack-study")]
            study: None,
            #[cfg(feature = "pivotal-study")]
            allocation: [0; 8],
            #[cfg(feature = "pivotal-audit")]
            alternative: None,
            work: Scratch::new(),
            crew: vec![],
            times: 1,
        }
    }
    pub(crate) fn sample(&mut self, times: usize, threads: usize) {
        self.times = times.max(1);
        self.crew = (1..threads).map(|_| Scratch::new()).collect();
    }
    /// Adds the learned correction of study #113: tables for every board, a network for final boards.
    pub(crate) fn learn(&mut self) {
        self.flux.leaf = Some(super::leaf::Leaf::new());
        self.flux.net = Some(super::net::Net::new());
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
        self.work.bag = mask;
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
            w = w.max(1152);
            worlds = worlds.max(28);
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
        worlds *= self.times;
        let target = left <= horizon && rem <= left;
        if target {
            horizon = left
        }

        // Every prefix placement can be made without knowing another
        // piece or a hidden hole. The residual hand stays available.
        let shared = (n - 1).min(if g == rem { n } else { g }).min(horizon);
        let mut first = Vec::new();
        let mut first_states = [(0u64, 0u8, 0u8); 128];
        let mut prefix = vec![Item {
            cap,
            hand: q[0],
            ..Default::default()
        }];
        let mut tmp = vec![];
        self.work.nodes = 0;
        for depth in 1..=shared {
            if depth == 1 || prefix.len() < 128 {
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
                if depth == 1 {
                    for item in &prefix {
                        let mut r = item.roots;
                        while r != 0 {
                            let idx = r.trailing_zeros() as usize;
                            r &= r - 1;
                            first_states[idx] = (item.cap, item.hand, item.d);
                        }
                    }
                }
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
        let mut samples = 0;
        let mut finishes = [0i64; 128];
        let mut has_success = false;
        let mut outcomes = Vec::with_capacity(worlds);
        if available.count_ones() > 1 && prefix[0].cost != GOAL {
            // Deal every world before searching any, so that the order of the
            // dice does not depend on the number of threads.
            let mut dealt = Vec::with_capacity(worlds);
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
            let search = |work: &mut Scratch, world: &World| {
                work.bag = if world.bag == 0 { 127 } else { world.bag };
                let mut layer = std::mem::take(&mut work.layer);
                let mut tmp = std::mem::take(&mut work.next);
                layer.clear();
                layer.extend_from_slice(&prefix[..prefix.len().min(width)]);
                for depth in shared + 1..=horizon {
                    work.layer(
                        flux,
                        &layer,
                        &mut tmp,
                        &world.holes,
                        world.q[depth],
                        rem,
                        depth,
                        width,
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
                    layer.truncate(FINAL);
                    let r0 = layer[0].roots;
                    let same_roots = !tilted_world && layer.iter().all(|x| x.roots == r0);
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
            && rem > 12
            && !has_success
            && samples > 0
            && order.len() >= 2
            && prefix[0].cost != GOAL
        {
            self.replan_rerank(
                &mut order,
                &first_states,
                &scores,
                samples,
                cap,
                g,
                rem,
                &holes,
                &q,
                n,
                mask,
                ctx.next_bag_mask.unwrap(),
            );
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
    /// Selective exact-p7 2-step closed-loop replanning for V2 Wide (100% legal strict Next-5).
    /// Triggered only when the regret-credit gap between #1 and #2 first moves is below `margin`
    /// milli-rows. Evaluates up to `top_k` candidates across every legal next piece `p7` using
    /// Common Random Numbers (CRN) for `p8..p_h` and hidden holes, parallelized via `spread`.
    #[allow(clippy::too_many_arguments)]
    fn replan_rerank(
        &mut self,
        order: &mut [((i64, i64), usize)],
        first_states: &[(u64, u8, u8); 128],
        scores: &[i64; 128],
        samples: i64,
        cap: u64,
        g: usize,
        rem: usize,
        holes: &[u64; 20],
        q: &[u8; 16],
        _n: usize,
        mask: u8,
        orig_mask: u8,
    ) {
        let cfg = KiteReplanCfg::from_env();
        if cfg.top_k < 2 {
            return;
        }
        let idx0 = order[0].1;
        let idx1 = order[1].1;
        let gap_milli = (scores[idx0] - scores[idx1]) / samples;
        if gap_milli >= cfg.margin {
            return;
        }
        let mut cands: Vec<usize> = Vec::with_capacity(cfg.top_k);
        for &(_, idx) in order.iter().take(cfg.top_k) {
            if !cands.is_empty() && (scores[idx0] - scores[idx]) / samples >= cfg.margin {
                break;
            }
            cands.push(idx);
        }
        if cands.len() < 2 {
            return;
        }
        // Build exact legal p7 list and Common Random Number (CRN) child worlds per p7.
        struct P7Plan {
            q_base: [u8; 16],
            n_child: usize,
            mask_child: u8,
            worlds: Vec<World>,
        }
        let mut p7_plans: Vec<P7Plan> = Vec::with_capacity(7);
        let p7_iter_mask = if orig_mask.count_ones() == 1 {
            orig_mask
        } else {
            mask
        };
        let mut b = p7_iter_mask;
        while b != 0 {
            let p7 = b.trailing_zeros() as u8;
            b &= b - 1;
            let mut qc = [0u8; 16];
            // q[0]=Hold, q[1]=Cur; after locking candidate r, q_child[0]=r.hand, q_child[1..6]=q[2..7], q_child[6]=p7
            for i in 1..6 {
                qc[i] = q[i + 1];
            }
            qc[6] = p7;
            let mut nc = 7usize;
            let mut mc = if orig_mask.count_ones() == 1 {
                127u8
            } else {
                let rem_m = mask ^ (1 << p7);
                if rem_m == 0 {
                    127
                } else {
                    rem_m
                }
            };
            if mc.count_ones() == 1 {
                qc[nc] = mc.trailing_zeros() as u8;
                nc += 1;
                mc = 127;
            }
            // Deterministic CRN worlds for this p7 (public inputs only, thread-count invariant).
            let mut rng = 0x9e3779b97f4a7c15u64
                ^ cap.wrapping_mul(0xbf58476d1ce4e5b9)
                ^ ((rem as u64) << 16)
                ^ (p7 as u64);
            let mut cworlds = Vec::with_capacity(cfg.worlds);
            for wi in 0..cfg.worlds {
                let mut roll = || {
                    rng ^= rng << 13;
                    rng ^= rng >> 7;
                    rng ^= rng << 17;
                    (rng >> 32) as u32
                };
                let mut qw = qc;
                let mut m = mc;
                for j in nc..=cfg.horizon {
                    if m == 0 {
                        m = 127;
                    }
                    let mut p = m;
                    let pick = if j == nc {
                        wi as u32 % m.count_ones()
                    } else {
                        roll() % m.count_ones()
                    };
                    for _ in 0..pick {
                        p &= p - 1;
                    }
                    qw[j] = p.trailing_zeros() as u8;
                    m ^= 1 << qw[j];
                }
                let mut hw = *holes;
                for j in g..20 {
                    loop {
                        let x = (roll() % 18 + 1) / 2;
                        let col = 1u64 << x;
                        if hw[j - 1] != col {
                            hw[j] = col;
                            break;
                        }
                    }
                }
                cworlds.push(World {
                    q: qw,
                    holes: hw,
                    bag: if m == 0 { 127 } else { m },
                });
            }
            p7_plans.push(P7Plan {
                q_base: qc,
                n_child: nc,
                mask_child: mc,
                worlds: cworlds,
            });
        }
        // Flatten all (cand_pos, p7_idx) tasks and execute in parallel across all threads via spread.
        let mut tasks: Vec<(usize, usize)> = Vec::with_capacity(cands.len() * p7_plans.len());
        for ci in 0..cands.len() {
            for pi in 0..p7_plans.len() {
                tasks.push((ci, pi));
            }
        }
        let flux = &self.flux;
        let results = spread(&mut self.work, &mut self.crew, &tasks, |work, &(ci, pi)| {
            let (r_cap, r_hand, r_d) = first_states[cands[ci]];
            let rd = r_d as usize;
            let rem_c = rem - rd;
            let g_c = g - rd;
            let plan = &p7_plans[pi];
            let mut holes_pref = [0u64; 20];
            for j in 0..(20 - rd) {
                holes_pref[j] = holes[j + rd];
            }
            let shared_c = (plan.n_child - 1).min(g_c).min(cfg.horizon);
            work.bag = plan.mask_child;
            let mut pref = vec![Item {
                cap: r_cap,
                hand: r_hand,
                ..Default::default()
            }];
            let mut tmp = Vec::new();
            let mut dummy_first = Vec::new();
            for depth in 1..=shared_c {
                work.layer(
                    flux,
                    &pref,
                    &mut tmp,
                    &holes_pref,
                    plan.q_base[depth],
                    rem_c,
                    depth,
                    cfg.w,
                    &mut dummy_first,
                    true,
                    depth == shared_c,
                );
                std::mem::swap(&mut pref, &mut tmp);
                if pref.is_empty() {
                    break;
                }
            }
            if pref.is_empty() {
                return (ci, pi, vec![9000i32; cfg.worlds]);
            }
            let mut costs = Vec::with_capacity(cfg.worlds);
            let mut layer = std::mem::take(&mut work.layer);
            let mut next_l = std::mem::take(&mut work.next);
            for wld in &plan.worlds {
                let mut hw = [0u64; 20];
                for j in 0..(20 - rd) {
                    hw[j] = wld.holes[j + rd];
                }
                work.bag = wld.bag;
                layer.clear();
                layer.extend_from_slice(&pref[..pref.len().min(cfg.width)]);
                for depth in (shared_c + 1)..=cfg.horizon {
                    work.layer(
                        flux,
                        &layer,
                        &mut next_l,
                        &hw,
                        wld.q[depth],
                        rem_c,
                        depth,
                        cfg.width,
                        &mut dummy_first,
                        true,
                        depth == cfg.horizon,
                    );
                    if next_l.is_empty() {
                        layer.clear();
                        break;
                    }
                    std::mem::swap(&mut next_l, &mut layer);
                }
                if layer.is_empty() {
                    costs.push(9000);
                    continue;
                }
                if let Some(net) = &flux.net {
                    layer.truncate(cfg.final_n);
                    let boards: Vec<_> = layer
                        .iter()
                        .map(|x| (x.cap, x.hand, &hw[x.d as usize..x.d as usize + 4]))
                        .collect();
                    net.values(&mut work.room, &boards, work.bag, |i, v| {
                        let x = &mut layer[i];
                        let fade = ((rem_c - x.d as usize) as f32 / 10.).min(1.);
                        x.cost += (1000. * fade * v) as i32;
                    });
                    layer.sort_unstable_by_key(|x| x.cost);
                }
                costs.push(layer[0].cost - 1000 * rd as i32);
            }
            work.layer = layer;
            work.next = next_l;
            (ci, pi, costs)
        });
        for other in &mut self.crew {
            self.work.nodes += std::mem::take(&mut other.nodes);
        }
        let n_c = cands.len();
        let n_p = p7_plans.len();
        let mut grid = vec![vec![vec![9000i32; cfg.worlds]; n_p]; n_c];
        for (ci, pi, costs) in results {
            grid[ci][pi] = costs;
        }
        let best_ci = if cfg.regret {
            // v2: truncated regret credit (MARGIN = 1100) per CRN (p7, world) + Bayesian prior blending.
            let mut replan_credit = vec![0.0f64; n_c];
            let denom = (n_p * cfg.worlds) as f64;
            for pi in 0..n_p {
                for wi in 0..cfg.worlds {
                    let mut top = i32::MAX;
                    for ci in 0..n_c {
                        top = top.min(grid[ci][pi][wi]);
                    }
                    for ci in 0..n_c {
                        let c = (1100 - (grid[ci][pi][wi] - top)).max(0) as f64;
                        replan_credit[ci] += c;
                    }
                }
            }
            let mut best = 0usize;
            let mut best_val = f64::NEG_INFINITY;
            for ci in 0..n_c {
                let rc = replan_credit[ci] / denom;
                let bc = scores[cands[ci]] as f64 / samples as f64;
                let val = cfg.alpha * bc + (1.0 - cfg.alpha) * rc;
                if val > best_val {
                    best_val = val;
                    best = ci;
                }
            }
            best
        } else {
            // v1 (#177): pure argmin of raw untruncated cost.
            let mut totals = vec![0i64; n_c];
            for ci in 0..n_c {
                for pi in 0..n_p {
                    for wi in 0..cfg.worlds {
                        totals[ci] += i64::from(grid[ci][pi][wi]);
                    }
                }
            }
            let mut best = 0usize;
            for ci in 1..n_c {
                if totals[ci] < totals[best] {
                    best = ci;
                }
            }
            best
        };
        if cfg.log {
            eprintln!(
                "kite_replan rem={} gap={} cands={} p7s={} flipped={}",
                rem,
                gap_milli,
                cands.len(),
                p7_plans.len(),
                best_ci != 0
            );
        }
        if cfg.swap_audit {
            if best_ci != 0 {
                let (gain, se) = self.eval_swap_pair(
                    first_states[cands[0]],
                    first_states[cands[best_ci]],
                    cap,
                    g,
                    rem,
                    holes,
                    q,
                    orig_mask,
                );
                eprintln!(
                    "{{\"swap\":true,\"rem\":{},\"gap\":{},\"gain\":{:.5},\"se\":{:.5}}}",
                    rem, gap_milli, gain, se
                );
            }
            // In swap-audit mode, keep the base trajectory untouched so v1 and v2 see identical boards.
            return;
        }
        if best_ci != 0 {
            let best_idx = cands[best_ci];
            if let Some(pos) = order.iter().position(|x| x.1 == best_idx) {
                order.swap(0, pos);
            }
        }
    }
    /// Paired-future counterfactual rollout comparing two candidate first moves (base vs replan)
    /// over 32 independent paired futures x 12 locks using fast V2 Wide (leaf.bin + net.bin).
    /// Returns (mean_rows_gained_by_alt, se) in rows (positive = alt is better).
    #[allow(clippy::too_many_arguments)]
    fn eval_swap_pair(
        &mut self,
        base_s: (u64, u8, u8),
        alt_s: (u64, u8, u8),
        cap: u64,
        g: usize,
        rem: usize,
        holes: &[u64; 20],
        q: &[u8; 16],
        orig_mask: u8,
    ) -> (f64, f64) {
        const FUTURES: usize = 32;
        const LOCKS: usize = 12;
        const W_ROLL: usize = 64;
        const FINAL_ROLL: usize = 16;
        // Pre-deal 32 paired future piece streams (length 24) and hole streams (length 28).
        struct RollFut {
            q: [u8; 26],
            holes: [u64; 28],
            bags: [u8; 26],
        }
        let mut futs = Vec::with_capacity(FUTURES);
        let mut rng = 0x517cc1b727220a95u64
            ^ cap.wrapping_mul(0x9e3779b97f4a7c15)
            ^ ((rem as u64) << 20);
        for _ in 0..FUTURES {
            let mut roll = || {
                rng ^= rng << 13;
                rng ^= rng >> 7;
                rng ^= rng << 17;
                (rng >> 32) as u32
            };
            let mut fq = [0u8; 26];
            let mut fbags = [127u8; 26];
            for i in 1..6 {
                fq[i] = q[i + 1];
            }
            let mut m = orig_mask;
            for j in 6..26 {
                if m == 0 {
                    m = 127;
                }
                let mut p = m;
                let pick = roll() % m.count_ones();
                for _ in 0..pick {
                    p &= p - 1;
                }
                fq[j] = p.trailing_zeros() as u8;
                m ^= 1 << fq[j];
                fbags[j] = if m == 0 { 127 } else { m };
            }
            let mut fh = [0u64; 28];
            for j in 0..g {
                fh[j] = holes[j];
            }
            for j in g..28 {
                loop {
                    let x = (roll() % 18 + 1) / 2;
                    let col = 1u64 << x;
                    if fh[j - 1] != col {
                        fh[j] = col;
                        break;
                    }
                }
            }
            futs.push(RollFut { q: fq, holes: fh, bags: fbags });
        }
        let flux = &self.flux;
        let diffs = spread(&mut self.work, &mut self.crew, &futs, |work, fut| {
            let mut run_one = |init: (u64, u8, u8)| -> f64 {
                let mut cur_cap = init.0;
                let mut cur_hand = init.1;
                let mut cur_d = init.2 as usize;
                let mut cur_rem = rem - cur_d;
                let mut layer = Vec::new();
                let mut tmp = Vec::new();
                let mut first = Vec::new();
                let mut fstates = [(0u64, 0u8, 0u8); 128];
                for step in 0..LOCKS {
                    if cur_rem == 0 {
                        return cur_d as f64;
                    }
                    let mut h20 = [0u64; 20];
                    let avail = (28 - cur_d).min(20);
                    h20[..avail].copy_from_slice(&fut.holes[cur_d..cur_d + avail]);
                    work.bag = fut.bags[step + 6];
                    layer.clear();
                    layer.push(Item {
                        cap: cur_cap,
                        hand: cur_hand,
                        ..Default::default()
                    });
                    first.clear();
                    let h_len = 6usize.min(cur_rem);
                    for depth in 1..=h_len {
                        work.layer(
                            flux,
                            &layer,
                            &mut tmp,
                            &h20,
                            fut.q[step + depth],
                            cur_rem,
                            depth,
                            W_ROLL,
                            &mut first,
                            true,
                            depth == h_len,
                        );
                        std::mem::swap(&mut layer, &mut tmp);
                        if depth == 1 {
                            for item in &layer {
                                let mut r = item.roots;
                                while r != 0 {
                                    let idx = r.trailing_zeros() as usize;
                                    r &= r - 1;
                                    fstates[idx] = (item.cap, item.hand, item.d);
                                }
                            }
                        }
                        if layer.is_empty() || layer[0].cost == GOAL {
                            break;
                        }
                    }
                    if layer.is_empty() {
                        return cur_d as f64 - 20.0;
                    }
                    if let (Some(net), true) = (&flux.net, layer[0].cost != GOAL) {
                        layer.truncate(FINAL_ROLL);
                        let boards: Vec<_> = layer
                            .iter()
                            .map(|x| (x.cap, x.hand, &h20[x.d as usize..x.d as usize + 4]))
                            .collect();
                        net.values(&mut work.room, &boards, work.bag, |i, v| {
                            let x = &mut layer[i];
                            let fade = ((cur_rem - x.d as usize) as f32 / 10.).min(1.);
                            x.cost += (1000. * fade * v) as i32;
                        });
                        layer.sort_unstable_by_key(|x| x.cost);
                    }
                    let chosen_idx = layer[0].roots.trailing_zeros() as usize;
                    let (nc, nh, nd) = fstates[chosen_idx];
                    cur_cap = nc;
                    cur_hand = nh;
                    cur_d += nd as usize;
                    cur_rem -= nd as usize;
                }
                // Terminal board value in rows (using leaf + net at the end of LOCKS).
                let mut h4 = [0u64; 4];
                for j in 0..4 {
                    h4[j] = fut.holes[cur_d + j];
                }
                let base_pen = predict(cur_cap, cur_hand, &h4, &flux.weights)
                    + 50 * (cur_cap >> 30).count_ones() as i32
                    + 5 * cur_cap.count_ones() as i32;
                let fade_milli = (cur_rem.min(10) as i64) * 100;
                let leaf_v = flux
                    .leaf
                    .as_ref()
                    .map_or(0, |lf| lf.value_milli(cur_cap, cur_hand, fut.bags[LOCKS + 5], &h4, fade_milli));
                let mut net_v = 0i32;
                if let Some(net) = &flux.net {
                    let boards = [(cur_cap, cur_hand, &h4[..])];
                    net.values(&mut work.room, &boards, fut.bags[LOCKS + 5], |_, v| {
                        let fade = (cur_rem as f32 / 10.).min(1.);
                        net_v = (1000. * fade * v) as i32;
                    });
                }
                let term_rows = (base_pen + leaf_v + net_v) as f64 / 1000.0;
                cur_d as f64 - term_rows
            };
            run_one(alt_s) - run_one(base_s)
        });
        let n = diffs.len() as f64;
        let mean = diffs.iter().sum::<f64>() / n;
        let se = (diffs.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / (n * (n - 1.0))).sqrt();
        (mean, se)
    }
    fn placement(&self, m: Move, g: usize) -> FastPlace {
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

#[derive(Clone, Copy)]
struct KiteReplanCfg {
    top_k: usize,
    margin: i64,
    w: usize,
    worlds: usize,
    width: usize,
    horizon: usize,
    final_n: usize,
    regret: bool,
    alpha: f64,
    swap_audit: bool,
    log: bool,
}
impl KiteReplanCfg {
    fn from_env() -> Self {
        static CFG: std::sync::OnceLock<KiteReplanCfg> = std::sync::OnceLock::new();
        *CFG.get_or_init(|| Self {
            top_k: std::env::var("KITE_REPLAN").map_or(0, |x| x.parse().unwrap()),
            margin: std::env::var("KITE_REPLAN_MARGIN").map_or(150, |x| x.parse().unwrap()),
            w: std::env::var("KITE_REPLAN_W").map_or(128, |x| x.parse().unwrap()),
            worlds: std::env::var("KITE_REPLAN_WORLDS").map_or(4, |x| x.parse().unwrap()),
            width: std::env::var("KITE_REPLAN_WIDTH").map_or(96, |x| x.parse().unwrap()),
            horizon: std::env::var("KITE_REPLAN_H").map_or(10, |x| x.parse().unwrap()),
            final_n: std::env::var("KITE_REPLAN_FINAL").map_or(32, |x| x.parse().unwrap()),
            regret: std::env::var("KITE_REPLAN_MODE").map_or(false, |x| x == "regret"),
            alpha: std::env::var("KITE_REPLAN_ALPHA").map_or(0.50, |x| x.parse().unwrap()),
            swap_audit: std::env::var("KITE_SWAP_AUDIT").is_ok(),
            log: std::env::var("KITE_REPLAN_LOG").is_ok(),
        })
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
