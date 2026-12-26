//! Depth-10 competing sibling-terminal pairwise Bayes-bias decomposition for `wide_v2_48_net`.
//! Directly extracts real (s_A, s_B) top-2 competing root moves' best terminal boards at depth=10
//! (w=768 prefix -> width=256 suffix -> FINAL=64 net rerank) and runs K=32 CRN paired rollouts.
use super::*;
use crate::ai::fast::FastShapeTable;
use std::sync::atomic::{AtomicUsize, Ordering};

#[derive(Clone, Copy)]
pub struct RootDecision {
    pub seed: u64,
    pub lock: u16,
    pub rem: u16,
    pub cap: u64,
    pub q: [u8; 7],
    pub n: usize,
    pub held: bool,
    pub bag: u8,
    pub holes: [u8; 9],
    pub g: usize,
}

#[derive(Clone)]
pub struct SiblingPairResult {
    pub seed: u64,
    pub lock: u16,
    pub rem: u16,
    pub world_bag: u8,
    pub cap_a: u64,
    pub hand_a: u8,
    pub d_a: u8,
    pub c_flux_a: f64,
    pub c_leaf_a: f64,
    pub c_net_a: f64,
    pub cap_b: u64,
    pub hand_b: u8,
    pub d_b: u8,
    pub c_flux_b: f64,
    pub c_leaf_b: f64,
    pub c_net_b: f64,
    pub rank_b: usize,
    pub y16_a: Vec<u8>,
    pub y24_a: Vec<u8>,
    pub y16_b: Vec<u8>,
    pub y24_b: Vec<u8>,
    pub dead_a: u32,
    pub dead_b: u32,
}

#[derive(Clone, Copy, Default)]
struct SearchItem {
    roots: u128,
    cap: u64,
    cost: i32,
    hand: u8,
    d: u8,
}

#[derive(Clone, Copy, Default)]
struct RollItem {
    root: u8,
    cap: u64,
    cost: i32,
    hand: u8,
    d: u8,
}

#[derive(Clone, Copy, Default)]
struct FirstMove {
    cap: u64,
    hand: u8,
    dd: u8,
}

struct Scratch {
    s_buf: Vec<SearchItem>,
    r_buf: Vec<RollItem>,
    table: Vec<usize>,
    s_layer: Vec<SearchItem>,
    s_next: Vec<SearchItem>,
    r_layer: Vec<RollItem>,
    r_next: Vec<RollItem>,
    first: Vec<FirstMove>,
    room: super::net::Room,
}

impl Scratch {
    fn new() -> Self {
        Self {
            s_buf: Vec::with_capacity(4096),
            r_buf: Vec::with_capacity(2048),
            table: vec![usize::MAX; 16384],
            s_layer: Vec::with_capacity(1024),
            s_next: Vec::with_capacity(1024),
            r_layer: Vec::with_capacity(256),
            r_next: Vec::with_capacity(256),
            first: Vec::with_capacity(128),
            room: Default::default(),
        }
    }

    fn expand_search_layer(
        &mut self,
        geom: &Search,
        h: &[u64; 20],
        c: u8,
        bag: u8,
        rem: usize,
        depth: usize,
        w: usize,
        final_layer: bool,
        root_count: &mut usize,
    ) {
        self.s_buf.clear();
        let mut bound = i32::MAX;
        let leaf = geom.leaf.as_ref().unwrap();
        for idx in 0..self.s_layer.len() {
            let parent = self.s_layer[idx];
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
                            let base = penalty - 1000 * dd as i32;
                            if base > bound.saturating_add(1000) {
                                continue;
                            }
                            let fade_milli = ((rem - dd).min(10) as i64) * 100;
                            base + leaf.value_milli(cap, hand, bag, &h[dd..dd + 4], fade_milli)
                        };
                        if cost > bound {
                            continue;
                        }
                        let roots = if depth == 1 {
                            if *root_count >= 128 {
                                continue;
                            }
                            let bit = 1u128 << *root_count;
                            *root_count += 1;
                            bit
                        } else {
                            parent.roots
                        };
                        self.s_buf.push(SearchItem {
                            cap,
                            d: dd as u8,
                            hand,
                            cost,
                            roots,
                        });
                        if self.s_buf.len() >= w * 2 + w / 2 && depth != 1 {
                            self.s_buf.select_nth_unstable_by_key(w * 2, |x| x.cost);
                            bound = self.s_buf[w * 2].cost;
                            self.s_buf.truncate(w * 2);
                        }
                    }
                }
            }
        }
        let _ = final_layer;
        self.s_buf.sort_unstable_by_key(|x| x.cost);
        self.s_next.clear();
        let mut cutoff = i32::MAX;
        for x in &self.s_buf {
            if x.cost > cutoff {
                break;
            }
            let hash = (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
            let slot = &mut self.table[(hash >> 50) as usize];
            if let Some(y) = self.s_next.get_mut(*slot) {
                if y.cap == x.cap && y.hand == x.hand && y.d == x.d {
                    y.roots |= x.roots;
                    continue;
                }
            }
            if self.s_next.len() < w {
                *slot = self.s_next.len();
                self.s_next.push(*x);
                if self.s_next.len() == w {
                    cutoff = x.cost;
                }
            }
        }
        std::mem::swap(&mut self.s_layer, &mut self.s_next);
    }

    fn expand_roll_layer(
        &mut self,
        geom: &Search,
        h: &[u64],
        c: u8,
        bag_after: u8,
        depth: usize,
        w: usize,
    ) {
        self.r_buf.clear();
        let mut bound = i32::MAX;
        let leaf = geom.leaf.as_ref().unwrap();
        for idx in 0..self.r_layer.len() {
            let parent = self.r_layer[idx];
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
                        let penalty = predict(cap, hand, &h[dd..], &geom.weights)
                            + 50 * (cap >> 30).count_ones() as i32
                            + 5 * cap.count_ones() as i32;
                        let base = penalty - 1000 * dd as i32;
                        if base > bound.saturating_add(1000) {
                            continue;
                        }
                        let cost = base + leaf.value_milli(cap, hand, bag_after, &h[dd..dd + 4], 1000);
                        if cost > bound {
                            continue;
                        }
                        let root = if depth == 1 {
                            if self.first.len() >= 128 {
                                continue;
                            }
                            let r = self.first.len() as u8;
                            self.first.push(FirstMove {
                                cap,
                                hand,
                                dd: dd as u8,
                            });
                            r
                        } else {
                            parent.root
                        };
                        self.r_buf.push(RollItem {
                            cap,
                            d: dd as u8,
                            hand,
                            cost,
                            root,
                        });
                        if self.r_buf.len() >= w * 2 + w / 2 && depth != 1 {
                            self.r_buf.select_nth_unstable_by_key(w * 2, |x| x.cost);
                            bound = self.r_buf[w * 2].cost;
                            self.r_buf.truncate(w * 2);
                        }
                    }
                }
            }
        }
        self.r_buf.sort_unstable_by_key(|x| x.cost);
        self.r_next.clear();
        for x in &self.r_buf {
            let hash = (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
            let slot = &mut self.table[(hash >> 50) as usize];
            if let Some(y) = self.r_next.get(*slot) {
                if y.cap == x.cap && y.hand == x.hand && y.d == x.d {
                    continue;
                }
            }
            if self.r_next.len() < w {
                *slot = self.r_next.len();
                self.r_next.push(*x);
            } else {
                break;
            }
        }
        std::mem::swap(&mut self.r_layer, &mut self.r_next);
    }

    fn choose_move(
        &mut self,
        geom: &Search,
        cap: u64,
        hand: u8,
        holes: &[u64],
        q6: &[u8; 6],
        bag_after_6: u8,
    ) -> Option<FirstMove> {
        const W: usize = 128;
        const FINAL: usize = 32;
        self.first.clear();
        self.r_layer.clear();
        self.r_layer.push(RollItem {
            cap,
            hand,
            d: 0,
            cost: 0,
            root: 0,
        });
        for depth in 1..=6 {
            self.expand_roll_layer(geom, holes, q6[depth - 1], bag_after_6, depth, W);
            if self.r_layer.is_empty() {
                return None;
            }
        }
        if let Some(net) = &geom.net {
            self.r_layer.truncate(FINAL);
            let layer = &mut self.r_layer;
            let room = &mut self.room;
            let boards: Vec<_> = layer
                .iter()
                .map(|x| (x.cap, x.hand, &holes[x.d as usize..x.d as usize + 4]))
                .collect();
            net.values(room, &boards, bag_after_6, |i, v| {
                layer[i].cost += (1000.0 * v) as i32;
            });
            layer.sort_unstable_by_key(|x| x.cost);
        }
        Some(self.first[self.r_layer[0].root as usize])
    }
}

#[inline]
fn next_u32(rng: &mut u64) -> u32 {
    *rng ^= *rng << 13;
    *rng ^= *rng >> 7;
    *rng ^= *rng << 17;
    (*rng >> 32) as u32
}

fn draw_queue(rng: &mut u64, init_bag: u8, len: usize) -> (Vec<u8>, Vec<u8>) {
    let mut q = Vec::with_capacity(len);
    let mut bags = Vec::with_capacity(len);
    let mut m = if init_bag == 0 { 127 } else { init_bag & 127 };
    for _ in 0..len {
        if m == 0 {
            m = 127;
        }
        let cnt = m.count_ones();
        let idx = next_u32(rng) % cnt;
        let mut p = m;
        for _ in 0..idx {
            p &= p - 1;
        }
        let piece = p.trailing_zeros() as u8;
        m ^= 1 << piece;
        q.push(piece);
        bags.push(if m == 0 { 127 } else { m });
    }
    (q, bags)
}

fn draw_holes_from_masks(rng: &mut u64, prefix: &[u64], total: usize) -> Vec<u64> {
    let mut holes = Vec::with_capacity(total);
    holes.extend_from_slice(prefix);
    while holes.len() < total {
        let prev = *holes.last().unwrap();
        loop {
            let x = (next_u32(rng) % 18 + 1) / 2;
            let col = 1u64 << x;
            if col != prev {
                holes.push(col);
                break;
            }
        }
    }
    holes
}

fn run_rollout_24(
    scratch: &mut Scratch,
    geom: &Search,
    init_cap: u64,
    init_hand: u8,
    q: &[u8],
    bags: &[u8],
    holes: &[u64],
) -> (u8, u8, bool) {
    let mut cap = init_cap;
    let mut hand = init_hand;
    let mut dug = 0usize;
    let mut d16 = 0u8;
    let mut dead = false;
    for t in 0..24 {
        let q6 = [q[t], q[t + 1], q[t + 2], q[t + 3], q[t + 4], q[t + 5]];
        let bag_after_6 = bags[t + 5];
        match scratch.choose_move(geom, cap, hand, &holes[dug..], &q6, bag_after_6) {
            Some(mv) => {
                cap = mv.cap;
                hand = mv.hand;
                dug += mv.dd as usize;
            }
            None => {
                dead = true;
                break;
            }
        }
        if t == 15 {
            d16 = dug as u8;
        }
    }
    if dead && d16 == 0 {
        d16 = dug as u8;
    }
    (d16, dug as u8, dead)
}

fn eval_three_stages(
    geom: &Search,
    room: &mut super::net::Room,
    cap: u64,
    hand: u8,
    h4: &[u64],
    bag: u8,
) -> (f64, f64, f64) {
    let penalty = predict(cap, hand, h4, &geom.weights)
        + 50 * (cap >> 30).count_ones() as i32
        + 5 * cap.count_ones() as i32;
    let leaf_delta = geom.leaf.as_ref().unwrap().value_milli(cap, hand, bag, h4, 1000);
    let mut net_delta = 0.0f32;
    geom.net
        .as_ref()
        .unwrap()
        .values(room, &[(cap, hand, h4)], bag, |_, v| net_delta = v);
    let c_flux = penalty as f64 / 1000.0;
    let c_leaf = (penalty + leaf_delta) as f64 / 1000.0;
    let c_net = c_leaf + net_delta as f64;
    (c_flux, c_leaf, c_net)
}

/// Extract depth-10 world-0 competing sibling pair (s_A, s_B) and evaluate with K CRN futures.
pub fn evaluate_sibling_pairs(
    decisions: &[RootDecision],
    k_futures: usize,
    threads: usize,
) -> Vec<SiblingPairResult> {
    let fst = FastShapeTable::jstris_180();
    let mut geom = Search::new(&fst);
    geom.enable_v2_landings();
    geom.leaf = Some(super::leaf::Leaf::new());
    geom.net = Some(super::net::Net::new());

    let next_idx = AtomicUsize::new(0);
    let mut indexed: Vec<(usize, SiblingPairResult)> = std::thread::scope(|s| {
        let geom = &geom;
        let next_idx = &next_idx;
        let handles: Vec<_> = (0..threads)
            .map(|_| {
                s.spawn(move || {
                    let mut scratch = Scratch::new();
                    let mut out = Vec::new();
                    loop {
                        let i = next_idx.fetch_add(1, Ordering::Relaxed);
                        let dec = match decisions.get(i) {
                            Some(x) => *x,
                            None => break,
                        };
                        let mut q = [0u8; 16];
                        let mut n = dec.n;
                        q[..n].copy_from_slice(&dec.q[..n]);
                        let mut mask = dec.bag;
                        if mask.count_ones() == 1 {
                            q[n] = mask.trailing_zeros() as u8;
                            n += 1;
                            mask = 127;
                        }
                        let mut holes = [0u64; 20];
                        for d in 0..dec.g {
                            holes[d] = 1u64 << dec.holes[d];
                        }
                        const W_PREFIX: usize = 768;
                        const W_SUFFIX: usize = 256;
                        const HORIZON: usize = 10;
                        const FINAL: usize = 64;

                        // Deal world 0 identically to kite.rs
                        let mut rng = 0x519633d25dcd4e1u64
                            ^ dec.cap.wrapping_mul(0x9e3779b97f4a7c15)
                            ^ (dec.rem as u64);
                        let mut m = mask;
                        for j in n..=HORIZON {
                            if m == 0 {
                                m = 127;
                            }
                            let mut p = m;
                            let idx_draw = if j == n {
                                0u32
                            } else {
                                next_u32(&mut rng) % m.count_ones()
                            };
                            for _ in 0..idx_draw {
                                p &= p - 1;
                            }
                            q[j] = p.trailing_zeros() as u8;
                            m ^= 1 << q[j];
                        }
                        let world_bag = if m == 0 { 127 } else { m };
                        for j in dec.g..20 {
                            loop {
                                let x = (next_u32(&mut rng) % 18 + 1) / 2;
                                let col = 1u64 << x;
                                if holes[j - 1] != col {
                                    holes[j] = col;
                                    break;
                                }
                            }
                        }

                        // Prefix expansion (depth 1..=shared) with w=768
                        let shared = (n - 1).min(dec.g).min(HORIZON);
                        scratch.s_layer.clear();
                        scratch.s_layer.push(SearchItem {
                            cap: dec.cap,
                            hand: q[0],
                            ..Default::default()
                        });
                        let mut root_count = 0usize;
                        let mut ok = true;
                        for depth in 1..=shared {
                            scratch.expand_search_layer(
                                geom,
                                &holes,
                                q[depth],
                                mask,
                                dec.rem as usize,
                                depth,
                                W_PREFIX,
                                depth == shared,
                                &mut root_count,
                            );
                            if scratch.s_layer.is_empty() || scratch.s_layer[0].cost == GOAL {
                                ok = false;
                                break;
                            }
                        }
                        if !ok {
                            continue;
                        }
                        // Suffix expansion (depth shared+1..=10) with width=256
                        scratch.s_layer.truncate(W_SUFFIX);
                        for depth in shared + 1..=HORIZON {
                            scratch.expand_search_layer(
                                geom,
                                &holes,
                                q[depth],
                                world_bag,
                                dec.rem as usize,
                                depth,
                                W_SUFFIX,
                                depth == HORIZON,
                                &mut root_count,
                            );
                            if scratch.s_layer.is_empty() || scratch.s_layer[0].cost == GOAL {
                                ok = false;
                                break;
                            }
                        }
                        if !ok {
                            continue;
                        }
                        // Rerank top FINAL=64 with net.bin
                        scratch.s_layer.truncate(FINAL);
                        {
                            let layer = &mut scratch.s_layer;
                            let room = &mut scratch.room;
                            let boards: Vec<_> = layer
                                .iter()
                                .map(|x| (x.cap, x.hand, &holes[x.d as usize..x.d as usize + 4]))
                                .collect();
                            geom.net.as_ref().unwrap().values(room, &boards, world_bag, |idx, v| {
                                let x = &mut layer[idx];
                                let fade = ((dec.rem as usize - x.d as usize) as f32 / 10.0).min(1.0);
                                x.cost += (1000.0 * fade * v) as i32;
                            });
                            layer.sort_unstable_by_key(|x| x.cost);
                        }

                        // Find s_A = layer[0] and s_B = best disjoint-root competitor
                        let s_a = scratch.s_layer[0];
                        let found_b = scratch
                            .s_layer
                            .iter()
                            .enumerate()
                            .skip(1)
                            .find(|(_, x)| (x.roots & s_a.roots) == 0);
                        let (rank_b, s_b) = match found_b {
                            Some((r, x)) => (r, *x),
                            None => continue, // all 64 share same root -> skip
                        };

                        let (c_flux_a, c_leaf_a, c_net_a) = eval_three_stages(
                            geom,
                            &mut scratch.room,
                            s_a.cap,
                            s_a.hand,
                            &holes[s_a.d as usize..s_a.d as usize + 4],
                            world_bag,
                        );
                        let (c_flux_b, c_leaf_b, c_net_b) = eval_three_stages(
                            geom,
                            &mut scratch.room,
                            s_b.cap,
                            s_b.hand,
                            &holes[s_b.d as usize..s_b.d as usize + 4],
                            world_bag,
                        );

                        // Fix world.holes up to max(d_a, d_b) + 4 so both terminals see their exact 4 evaluated holes
                        let fixed_len = (s_a.d.max(s_b.d) as usize + 4).min(20);
                        let mut y16_a = Vec::with_capacity(k_futures);
                        let mut y24_a = Vec::with_capacity(k_futures);
                        let mut y16_b = Vec::with_capacity(k_futures);
                        let mut y24_b = Vec::with_capacity(k_futures);
                        let mut dead_a = 0u32;
                        let mut dead_b = 0u32;

                        for k in 0..k_futures {
                            let mut q_rng = 0x517cc1b727220a95u64
                                ^ dec.seed.wrapping_mul(0x9e3779b97f4a7c15)
                                ^ ((dec.lock as u64) << 16)
                                ^ (k as u64 + 1).wrapping_mul(0xbf58476d1ce4e5b9);
                            let mut h_rng = q_rng ^ 0x94d049bb133111ebu64;
                            let (fut_q, fut_bags) = draw_queue(&mut q_rng, world_bag, 32);
                            let fut_holes = draw_holes_from_masks(&mut h_rng, &holes[..fixed_len], 48);

                            let (a16, a24, da) = run_rollout_24(
                                &mut scratch,
                                geom,
                                s_a.cap,
                                s_a.hand,
                                &fut_q,
                                &fut_bags,
                                &fut_holes[s_a.d as usize..],
                            );
                            let (b16, b24, db) = run_rollout_24(
                                &mut scratch,
                                geom,
                                s_b.cap,
                                s_b.hand,
                                &fut_q,
                                &fut_bags,
                                &fut_holes[s_b.d as usize..],
                            );
                            y16_a.push(s_a.d + a16);
                            y24_a.push(s_a.d + a24);
                            y16_b.push(s_b.d + b16);
                            y24_b.push(s_b.d + b24);
                            if da {
                                dead_a += 1;
                            }
                            if db {
                                dead_b += 1;
                            }
                        }

                        out.push((
                            i,
                            SiblingPairResult {
                                seed: dec.seed,
                                lock: dec.lock,
                                rem: dec.rem,
                                world_bag,
                                cap_a: s_a.cap,
                                hand_a: s_a.hand,
                                d_a: s_a.d,
                                c_flux_a,
                                c_leaf_a,
                                c_net_a,
                                cap_b: s_b.cap,
                                hand_b: s_b.hand,
                                d_b: s_b.d,
                                c_flux_b,
                                c_leaf_b,
                                c_net_b,
                                rank_b,
                                y16_a,
                                y24_a,
                                y16_b,
                                y24_b,
                                dead_a,
                                dead_b,
                            },
                        ));
                    }
                    out
                })
            })
            .collect();
        handles.into_iter().flat_map(|h| h.join().unwrap()).collect()
    });
    indexed.sort_unstable_by_key(|x| x.0);
    indexed.into_iter().map(|x| x.1).collect()
}
