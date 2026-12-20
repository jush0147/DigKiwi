//! First-principles parameterized search & diagnostic engine.
//! Strict Next-5 compliant for `decide()`; `decide_oracle()` is strictly for
//! offline theoretical-ceiling diagnostics on DEV seeds.
use super::*;
use crate::ai::fast::FastPlaceGen;
use crate::{ai::FastAI, Input};

#[derive(Clone, Copy, Debug)]
pub struct FpConfig {
    pub w: usize,
    pub width: usize,
    pub worlds: usize,
    pub horizon: usize,
    pub margin: i32,
    pub prior: i64,
    pub stratified_fix: bool,
    /// 0 = Kite truncated regret (MARGIN - (cost - top))
    /// 1 = Uncapped expected best-cost per root (pruned -> worst + 500)
    /// 2 = Risk-seeking exponential utility E[exp(-beta * (cost - top) / 1000)]
    pub agg_mode: u8,
    /// Used when agg_mode == 2 (or world tilting if world_temp != 0.0)
    pub world_temp: f64,
    pub mid_factor: i32,
    pub endgame_rem: usize,
    pub endgame_w: usize,
    pub endgame_width: usize,
    pub endgame_worlds: usize,
    pub endgame_horizon: usize,
    pub blend_eval: bool,
    pub root_div_cap: usize,
    /// If > 1, run 1-step exact Next-5 Expectimax over top-K close candidates.
    pub expectimax_k: usize,
    /// Dynamically boost beam width to 1536/512 when on-pace for fast tail.
    pub pace_boost: bool,
}

impl Default for FpConfig {
    fn default() -> Self {
        // Exact V2 Wide defaults
        Self {
            w: 768,
            width: 256,
            worlds: 12,
            horizon: 10,
            margin: 1100,
            prior: 15,
            stratified_fix: false,
            agg_mode: 0,
            world_temp: 0.0,
            mid_factor: 920,
            endgame_rem: 12,
            endgame_w: 1152,
            endgame_width: 256,
            endgame_worlds: 28,
            endgame_horizon: 12,
            blend_eval: false,
            root_div_cap: 0,
            expectimax_k: 0,
            pace_boost: false,
        }
    }
}

pub struct FpPilot {
    flux: Search,
    fst: FastShapeTable,
    buf: Vec<Item>,
    table: Vec<usize>,
    rich_weights: Option<std::sync::Arc<[i16; rich::RICH_SIZE]>>,
    pub nodes: usize,
    pub fallbacks: usize,
    pub cfg: FpConfig,
}

impl FpPilot {
    pub fn new(cfg: FpConfig) -> Self {
        Self::with_rich(cfg, None)
    }

    pub fn with_rich(
        cfg: FpConfig,
        rich_weights: Option<std::sync::Arc<[i16; rich::RICH_SIZE]>>,
    ) -> Self {
        let fst = FastShapeTable::jstris_180();
        let mut flux = Search::new(&fst);
        flux.enable_v2_landings();
        Self {
            flux,
            fst,
            buf: Vec::new(),
            table: vec![usize::MAX; 65536],
            rich_weights,
            nodes: 0,
            fallbacks: 0,
            cfg,
        }
    }

    pub fn set_rich_weights(&mut self, w: Option<std::sync::Arc<[i16; rich::RICH_SIZE]>>) {
        self.rich_weights = w;
    }

    fn layer(
        &mut self,
        layer: &[Item],
        dst: &mut Vec<Item>,
        h: &[u64; 40],
        c: u8,
        bag: u8,
        rem: usize,
        depth: usize,
        w: usize,
        first: &mut Vec<Move>,
        held: bool,
        final_layer: bool,
    ) {
        self.buf.clear();
        let mut bound = i32::MAX;
        let factor = if final_layer { 1000 } else { self.cfg.mid_factor };
        let rw_ref = self.rich_weights.as_deref();
        for parent in layer {
            let a = parent.cap;
            let d = parent.d as usize;
            let old = parent.hand;
            for (piece, hand, swap) in [(old, c, true), (c, old, false)] {
                if !swap && c == old {
                    continue;
                }
                let p = &self.flux.shapes[piece as usize];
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
                            let penalty = if let Some(rw) = rw_ref {
                                let rp = rich::rich_predict(cap, hand, bag, &h[dd..], rw);
                                if self.cfg.blend_eval {
                                    let fp = predict(cap, hand, &h[dd..], &self.flux.weights)
                                        + 50 * (cap >> 30).count_ones() as i32
                                        + 5 * cap.count_ones() as i32;
                                    (rp + fp) / 2
                                } else {
                                    rp
                                }
                            } else {
                                predict(cap, hand, &h[dd..], &self.flux.weights)
                                    + 50 * (cap >> 30).count_ones() as i32
                                    + 5 * cap.count_ones() as i32
                            };
                            let tail = match rem - dd {
                                1 => 24,
                                2 => 16,
                                3 => 8,
                                _ => 0,
                            };
                            penalty - factor * dd as i32 - tail * cap.count_ones() as i32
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
        let mut cutoff = i32::MAX;
        for x in &self.buf {
            if x.cost > cutoff {
                break;
            }
            let hash = (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
            let slot = &mut self.table[(hash >> 48) as usize];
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
            self.table[(hash >> 48) as usize] = usize::MAX;
        }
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

    fn fallback(
        &mut self,
        ai: &mut FastAI,
        s: &Snapshot,
        ctx: GameContext,
    ) -> Option<(FastPlace, Vec<Input>, i32, usize)> {
        self.fallbacks += 1;
        let moves = self.flux.plan(&self.fst, s, ctx, &mut vec![]);
        moves
            .into_iter()
            .find_map(|(m, c)| {
                ai.inputs_for_place(&s.matrix, m)
                    .map(|p| (m, p, c, self.flux.nodes))
            })
            .or_else(|| {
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

    pub fn decide(
        &mut self,
        ai: &mut FastAI,
        s: &Snapshot,
        ctx: GameContext,
        locks: usize,
    ) -> Option<(FastPlace, Vec<Input>, i32, usize)> {
        if let Some(res) = self.plan_next5(ai, s, ctx, locks) {
            return Some(res);
        }
        self.fallback(ai, s, ctx)
    }

    fn plan_next5(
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
        let mut cap = 0u64;
        for y in (g..b.rows as usize).rev() {
            cap = cap << 10 | (b.data[y] as u64 & ROW);
        }
        let mut holes = [0u64; 40];
        for d in 0..g {
            holes[d] = (!b.data[g - 1 - d]) as u64 & ROW;
        }
        assert_eq!(s.queue.len(), 6);
        let mut q = [0u8; 36];
        let mut n = 0;
        for &c in s.hold.iter().chain(s.queue.iter()) {
            q[n] = color_to_idx(c) as u8;
            n += 1;
        }
        let mut mask = ctx.next_bag_mask?;
        if mask.count_ones() == 1 {
            q[n] = mask.trailing_zeros() as u8;
            n += 1;
            mask = 127;
        }
        let left = 159usize.saturating_sub(locks);
        let mut w = self.cfg.w;
        let mut worlds = self.cfg.worlds;
        let mut width = self.cfg.width;
        let mut horizon = self.cfg.horizon;
        if self.cfg.pace_boost && locks >= 24 {
            let cleared = 100usize.saturating_sub(rem);
            // Fast-tail pace: >= 0.56 digs/piece + 1 line (top ~15% of trajectories)
            if (cleared as f64) >= 0.56 * (locks as f64) + 1.0 {
                w = w.max(1536);
                width = width.max(512);
            }
        }
        if rem <= self.cfg.endgame_rem {
            w = w.max(self.cfg.endgame_w);
            worlds = worlds.max(self.cfg.endgame_worlds);
            width = width.max(self.cfg.endgame_width);
            horizon = horizon.max(self.cfg.endgame_horizon);
        }
        let target = left > 0 && left <= horizon && rem <= left;
        if target {
            horizon = left;
        }
        horizon = horizon.min(34);

        let shared = (n - 1).min(if g == rem { n } else { g }).min(horizon);
        // Compute exact remaining bag_mask at each depth 1..=shared
        let mut bag_at = [127u8; 36];
        {
            let mut bm = 127u8;
            let base_offset = (locks + usize::from(s.hold.is_some())) % 7;
            // s.queue[0..6] starts at q[if s.hold.is_some() { 1 } else { 0 }]
            let q_start = usize::from(s.hold.is_some());
            // Fill prefix bag_at using exact 7-bag tracking on q[q_start..n]
            for (k, &piece) in q[q_start..n].iter().enumerate() {
                bm &= !(1u8 << piece);
                if (base_offset + k + 1) % 7 == 0 {
                    bm = 127;
                }
                let depth_idx = q_start + k;
                if depth_idx < 36 {
                    bag_at[depth_idx] = bm;
                }
            }
            bag_at[shared] = if mask == 0 { 127 } else { mask };
        }
        let mut first = Vec::new();
        let mut prefix = vec![Item {
            cap,
            hand: q[0],
            ..Default::default()
        }];
        let mut tmp = vec![];
        self.nodes = 0;
        for depth in 1..=shared {
            self.layer(
                &prefix,
                &mut tmp,
                &holes,
                q[depth],
                bag_at[depth],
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
        let mut available = 0u128;
        for x in &prefix {
            available |= x.roots;
        }
        let mut rng = 0x519633d25dcd4e1u64 ^ cap.wrapping_mul(0x9e3779b97f4a7c15) ^ (rem as u64);
        let mut layer = vec![];
        let mut scores = [0.0f64; 128];
        let mut finishes = [0i64; 128];
        let mut has_success = false;
        let mut total_weight = 0.0f64;

        let margin = self.cfg.margin;
        let agg_mode = self.cfg.agg_mode;
        let k_bag = mask.count_ones() as usize;

        if available.count_ones() > 1 && prefix[0].cost != GOAL && horizon > shared && worlds > 0 {
            let mut outcomes: Vec<(i32, i32, f64, Vec<(i32, u128)>)> = Vec::with_capacity(worlds);
            for i in 0..worlds {
                let mut roll = || {
                    rng ^= rng << 13;
                    rng ^= rng >> 7;
                    rng ^= rng << 17;
                    (rng >> 32) as u32
                };
                let mut m = mask;
                let mut first_bucket = 0usize;
                for j in n..=horizon {
                    if m == 0 {
                        m = 127;
                    }
                    let mut p = m;
                    let idx = if j == n {
                        let b_idx = i % m.count_ones() as usize;
                        first_bucket = b_idx;
                        b_idx as u32
                    } else {
                        roll() % m.count_ones()
                    };
                    for _ in 0..idx {
                        p &= p - 1;
                    }
                    q[j] = p.trailing_zeros() as u8;
                    m ^= 1 << q[j];
                    bag_at[j] = if m == 0 { 127 } else { m };
                }
                for j in g..40 {
                    loop {
                        let x = (roll() % 18 + 1) / 2;
                        let col = 1u64 << x;
                        if holes[j - 1] != col {
                            holes[j] = col;
                            break;
                        }
                    }
                }
                layer.clear();
                layer.extend_from_slice(&prefix[..prefix.len().min(width)]);
                for depth in shared + 1..=horizon {
                    self.layer(
                        &layer,
                        &mut tmp,
                        &holes,
                        q[depth],
                        bag_at[depth],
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
                }
                let best = layer[0].cost;
                let worst = layer.last().map_or(best + margin, |x| x.cost);
                let strat_w = if self.cfg.stratified_fix && k_bag > 0 {
                    let count_for_bucket = (worlds / k_bag) + usize::from(first_bucket < (worlds % k_bag));
                    1.0 / (k_bag as f64 * count_for_bucket as f64)
                } else {
                    1.0 / (worlds as f64)
                };
                let kept: Vec<(i32, u128)> = if agg_mode == 0 {
                    layer
                        .iter()
                        .take_while(|x| x.cost < best + margin)
                        .map(|x| (x.cost, x.roots))
                        .collect()
                } else {
                    layer.iter().map(|x| (x.cost, x.roots)).collect()
                };
                outcomes.push((best, worst, strat_w, kept));
            }

            let anchor = outcomes.iter().map(|(c, _, _, _)| *c).min()?;
            let theta = self.cfg.world_temp.max(0.05);
            for (top, worst, strat_w, moves) in outcomes {
                let tilt_w = if agg_mode != 3 && self.cfg.world_temp != 0.0 && anchor != GOAL {
                    (-self.cfg.world_temp * (top - anchor) as f64 / 1000.0).exp().max(1e-4)
                } else {
                    1.0
                };
                let weight = strat_w * tilt_w;
                total_weight += weight;
                let success = target && top == GOAL;
                has_success |= success;
                let mut seen = 0u128;
                for (cost, roots) in moves {
                    let mut fresh = roots & !seen;
                    if fresh == 0 {
                        continue;
                    }
                    let credit = match agg_mode {
                        0 => (margin - (cost - top)) as f64,
                        1 => -(cost - top) as f64,
                        3 => {
                            // True Cramér risk-sensitive exponential utility: E[exp(-theta * cost / 1000)]
                            let rel = (cost - anchor).clamp(-10000, 10000) as f64 / 1000.0;
                            (-theta * rel).exp()
                        }
                        _ => (-(cost - top) as f64 / 1000.0).exp() * 1000.0,
                    };
                    while fresh != 0 {
                        let idx = fresh.trailing_zeros() as usize;
                        fresh &= fresh - 1;
                        scores[idx] += weight * credit;
                        if success {
                            finishes[idx] += 1;
                        }
                    }
                    seen |= roots;
                }
                if agg_mode == 1 {
                    let miss_penalty = -((worst - top) + 500) as f64;
                    let mut missed = available & !seen;
                    while missed != 0 {
                        let idx = missed.trailing_zeros() as usize;
                        missed &= missed - 1;
                        scores[idx] += weight * miss_penalty;
                    }
                } else if agg_mode == 3 {
                    let miss_rel = ((worst + 500) - anchor).clamp(-10000, 10000) as f64 / 1000.0;
                    let miss_credit = (-theta * miss_rel).exp();
                    let mut missed = available & !seen;
                    while missed != 0 {
                        let idx = missed.trailing_zeros() as usize;
                        missed &= missed - 1;
                        scores[idx] += weight * miss_credit;
                    }
                }
            }
            if agg_mode == 3 && total_weight > 0.0 {
                // Convert E[exp(-theta * (cost - anchor)/1000)] to certainty equivalent in milli-lines
                for idx in 0..first.len() {
                    if (available & (1u128 << idx)) != 0 {
                        let avg_exp = (scores[idx] / total_weight).max(1e-30);
                        scores[idx] = (avg_exp.ln() / theta) * 1000.0 * total_weight;
                    }
                }
            }
        }

        let mut order: Vec<((i64, i64), usize)> = Vec::new();
        let mut seen = 0u128;
        let prior_frac = self.cfg.prior as f64 / 100.0;
        for x in &prefix {
            let mut fresh = x.roots & !seen;
            while fresh != 0 {
                let idx = fresh.trailing_zeros() as usize;
                fresh &= fresh - 1;
                let bonus = if agg_mode == 1 || agg_mode == 3 {
                    -(x.cost - prefix[0].cost) as f64
                } else {
                    (margin - (x.cost - prefix[0].cost)).max(0) as f64
                };
                let world_avg = if total_weight > 0.0 {
                    scores[idx] / total_weight
                } else {
                    0.0
                };
                let combined = world_avg + prior_frac * bonus;
                let wins = if has_success { finishes[idx] } else { 0 };
                order.push(((wins, (combined * 1000.0).round() as i64), idx));
            }
            seen |= x.roots;
        }
        order.sort_by_key(|x| std::cmp::Reverse(x.0));

        // 1-Step Exact Next-5 Expectimax over close top-K candidates
        if self.cfg.expectimax_k >= 2
            && order.len() >= 2
            && !has_success
            && rem > 12
            && s.hold.is_some()
            && (order[0].0 .1 - order[1].0 .1) <= 220_000
        {
            let top_sc = order[0].0 .1;
            let mut cands: Vec<(usize, FastPlace, Vec<Input>)> = Vec::new();
            for &((_, sc), idx) in &order {
                if sc < top_sc - 220_000 && cands.len() >= 2 {
                    break;
                }
                let fp = self.placement(first[idx], g);
                if let Some(keys) = ai.inputs_for_place(&s.matrix, fp) {
                    cands.push((idx, fp, keys));
                    if cands.len() >= self.cfg.expectimax_k {
                        break;
                    }
                }
            }
            if cands.len() >= 2 {
                // Pre-generate common random suffixes & holes for each exact p_new in mask
                let mut ex_rng = 0xa0761d6478bd642fu64
                    ^ cap.wrapping_mul(0xe7037ed1a0b428db)
                    ^ (rem as u64);
                let mut ex_roll = || {
                    ex_rng ^= ex_rng << 13;
                    ex_rng ^= ex_rng >> 7;
                    ex_rng ^= ex_rng << 17;
                    (ex_rng >> 32) as u32
                };
                // Collect exact p_new pieces from mask
                let mut next_pieces = Vec::with_capacity(7);
                let mut mm = if mask == 0 { 127 } else { mask };
                while mm != 0 {
                    let p = mm.trailing_zeros() as u8;
                    next_pieces.push(p);
                    mm &= mm - 1;
                }
                // For each p_new, sample 7 worlds of 3 extra pieces + common holes
                const EX_WORLDS: usize = 7;
                const EX_EXTRA: usize = 3; // total depth 6 + 3 = 9
                let mut world_q: Vec<[[u8; EX_EXTRA]; EX_WORLDS]> = Vec::with_capacity(next_pieces.len());
                let mut world_h: Vec<[[u64; 40]; EX_WORLDS]> = Vec::with_capacity(next_pieces.len());
                for &p_new in &next_pieces {
                    let mut m2 = (if mask == 0 { 127 } else { mask }) ^ (1 << p_new);
                    if m2 == 0 {
                        m2 = 127;
                    }
                    let mut wq = [[0u8; EX_EXTRA]; EX_WORLDS];
                    let mut wh = [holes; EX_WORLDS];
                    for wi in 0..EX_WORLDS {
                        let mut bm = m2;
                        for step in 0..EX_EXTRA {
                            if bm == 0 {
                                bm = 127;
                            }
                            let mut bp = bm;
                            let pick = if step == 0 {
                                wi as u32 % bm.count_ones()
                            } else {
                                ex_roll() % bm.count_ones()
                            };
                            for _ in 0..pick {
                                bp &= bp - 1;
                            }
                            let piece = bp.trailing_zeros() as u8;
                            wq[wi][step] = piece;
                            bm ^= 1 << piece;
                        }
                        for j in g..40 {
                            loop {
                                let x = (ex_roll() % 18 + 1) / 2;
                                let col = 1u64 << x;
                                if wh[wi][j - 1] != col {
                                    wh[wi][j] = col;
                                    break;
                                }
                            }
                        }
                    }
                    world_q.push(wq);
                    world_h.push(wh);
                }

                let mut best_cand = 0usize;
                let mut best_ev = f64::INFINITY;
                let mut dummy_first = Vec::new();
                let mut ex_prefix = Vec::new();
                let mut ex_layer = Vec::new();
                let mut ex_tmp = Vec::new();

                for (ci, &(idx, _, _)) in cands.iter().enumerate() {
                    let m = first[idx];
                    let p_shape = &self.flux.shapes[m.piece as usize];
                    let Some(shape) = p_shape.forms.iter().find(|f| f.rot == m.rot) else {
                        continue;
                    };
                    let pos_i = (m.pos + 10) as u32;
                    let (placed, dd) = if pos_i < 10 {
                        (cap | ((shape.mask >> 10) << pos_i), 1usize)
                    } else {
                        (cap | (shape.mask << (pos_i - 10)), 0usize)
                    };
                    let cap1 = sift(placed);
                    let hand1 = if m.swap { q[1] } else { q[0] };
                    let rem1 = rem - dd;

                    let mut ev_sum = 0.0f64;
                    for (pi, &p_new) in next_pieces.iter().enumerate() {
                        // Build post-reveal known queue: q2[0] = hand1, q2[1..=6] = q[2..=6] + p_new (or q[2..n])
                        let mut q2 = [0u8; 10];
                        q2[0] = hand1;
                        let mut len2 = 1usize;
                        for j in 2..n {
                            if len2 < 7 {
                                q2[len2] = q[j];
                                len2 += 1;
                            }
                        }
                        if len2 < 7 {
                            q2[len2] = p_new;
                            len2 += 1;
                        }
                        let shared2 = (len2 - 1).min(6);
                        // Shift holes by dd
                        let mut h_base = [0u64; 40];
                        h_base[..40 - dd].copy_from_slice(&holes[dd..]);

                        ex_prefix.clear();
                        ex_prefix.push(Item {
                            cap: cap1,
                            hand: q2[0],
                            ..Default::default()
                        });
                        dummy_first.clear();
                        let mut ok = true;
                        for depth in 1..=shared2 {
                            self.layer(
                                &ex_prefix,
                                &mut ex_tmp,
                                &h_base,
                                q2[depth],
                                127,
                                rem1,
                                depth,
                                256,
                                &mut dummy_first,
                                true,
                                depth == shared2,
                            );
                            if ex_tmp.is_empty() {
                                ok = false;
                                break;
                            }
                            std::mem::swap(&mut ex_prefix, &mut ex_tmp);
                        }
                        if !ok {
                            ev_sum += 20000.0;
                            continue;
                        }
                        let mut w_sum = 0.0f64;
                        for wi in 0..EX_WORLDS {
                            let mut hw = [0u64; 40];
                            hw[..40 - dd].copy_from_slice(&world_h[pi][wi][dd..]);
                            ex_layer.clear();
                            ex_layer.extend_from_slice(&ex_prefix[..ex_prefix.len().min(96)]);
                            for step in 0..EX_EXTRA {
                                self.layer(
                                    &ex_layer,
                                    &mut ex_tmp,
                                    &hw,
                                    world_q[pi][wi][step],
                                    127,
                                    rem1,
                                    shared2 + 1 + step,
                                    96,
                                    &mut dummy_first,
                                    true,
                                    step + 1 == EX_EXTRA,
                                );
                                if ex_tmp.is_empty() {
                                    break;
                                }
                                std::mem::swap(&mut ex_layer, &mut ex_tmp);
                            }
                            let best_c = ex_layer.first().map_or(10000, |x| x.cost);
                            w_sum += (best_c - 1000 * dd as i32) as f64;
                        }
                        ev_sum += w_sum / EX_WORLDS as f64;
                    }
                    let ev = ev_sum / next_pieces.len() as f64;
                    if ev < best_ev {
                        best_ev = ev;
                        best_cand = ci;
                    }
                }
                let (_, fp, keys) = cands.swap_remove(best_cand);
                return Some((fp, keys, prefix[0].cost, self.nodes));
            }
        }

        for ((_, _), idx) in order {
            let fp = self.placement(first[idx], g);
            if let Some(keys) = ai.inputs_for_place(&s.matrix, fp) {
                return Some((fp, keys, prefix[0].cost, self.nodes));
            }
        }
        None
    }

    /// DIAGNOSTIC ONLY: Full or partial information oracle on DEV seeds:
    /// oracle_mode 1 = both pieces & holes known
    /// oracle_mode 2 = pieces known, holes unknown (sampled from JstrisRounded across worlds)
    /// oracle_mode 3 = holes known, pieces unknown (sampled from 7-bag across worlds)
    pub fn decide_oracle(
        &mut self,
        ai: &mut FastAI,
        s: &Snapshot,
        ctx: GameContext,
        future_pieces: &[u8],
        future_holes: &[u64],
        oracle_mode: u8,
    ) -> Option<(FastPlace, Vec<Input>, i32, usize)> {
        let g = ctx.garbage_rows? as usize;
        let rem = ctx.remaining_garbage? as usize;
        let b = FastBoard::from_basic_matrix(&s.matrix, g as u16);
        if b.rows as usize > g + 6 {
            return self.fallback(ai, s, ctx);
        }
        let mut cap = 0u64;
        for y in (g..b.rows as usize).rev() {
            cap = cap << 10 | (b.data[y] as u64 & ROW);
        }
        let mut true_holes = [0u64; 40];
        for d in 0..g.min(40) {
            true_holes[d] = (!b.data[g - 1 - d]) as u64 & ROW;
        }
        for d in g..40 {
            let extra_idx = d - g;
            true_holes[d] = if extra_idx < future_holes.len() {
                future_holes[extra_idx]
            } else {
                1
            };
        }
        let mut true_q = [0u8; 36];
        let mut n_vis = 0;
        for &c in s.hold.iter().chain(s.queue.iter()) {
            true_q[n_vis] = color_to_idx(c) as u8;
            n_vis += 1;
        }
        let mut n_tot = n_vis;
        for &p in future_pieces {
            if n_tot >= 36 {
                break;
            }
            true_q[n_tot] = p;
            n_tot += 1;
        }
        let horizon = self.cfg.horizon.min(n_tot - 1).min(34);
        if oracle_mode == 1 {
            let mut first = Vec::new();
            let mut layer = vec![Item {
                cap,
                hand: true_q[0],
                ..Default::default()
            }];
            let mut tmp = vec![];
            self.nodes = 0;
            for depth in 1..=horizon {
                self.layer(
                    &layer,
                    &mut tmp,
                    &true_holes,
                    true_q[depth],
                    127,
                    rem,
                    depth,
                    self.cfg.w,
                    &mut first,
                    if depth == 1 { s.hold.is_some() } else { true },
                    depth == horizon,
                );
                if tmp.is_empty() {
                    break;
                }
                std::mem::swap(&mut layer, &mut tmp);
                if layer[0].cost == GOAL {
                    break;
                }
            }
            let mut seen = 0u128;
            for x in &layer {
                let mut fresh = x.roots & !seen;
                while fresh != 0 {
                    let idx = fresh.trailing_zeros() as usize;
                    fresh &= fresh - 1;
                    let fp = self.placement(first[idx], g);
                    if let Some(keys) = ai.inputs_for_place(&s.matrix, fp) {
                        return Some((fp, keys, x.cost, self.nodes));
                    }
                }
                seen |= x.roots;
            }
            return self.fallback(ai, s, ctx);
        }

        // Partial oracle (mode 2 = pieces known / holes sampled; mode 3 = holes known / pieces sampled)
        let mut mask = ctx.next_bag_mask?;
        let mut n_known = n_vis;
        if oracle_mode == 3 && mask.count_ones() == 1 {
            true_q[n_known] = mask.trailing_zeros() as u8;
            n_known += 1;
            mask = 127;
        }
        let shared = if oracle_mode == 2 {
            g.min(horizon)
        } else {
            (n_known - 1).min(horizon)
        };
        let mut first = Vec::new();
        let mut prefix = vec![Item {
            cap,
            hand: true_q[0],
            ..Default::default()
        }];
        let mut tmp = vec![];
        self.nodes = 0;
        for depth in 1..=shared {
            self.layer(
                &prefix,
                &mut tmp,
                &true_holes,
                true_q[depth],
                127,
                rem,
                depth,
                self.cfg.w,
                &mut first,
                s.hold.is_some(),
                depth == shared,
            );
            std::mem::swap(&mut prefix, &mut tmp);
            if prefix.first()?.cost == GOAL {
                break;
            }
        }
        let worlds = self.cfg.worlds.max(14);
        let width = self.cfg.width;
        let margin = self.cfg.margin;
        let mut rng = 0x519633d25dcd4e1u64 ^ cap.wrapping_mul(0x9e3779b97f4a7c15) ^ (rem as u64);
        let mut scores = [0.0f64; 128];
        let mut layer = vec![];
        for wi in 0..worlds {
            let mut roll = || {
                rng ^= rng << 13;
                rng ^= rng >> 7;
                rng ^= rng << 17;
                (rng >> 32) as u32
            };
            let mut q = true_q;
            let mut h = true_holes;
            if oracle_mode == 2 {
                // Sample unknown holes g..40
                for j in g..40 {
                    loop {
                        let x = (roll() % 18 + 1) / 2;
                        let col = 1u64 << x;
                        if h[j - 1] != col {
                            h[j] = col;
                            break;
                        }
                    }
                }
            } else {
                // Sample unknown pieces n_known..=horizon
                let mut m = mask;
                for j in n_known..=horizon {
                    if m == 0 {
                        m = 127;
                    }
                    let mut p = m;
                    let pick = if j == n_known {
                        wi as u32 % m.count_ones()
                    } else {
                        roll() % m.count_ones()
                    };
                    for _ in 0..pick {
                        p &= p - 1;
                    }
                    q[j] = p.trailing_zeros() as u8;
                    m ^= 1 << q[j];
                }
            }
            layer.clear();
            layer.extend_from_slice(&prefix[..prefix.len().min(width)]);
            for depth in shared + 1..=horizon {
                self.layer(
                    &layer,
                    &mut tmp,
                    &h,
                    q[depth],
                    127,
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
                std::mem::swap(&mut layer, &mut tmp);
                if layer[0].cost == GOAL {
                    break;
                }
            }
            let top = layer[0].cost;
            let mut seen = 0u128;
            for x in layer.iter().take_while(|x| x.cost < top + margin) {
                let mut fresh = x.roots & !seen;
                while fresh != 0 {
                    let idx = fresh.trailing_zeros() as usize;
                    fresh &= fresh - 1;
                    scores[idx] += (margin - (x.cost - top)) as f64;
                }
                seen |= x.roots;
            }
        }
        let mut order: Vec<(i64, usize)> = Vec::new();
        let mut seen = 0u128;
        for x in &prefix {
            let mut fresh = x.roots & !seen;
            while fresh != 0 {
                let idx = fresh.trailing_zeros() as usize;
                fresh &= fresh - 1;
                order.push(((scores[idx] * 100.0).round() as i64, idx));
            }
            seen |= x.roots;
        }
        order.sort_by_key(|x| std::cmp::Reverse(x.0));
        for (_, idx) in order {
            let fp = self.placement(first[idx], g);
            if let Some(keys) = ai.inputs_for_place(&s.matrix, fp) {
                return Some((fp, keys, prefix[0].cost, self.nodes));
            }
        }
        self.fallback(ai, s, ctx)
    }

    /// Run a deterministic V2-landing beam search over `q[0..k]` pieces (with `hand` initially held)
    /// and return the final beam states `(cap, hand, digs, cost)`. Used for offline FVI training.
    pub fn rollout_block(
        &mut self,
        cap: u64,
        hand: u8,
        holes: &[u64; 40],
        q: &[u8],
        bags: &[u8],
        width: usize,
    ) -> Vec<(u64, u8, u8, i32)> {
        let mut first = Vec::new();
        let mut layer = vec![Item {
            cap,
            hand,
            ..Default::default()
        }];
        let mut tmp = Vec::new();
        let k = q.len();
        for depth in 1..=k {
            self.layer(
                &layer,
                &mut tmp,
                holes,
                q[depth - 1],
                bags[depth - 1],
                100,
                depth,
                width,
                &mut first,
                true,
                depth == k,
            );
            if tmp.is_empty() {
                return Vec::new();
            }
            std::mem::swap(&mut layer, &mut tmp);
        }
        layer
            .into_iter()
            .map(|x| (x.cap, x.hand, x.d, x.cost))
            .collect()
    }
}
