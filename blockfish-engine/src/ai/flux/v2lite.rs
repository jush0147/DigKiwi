//! Fast parameterized V2-Lite multi-world bitboard player & 2/3-step non-clairvoyant lookahead (Neon).
//! Strictly obeys Next-5 preview and visible-4-garbage-row observability at every step.

use super::*;
use crate::ai::fast::FastShapeTable;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Instant;

#[derive(Clone, Copy, Debug)]
pub struct V2LiteConfig {
    pub name: &'static str,
    pub prefix_w: usize,
    pub worlds: usize,
    pub width: usize,
    pub horizon: usize,
    pub final_n: usize,
}

#[derive(Clone, Copy, Debug)]
pub struct CloseDecision {
    pub cap: u64,
    pub q: [u8; 8],
    pub n: usize,
    pub mask: u8,
    pub holes: [u64; 10],
    pub g: usize,
    pub rem: usize,
    pub cap0: u64,
    pub hand0: u8,
    pub dug0: u8,
    pub cap1: u64,
    pub hand1: u8,
    pub dug1: u8,
    pub gap_milli: f64,
}

#[derive(Clone, Copy, Debug, Default)]
pub struct MetaFeatures {
    pub gap_milli: f64,
    pub d_mean_credit: f64,    // mean_credit(m1) - mean_credit(m0)
    pub d_prefix_bonus: f64,   // prefix_bonus(m1) - prefix_bonus(m0)
    pub d_clair_uplift: f64,   // (mean_credit - prefix_bonus)(m1) - (m0)
    pub d_win_rate: f64,       // win_rate(m1) - win_rate(m0)
    pub d_zero_rate: f64,      // zero_rate(m1) - zero_rate(m0)
    pub d_std_credit: f64,     // std_credit(m1) - std_credit(m0)
    pub d_p25_credit: f64,     // p25(m1) - p25(m0)
    pub d_p50_credit: f64,     // p50(m1) - p50(m0)
    pub d_p75_credit: f64,     // p75(m1) - p75(m0)
    pub beat_rate_1_over_0: f64,
    pub tie_rate: f64,
    pub d_dug: f64,            // dug1 - dug0
    pub d_refills: f64,        // refills1 - refills0
    pub d_cap_cells: f64,      // popcnt(cap1) - popcnt(cap0)
    pub d_cap_high: f64,       // popcnt(cap1>>30) - popcnt(cap0>>30)
    pub d_hole0_cov: f64,      // hole0_covered(m1) - (m0)
    pub d_holes_cov4: f64,     // holes_cov4(m1) - (m0)
    pub g_vis: f64,            // visible garbage rows (4..9)
    pub unseen_x_ddug: f64,    // (9 - g_vis) * (dug1 - dug0)
    pub bag_cnt: f64,          // remaining bag size (1..7)
    pub n_close_roots: f64,    // # roots within 150 mr of m0
}

#[derive(Clone, Copy, Debug)]
pub struct MetaDecision {
    pub cd: CloseDecision,
    pub feat: MetaFeatures,
}

#[derive(Clone)]
pub struct SampledFuture {
    pub pieces: Vec<u8>,
    pub bags: Vec<u8>,
    pub holes: Vec<u64>,
}

#[derive(Clone, Copy, Debug, Default)]
pub struct PairLookaheadStats {
    pub mean_d0: f64,
    pub mean_d1: f64,
    pub mean_v0: f64,
    pub mean_v1: f64,
    pub ovf0: usize,
    pub ovf1: usize,
    pub elapsed_ms: f64,
}

#[derive(Clone, Copy, Default)]
struct Item {
    roots: u128,
    cap: u64,
    cost: i32,
    hand: u8,
    d: u8,
}

#[derive(Clone, Copy, Default)]
pub struct StepResult {
    pub cap: u64,
    pub hand: u8,
    pub dug: u8,
}

pub struct V2LiteScratch {
    buf: Vec<Item>,
    table: Vec<usize>,
    prefix: Vec<Item>,
    layer: Vec<Item>,
    next: Vec<Item>,
    first: Vec<StepResult>,
    room: super::net::Room,
    bag: u8,
}

struct Rng(u64);
impl Rng {
    fn new(seed: u64) -> Self {
        Self(if seed == 0 { 0x9e3779b97f4a7c15 } else { seed })
    }
    #[inline]
    fn next_u32(&mut self) -> u32 {
        let mut x = self.0;
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        self.0 = x;
        (x >> 32) as u32
    }
}

impl V2LiteScratch {
    pub fn new() -> Self {
        Self {
            buf: Vec::with_capacity(2048),
            table: vec![usize::MAX; 8192],
            prefix: Vec::with_capacity(512),
            layer: Vec::with_capacity(256),
            next: Vec::with_capacity(256),
            first: Vec::with_capacity(128),
            room: Default::default(),
            bag: 127,
        }
    }

    fn expand_layer(
        &mut self,
        geom: &Search,
        src: &[Item],
        dst: &mut Vec<Item>,
        h: &[u64; 20],
        c: u8,
        rem: usize,
        depth: usize,
        w: usize,
        record_first: bool,
        final_layer: bool,
    ) {
        self.buf.clear();
        let mut bound = i32::MAX;
        let leaf = geom.leaf.as_ref();
        for parent in src {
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
                        let cap = sift(placed);
                        let cost = if dd >= rem {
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
                            let base = penalty - factor * dd as i32 - tail * cap.count_ones() as i32;
                            match leaf {
                                Some(lf) => {
                                    let c_adj = base + (factor - 1000) * dd as i32;
                                    if c_adj > bound.saturating_add(1000) {
                                        continue;
                                    }
                                    let fade_milli = ((rem - dd).min(10) as i64) * 100;
                                    c_adj + lf.value_milli(cap, hand, self.bag, &h[dd..dd + 4], fade_milli)
                                }
                                None => base,
                            }
                        };
                        if cost > bound {
                            continue;
                        }
                        let roots = if record_first {
                            if self.first.len() >= 128 {
                                continue;
                            }
                            let bit = 1u128 << self.first.len();
                            self.first.push(StepResult {
                                cap,
                                hand,
                                dug: dd as u8,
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
                        if self.buf.len() >= w * 2 + w / 2 && !record_first {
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
            let slot = &mut self.table[(hash >> 51) as usize];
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
            self.table[(hash >> 51) as usize] = usize::MAX;
        }
    }

    /// Single-thread V2-Lite decision strictly observing only:
    /// - `cap`, `hand`
    /// - `q_vis` (`[current, p1, p2, p3, p4, p5]`, len 6)
    /// - `h_vis` (visible garbage holes, len `g_vis` typically 4)
    /// - `mask` (remaining bag mask after `q_vis`)
    /// - `rem` (remaining garbage lines)
    pub(super) fn decide_step(
        &mut self,
        geom: &Search,
        cap: u64,
        hand: u8,
        q_vis: &[u8],
        h_vis: &[u64],
        mut mask: u8,
        rem: usize,
        cfg: &V2LiteConfig,
    ) -> Option<StepResult> {
        const MARGIN: i32 = 1100;
        const PRIOR: i64 = 15;

        let g = h_vis.len().min(10);
        let mut holes = [0u64; 20];
        holes[..g].copy_from_slice(&h_vis[..g]);

        let mut q = [0u8; 16];
        q[0] = hand;
        let mut n = 1;
        for &c in &q_vis[..6] {
            q[n] = c;
            n += 1;
        }
        if mask == 0 {
            mask = 127;
        }
        if mask.count_ones() == 1 {
            q[n] = mask.trailing_zeros() as u8;
            n += 1;
            mask = 127;
        }
        self.bag = mask;

        let horizon = cfg.horizon.min(15);
        let shared = (n - 1).min(if g == rem { n } else { g }).min(horizon);

        self.first.clear();
        let mut prefix = std::mem::take(&mut self.prefix);
        let mut tmp = std::mem::take(&mut self.next);
        prefix.clear();
        prefix.push(Item {
            cap,
            hand: q[0],
            ..Default::default()
        });

        for depth in 1..=shared {
            self.expand_layer(
                geom,
                &prefix,
                &mut tmp,
                &holes,
                q[depth],
                rem,
                depth,
                cfg.prefix_w,
                depth == 1,
                depth == shared,
            );
            std::mem::swap(&mut prefix, &mut tmp);
            if prefix.is_empty() || prefix[0].cost == GOAL {
                break;
            }
        }
        if prefix.is_empty() || self.first.is_empty() {
            self.prefix = prefix;
            self.next = tmp;
            return None;
        }

        let mut available = 0u128;
        for x in &prefix {
            available |= x.roots;
        }
        let mut scores = [0i64; 128];
        let mut samples = 0i64;

        if available.count_ones() > 1 && prefix[0].cost != GOAL && horizon > shared {
            let mut rng = Rng::new(
                0x519633d25dcd4e1u64 ^ cap.wrapping_mul(0x9e3779b97f4a7c15) ^ (rem as u64),
            );
            let mut layer = std::mem::take(&mut self.layer);
            for i in 0..cfg.worlds {
                let mut wq = q;
                let mut m = mask;
                for j in n..=horizon {
                    if m == 0 {
                        m = 127;
                    }
                    let mut p = m;
                    let idx = if j == n {
                        (i as u32) % m.count_ones()
                    } else {
                        rng.next_u32() % m.count_ones()
                    };
                    for _ in 0..idx {
                        p &= p - 1;
                    }
                    wq[j] = p.trailing_zeros() as u8;
                    m ^= 1 << wq[j];
                }
                let mut wh = holes;
                for j in g..20 {
                    loop {
                        let x = (rng.next_u32() % 18 + 1) / 2;
                        let col = 1u64 << x;
                        if wh[j - 1] != col {
                            wh[j] = col;
                            break;
                        }
                    }
                }
                self.bag = if m == 0 { 127 } else { m };
                layer.clear();
                layer.extend_from_slice(&prefix[..prefix.len().min(cfg.width)]);
                for depth in shared + 1..=horizon {
                    self.expand_layer(
                        geom,
                        &layer,
                        &mut tmp,
                        &wh,
                        wq[depth],
                        rem,
                        depth,
                        cfg.width,
                        false,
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
                if let (Some(net), true) = (&geom.net, layer[0].cost != GOAL && cfg.final_n > 0) {
                    layer.truncate(cfg.final_n);
                    let r0 = layer[0].roots;
                    let same_roots = layer.iter().all(|x| x.roots == r0);
                    if !same_roots {
                        let boards: Vec<_> = layer
                            .iter()
                            .map(|x| (x.cap, x.hand, &wh[x.d as usize..x.d as usize + 4]))
                            .collect();
                        let bag_w = self.bag;
                        net.values(&mut self.room, &boards, bag_w, |idx, v| {
                            let x = &mut layer[idx];
                            let fade = ((rem - x.d as usize) as f32 / 10.0).min(1.0);
                            x.cost += (1000.0 * fade * v) as i32;
                        });
                        layer.sort_unstable_by_key(|x| x.cost);
                    }
                }
                let best = layer[0].cost;
                let mut seen = 0u128;
                for x in &layer {
                    if x.cost >= best + MARGIN {
                        break;
                    }
                    let credit = MARGIN - (x.cost - best);
                    let mut fresh = x.roots & !seen;
                    while fresh != 0 {
                        let idx = fresh.trailing_zeros() as usize;
                        fresh &= fresh - 1;
                        scores[idx] += i64::from(credit);
                    }
                    seen |= x.roots;
                }
                samples += 1;
            }
            self.layer = layer;
        }

        let mut best_score = i64::MIN;
        let mut best_idx = 0usize;
        let mut seen = 0u128;
        for x in &prefix {
            let mut fresh = x.roots & !seen;
            while fresh != 0 {
                let idx = fresh.trailing_zeros() as usize;
                fresh &= fresh - 1;
                let bonus = (i64::from(MARGIN) - (x.cost - prefix[0].cost) as i64).max(0);
                let score = scores[idx] * 100 + bonus * (1 + samples * PRIOR);
                if score > best_score {
                    best_score = score;
                    best_idx = idx;
                }
            }
            seen |= x.roots;
        }

        let chosen = self.first[best_idx];
        self.prefix = prefix;
        self.next = tmp;
        Some(chosen)
    }

    /// Evaluate a board with flux + leaf + net (using 4 real holes).
    pub(super) fn eval_board_milli(
        &mut self,
        geom: &Search,
        cap: u64,
        hand: u8,
        h4: &[u64; 4],
        bag: u8,
        rem: usize,
    ) -> i32 {
        let mut h = [0u64; 8];
        h[..4].copy_from_slice(h4);
        let penalty = predict(cap, hand, &h, &geom.weights)
            + 50 * (cap >> 30).count_ones() as i32
            + 5 * cap.count_ones() as i32;
        let tail = match rem {
            1 => 24,
            2 => 16,
            3 => 8,
            _ => 0,
        };
        let mut cost = penalty - tail * cap.count_ones() as i32;
        if let Some(leaf) = &geom.leaf {
            let fade_milli = (rem.min(10) as i64) * 100;
            cost += leaf.value_milli(cap, hand, bag, &h[..4], fade_milli);
        }
        if let Some(net) = &geom.net {
            let boards = [(cap, hand, &h[..4])];
            let fade = (rem as f32 / 10.0).min(1.0);
            let mut delta = 0i32;
            net.values(&mut self.room, &boards, bag, |_, v| {
                delta = (1000.0 * fade * v) as i32;
            });
            cost += delta;
        }
        cost
    }

    /// Next-5-aware 4-ply non-clairvoyant terminal settlement (strictly uses only visible q_vis[0..4]
    /// and visible 4 holes h4; unseen holes >= 4 are legally sampled, never reading true future holes).
    /// Returns best cost in milli-rows (already subtracts 1000 * dd_during_settle).
    pub(super) fn settle_known4_milli(
        &mut self,
        geom: &Search,
        cap: u64,
        hand: u8,
        q_vis: &[u8],
        h4: &[u64; 4],
        bag: u8,
        rem: usize,
    ) -> i32 {
        let mut h = [0u64; 20];
        h[..4].copy_from_slice(h4);
        // Legally fill holes[4..12] deterministically from visible state to keep leaf/net in-distribution
        let mut rng = Rng::new(
            0x519633d25dcd4e1u64 ^ cap.wrapping_mul(0x9e3779b97f4a7c15) ^ (rem as u64) ^ (h4[3] << 5),
        );
        for j in 4..12 {
            loop {
                let x = (rng.next_u32() % 18 + 1) / 2;
                let col = 1u64 << x;
                if h[j - 1] != col {
                    h[j] = col;
                    break;
                }
            }
        }
        self.bag = bag;
        let mut layer = std::mem::take(&mut self.layer);
        let mut tmp = std::mem::take(&mut self.next);
        layer.clear();
        layer.push(Item {
            cap,
            hand,
            ..Default::default()
        });
        let plies = 4usize.min(rem);
        for d in 1..=plies {
            self.expand_layer(
                geom,
                &layer,
                &mut tmp,
                &h,
                q_vis[d - 1],
                rem,
                d,
                32,
                false,
                d == plies,
            );
            if tmp.is_empty() {
                break;
            }
            std::mem::swap(&mut layer, &mut tmp);
            if layer[0].cost == GOAL {
                break;
            }
        }
        let best = if layer.is_empty() {
            6000
        } else if layer[0].cost == GOAL {
            -(rem as i32) * 1000
        } else {
            if let Some(net) = &geom.net {
                layer.truncate(8);
                let boards: Vec<_> = layer
                    .iter()
                    .map(|x| (x.cap, x.hand, &h[x.d as usize..x.d as usize + 4]))
                    .collect();
                net.values(&mut self.room, &boards, bag, |idx, v| {
                    let x = &mut layer[idx];
                    let fade = ((rem - x.d as usize) as f32 / 10.0).min(1.0);
                    x.cost += (1000.0 * fade * v) as i32;
                });
                layer.sort_unstable_by_key(|x| x.cost);
            }
            layer[0].cost
        };
        self.layer = layer;
        self.next = tmp;
        best
    }
}

pub fn gen_stream(seed: u64, n_pieces: usize, n_holes: usize) -> (Vec<u8>, Vec<u64>) {
    let mut rng = Rng::new(seed);
    let mut pieces = Vec::with_capacity(n_pieces);
    let mut mask = 127u8;
    for _ in 0..n_pieces {
        if mask == 0 {
            mask = 127;
        }
        let idx = rng.next_u32() % mask.count_ones();
        let mut p = mask;
        for _ in 0..idx {
            p &= p - 1;
        }
        let c = p.trailing_zeros() as u8;
        mask ^= 1 << c;
        pieces.push(c);
    }
    let mut holes = Vec::with_capacity(n_holes);
    let mut prev = 0u64;
    for _ in 0..n_holes {
        loop {
            let x = (rng.next_u32() % 18 + 1) / 2;
            let col = 1u64 << x;
            if col != prev {
                holes.push(col);
                prev = col;
                break;
            }
        }
    }
    (pieces, holes)
}

#[derive(Debug, Clone)]
pub struct V2LadderResult {
    pub name: &'static str,
    pub games: usize,
    pub overflows: usize,
    pub mean_pieces_per_100l: f64,
    /// Single-core ms per step (total thread CPU time / steps).
    pub ms_per_step_1core: f64,
}

/// Parallel 4-thread benchmark of V2LiteConfigs on 32 calibration games (infinite-garbage 100L, strict h4).
pub fn bench_v2lite_ladder(seeds: &[u64], configs: &[V2LiteConfig]) -> Vec<V2LadderResult> {
    let fst = FastShapeTable::jstris_180();
    let mut geom = Search::new(&fst);
    geom.enable_v2_landings();
    geom.leaf = Some(super::leaf::Leaf::new());
    geom.net = Some(super::net::Net::new());
    let geom_ref = &geom;

    let streams: Vec<_> = seeds.iter().map(|&s| gen_stream(s, 500, 120)).collect();
    let mut results = Vec::new();

    for cfg in configs {
        let next_game = AtomicUsize::new(0);
        let t0 = Instant::now();
        let parts: Vec<(usize, usize, usize, f64)> = std::thread::scope(|s| {
            let mut handles = Vec::new();
            for _ in 0..4 {
                let ng = &next_game;
                let st_ref = &streams;
                handles.push(s.spawn(move || {
                    let mut sc = V2LiteScratch::new();
                    let mut tot_p = 0usize;
                    let mut tot_l = 0usize;
                    let mut ovf = 0usize;
                    let mut thread_ms = 0.0f64;
                    loop {
                        let gi = ng.fetch_add(1, Ordering::Relaxed);
                        if gi >= st_ref.len() {
                            break;
                        }
                        let (pieces, holes) = &st_ref[gi];
                        let mut cap = 0u64;
                        let mut hand = pieces[0];
                        let mut dug = 0usize;
                        let mut step = 0usize;
                        let gt0 = Instant::now();
                        while dug < 100 && step < 350 {
                            let q_vis = &pieces[step + 1..step + 7];
                            let h_vis = &holes[dug..dug + 4];
                            let seen = step + 7;
                            let in_cur_bag = seen % 7;
                            let mut bag = 127u8;
                            if in_cur_bag > 0 {
                                for &p in &pieces[seen - in_cur_bag..seen] {
                                    bag ^= 1 << p;
                                }
                            }
                            match sc.decide_step(geom_ref, cap, hand, q_vis, h_vis, bag, 100, cfg) {
                                Some(out) => {
                                    cap = out.cap;
                                    hand = out.hand;
                                    dug += out.dug as usize;
                                    step += 1;
                                }
                                None => {
                                    ovf += 1;
                                    break;
                                }
                            }
                        }
                        thread_ms += gt0.elapsed().as_secs_f64() * 1000.0;
                        if dug >= 100 {
                            tot_p += step;
                            tot_l += dug;
                        }
                    }
                    (tot_p, tot_l, ovf, thread_ms)
                }));
            }
            handles.into_iter().map(|h| h.join().unwrap()).collect()
        });
        let _wall = t0.elapsed();
        let mut tp = 0;
        let mut tl = 0;
        let mut ov = 0;
        let mut tms = 0.0;
        for (a, b, c, d) in parts {
            tp += a;
            tl += b;
            ov += c;
            tms += d;
        }
        let mean_p = if tl > 0 {
            (tp as f64) * 100.0 / (tl as f64)
        } else {
            f64::NAN
        };
        results.push(V2LadderResult {
            name: cfg.name,
            games: seeds.len(),
            overflows: ov,
            mean_pieces_per_100l: mean_p,
            ms_per_step_1core: tms / (tp.max(1) as f64),
        });
    }
    results
}

/// Generate `k` independent legal CRN futures from a `CloseDecision`.
pub fn gen_futures_for_decision(
    dec: &CloseDecision,
    k: usize,
    steps: usize,
    seed: u64,
    stratify_first: bool,
) -> Vec<SampledFuture> {
    let mut rng = Rng::new(seed);
    let total_pieces = steps + 8;
    let total_holes = (steps + 16).max(dec.g + 16);
    let mut futures = Vec::with_capacity(k);

    for i in 0..k {
        let mut pieces = Vec::with_capacity(total_pieces);
        let mut bags = Vec::with_capacity(steps + 2);

        for j in 2..dec.n {
            pieces.push(dec.q[j]);
        }
        let mut m = if dec.mask == 0 { 127 } else { dec.mask & 127 };
        let mut first_unknown = true;
        while pieces.len() < total_pieces {
            if m == 0 {
                m = 127;
            }
            let cnt = m.count_ones();
            let idx = if first_unknown && stratify_first {
                (i as u32) % cnt
            } else {
                rng.next_u32() % cnt
            };
            first_unknown = false;
            let mut p = m;
            for _ in 0..idx {
                p &= p - 1;
            }
            let c = p.trailing_zeros() as u8;
            m ^= 1 << c;
            pieces.push(c);
        }

        let mut cur_mask = if dec.mask == 0 { 127 } else { dec.mask & 127 };
        let mut consumed = dec.n - 2;
        for step in 0..=steps {
            let need_seen = step + 6;
            while consumed < need_seen {
                if cur_mask == 0 {
                    cur_mask = 127;
                }
                cur_mask ^= 1 << pieces[consumed];
                consumed += 1;
            }
            bags.push(if cur_mask == 0 { 127 } else { cur_mask });
        }

        let mut holes = Vec::with_capacity(total_holes);
        for j in 0..dec.g {
            holes.push(dec.holes[j]);
        }
        let mut prev = if dec.g > 0 { dec.holes[dec.g - 1] } else { 0 };
        while holes.len() < total_holes {
            loop {
                let x = (rng.next_u32() % 18 + 1) / 2;
                let col = 1u64 << x;
                if col != prev {
                    holes.push(col);
                    prev = col;
                    break;
                }
            }
        }
        futures.push(SampledFuture { pieces, bags, holes });
    }
    futures
}

pub struct V2LitePool {
    geom: Search,
    scratches: Vec<V2LiteScratch>,
}

impl V2LitePool {
    pub fn new(threads: usize) -> Self {
        let fst = FastShapeTable::jstris_180();
        let mut geom = Search::new(&fst);
        geom.enable_v2_landings();
        geom.leaf = Some(super::leaf::Leaf::new());
        geom.net = Some(super::net::Net::new());
        let scratches = (0..threads.max(1)).map(|_| V2LiteScratch::new()).collect();
        Self { geom, scratches }
    }

    pub fn lookahead_pair(
        &mut self,
        dec: &CloseDecision,
        futures: &[SampledFuture],
        steps: usize,
        cfg: &V2LiteConfig,
    ) -> PairLookaheadStats {
        lookahead_pair_with_geom(&self.geom, &mut self.scratches, dec, futures, steps, cfg)
    }
}

/// Evaluate candidate pair `(m0, m1)` via `steps` legal non-clairvoyant V2-Lite steps + direct
/// `flux+leaf+net` settlement on 4 real sampled holes.
/// Includes exact step-1 deduplication when `dug_init == 0` (at most 7 distinct visible states!).
pub(super) fn lookahead_pair_with_geom(
    geom: &Search,
    scratches: &mut [V2LiteScratch],
    dec: &CloseDecision,
    futures: &[SampledFuture],
    steps: usize,
    cfg: &V2LiteConfig,
) -> PairLookaheadStats {
    let t0 = Instant::now();
    let k = futures.len();

    // Exact step-1 cache per candidate when dug_init == 0 (all futures with same q_vis[0..6] and bag[0]
    // have identical step-1 input and deterministic V2-Lite output).
    // Key = (pieces[5], bags[0]) since pieces[0..5] are identical across all futures when n >= 7!
    let mut step1_cache0: [Option<Option<StepResult>>; 7] = [None; 7];
    let mut step1_cache1: [Option<Option<StepResult>>; 7] = [None; 7];
    let can_dedup = steps >= 1 && dec.n >= 7;

    if can_dedup && (dec.dug0 == 0 || dec.dug1 == 0) {
        // Collect distinct piece[5] values (at most 7) and compute step-1 in parallel
        let mut jobs: Vec<(u8, u8, usize)> = Vec::new(); // (cand 0/1, p5, first_future_idx)
        let mut seen0 = 0u8;
        let mut seen1 = 0u8;
        for (fi, f) in futures.iter().enumerate() {
            let p5 = f.pieces[5];
            if dec.dug0 == 0 && (seen0 & (1 << p5)) == 0 {
                seen0 |= 1 << p5;
                jobs.push((0, p5, fi));
            }
            if dec.dug1 == 0 && (seen1 & (1 << p5)) == 0 {
                seen1 |= 1 << p5;
                jobs.push((1, p5, fi));
            }
        }
        let next_j = AtomicUsize::new(0);
        let done: Vec<(u8, u8, Option<StepResult>)> = std::thread::scope(|s| {
            let mut hs = Vec::new();
            for sc in scratches.iter_mut() {
                let nj = &next_j;
                let jref = &jobs;
                hs.push(s.spawn(move || {
                    let mut out = Vec::new();
                    loop {
                        let ji = nj.fetch_add(1, Ordering::Relaxed);
                        if ji >= jref.len() {
                            break;
                        }
                        let (cand, p5, fi) = jref[ji];
                        let f = &futures[fi];
                        let (cap, hand) = if cand == 0 { (dec.cap0, dec.hand0) } else { (dec.cap1, dec.hand1) };
                        let g_vis = dec.rem.min(dec.g.max(4));
                        let res = sc.decide_step(
                            geom,
                            cap,
                            hand,
                            &f.pieces[0..6],
                            &f.holes[0..g_vis],
                            f.bags[0],
                            dec.rem,
                            cfg,
                        );
                        out.push((cand, p5, res));
                    }
                    out
                }));
            }
            let mut all = Vec::new();
            for h in hs {
                all.extend(h.join().unwrap());
            }
            all
        });
        for (cand, p5, res) in done {
            if cand == 0 {
                step1_cache0[p5 as usize] = Some(res);
            } else {
                step1_cache1[p5 as usize] = Some(res);
            }
        }
    }

    let c0_ref = &step1_cache0;
    let c1_ref = &step1_cache1;
    let next_f = AtomicUsize::new(0);
    let partials: Vec<(f64, f64, f64, f64, usize, usize)> = std::thread::scope(|s| {
        let mut hs = Vec::new();
        for sc in scratches.iter_mut() {
            let nf = &next_f;
            hs.push(s.spawn(move || {
                let mut sd0 = 0.0;
                let mut sd1 = 0.0;
                let mut sv0 = 0.0;
                let mut sv1 = 0.0;
                let mut ov0 = 0usize;
                let mut ov1 = 0usize;
                let run_cand = |sc: &mut V2LiteScratch,
                                cap0: u64,
                                hand0: u8,
                                dug0: usize,
                                f: &SampledFuture,
                                cache: &[Option<Option<StepResult>>; 7]|
                 -> (f64, f64, bool) {
                    let mut cap = cap0;
                    let mut hand = hand0;
                    let mut dug = dug0;
                    for step in 0..steps {
                        if dug >= dec.rem {
                            break;
                        }
                        let rem = dec.rem - dug;
                        let out = if step == 0 && dug0 == 0 && can_dedup {
                            cache[f.pieces[5] as usize].unwrap()
                        } else {
                            let g_vis = rem.min(dec.g.saturating_sub(dug).max(4));
                            sc.decide_step(
                                geom,
                                cap,
                                hand,
                                &f.pieces[step..step + 6],
                                &f.holes[dug..dug + g_vis],
                                f.bags[step],
                                rem,
                                cfg,
                            )
                        };
                        match out {
                            Some(sr) => {
                                cap = sr.cap;
                                hand = sr.hand;
                                dug += sr.dug as usize;
                            }
                            None => return (dug as f64, dug as f64 - 6.0, true),
                        }
                    }
                    let df = dug as f64;
                    if dug >= dec.rem {
                        return (df, df, false);
                    }
                    let rem_end = dec.rem - dug;
                    let h4 = [
                        f.holes[dug],
                        f.holes[dug + 1],
                        f.holes[dug + 2],
                        f.holes[dug + 3],
                    ];
                    let bag_end = f.bags[steps.min(f.bags.len() - 1)];
                    let cost_milli = sc.settle_known4_milli(
                        geom,
                        cap,
                        hand,
                        &f.pieces[steps..steps + 6],
                        &h4,
                        bag_end,
                        rem_end,
                    );
                    (df, df - (cost_milli as f64) / 1000.0, false)
                };
                loop {
                    let fi = nf.fetch_add(1, Ordering::Relaxed);
                    if fi >= k {
                        break;
                    }
                    let f = &futures[fi];
                    let (d0, v0, o0) = run_cand(sc, dec.cap0, dec.hand0, dec.dug0 as usize, f, c0_ref);
                    let (d1, v1, o1) = run_cand(sc, dec.cap1, dec.hand1, dec.dug1 as usize, f, c1_ref);
                    sd0 += d0;
                    sd1 += d1;
                    sv0 += v0;
                    sv1 += v1;
                    if o0 { ov0 += 1; }
                    if o1 { ov1 += 1; }
                }
                (sd0, sd1, sv0, sv1, ov0, ov1)
            }));
        }
        hs.into_iter().map(|h| h.join().unwrap()).collect()
    });

    let mut sd0 = 0.0;
    let mut sd1 = 0.0;
    let mut sv0 = 0.0;
    let mut sv1 = 0.0;
    let mut o0 = 0;
    let mut o1 = 0;
    for (a, b, c, d, e, f) in partials {
        sd0 += a;
        sd1 += b;
        sv0 += c;
        sv1 += d;
        o0 += e;
        o1 += f;
    }
    let kf = k.max(1) as f64;
    PairLookaheadStats {
        mean_d0: sd0 / kf,
        mean_d1: sd1 / kf,
        mean_v0: sv0 / kf,
        mean_v1: sv1 / kf,
        ovf0: o0,
        ovf1: o1,
        elapsed_ms: t0.elapsed().as_secs_f64() * 1000.0,
    }
}
