//! Audit of `wide_v2_48_net` internal bottlenecks (Neon):
//! Part 1: Exact `FINAL = 64` vs `256` leaf truncation audit (champion rank distribution,
//!         exact move agreement & 256-leaf regret for FINAL in {16, 24, 32, 48, 64, 96, 128, 256},
//!         plus 4-core wall-time profiling of prefix vs world-beam vs net.bin).
//! Part 2: Exact 2D Orthogonal Stratified Sampling `(q[n], holes[g])` vs 1D `q[n]` variance reduction.

use super::*;
use crate::ai::fast::{color_to_idx, FastBoard, FastShapeTable};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Instant;

const MARGIN: i32 = 1100;
const PRIOR: i64 = 15;
pub const FINALS: [usize; 8] = [16, 24, 32, 48, 64, 96, 128, 256];

#[derive(Clone, Copy, Default)]
struct Item {
    roots: u128,
    cap: u64,
    cost: i32,
    hand: u8,
    d: u8,
}

struct World {
    q: [u8; 16],
    holes: [u64; 20],
    bag: u8,
}

struct Scratch {
    buf: Vec<Item>,
    table: Vec<usize>,
    layer: Vec<Item>,
    next: Vec<Item>,
    bag: u8,
    room: super::net::Room,
}

impl Scratch {
    fn new() -> Self {
        Self {
            buf: Vec::with_capacity(4096),
            table: vec![usize::MAX; 16384],
            layer: Vec::with_capacity(512),
            next: Vec::with_capacity(512),
            bag: 127,
            room: Default::default(),
        }
    }

    fn expand(
        &mut self,
        geom: &Search,
        src: &[Item],
        dst: &mut Vec<Item>,
        h: &[u64; 20],
        c: u8,
        rem: usize,
        depth: usize,
        w: usize,
        n_first: &mut usize,
        final_layer: bool,
    ) {
        self.buf.clear();
        let mut bound = i32::MAX;
        let leaf = geom.leaf.as_ref().unwrap();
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
                        let cost = if dd == rem {
                            GOAL
                        } else {
                            let penalty = predict(cap, hand, &h[dd..], &geom.weights)
                                + 50 * (cap >> 30).count_ones() as i32
                                + 5 * cap.count_ones() as i32;
                            let tail = match rem - dd {
                                1 => 24,
                                2 => 16,
                                3 => 8,
                                _ => 0,
                            };
                            let base = penalty - 1000 * dd as i32 - tail * cap.count_ones() as i32;
                            if base > bound.saturating_add(1000) {
                                continue;
                            }
                            let fade_milli = ((rem - dd).min(10) as i64) * 100;
                            base + leaf.value_milli(cap, hand, self.bag, &h[dd..dd + 4], fade_milli)
                        };
                        let _ = final_layer;
                        if cost > bound {
                            continue;
                        }
                        let roots = if depth == 1 {
                            if *n_first == 128 {
                                continue;
                            }
                            let bit = 1u128 << *n_first;
                            *n_first += 1;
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

#[derive(Clone)]
pub struct BoardState {
    pub cap: u64,
    pub holes: [u64; 20],
    pub g: usize,
    pub rem: usize,
    pub q: [u8; 16],
    pub n: usize,
    pub mask: u8,
}

impl BoardState {
    pub fn from_snapshot(s: &Snapshot, ctx: GameContext) -> Option<Self> {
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
        let mut holes = [0u64; 20];
        for d in 0..g {
            holes[d] = (!b.data[g - 1 - d]) as u64 & ROW;
        }
        let mut q = [0u8; 16];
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
        Some(Self { cap, holes, g, rem, q, n, mask })
    }
}

#[derive(Default, Clone, Debug)]
pub struct FinalAuditSummary {
    pub boards_audited: usize,
    pub worlds_audited: usize,
    /// Histogram of pre-net rank (0..256) of the true post-net champion leaf in each world.
    /// Buckets: [0..16, 16..32, 32..48, 48..64, 64..96, 96..128, 128..192, 192..256]
    pub champ_rank_hist: [usize; 8],
    /// Exact move agreement with FINAL=256 for each F in FINALS.
    pub move_agree: [usize; 8],
    /// Sum of 256-leaf score regret (in milli-rows) when FINAL=F disagrees with FINAL=256.
    pub regret_sum_milli: [f64; 8],
    /// Wall time breakdown (ms) across all audited boards (4 cores).
    pub prefix_ms: f64,
    pub world_beam_ms: f64,
    pub net_64_ms: f64,
    pub net_256_ms: f64,
}

fn rank_bucket(r: usize) -> usize {
    if r < 16 { 0 }
    else if r < 32 { 1 }
    else if r < 48 { 2 }
    else if r < 64 { 3 }
    else if r < 96 { 4 }
    else if r < 128 { 5 }
    else if r < 192 { 6 }
    else { 7 }
}

/// Build Jstris 18-weight hole CDF excluding `prev_hole` (returns list of (col_mask, weight)).
fn hole_weights(prev_hole: u64) -> Vec<(u64, u32)> {
    let mut out = Vec::with_capacity(9);
    for col in 0..10u32 {
        let m = 1u64 << col;
        if m == prev_hole {
            continue;
        }
        let w = if col == 0 || col == 9 { 1 } else { 2 };
        out.push((m, w));
    }
    out
}

fn deal_worlds(bs: &BoardState, worlds: usize, horizon: usize, seed: u64, strat_2d: bool) -> Vec<World> {
    let mut rng = seed;
    let mut roll = || -> u32 {
        rng ^= rng << 13;
        rng ^= rng >> 7;
        rng ^= rng << 17;
        (rng >> 32) as u32
    };
    let mut dealt = Vec::with_capacity(worlds);

    // Precompute stratified first unknown hole (holes[g]) if strat_2d is enabled.
    let mut h_first_strat: Vec<u64> = Vec::with_capacity(worlds);
    if strat_2d && bs.g > 0 && bs.g < 20 {
        let hw = hole_weights(bs.holes[bs.g - 1]);
        let tot_w: u32 = hw.iter().map(|x| x.1).sum();
        // Exact deterministic proportional allocation of `worlds` slots across the 9 columns,
        // then randomly permuted per (q[n]) stratum for 2D orthogonality!
        let mut counts: Vec<(u64, usize, f64)> = hw
            .iter()
            .map(|&(m, w)| {
                let exact = (worlds as f64) * (w as f64) / (tot_w as f64);
                (m, exact.floor() as usize, exact - exact.floor())
            })
            .collect();
        let used: usize = counts.iter().map(|x| x.1).sum();
        let rem_slots = worlds - used;
        let mut order: Vec<usize> = (0..counts.len()).collect();
        order.sort_by(|&a, &b| counts[b].2.partial_cmp(&counts[a].2).unwrap());
        for &idx in order.iter().take(rem_slots) {
            counts[idx].1 += 1;
        }
        for (m, c, _) in counts {
            for _ in 0..c {
                h_first_strat.push(m);
            }
        }
        // Fisher-Yates shuffle so holes[g] is orthogonal to q[n] (i % mask.count_ones())
        for i in (1..h_first_strat.len()).rev() {
            let j = (roll() as usize) % (i + 1);
            h_first_strat.swap(i, j);
        }
    }

    for i in 0..worlds {
        let mut q = bs.q;
        let mut m = bs.mask;
        for j in bs.n..=horizon {
            if m == 0 {
                m = 127;
            }
            let mut p = m;
            let idx = if j == bs.n {
                (i as u32) % m.count_ones()
            } else {
                roll() % m.count_ones()
            };
            for _ in 0..idx {
                p &= p - 1;
            }
            q[j] = p.trailing_zeros() as u8;
            m ^= 1 << q[j];
        }
        let mut holes = bs.holes;
        for j in bs.g..20 {
            if strat_2d && j == bs.g && i < h_first_strat.len() {
                holes[j] = h_first_strat[i];
            } else {
                loop {
                    let x = (roll() % 18 + 1) / 2;
                    let col = 1u64 << x;
                    if holes[j - 1] != col {
                        holes[j] = col;
                        break;
                    }
                }
            }
        }
        dealt.push(World { q, holes, bag: if m == 0 { 127 } else { m } });
    }
    dealt
}

pub struct AuditEngine {
    geom: Search,
    scratches: Vec<Scratch>,
}

impl AuditEngine {
    pub fn new(threads: usize) -> Self {
        let fst = FastShapeTable::jstris_180();
        let mut geom = Search::new(&fst);
        geom.enable_v2_landings();
        geom.leaf = Some(super::leaf::Leaf::new());
        geom.net = Some(super::net::Net::new());
        let scratches = (0..threads.max(1)).map(|_| Scratch::new()).collect();
        Self { geom, scratches }
    }

    /// Run Part 1 FINAL=16..256 audit on one mid-game board (exact wide_v2_48_net parameters).
    pub fn audit_final_on_board(&mut self, bs: &BoardState, summary: &mut FinalAuditSummary) {
        let w = 768usize;
        let worlds = 48usize;
        let width = 256usize;
        let horizon = 10usize;
        let shared = (bs.n - 1).min(if bs.g == bs.rem { bs.n } else { bs.g }).min(horizon);

        let t0 = Instant::now();
        let mut prefix = vec![Item { cap: bs.cap, hand: bs.q[0], ..Default::default() }];
        let mut tmp = Vec::new();
        let mut n_first = 0usize;
        self.scratches[0].bag = bs.mask;
        for depth in 1..=shared {
            self.scratches[0].expand(
                &self.geom,
                &prefix,
                &mut tmp,
                &bs.holes,
                bs.q[depth],
                bs.rem,
                depth,
                w,
                &mut n_first,
                depth == shared,
            );
            std::mem::swap(&mut prefix, &mut tmp);
            if prefix.is_empty() || prefix[0].cost == GOAL {
                return;
            }
        }
        let mut available = 0u128;
        for x in &prefix {
            available |= x.roots;
        }
        if available.count_ones() <= 1 {
            return;
        }
        summary.prefix_ms += t0.elapsed().as_secs_f64() * 1000.0;

        let seed = 0x519633d25dcd4e1u64 ^ bs.cap.wrapping_mul(0x9e3779b97f4a7c15) ^ (bs.rem as u64);
        let dealt = deal_worlds(bs, worlds, horizon, seed, false);

        // Parallel expand all 48 worlds to depth=10 (width=256), returning raw pre-net layers.
        let t1 = Instant::now();
        let next_w = AtomicUsize::new(0);
        let geom_ref = &self.geom;
        let scratches = &mut self.scratches;
        let prefix_slice = &prefix[..prefix.len().min(width)];
        let raw_layers: Vec<(usize, Vec<Item>)> = std::thread::scope(|s| {
            let mut hs = Vec::new();
            for sc in scratches.iter_mut() {
                let nw = &next_w;
                let dref = &dealt;
                hs.push(s.spawn(move || {
                    let mut done = Vec::new();
                    let mut layer = Vec::with_capacity(width);
                    let mut next = Vec::with_capacity(width);
                    loop {
                        let wi = nw.fetch_add(1, Ordering::Relaxed);
                        if wi >= worlds {
                            break;
                        }
                        let world = &dref[wi];
                        sc.bag = world.bag;
                        layer.clear();
                        layer.extend_from_slice(prefix_slice);
                        let mut dummy_f = 0usize;
                        for depth in shared + 1..=horizon {
                            sc.expand(
                                geom_ref,
                                &layer,
                                &mut next,
                                &world.holes,
                                world.q[depth],
                                bs.rem,
                                depth,
                                width,
                                &mut dummy_f,
                                depth == horizon,
                            );
                            if next.is_empty() {
                                break;
                            }
                            std::mem::swap(&mut layer, &mut next);
                            if layer[0].cost == GOAL {
                                break;
                            }
                        }
                        done.push((wi, layer.clone()));
                    }
                    done
                }));
            }
            let mut all = Vec::with_capacity(worlds);
            for h in hs {
                all.extend(h.join().unwrap());
            }
            all.sort_unstable_by_key(|x| x.0);
            all
        });
        summary.world_beam_ms += t1.elapsed().as_secs_f64() * 1000.0;

        // Time net.bin on top-64 across 48 worlds (4 cores)
        let t2 = Instant::now();
        let next_w2 = AtomicUsize::new(0);
        let net_ref = geom_ref.net.as_ref().unwrap();
        let raw_ref = &raw_layers;
        std::thread::scope(|s| {
            for sc in scratches.iter_mut() {
                let nw = &next_w2;
                let dref = &dealt;
                s.spawn(move || loop {
                    let wi = nw.fetch_add(1, Ordering::Relaxed);
                    if wi >= worlds {
                        break;
                    }
                    let lay = &raw_ref[wi].1;
                    if lay.is_empty() || lay[0].cost == GOAL {
                        continue;
                    }
                    let n = lay.len().min(64);
                    let r0 = lay[0].roots;
                    if lay[..n].iter().all(|x| x.roots == r0) {
                        continue;
                    }
                    let world = &dref[wi];
                    let boards: Vec<_> = lay[..n]
                        .iter()
                        .map(|x| (x.cap, x.hand, &world.holes[x.d as usize..x.d as usize + 4]))
                        .collect();
                    let mut sink = 0i32;
                    net_ref.values(&mut sc.room, &boards, world.bag, |_, v| {
                        sink = sink.wrapping_add((1000.0 * v) as i32);
                    });
                    std::hint::black_box(sink);
                });
            }
        });
        summary.net_64_ms += t2.elapsed().as_secs_f64() * 1000.0;

        // Now evaluate net.bin on ALL <=256 leaves per world (4 cores) and return scored items with original pre-net rank!
        let t3 = Instant::now();
        let next_w3 = AtomicUsize::new(0);
        let scored_worlds: Vec<(usize, Vec<(i32, u128, usize)>)> = std::thread::scope(|s| {
            let mut hs = Vec::new();
            for sc in scratches.iter_mut() {
                let nw = &next_w3;
                let dref = &dealt;
                hs.push(s.spawn(move || {
                    let mut out = Vec::new();
                    loop {
                        let wi = nw.fetch_add(1, Ordering::Relaxed);
                        if wi >= worlds {
                            break;
                        }
                        let lay = &raw_ref[wi].1;
                        if lay.is_empty() {
                            out.push((wi, vec![]));
                            continue;
                        }
                        let mut items: Vec<(i32, u128, usize)> = lay
                            .iter()
                            .enumerate()
                            .map(|(rk, x)| (x.cost, x.roots, rk))
                            .collect();
                        if lay[0].cost != GOAL {
                            let world = &dref[wi];
                            let boards: Vec<_> = lay
                                .iter()
                                .map(|x| (x.cap, x.hand, &world.holes[x.d as usize..x.d as usize + 4]))
                                .collect();
                            net_ref.values(&mut sc.room, &boards, world.bag, |i, v| {
                                let fade = ((bs.rem - lay[i].d as usize) as f32 / 10.0).min(1.0);
                                items[i].0 += (1000.0 * fade * v) as i32;
                            });
                        }
                        out.push((wi, items));
                    }
                    out
                }));
            }
            let mut all = Vec::with_capacity(worlds);
            for h in hs {
                all.extend(h.join().unwrap());
            }
            all.sort_unstable_by_key(|x| x.0);
            all
        });
        summary.net_256_ms += t3.elapsed().as_secs_f64() * 1000.0;

        // Compute scores per root for each FINAL cutoff in FINALS
        let mut scores_f = [[0i64; 128]; 8];
        for (_, items) in &scored_worlds {
            if items.is_empty() {
                continue;
            }
            // Find true 256-leaf champion's pre-net rank
            let best256 = items.iter().min_by_key(|x| x.0).unwrap();
            summary.champ_rank_hist[rank_bucket(best256.2)] += 1;
            summary.worlds_audited += 1;

            for (fi, &f_cut) in FINALS.iter().enumerate() {
                let mut sub: Vec<(i32, u128)> = items
                    .iter()
                    .take(f_cut)
                    .map(|&(c, r, _)| (c, r))
                    .collect();
                sub.sort_unstable_by_key(|x| x.0);
                let top = sub[0].0;
                let mut seen = 0u128;
                for &(cost, roots) in &sub {
                    if cost >= top + MARGIN {
                        break;
                    }
                    let credit = MARGIN - (cost - top);
                    let mut fresh = roots & !seen;
                    while fresh != 0 {
                        let idx = fresh.trailing_zeros() as usize;
                        fresh &= fresh - 1;
                        scores_f[fi][idx] += i64::from(credit);
                    }
                    seen |= roots;
                }
            }
        }

        // Prefix bonus per root
        let mut bonus = [0i64; 128];
        let mut seen = 0u128;
        for x in &prefix {
            let mut fresh = x.roots & !seen;
            while fresh != 0 {
                let idx = fresh.trailing_zeros() as usize;
                fresh &= fresh - 1;
                bonus[idx] = (i64::from(MARGIN) - (x.cost - prefix[0].cost) as i64).max(0);
            }
            seen |= x.roots;
        }
        let denom = (worlds as i64 * (100 + PRIOR) + 1) as f64;
        let total_score = |fi: usize, idx: usize| -> i64 {
            scores_f[fi][idx] * 100 + bonus[idx] * (1 + worlds as i64 * PRIOR)
        };

        // Reference winner at FINAL=256 (fi = 7)
        let mut best_idx_256 = 0usize;
        let mut best_sc_256 = i64::MIN;
        let mut avail = available;
        while avail != 0 {
            let idx = avail.trailing_zeros() as usize;
            avail &= avail - 1;
            let sc = total_score(7, idx);
            if sc > best_sc_256 {
                best_sc_256 = sc;
                best_idx_256 = idx;
            }
        }

        for fi in 0..8 {
            let mut bi = 0usize;
            let mut bs_sc = i64::MIN;
            let mut av = available;
            while av != 0 {
                let idx = av.trailing_zeros() as usize;
                av &= av - 1;
                let sc = total_score(fi, idx);
                if sc > bs_sc {
                    bs_sc = sc;
                    bi = idx;
                }
            }
            if bi == best_idx_256 {
                summary.move_agree[fi] += 1;
            } else {
                let sc_chosen_on_256 = total_score(7, bi);
                summary.regret_sum_milli[fi] += (best_sc_256 - sc_chosen_on_256) as f64 / denom;
            }
        }
        summary.boards_audited += 1;
    }

    /// Run Part 2: Measure 48-world score variance (top2 gap SD across `n_trials` RNG seeds)
    /// comparing 1D stratification (stock `q[n]`) vs 2D orthogonal stratification (`q[n]` + `holes[g]`).
    pub fn audit_2d_strat_on_board(&mut self, bs: &BoardState, n_trials: usize) -> Option<(f64, f64)> {
        let w = 768usize;
        let worlds = 48usize;
        let width = 256usize;
        let horizon = 10usize;
        let shared = (bs.n - 1).min(if bs.g == bs.rem { bs.n } else { bs.g }).min(horizon);

        let mut prefix = vec![Item { cap: bs.cap, hand: bs.q[0], ..Default::default() }];
        let mut tmp = Vec::new();
        let mut n_first = 0usize;
        self.scratches[0].bag = bs.mask;
        for depth in 1..=shared {
            self.scratches[0].expand(
                &self.geom,
                &prefix,
                &mut tmp,
                &bs.holes,
                bs.q[depth],
                bs.rem,
                depth,
                w,
                &mut n_first,
                depth == shared,
            );
            std::mem::swap(&mut prefix, &mut tmp);
            if prefix.is_empty() || prefix[0].cost == GOAL {
                return None;
            }
        }
        let mut available = 0u128;
        for x in &prefix {
            available |= x.roots;
        }
        if available.count_ones() <= 1 {
            return None;
        }

        let eval_scores = |scratches: &mut [Scratch], geom_ref: &Search, dealt: &[World]| -> [i64; 128] {
            let next_w = AtomicUsize::new(0);
            let prefix_slice = &prefix[..prefix.len().min(width)];
            let net_ref = geom_ref.net.as_ref().unwrap();
            let parts: Vec<[i64; 128]> = std::thread::scope(|s| {
                let mut hs = Vec::new();
                for sc in scratches.iter_mut() {
                    let nw = &next_w;
                    hs.push(s.spawn(move || {
                        let mut local = [0i64; 128];
                        let mut layer = Vec::with_capacity(width);
                        let mut next = Vec::with_capacity(width);
                        loop {
                            let wi = nw.fetch_add(1, Ordering::Relaxed);
                            if wi >= worlds {
                                break;
                            }
                            let world = &dealt[wi];
                            sc.bag = world.bag;
                            layer.clear();
                            layer.extend_from_slice(prefix_slice);
                            let mut df = 0usize;
                            for depth in shared + 1..=horizon {
                                sc.expand(
                                    geom_ref,
                                    &layer,
                                    &mut next,
                                    &world.holes,
                                    world.q[depth],
                                    bs.rem,
                                    depth,
                                    width,
                                    &mut df,
                                    depth == horizon,
                                );
                                if next.is_empty() {
                                    break;
                                }
                                std::mem::swap(&mut layer, &mut next);
                                if layer[0].cost == GOAL {
                                    break;
                                }
                            }
                            if layer[0].cost != GOAL {
                                layer.truncate(64);
                                let r0 = layer[0].roots;
                                if !layer.iter().all(|x| x.roots == r0) {
                                    let boards: Vec<_> = layer
                                        .iter()
                                        .map(|x| (x.cap, x.hand, &world.holes[x.d as usize..x.d as usize + 4]))
                                        .collect();
                                    net_ref.values(&mut sc.room, &boards, world.bag, |i, v| {
                                        let fade = ((bs.rem - layer[i].d as usize) as f32 / 10.0).min(1.0);
                                        layer[i].cost += (1000.0 * fade * v) as i32;
                                    });
                                    layer.sort_unstable_by_key(|x| x.cost);
                                }
                            }
                            let top = layer[0].cost;
                            let mut seen = 0u128;
                            for x in &layer {
                                if x.cost >= top + MARGIN {
                                    break;
                                }
                                let credit = MARGIN - (x.cost - top);
                                let mut fresh = x.roots & !seen;
                                while fresh != 0 {
                                    let idx = fresh.trailing_zeros() as usize;
                                    fresh &= fresh - 1;
                                    local[idx] += i64::from(credit);
                                }
                                seen |= x.roots;
                            }
                        }
                        local
                    }));
                }
                hs.into_iter().map(|h| h.join().unwrap()).collect()
            });
            let mut tot = [0i64; 128];
            for p in parts {
                for i in 0..128 {
                    tot[i] += p[i];
                }
            }
            tot
        };

        // Pick top-2 roots from trial 0 of 1D
        let base_seed = 0x519633d25dcd4e1u64 ^ bs.cap.wrapping_mul(0x9e3779b97f4a7c15) ^ (bs.rem as u64);
        let d0 = deal_worlds(bs, worlds, horizon, base_seed, false);
        let sc0 = eval_scores(&mut self.scratches, &self.geom, &d0);
        let mut ranked: Vec<(i64, usize)> = Vec::new();
        let mut av = available;
        while av != 0 {
            let idx = av.trailing_zeros() as usize;
            av &= av - 1;
            ranked.push((sc0[idx], idx));
        }
        ranked.sort_by_key(|x| std::cmp::Reverse(x.0));
        if ranked.len() < 2 {
            return None;
        }
        let (r0, r1) = (ranked[0].1, ranked[1].1);

        let mut g1d = Vec::with_capacity(n_trials);
        let mut g2d = Vec::with_capacity(n_trials);
        for t in 0..n_trials {
            let sd = base_seed ^ ((t as u64 + 1).wrapping_mul(0x9e3779b97f4a7c15));
            let s1 = eval_scores(&mut self.scratches, &self.geom, &deal_worlds(bs, worlds, horizon, sd, false));
            let s2 = eval_scores(&mut self.scratches, &self.geom, &deal_worlds(bs, worlds, horizon, sd, true));
            g1d.push((s1[r0] - s1[r1]) as f64 / (worlds as f64));
            g2d.push((s2[r0] - s2[r1]) as f64 / (worlds as f64));
        }
        let var = |xs: &[f64]| -> f64 {
            let m = xs.iter().sum::<f64>() / xs.len() as f64;
            xs.iter().map(|x| (x - m) * (x - m)).sum::<f64>() / (xs.len() - 1) as f64
        };
        Some((var(&g1d), var(&g2d)))
    }
}
