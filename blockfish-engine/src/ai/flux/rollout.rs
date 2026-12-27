//! Online Non-Clairvoyant Fast-Policy Rollout module (Neon).
//! Strictly obeys Next-5 preview and 4-visible-garbage-row observability at every step.

use super::*;
use crate::ai::fast::FastShapeTable;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Instant;

#[derive(Clone, Copy, Debug)]
pub struct FastPolicyConfig {
    pub name: &'static str,
    /// Search depth in plies (1..=6). Depth d uses current+hold + (d-1) preview pieces.
    pub depth: usize,
    /// Beam width per layer.
    pub width: usize,
    /// Number of top final-layer nodes reranked with net.bin (0 = no net).
    pub net_top: usize,
    /// Use leaf tables during layer expansion.
    pub use_leaf: bool,
    /// Legally fill unseen holes >= g_vis with a sampled continuation (avoids OOD NONE hole bias).
    pub fill_holes: bool,
    /// Diagnostic only: pass 10 visible holes (to compare with H9/oracle-hole baseline).
    pub diag_10_holes: bool,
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
    /// wide_v2_48_net lead of m0 over m1 in milli-rows (> 0).
    pub gap_milli: f64,
}

#[derive(Clone)]
pub struct SampledFuture {
    /// Piece queue starting at the first piece AFTER the root decision (i.e. q[2..] + sampled).
    pub pieces: Vec<u8>,
    /// Remaining 7-bag mask after seeing pieces[step..step+6] (length >= steps + 1).
    pub bags: Vec<u8>,
    /// Garbage holes starting at index 0 of the root board (visible holes[0..g] + sampled).
    pub holes: Vec<u64>,
}

#[derive(Clone, Copy, Debug, Default)]
pub struct PairRolloutStats {
    /// Mean lines dug (including root dug0/dug1) over K worlds.
    pub mean_d0: f64,
    pub mean_d1: f64,
    /// Mean terminal-settled score (D_T - terminal_cost_milli / 1000.0) over K worlds.
    pub mean_v0: f64,
    pub mean_v1: f64,
    pub ovf0: usize,
    pub ovf1: usize,
    pub elapsed_ms: f64,
}

#[derive(Clone, Copy, Default)]
struct RItem {
    cap: u64,
    cost: i32,
    hand: u8,
    d: u8,
    /// Root action index (0..128) at depth 1.
    root_idx: u8,
}

#[derive(Clone, Copy, Default)]
pub struct StepOutcome {
    pub cap: u64,
    pub hand: u8,
    pub dug: u8,
}

pub struct RolloutScratch {
    buf: Vec<RItem>,
    layer: Vec<RItem>,
    next: Vec<RItem>,
    table: Vec<usize>,
    first_outcomes: Vec<StepOutcome>,
}

impl RolloutScratch {
    pub fn new() -> Self {
        Self {
            buf: Vec::with_capacity(2048),
            layer: Vec::with_capacity(256),
            next: Vec::with_capacity(256),
            table: vec![usize::MAX; 4096],
            first_outcomes: Vec::with_capacity(128),
        }
    }

    /// Strict Next-5 + visible-4-hole fast step using a shared `Search` (pure leaf, no net).
    pub(super) fn choose_step_fast(
        &mut self,
        geom: &Search,
        cap: u64,
        hand: u8,
        q_vis: &[u8],
        h_vis: &[u64],
        bag: u8,
        rem: usize,
        depth_max: usize,
        w: usize,
    ) -> Option<StepOutcome> {
        let mut h = [0u64; 16];
        let g_vis = h_vis.len().min(10);
        h[..g_vis].copy_from_slice(&h_vis[..g_vis]);

        self.layer.clear();
        self.layer.push(RItem {
            cap,
            cost: 0,
            hand,
            d: 0,
            root_idx: 0,
        });
        self.first_outcomes.clear();
        let leaf_ref = geom.leaf.as_ref();

        for depth in 1..=depth_max {
            let c = q_vis[depth - 1];
            let final_layer = depth == depth_max;
            self.buf.clear();
            let mut bound = i32::MAX;

            for parent_idx in 0..self.layer.len() {
                let parent = self.layer[parent_idx];
                let a = parent.cap;
                let d = parent.d as usize;
                let old = parent.hand;
                for (piece, new_hand, swap) in [(old, c, true), (c, old, false)] {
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
                            let next_cap = sift(placed);
                            let cost = if dd >= rem {
                                GOAL
                            } else {
                                let penalty = predict(next_cap, new_hand, &h[dd..], &geom.weights)
                                    + 50 * (next_cap >> 30).count_ones() as i32
                                    + 5 * next_cap.count_ones() as i32;
                                let factor = if final_layer { 1000 } else { 920 };
                                let tail = match rem - dd {
                                    1 => 24,
                                    2 => 16,
                                    3 => 8,
                                    _ => 0,
                                };
                                let base_cost =
                                    penalty - factor * dd as i32 - tail * next_cap.count_ones() as i32;
                                match leaf_ref {
                                    Some(leaf) => {
                                        let c_adj = base_cost + (factor - 1000) * dd as i32;
                                        if c_adj > bound.saturating_add(1000) {
                                            continue;
                                        }
                                        let fade_milli = ((rem - dd).min(10) as i64) * 100;
                                        c_adj
                                            + leaf.value_milli(
                                                next_cap,
                                                new_hand,
                                                bag,
                                                &h[dd..dd + 4],
                                                fade_milli,
                                            )
                                    }
                                    None => base_cost,
                                }
                            };
                            if cost > bound {
                                continue;
                            }
                            let root_idx = if depth == 1 {
                                if self.first_outcomes.len() >= 128 {
                                    continue;
                                }
                                let idx = self.first_outcomes.len() as u8;
                                self.first_outcomes.push(StepOutcome {
                                    cap: next_cap,
                                    hand: new_hand,
                                    dug: dd as u8,
                                });
                                idx
                            } else {
                                parent.root_idx
                            };
                            self.buf.push(RItem {
                                cap: next_cap,
                                cost,
                                hand: new_hand,
                                d: dd as u8,
                                root_idx,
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
            if self.buf.is_empty() {
                break;
            }
            self.buf.sort_unstable_by_key(|x| x.cost);
            self.next.clear();
            let mut cutoff = i32::MAX;
            for x in &self.buf {
                if x.cost > cutoff {
                    break;
                }
                let hash = (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
                let slot = &mut self.table[(hash >> 52) as usize];
                if let Some(y) = self.next.get(*slot) {
                    if y.cap == x.cap && y.hand == x.hand && y.d == x.d {
                        continue;
                    }
                }
                if self.next.len() < w {
                    *slot = self.next.len();
                    self.next.push(*x);
                    if self.next.len() == w || x.cost == GOAL {
                        cutoff = x.cost;
                    }
                }
            }
            for x in &self.next {
                let hash = (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
                self.table[(hash >> 52) as usize] = usize::MAX;
            }
            std::mem::swap(&mut self.layer, &mut self.next);
            if self.layer[0].cost == GOAL {
                break;
            }
        }
        if self.layer.is_empty() || self.first_outcomes.is_empty() {
            return None;
        }
        Some(self.first_outcomes[self.layer[0].root_idx as usize])
    }

    pub(super) fn rollout_dug(
        &mut self,
        geom: &Search,
        cap_init: u64,
        hand_init: u8,
        dug_init: usize,
        rem_root: usize,
        g_root: usize,
        future: &SampledFuture,
        steps: usize,
        depth_max: usize,
        w: usize,
    ) -> i64 {
        let mut cap = cap_init;
        let mut hand = hand_init;
        let mut dug = dug_init;
        for step in 0..steps {
            if dug >= rem_root {
                break;
            }
            let rem = rem_root - dug;
            let q_vis = &future.pieces[step..step + 6];
            let g_vis = rem.min(g_root.saturating_sub(dug).max(4));
            let h_vis = &future.holes[dug..dug + g_vis];
            let bag = future.bags[step];
            match self.choose_step_fast(geom, cap, hand, q_vis, h_vis, bag, rem, depth_max, w) {
                Some(out) => {
                    cap = out.cap;
                    hand = out.hand;
                    dug += out.dug as usize;
                }
                None => return dug as i64 - 6,
            }
        }
        dug as i64
    }
}

/// Deterministic, thread-count-independent parallel CRN rollout returning (sum_d1 - sum_d0) over K futures.
pub(super) fn rollout_dd_diff_parallel(
    geom: &Search,
    scratches: &mut [RolloutScratch],
    dec: &CloseDecision,
    k: usize,
    steps: usize,
    depth_max: usize,
    w: usize,
) -> f64 {
    let seed = 0x519633d25dcd4e1u64
        ^ dec.cap.wrapping_mul(0x9e3779b97f4a7c15)
        ^ ((dec.rem as u64) << 17)
        ^ (dec.holes[dec.g.saturating_sub(1)] << 3)
        ^ ((dec.mask as u64) << 29);
    let futures = gen_futures_for_decision(dec, k, steps, seed, true);
    let next_idx = AtomicUsize::new(0);
    let n_threads = scratches.len().max(1);
    let total_diff: i64 = if n_threads == 1 {
        let sc = &mut scratches[0];
        let mut diff = 0i64;
        for f in &futures {
            let d0 = sc.rollout_dug(geom, dec.cap0, dec.hand0, dec.dug0 as usize, dec.rem, dec.g, f, steps, depth_max, w);
            let d1 = sc.rollout_dug(geom, dec.cap1, dec.hand1, dec.dug1 as usize, dec.rem, dec.g, f, steps, depth_max, w);
            diff += d1 - d0;
        }
        diff
    } else {
        std::thread::scope(|s| {
            let mut handles = Vec::with_capacity(n_threads);
            for sc in scratches.iter_mut() {
                let next_ref = &next_idx;
                let fut_ref = &futures;
                handles.push(s.spawn(move || {
                    let mut diff = 0i64;
                    loop {
                        let i = next_ref.fetch_add(1, Ordering::Relaxed);
                        if i >= k {
                            break;
                        }
                        let f = &fut_ref[i];
                        let d0 = sc.rollout_dug(geom, dec.cap0, dec.hand0, dec.dug0 as usize, dec.rem, dec.g, f, steps, depth_max, w);
                        let d1 = sc.rollout_dug(geom, dec.cap1, dec.hand1, dec.dug1 as usize, dec.rem, dec.g, f, steps, depth_max, w);
                        diff += d1 - d0;
                    }
                    diff
                }));
            }
            handles.into_iter().map(|h| h.join().unwrap()).sum()
        })
    };
    (total_diff as f64) / (k.max(1) as f64)
}

pub struct FastRolloutEngine {
    pub(super) geom: Search,
    buf: Vec<RItem>,
    layer: Vec<RItem>,
    next: Vec<RItem>,
    table: Vec<usize>,
    first_outcomes: Vec<StepOutcome>,
    room: super::net::Room,
}

impl FastRolloutEngine {
    pub fn new(v2_landings: bool) -> Self {
        let fst = FastShapeTable::jstris_180();
        let mut geom = Search::new(&fst);
        if v2_landings {
            geom.enable_v2_landings();
        }
        geom.leaf = Some(super::leaf::Leaf::new());
        geom.net = Some(super::net::Net::new());
        Self {
            geom,
            buf: Vec::with_capacity(2048),
            layer: Vec::with_capacity(256),
            next: Vec::with_capacity(256),
            table: vec![usize::MAX; 4096],
            first_outcomes: Vec::with_capacity(128),
            room: Default::default(),
        }
    }

    /// Evaluate a single terminal board with flux + leaf + net (using 4 real sampled holes).
    /// Returns cost in milli-rows (lower is better; does NOT subtract digs).
    pub fn eval_board_milli(&mut self, cap: u64, hand: u8, h4: &[u64; 4], bag: u8, rem: usize) -> i32 {
        let mut h = [0u64; 8];
        h[..4].copy_from_slice(h4);
        let penalty = predict(cap, hand, &h, &self.geom.weights)
            + 50 * (cap >> 30).count_ones() as i32
            + 5 * cap.count_ones() as i32;
        let tail = match rem {
            1 => 24,
            2 => 16,
            3 => 8,
            _ => 0,
        };
        let mut cost = penalty - tail * cap.count_ones() as i32;
        if let Some(leaf) = &self.geom.leaf {
            let fade_milli = (rem.min(10) as i64) * 100;
            cost += leaf.value_milli(cap, hand, bag, &h[..4], fade_milli);
        }
        if let Some(net) = &self.geom.net {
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

    /// Choose one legal placement strictly observing only:
    /// - `cap`, `hand`
    /// - `q_vis`: `[current, preview1, ..., preview5]` (len >= cfg.depth, cfg.depth <= 6)
    /// - `h_vis`: visible garbage holes (`g_vis` rows, typically 4; rows >= g_vis are 0!)
    /// - `bag`: remaining bag mask after visible queue
    /// - `rem`: remaining garbage rows
    pub fn choose_step(
        &mut self,
        cap: u64,
        hand: u8,
        q_vis: &[u8],
        h_vis: &[u64],
        bag: u8,
        rem: usize,
        cfg: &FastPolicyConfig,
    ) -> Option<StepOutcome> {
        debug_assert!(cfg.depth >= 1 && cfg.depth <= 6);
        debug_assert!(q_vis.len() >= cfg.depth);

        let mut h = [0u64; 16];
        let g_vis = h_vis.len().min(10);
        h[..g_vis].copy_from_slice(&h_vis[..g_vis]);
        if cfg.fill_holes && g_vis > 0 && g_vis < rem {
            let mut rng = Rng::new(
                0x519633d25dcd4e1u64 ^ cap.wrapping_mul(0x9e3779b97f4a7c15) ^ (rem as u64) ^ (h[g_vis - 1] << 7),
            );
            let limit = rem.min(16);
            for j in g_vis..limit {
                loop {
                    let x = (rng.next_u32() % 18 + 1) / 2;
                    let col = 1u64 << x;
                    if h[j - 1] != col {
                        h[j] = col;
                        break;
                    }
                }
            }
        }

        self.layer.clear();
        self.layer.push(RItem {
            cap,
            cost: 0,
            hand,
            d: 0,
            root_idx: 0,
        });
        self.first_outcomes.clear();

        let use_leaf = cfg.use_leaf && self.geom.leaf.is_some();
        let leaf_ref = if use_leaf { self.geom.leaf.as_ref() } else { None };
        let w = cfg.width.max(1);

        for depth in 1..=cfg.depth {
            let c = q_vis[depth - 1];
            let final_layer = depth == cfg.depth;
            self.buf.clear();
            let mut bound = i32::MAX;

            for parent_idx in 0..self.layer.len() {
                let parent = self.layer[parent_idx];
                let a = parent.cap;
                let d = parent.d as usize;
                let old = parent.hand;
                for (piece, new_hand, swap) in [(old, c, true), (c, old, false)] {
                    if !swap && c == old {
                        continue;
                    }
                    let p = &self.geom.shapes[piece as usize];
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
                            let next_cap = sift(placed);
                            let cost = if dd >= rem {
                                GOAL
                            } else {
                                let penalty = predict(next_cap, new_hand, &h[dd..], &self.geom.weights)
                                    + 50 * (next_cap >> 30).count_ones() as i32
                                    + 5 * next_cap.count_ones() as i32;
                                let factor = if final_layer { 1000 } else { 920 };
                                let tail = match rem - dd {
                                    1 => 24,
                                    2 => 16,
                                    3 => 8,
                                    _ => 0,
                                };
                                let base_cost =
                                    penalty - factor * dd as i32 - tail * next_cap.count_ones() as i32;
                                match leaf_ref {
                                    Some(leaf) => {
                                        let c_adj = base_cost + (factor - 1000) * dd as i32;
                                        if c_adj > bound.saturating_add(1000) {
                                            continue;
                                        }
                                        let fade_milli = ((rem - dd).min(10) as i64) * 100;
                                        c_adj
                                            + leaf.value_milli(
                                                next_cap,
                                                new_hand,
                                                bag,
                                                &h[dd..dd + 4],
                                                fade_milli,
                                            )
                                    }
                                    None => base_cost,
                                }
                            };
                            if cost > bound {
                                continue;
                            }
                            let root_idx = if depth == 1 {
                                if self.first_outcomes.len() >= 128 {
                                    continue;
                                }
                                let idx = self.first_outcomes.len() as u8;
                                self.first_outcomes.push(StepOutcome {
                                    cap: next_cap,
                                    hand: new_hand,
                                    dug: dd as u8,
                                });
                                idx
                            } else {
                                parent.root_idx
                            };
                            self.buf.push(RItem {
                                cap: next_cap,
                                cost,
                                hand: new_hand,
                                d: dd as u8,
                                root_idx,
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

            if self.buf.is_empty() {
                break;
            }
            self.buf.sort_unstable_by_key(|x| x.cost);
            self.next.clear();
            let mut cutoff = i32::MAX;
            for x in &self.buf {
                if x.cost > cutoff {
                    break;
                }
                let hash = (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
                let slot = &mut self.table[(hash >> 52) as usize];
                if let Some(y) = self.next.get(*slot) {
                    if y.cap == x.cap && y.hand == x.hand && y.d == x.d {
                        continue;
                    }
                }
                if self.next.len() < w {
                    *slot = self.next.len();
                    self.next.push(*x);
                    if self.next.len() == w || x.cost == GOAL {
                        cutoff = x.cost;
                    }
                }
            }
            for x in &self.next {
                let hash = (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
                self.table[(hash >> 52) as usize] = usize::MAX;
            }
            std::mem::swap(&mut self.layer, &mut self.next);
            if self.layer[0].cost == GOAL {
                break;
            }
        }

        if self.layer.is_empty() || self.first_outcomes.is_empty() {
            return None;
        }

        if cfg.net_top > 0 && self.layer[0].cost != GOAL {
            if let Some(net) = &self.geom.net {
                let layer = &mut self.layer;
                let room = &mut self.room;
                let top_n = layer.len().min(cfg.net_top);
                layer.truncate(top_n);
                let r0 = layer[0].root_idx;
                let all_same = layer.iter().all(|x| x.root_idx == r0);
                if !all_same {
                    let boards: Vec<_> = layer
                        .iter()
                        .map(|x| (x.cap, x.hand, &h[x.d as usize..x.d as usize + 4]))
                        .collect();
                    net.values(room, &boards, bag, |i, v| {
                        let x = &mut layer[i];
                        let fade = ((rem - x.d as usize) as f32 / 10.0).min(1.0);
                        x.cost += (1000.0 * fade * v) as i32;
                    });
                    layer.sort_unstable_by_key(|x| x.cost);
                }
            }
        }

        Some(self.first_outcomes[self.layer[0].root_idx as usize])
    }

    /// Roll out one post-root candidate state `(cap_init, hand_init, dug_init)` for `steps` plies
    /// in `future`, returning `(total_dug as f64, settled_v as f64, overflowed)`.
    pub fn rollout_one(
        &mut self,
        cap_init: u64,
        hand_init: u8,
        dug_init: usize,
        rem_root: usize,
        g_root: usize,
        future: &SampledFuture,
        steps: usize,
        cfg: &FastPolicyConfig,
    ) -> (f64, f64, bool) {
        let mut cap = cap_init;
        let mut hand = hand_init;
        let mut dug = dug_init;

        for step in 0..steps {
            if dug >= rem_root {
                break;
            }
            let rem = rem_root - dug;
            let q_vis = &future.pieces[step..step + 6];
            // Visible garbage rows: max(4, g_root - dug) capped by rem (or 10 in diag_10_holes mode)
            let g_vis = if cfg.diag_10_holes {
                rem.min(10)
            } else {
                rem.min(g_root.saturating_sub(dug).max(4))
            };
            let h_vis = &future.holes[dug..dug + g_vis];
            let bag = future.bags[step];
            match self.choose_step(cap, hand, q_vis, h_vis, bag, rem, cfg) {
                Some(out) => {
                    cap = out.cap;
                    hand = out.hand;
                    dug += out.dug as usize;
                }
                None => {
                    // Overflow penalty: treat as losing 6.0 rows
                    return (dug as f64, dug as f64 - 6.0, true);
                }
            }
        }
        let d_f = dug as f64;
        if dug >= rem_root {
            return (d_f, d_f, false);
        }
        let rem_end = rem_root - dug;
        let h4 = [
            future.holes[dug],
            future.holes[dug + 1],
            future.holes[dug + 2],
            future.holes[dug + 3],
        ];
        let bag_end = future.bags[steps.min(future.bags.len() - 1)];
        let cost_milli = self.eval_board_milli(cap, hand, &h4, bag_end, rem_end);
        (d_f, d_f - (cost_milli as f64) / 1000.0, false)
    }
}

/// Generate `k` independent legal CRN futures from a `CloseDecision`.
/// `seed` must be distinct for Online vs Eval futures to guarantee zero overlap.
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

        // Known pieces after root decision: dec.q[2..dec.n]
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

        // Compute bag mask after seeing pieces[step..step+6] for each step.
        // At step=0, we have seen dec.q[0..dec.n] plus (6 - (dec.n - 2)) unknown pieces.
        let mut cur_mask = if dec.mask == 0 { 127 } else { dec.mask & 127 };
        let mut consumed = dec.n - 2; // pieces[0..consumed] are already reflected in dec.mask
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

/// Evaluate candidate pair `(m0, m1)` on `futures` in parallel across `engines.len()` threads.
pub fn rollout_pair_parallel(
    engines: &mut [FastRolloutEngine],
    dec: &CloseDecision,
    futures: &[SampledFuture],
    steps: usize,
    cfg: &FastPolicyConfig,
) -> PairRolloutStats {
    let t0 = Instant::now();
    let k = futures.len();
    let next_idx = AtomicUsize::new(0);

    let partials: Vec<(f64, f64, f64, f64, usize, usize)> = std::thread::scope(|s| {
        let mut handles = Vec::with_capacity(engines.len());
        for eng in engines.iter_mut() {
            let next_ref = &next_idx;
            handles.push(s.spawn(move || {
                let mut sum_d0 = 0.0;
                let mut sum_d1 = 0.0;
                let mut sum_v0 = 0.0;
                let mut sum_v1 = 0.0;
                let mut ovf0 = 0usize;
                let mut ovf1 = 0usize;
                loop {
                    let i = next_ref.fetch_add(1, Ordering::Relaxed);
                    if i >= k {
                        break;
                    }
                    let f = &futures[i];
                    let (d0, v0, o0) = eng.rollout_one(
                        dec.cap0,
                        dec.hand0,
                        dec.dug0 as usize,
                        dec.rem,
                        dec.g,
                        f,
                        steps,
                        cfg,
                    );
                    let (d1, v1, o1) = eng.rollout_one(
                        dec.cap1,
                        dec.hand1,
                        dec.dug1 as usize,
                        dec.rem,
                        dec.g,
                        f,
                        steps,
                        cfg,
                    );
                    sum_d0 += d0;
                    sum_d1 += d1;
                    sum_v0 += v0;
                    sum_v1 += v1;
                    if o0 { ovf0 += 1; }
                    if o1 { ovf1 += 1; }
                }
                (sum_d0, sum_d1, sum_v0, sum_v1, ovf0, ovf1)
            }));
        }
        handles.into_iter().map(|h| h.join().unwrap()).collect()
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
    PairRolloutStats {
        mean_d0: sd0 / kf,
        mean_d1: sd1 / kf,
        mean_v0: sv0 / kf,
        mean_v1: sv1 / kf,
        ovf0: o0,
        ovf1: o1,
        elapsed_ms: t0.elapsed().as_secs_f64() * 1000.0,
    }
}

/// Simple deterministic xorshift64 RNG for self-contained bitboard game simulation.
struct Rng(u64);
impl Rng {
    fn new(seed: u64) -> Self {
        Self(if seed == 0 { 0x9e3779b97f4a7c15 } else { seed })
    }
    fn next_u32(&mut self) -> u32 {
        let mut x = self.0;
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        self.0 = x;
        (x >> 32) as u32
    }
}

/// Generate a full infinite-garbage bitboard game stream (pieces + holes) from seed.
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
pub struct LadderResult {
    pub name: &'static str,
    pub games: usize,
    pub overflows: usize,
    pub mean_pieces_per_100l: f64,
    pub mean_us_per_step: f64,
    pub total_steps: usize,
}

pub fn bench_policy_ladder(
    seeds: &[u64],
    configs: &[FastPolicyConfig],
    finite_100l: bool,
) -> Vec<LadderResult> {
    let streams: Vec<_> = seeds.iter().map(|&s| gen_stream(s, 600, 120)).collect();
    let mut engine = FastRolloutEngine::new(true);
    let mut results = Vec::new();

    for cfg in configs {
        let mut total_pieces = 0usize;
        let mut total_lines = 0usize;
        let mut overflows = 0usize;
        let t0 = Instant::now();
        let mut total_steps = 0usize;

        for (pieces, holes) in &streams {
            let mut cap = 0u64;
            let mut hand = pieces[0];
            let mut dug = 0usize;
            let mut step = 0usize;
            let target_lines = 100usize;
            while dug < target_lines && step < 400 {
                let rem = if finite_100l {
                    target_lines - dug
                } else {
                    100
                };
                let g_vis = if cfg.diag_10_holes {
                    10
                } else if finite_100l {
                    rem.min(4)
                } else {
                    4
                };
                let q_vis = &pieces[step + 1..step + 1 + 6];
                let h_vis = &holes[dug..dug + g_vis];
                let seen = step + 7;
                let in_cur_bag = seen % 7;
                let mut bag = 127u8;
                if in_cur_bag > 0 {
                    for &p in &pieces[seen - in_cur_bag..seen] {
                        bag ^= 1 << p;
                    }
                }
                match engine.choose_step(cap, hand, q_vis, h_vis, bag, rem, cfg) {
                    Some(out) => {
                        cap = out.cap;
                        hand = out.hand;
                        dug += out.dug as usize;
                        step += 1;
                        total_steps += 1;
                    }
                    None => {
                        overflows += 1;
                        break;
                    }
                }
            }
            if dug >= target_lines {
                total_pieces += step;
                total_lines += dug;
            }
        }
        let elapsed_us = t0.elapsed().as_secs_f64() * 1e6;
        let mean_p = if total_lines > 0 {
            (total_pieces as f64) * 100.0 / (total_lines as f64)
        } else {
            f64::NAN
        };
        results.push(LadderResult {
            name: cfg.name,
            games: seeds.len(),
            overflows,
            mean_pieces_per_100l: mean_p,
            mean_us_per_step: elapsed_us / (total_steps.max(1) as f64),
            total_steps,
        });
    }
    results
}
