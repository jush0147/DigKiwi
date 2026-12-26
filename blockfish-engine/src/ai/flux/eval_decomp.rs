//! Exact 3-way orthogonal Bayes-bias vs irreducible-variance vs hole-5..9 decomposition
//! for `wide_v2_48_net` (`flux` -> `flux+leaf` -> `flux+leaf+net`).
use super::*;
use crate::ai::fast::FastShapeTable;
use std::sync::atomic::{AtomicUsize, Ordering};

#[derive(Clone, Copy)]
pub struct BoardState {
    pub seed: u64,
    pub lock: u16,
    pub rem: u16,
    pub cap: u64,
    pub hand: u8,
    pub bag: u8,
    pub holes: [u8; 9], // column index 0..9
}

#[derive(Clone)]
pub struct BoardResult {
    pub state: BoardState,
    pub c_flux: f64,
    pub c_leaf: f64,
    pub c_net: f64,
    pub h4_d16: Vec<u8>,
    pub h4_d24: Vec<u8>,
    pub h4_d32: Vec<u8>,
    pub h9_d16: Vec<u8>,
    pub h9_d24: Vec<u8>,
    pub h9_d32: Vec<u8>,
    pub h4_dead: u32,
    pub h9_dead: u32,
}

#[derive(Clone, Copy, Default)]
struct Item {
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

struct RollScratch {
    buf: Vec<Item>,
    table: Vec<usize>,
    layer: Vec<Item>,
    next: Vec<Item>,
    first: Vec<FirstMove>,
    room: super::net::Room,
}

impl RollScratch {
    fn new() -> Self {
        Self {
            buf: Vec::with_capacity(2048),
            table: vec![usize::MAX; 16384],
            layer: Vec::with_capacity(256),
            next: Vec::with_capacity(256),
            first: Vec::with_capacity(128),
            room: Default::default(),
        }
    }

    fn expand_layer(
        &mut self,
        geom: &Search,
        h: &[u64],
        c: u8,
        bag_after: u8,
        depth: usize,
        w: usize,
        final_layer: bool,
    ) {
        self.buf.clear();
        let mut bound = i32::MAX;
        let leaf = geom.leaf.as_ref().unwrap();
        for idx in 0..self.layer.len() {
            let parent = self.layer[idx];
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
                        self.buf.push(Item {
                            cap,
                            d: dd as u8,
                            hand,
                            cost,
                            root,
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
        let _ = final_layer;
        self.buf.sort_unstable_by_key(|x| x.cost);
        self.next.clear();
        for x in &self.buf {
            let hash = (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
            let slot = &mut self.table[(hash >> 50) as usize];
            if let Some(y) = self.next.get(*slot) {
                if y.cap == x.cap && y.hand == x.hand && y.d == x.d {
                    continue;
                }
            }
            if self.next.len() < w {
                *slot = self.next.len();
                self.next.push(*x);
            } else {
                break;
            }
        }
        std::mem::swap(&mut self.layer, &mut self.next);
    }

    /// Strong strict-Next-5 bitboard move selector: depth 6, w=128, flux+leaf+net(FINAL=32).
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
        self.layer.clear();
        self.layer.push(Item {
            cap,
            hand,
            d: 0,
            cost: 0,
            root: 0,
        });
        for depth in 1..=6 {
            self.expand_layer(geom, holes, q6[depth - 1], bag_after_6, depth, W, depth == 6);
            if self.layer.is_empty() {
                return None;
            }
        }
        if let Some(net) = &geom.net {
            self.layer.truncate(FINAL);
            let layer = &mut self.layer;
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
        let best_root = self.layer[0].root as usize;
        Some(self.first[best_root])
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

fn draw_holes(rng: &mut u64, prefix: &[u8], total: usize) -> Vec<u64> {
    let mut holes = Vec::with_capacity(total);
    for &c in prefix {
        holes.push(1u64 << c);
    }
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

fn run_rollout(
    scratch: &mut RollScratch,
    geom: &Search,
    init_cap: u64,
    init_hand: u8,
    q: &[u8],
    bags: &[u8],
    holes: &[u64],
) -> (u8, u8, u8, bool) {
    let mut cap = init_cap;
    let mut hand = init_hand;
    let mut dug = 0usize;
    let mut d16 = 0u8;
    let mut d24 = 0u8;
    let mut dead = false;
    for t in 0..32 {
        let q6: [u8; 6] = [q[t], q[t + 1], q[t + 2], q[t + 3], q[t + 4], q[t + 5]];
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
        } else if t == 23 {
            d24 = dug as u8;
        }
    }
    if dead {
        if d16 == 0 {
            d16 = dug as u8;
        }
        if d24 == 0 {
            d24 = dug as u8;
        }
    }
    (d16, d24, dug as u8, dead)
}

/// Measure the infinite-garbage pieces/100L strength of the bitboard rollout policy `pi`.
pub fn calibrate_policy(games: usize, threads: usize) -> (f64, u32) {
    let fst = FastShapeTable::jstris_180();
    let mut geom = Search::new(&fst);
    geom.enable_v2_landings();
    geom.leaf = Some(super::leaf::Leaf::new());
    geom.net = Some(super::net::Net::new());
    let next_idx = AtomicUsize::new(0);
    let results: Vec<(usize, bool)> = std::thread::scope(|s| {
        let geom = &geom;
        let next_idx = &next_idx;
        let handles: Vec<_> = (0..threads)
            .map(|_| {
                s.spawn(move || {
                    let mut scratch = RollScratch::new();
                    let mut out = Vec::new();
                    loop {
                        let g = next_idx.fetch_add(1, Ordering::Relaxed);
                        if g >= games {
                            break;
                        }
                        let mut rng = 0x9e3779b97f4a7c15u64
                            ^ ((g as u64 + 1).wrapping_mul(0xbf58476d1ce4e5b9));
                        let (q, bags) = draw_queue(&mut rng, 127, 260);
                        let first_col = ((next_u32(&mut rng) % 18 + 1) / 2) as u8;
                        let holes = draw_holes(&mut rng, &[first_col], 120);
                        let mut cap = 0u64;
                        let mut hand = q[0];
                        let mut dug = 0usize;
                        let mut pieces = 0usize;
                        let mut dead = false;
                        for t in 1..250 {
                            let q6 = [q[t], q[t + 1], q[t + 2], q[t + 3], q[t + 4], q[t + 5]];
                            let bag_after_6 = bags[t + 5];
                            match scratch.choose_move(geom, cap, hand, &holes[dug..], &q6, bag_after_6) {
                                Some(mv) => {
                                    cap = mv.cap;
                                    hand = mv.hand;
                                    dug += mv.dd as usize;
                                    pieces += 1;
                                    if dug >= 100 {
                                        break;
                                    }
                                }
                                None => {
                                    dead = true;
                                    break;
                                }
                            }
                        }
                        out.push((pieces, dead));
                    }
                    out
                })
            })
            .collect();
        handles.into_iter().flat_map(|h| h.join().unwrap()).collect()
    });
    let dead_cnt = results.iter().filter(|x| x.1).count() as u32;
    let avg = results.iter().map(|x| x.0 as f64).sum::<f64>() / results.len() as f64;
    (avg, dead_cnt)
}

/// Evaluate all boards in parallel across `threads` threads using K paired CRN H4/H9 futures.
pub fn evaluate_boards(boards: &[BoardState], k_futures: usize, threads: usize) -> Vec<BoardResult> {
    let fst = FastShapeTable::jstris_180();
    let mut geom = Search::new(&fst);
    geom.enable_v2_landings();
    geom.leaf = Some(super::leaf::Leaf::new());
    geom.net = Some(super::net::Net::new());

    let next_idx = AtomicUsize::new(0);
    let mut indexed: Vec<(usize, BoardResult)> = std::thread::scope(|s| {
        let geom = &geom;
        let next_idx = &next_idx;
        let handles: Vec<_> = (0..threads)
            .map(|_| {
                s.spawn(move || {
                    let mut scratch = RollScratch::new();
                    let mut out = Vec::new();
                    loop {
                        let i = next_idx.fetch_add(1, Ordering::Relaxed);
                        let st = match boards.get(i) {
                            Some(x) => *x,
                            None => break,
                        };
                        let h4_masks: [u64; 4] = [
                            1u64 << st.holes[0],
                            1u64 << st.holes[1],
                            1u64 << st.holes[2],
                            1u64 << st.holes[3],
                        ];
                        let penalty = predict(st.cap, st.hand, &h4_masks, &geom.weights)
                            + 50 * (st.cap >> 30).count_ones() as i32
                            + 5 * st.cap.count_ones() as i32;
                        let leaf_delta = geom
                            .leaf
                            .as_ref()
                            .unwrap()
                            .value_milli(st.cap, st.hand, st.bag, &h4_masks, 1000);
                        let mut net_delta = 0.0f32;
                        geom.net.as_ref().unwrap().values(
                            &mut scratch.room,
                            &[(st.cap, st.hand, &h4_masks[..])],
                            st.bag,
                            |_, v| net_delta = v,
                        );
                        let c_flux = penalty as f64 / 1000.0;
                        let c_leaf = (penalty + leaf_delta) as f64 / 1000.0;
                        let c_net = c_leaf + net_delta as f64;

                        let mut h4_d16 = Vec::with_capacity(k_futures);
                        let mut h4_d24 = Vec::with_capacity(k_futures);
                        let mut h4_d32 = Vec::with_capacity(k_futures);
                        let mut h9_d16 = Vec::with_capacity(k_futures);
                        let mut h9_d24 = Vec::with_capacity(k_futures);
                        let mut h9_d32 = Vec::with_capacity(k_futures);
                        let mut h4_dead = 0u32;
                        let mut h9_dead = 0u32;

                        for k in 0..k_futures {
                            let mut q_rng = 0x517cc1b727220a95u64
                                ^ st.seed.wrapping_mul(0x9e3779b97f4a7c15)
                                ^ ((st.lock as u64) << 16)
                                ^ (k as u64 + 1).wrapping_mul(0xbf58476d1ce4e5b9);
                            let mut h_rng = q_rng ^ 0x94d049bb133111ebu64;
                            let mut h_rng9 = h_rng;
                            // Exact same queue stream for H4 and H9 (CRN!)
                            let (q, bags) = draw_queue(&mut q_rng, st.bag, 40);
                            let holes4 = draw_holes(&mut h_rng, &st.holes[0..4], 44);
                            let holes9 = draw_holes(&mut h_rng9, &st.holes[0..9], 44);

                            let (a16, a24, a32, da) =
                                run_rollout(&mut scratch, geom, st.cap, st.hand, &q, &bags, &holes4);
                            let (b16, b24, b32, db) =
                                run_rollout(&mut scratch, geom, st.cap, st.hand, &q, &bags, &holes9);
                            h4_d16.push(a16);
                            h4_d24.push(a24);
                            h4_d32.push(a32);
                            h9_d16.push(b16);
                            h9_d24.push(b24);
                            h9_d32.push(b32);
                            if da {
                                h4_dead += 1;
                            }
                            if db {
                                h9_dead += 1;
                            }
                        }
                        out.push((
                            i,
                            BoardResult {
                                state: st,
                                c_flux,
                                c_leaf,
                                c_net,
                                h4_d16,
                                h4_d24,
                                h4_d32,
                                h9_d16,
                                h9_d24,
                                h9_d32,
                                h4_dead,
                                h9_dead,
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
