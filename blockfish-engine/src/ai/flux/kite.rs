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
    #[cfg(feature = "v3-eval-study")]
    bag: u8,
}
/// One sampled future: the queue, the holes and what is left of its last bag.
struct World {
    q: [u8; 16],
    holes: [u64; 20],
    #[cfg_attr(not(any(feature = "tail-study", feature = "v3-eval-study")), allow(dead_code))]
    bag: u8,
    #[cfg(feature = "v3-eval-study")]
    bags: [u8; 16],
}
/// Searches every world and keeps their order. The number of helpers changes
/// the time a decision takes, never the decision.
fn spread<R: Send>(
    work: &mut Scratch,
    crew: &mut [Scratch],
    worlds: &[World],
    search: impl Fn(&mut Scratch, &World) -> R + Sync,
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
            #[cfg(feature = "v3-eval-study")]
            bag: 127,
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
                            #[cfg(feature = "v3-eval-study")]
                            let base_pred = if rem > 12 {
                                let w_ref =
                                    geom.v3_v2_weights.as_deref().unwrap_or(&geom.weights);
                                let v2_extra = geom.v3_v2_extra.as_deref().map_or(0, |ex| {
                                    v3_eval::predict_v2_extra(cap, hand, &h[dd..], ex)
                                });
                                predict(cap, hand, &h[dd..], w_ref) + v2_extra
                            } else {
                                predict(cap, hand, &h[dd..], &geom.weights)
                            };
                            #[cfg(not(feature = "v3-eval-study"))]
                            let base_pred = predict(cap, hand, &h[dd..], &geom.weights);
                            let penalty = base_pred
                                + 50 * (cap >> 30).count_ones() as i32
                                + 5 * cap.count_ones() as i32;
                            let factor = if final_layer { 1000 } else { 920 };
                            let tail = match rem - dd {
                                1 => 24,
                                2 => 16,
                                3 => 8,
                                _ => 0,
                            };
                            let cost =
                                penalty - factor * dd as i32 - tail * cap.count_ones() as i32;
                            #[cfg(feature = "v3-eval-study")]
                            let cost = if let Some(ref narrow) = geom.v3_narrow {
                                let base_adj = cost + (factor - 1000) * dd as i32;
                                if geom.v3_prune_margin > 0
                                    && bound < i32::MAX
                                    && base_adj > bound.saturating_add(geom.v3_prune_margin)
                                {
                                    continue;
                                }
                                let n_val = narrow.eval_milli(
                                    cap,
                                    hand,
                                    self.bag,
                                    &h[dd..dd + 4],
                                    rem - dd,
                                    geom.v3_fade_rows,
                                    geom.v3_narrow_scale,
                                );
                                base_adj + n_val
                            } else {
                                cost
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
                        });
                        if self.buf.len() >= w * 4 && depth != 1 {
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

    #[cfg(feature = "v3-eval-study")]
    fn layer_merge_safe(
        &mut self,
        geom: &Search,
        unsafe_parents: &[Item],
        safe_top: &[Item],
        safe_cutoff: i32,
        dst: &mut Vec<Item>,
        h: &[u64; 20],
        c: u8,
        rem: usize,
        w: usize,
    ) {
        self.buf.clear();
        self.buf.extend_from_slice(safe_top);
        let mut bound = safe_cutoff;
        for parent in unsafe_parents {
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
                            let base_pred = if rem > 12 {
                                let w_ref =
                                    geom.v3_v2_weights.as_deref().unwrap_or(&geom.weights);
                                let v2_extra = geom.v3_v2_extra.as_deref().map_or(0, |ex| {
                                    v3_eval::predict_v2_extra(cap, hand, &h[dd..], ex)
                                });
                                predict(cap, hand, &h[dd..], w_ref) + v2_extra
                            } else {
                                predict(cap, hand, &h[dd..], &geom.weights)
                            };
                            let penalty = base_pred
                                + 50 * (cap >> 30).count_ones() as i32
                                + 5 * cap.count_ones() as i32;
                            let tail = match rem - dd {
                                1 => 24,
                                2 => 16,
                                3 => 8,
                                _ => 0,
                            };
                            let cost = penalty - 920 * dd as i32 - tail * cap.count_ones() as i32;
                            if let Some(ref narrow) = geom.v3_narrow {
                                let base_adj = cost - 80 * dd as i32;
                                if geom.v3_prune_margin > 0
                                    && bound < i32::MAX
                                    && base_adj > bound.saturating_add(geom.v3_prune_margin)
                                {
                                    continue;
                                }
                                let n_val = narrow.eval_milli(
                                    cap,
                                    hand,
                                    self.bag,
                                    &h[dd..dd + 4],
                                    rem - dd,
                                    geom.v3_fade_rows,
                                    geom.v3_narrow_scale,
                                );
                                base_adj + n_val
                            } else {
                                cost
                            }
                        };
                        if cost > bound {
                            continue;
                        }
                        self.buf.push(Item {
                            cap,
                            d: dd as u8,
                            hand,
                            cost,
                            roots: parent.roots,
                        });
                        if self.buf.len() >= w * 4 {
                            self.buf.select_nth_unstable_by_key(w * 2, |x| x.cost);
                            bound = bound.min(self.buf[w * 2].cost);
                            self.buf.truncate(w * 2);
                        }
                    }
                }
            }
        }
        self.buf.sort_unstable_by_key(|x| x.cost);
        dst.clear();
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
                    cutoff = x.cost;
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
    #[cfg(feature = "v3-eval-study")]
    pub(crate) fn set_v3_eval(&mut self, spec: v3_eval::V3Spec) {
        self.flux.set_v3_eval(spec);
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
        let mut prefix = vec![Item {
            cap,
            hand: q[0],
            ..Default::default()
        }];
        let mut tmp = vec![];
        self.work.nodes = 0;
        #[cfg(feature = "v3-eval-study")]
        {
            self.work.bag = mask;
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
                #[cfg(feature = "v3-eval-study")]
                let mut bags = [mask; 16];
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
                    m ^= 1 << q[j];
                    #[cfg(feature = "v3-eval-study")]
                    {
                        bags[j] = if m == 0 { 127 } else { m };
                    }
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
                dealt.push(World {
                    q,
                    holes,
                    bag: m,
                    #[cfg(feature = "v3-eval-study")]
                    bags,
                })
            }
            #[cfg(feature = "v3-eval-study")]
            let (use_grouped, safe_parents_nonempty, unsafe_parents, single_safe, single_cutoff, cached_safe, cached_cutoff) = {
                let can_group = self.flux.v3_grouped_d1
                    && shared + 1 < horizon
                    && (self.flux.v3_narrow.is_none() || self.flux.v3_exact_depth_bag);
                let mut safe_p = Vec::new();
                let mut unsafe_p = Vec::new();
                let mut s_safe = Vec::new();
                let mut s_cut = i32::MAX;
                let mut c_safe: [Vec<Item>; 7] = Default::default();
                let mut c_cut = [i32::MAX; 7];
                if can_group {
                    for &item in &prefix[..prefix.len().min(width)] {
                        if (item.d as usize) + 4 < g {
                            safe_p.push(item);
                        } else {
                            unsafe_p.push(item);
                        }
                    }
                    if !safe_p.is_empty() {
                        if shared + 1 < n {
                            self.work.bag = mask;
                            self.work.layer(
                                &self.flux,
                                &safe_p,
                                &mut s_safe,
                                &holes,
                                q[shared + 1],
                                rem,
                                shared + 1,
                                width,
                                &mut vec![],
                                true,
                                false,
                            );
                            if s_safe.len() >= width {
                                s_cut = s_safe[width - 1].cost;
                            }
                        } else {
                            let pieces: Vec<u8> = (0u8..7)
                                .filter(|&piece| (mask & (1 << piece)) != 0)
                                .collect();
                            if self.crew.is_empty() || pieces.len() <= 1 {
                                for piece in pieces {
                                    let nm = mask ^ (1 << piece);
                                    self.work.bag = if nm == 0 { 127 } else { nm };
                                    self.work.layer(
                                        &self.flux,
                                        &safe_p,
                                        &mut c_safe[piece as usize],
                                        &holes,
                                        piece,
                                        rem,
                                        shared + 1,
                                        width,
                                        &mut vec![],
                                        true,
                                        false,
                                    );
                                    if c_safe[piece as usize].len() >= width {
                                        c_cut[piece as usize] =
                                            c_safe[piece as usize][width - 1].cost;
                                    }
                                }
                            } else {
                                let flux = &self.flux;
                                let work_main = &mut self.work;
                                let crew_slice = &mut self.crew;
                                let safe_ref = safe_p.as_slice();
                                let holes_ref = &holes;
                                let next_p = AtomicUsize::new(0);
                                let run_p = |work: &mut Scratch| {
                                    let mut out = Vec::new();
                                    loop {
                                        let idx = next_p.fetch_add(1, Ordering::Relaxed);
                                        let Some(&piece) = pieces.get(idx) else {
                                            break out;
                                        };
                                        let nm = mask ^ (1 << piece);
                                        work.bag = if nm == 0 { 127 } else { nm };
                                        let mut dst = Vec::new();
                                        work.layer(
                                            flux,
                                            safe_ref,
                                            &mut dst,
                                            holes_ref,
                                            piece,
                                            rem,
                                            shared + 1,
                                            width,
                                            &mut vec![],
                                            true,
                                            false,
                                        );
                                        let cut = if dst.len() >= width {
                                            dst[width - 1].cost
                                        } else {
                                            i32::MAX
                                        };
                                        out.push((piece as usize, dst, cut));
                                    }
                                };
                                let all_p = std::thread::scope(|s| {
                                    let run_p = &run_p;
                                    let handles: Vec<_> = crew_slice
                                        .iter_mut()
                                        .map(|w| s.spawn(move || run_p(w)))
                                        .collect();
                                    let mut all = run_p(work_main);
                                    for h in handles {
                                        all.extend(h.join().unwrap());
                                    }
                                    all
                                });
                                for (pi, dst, cut) in all_p {
                                    c_safe[pi] = dst;
                                    c_cut[pi] = cut;
                                }
                            }
                        }
                    }
                }
                (can_group, !safe_p.is_empty(), unsafe_p, s_safe, s_cut, c_safe, c_cut)
            };
            let flux = &self.flux;
            #[cfg(feature = "tail-study")]
            let study = self.study;
            let search = |work: &mut Scratch, world: &World| {
                let mut layer = std::mem::take(&mut work.layer);
                let mut tmp = std::mem::take(&mut work.next);
                layer.clear();
                #[cfg(feature = "v3-eval-study")]
                let start_depth = if use_grouped && safe_parents_nonempty {
                    let depth = shared + 1;
                    work.bag = if flux.v3_exact_depth_bag {
                        world.bags[depth]
                    } else if world.bag == 0 {
                        127
                    } else {
                        world.bag
                    };
                    let (s_top, s_cut) = if shared + 1 < n {
                        (single_safe.as_slice(), single_cutoff)
                    } else {
                        let p = world.q[depth] as usize;
                        (cached_safe[p].as_slice(), cached_cutoff[p])
                    };
                    if unsafe_parents.is_empty() {
                        layer.extend_from_slice(s_top);
                    } else {
                        work.layer_merge_safe(
                            flux,
                            &unsafe_parents,
                            s_top,
                            s_cut,
                            &mut layer,
                            &world.holes,
                            world.q[depth],
                            rem,
                            width,
                        );
                    }
                    if layer.is_empty() || layer[0].cost == GOAL {
                        horizon + 1
                    } else {
                        shared + 2
                    }
                } else {
                    layer.extend_from_slice(&prefix[..prefix.len().min(width)]);
                    shared + 1
                };
                #[cfg(not(feature = "v3-eval-study"))]
                let start_depth = {
                    layer.extend_from_slice(&prefix[..prefix.len().min(width)]);
                    shared + 1
                };
                for depth in start_depth..=horizon {
                    #[cfg(feature = "v3-eval-study")]
                    {
                        work.bag = if flux.v3_exact_depth_bag {
                            world.bags[depth]
                        } else if world.bag == 0 {
                            127
                        } else {
                            world.bag
                        };
                    }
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
