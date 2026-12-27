//! Independent model-free audit of #212 (`wide_v2_48_net` next-move headroom) and
//! zero-cost 48-world risk-averse / refill-aware aggregation test.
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
pub struct CandAudit {
    pub wide_score: f64,
    pub prefix_bonus: i32,
    pub credits: [i32; 48],
    pub d_first: u8,
    pub refills: bool,
    pub y16: Vec<u8>,
    pub y24: Vec<u8>,
    pub dead: u32,
}

#[derive(Clone)]
pub struct BoardAuditResult {
    pub seed: u64,
    pub lock: u16,
    pub rem: u16,
    pub g: usize,
    pub cands: Vec<CandAudit>,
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
struct FirstMove {
    cap: u64,
    hand: u8,
    dd: u8,
    refills: bool,
}

#[derive(Clone, Copy, Default)]
struct RollItem {
    root: u8,
    cap: u64,
    cost: i32,
    hand: u8,
    d: u8,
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
        first_moves: &mut Vec<FirstMove>,
    ) {
        self.s_buf.clear();
        let mut bound = i32::MAX;
        let leaf = geom.leaf.as_ref().unwrap();
        for idx in 0..self.s_layer.len() {
            let parent = self.s_layer[idx];
            let a = parent.cap;
            let a_pop = a.count_ones();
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
                            if first_moves.len() >= 128 {
                                continue;
                            }
                            let bit = 1u128 << first_moves.len();
                            // Refills garbage iff no garbage dug AND no normal line cleared
                            let refills = dd == 0 && cap.count_ones() == a_pop + 4;
                            first_moves.push(FirstMove {
                                cap,
                                hand,
                                dd: dd as u8,
                                refills,
                            });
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
                                refills: false,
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

fn draw_queue_with_prefix(rng: &mut u64, known: &[u8], init_bag: u8, total_len: usize) -> (Vec<u8>, Vec<u8>) {
    let mut q = Vec::with_capacity(total_len);
    let mut bags = Vec::with_capacity(total_len);
    let mut m = if init_bag == 0 { 127 } else { init_bag & 127 };
    for &p in known {
        q.push(p);
        bags.push(m);
    }
    while q.len() < total_len {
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

pub fn audit_headroom(
    decisions: &[RootDecision],
    k_futures: usize,
    max_cands: usize,
    max_gap_rows: f64,
    threads: usize,
) -> Vec<BoardAuditResult> {
    let fst = FastShapeTable::jstris_180();
    let mut geom = Search::new(&fst);
    geom.enable_v2_landings();
    geom.leaf = Some(super::leaf::Leaf::new());
    geom.net = Some(super::net::Net::new());

    let next_idx = AtomicUsize::new(0);
    let mut indexed: Vec<(usize, BoardAuditResult)> = std::thread::scope(|s| {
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
                        const W_PREFIX: usize = 768;
                        const W_SUFFIX: usize = 256;
                        const HORIZON: usize = 10;
                        const WORLDS: usize = 48;
                        const FINAL: usize = 64;
                        const MARGIN: i32 = 1100;
                        const PRIOR: i64 = 15;

                        let mut q_base = [0u8; 16];
                        let mut n = dec.n;
                        q_base[..n].copy_from_slice(&dec.q[..n]);
                        let mut mask = dec.bag;
                        if mask.count_ones() == 1 {
                            q_base[n] = mask.trailing_zeros() as u8;
                            n += 1;
                            mask = 127;
                        }
                        let mut holes_base = [0u64; 20];
                        for d in 0..dec.g {
                            holes_base[d] = 1u64 << dec.holes[d];
                        }

                        let shared = (n - 1).min(dec.g).min(HORIZON);
                        let mut first_moves = Vec::new();
                        scratch.s_layer.clear();
                        scratch.s_layer.push(SearchItem {
                            cap: dec.cap,
                            hand: q_base[0],
                            ..Default::default()
                        });
                        let mut ok = true;
                        for depth in 1..=shared {
                            scratch.expand_search_layer(
                                geom,
                                &holes_base,
                                q_base[depth],
                                mask,
                                dec.rem as usize,
                                depth,
                                W_PREFIX,
                                &mut first_moves,
                            );
                            if scratch.s_layer.is_empty() || scratch.s_layer[0].cost == GOAL {
                                ok = false;
                                break;
                            }
                        }
                        if !ok {
                            continue;
                        }

                        let prefix_full = scratch.s_layer.clone();
                        let mut available = 0u128;
                        for x in &prefix_full {
                            available |= x.roots;
                        }
                        let p_cnt = prefix_full.len().min(W_SUFFIX);
                        let prefix_256 = &prefix_full[..p_cnt];

                        let mut rng = 0x519633d25dcd4e1u64
                            ^ dec.cap.wrapping_mul(0x9e3779b97f4a7c15)
                            ^ (dec.rem as u64);
                        let mut root_w_credit = vec![[0i32; WORLDS]; first_moves.len()];

                        if available.count_ones() > 1 {
                            for w_idx in 0..WORLDS {
                                let mut q = q_base;
                                let mut holes = holes_base;
                                let mut m = mask;
                                for j in n..=HORIZON {
                                    if m == 0 {
                                        m = 127;
                                    }
                                    let mut p = m;
                                    let idx_draw = if j == n {
                                        w_idx as u32 % m.count_ones()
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
                                scratch.s_layer.clear();
                                scratch.s_layer.extend_from_slice(prefix_256);
                                let mut dummy = Vec::new();
                                for depth in shared + 1..=HORIZON {
                                    scratch.expand_search_layer(
                                        geom,
                                        &holes,
                                        q[depth],
                                        world_bag,
                                        dec.rem as usize,
                                        depth,
                                        W_SUFFIX,
                                        &mut dummy,
                                    );
                                    if scratch.s_layer.is_empty() || scratch.s_layer[0].cost == GOAL {
                                        break;
                                    }
                                }
                                if scratch.s_layer.is_empty() {
                                    continue;
                                }
                                if scratch.s_layer[0].cost != GOAL {
                                    scratch.s_layer.truncate(FINAL);
                                    let r0 = scratch.s_layer[0].roots;
                                    if !scratch.s_layer.iter().all(|x| x.roots == r0) {
                                        let layer = &mut scratch.s_layer;
                                        let room = &mut scratch.room;
                                        let boards: Vec<_> = layer
                                            .iter()
                                            .map(|x| (x.cap, x.hand, &holes[x.d as usize..x.d as usize + 4]))
                                            .collect();
                                        geom.net.as_ref().unwrap().values(room, &boards, world_bag, |k, v| {
                                            let x = &mut layer[k];
                                            let fade = ((dec.rem as usize - x.d as usize) as f32 / 10.0).min(1.0);
                                            x.cost += (1000.0 * fade * v) as i32;
                                        });
                                        layer.sort_unstable_by_key(|x| x.cost);
                                    }
                                }
                                let best = scratch.s_layer[0].cost;
                                let mut seen_r = 0u128;
                                for x in &scratch.s_layer {
                                    if x.cost >= best + MARGIN {
                                        break;
                                    }
                                    let credit = MARGIN - (x.cost - best);
                                    let mut fresh = x.roots & !seen_r;
                                    while fresh != 0 {
                                        let r_idx = fresh.trailing_zeros() as usize;
                                        fresh &= fresh - 1;
                                        root_w_credit[r_idx][w_idx] = credit;
                                    }
                                    seen_r |= x.roots;
                                }
                            }
                        }

                        // Rank roots by exact wide_v2_48_net formula
                        let samples: i64 = (WORLDS as i64) * 1000;
                        let denom = (samples * (100 + PRIOR)) as f64 * 1000.0;
                        let mut order = Vec::new();
                        let mut seen = 0u128;
                        for x in &prefix_full {
                            let mut fresh = x.roots & !seen;
                            while fresh != 0 {
                                let r_idx = fresh.trailing_zeros() as usize;
                                fresh &= fresh - 1;
                                let sum_c: i64 = root_w_credit[r_idx]
                                    .iter()
                                    .map(|&c| 1000i64 * i64::from(c))
                                    .sum();
                                let bonus = (i64::from(MARGIN) - (x.cost - prefix_full[0].cost) as i64).max(0);
                                let total = sum_c * 100 + bonus * (1 + samples * PRIOR);
                                order.push((total, bonus as i32, r_idx));
                            }
                            seen |= x.roots;
                        }
                        if order.is_empty() {
                            continue;
                        }
                        order.sort_by_key(|x| std::cmp::Reverse(x.0));
                        let best_score = order[0].0 as f64 / denom;

                        // Select up to `max_cands` distinct post-first-move states within `max_gap_rows`
                        let mut selected: Vec<(f64, i32, usize)> = Vec::new();
                        for &(tot, bonus, r_idx) in &order {
                            let sc = tot as f64 / denom;
                            if best_score - sc > max_gap_rows {
                                break;
                            }
                            let fm = first_moves[r_idx];
                            // Deduplicate identical post-move board states (e.g. symmetric placements)
                            if selected.iter().any(|&(_, _, prev)| {
                                let pf = first_moves[prev];
                                pf.cap == fm.cap && pf.hand == fm.hand && pf.dd == fm.dd
                            }) {
                                continue;
                            }
                            selected.push((sc, bonus, r_idx));
                            if selected.len() == max_cands {
                                break;
                            }
                        }

                        // Pre-generate K CRN futures shared across all selected candidates
                        let known_after_1 = &q_base[2..n];
                        let mut fut_qs = Vec::with_capacity(k_futures);
                        let mut fut_bs = Vec::with_capacity(k_futures);
                        let mut fut_hs = Vec::with_capacity(k_futures);
                        for k in 0..k_futures {
                            let mut q_rng = 0x517cc1b727220a95u64
                                ^ dec.seed.wrapping_mul(0x9e3779b97f4a7c15)
                                ^ ((dec.lock as u64) << 16)
                                ^ (k as u64 + 1).wrapping_mul(0xbf58476d1ce4e5b9);
                            let mut h_rng = q_rng ^ 0x94d049bb133111ebu64;
                            let (fq, fb) = draw_queue_with_prefix(&mut q_rng, known_after_1, mask, 34);
                            let fh = draw_holes_from_masks(&mut h_rng, &holes_base[..dec.g], 48);
                            fut_qs.push(fq);
                            fut_bs.push(fb);
                            fut_hs.push(fh);
                        }

                        let mut cands = Vec::with_capacity(selected.len());
                        for &(sc, bonus, r_idx) in &selected {
                            let fm = first_moves[r_idx];
                            let mut y16 = Vec::with_capacity(k_futures);
                            let mut y24 = Vec::with_capacity(k_futures);
                            let mut dead = 0u32;
                            // If only 1 candidate (forced move), still run rollouts for m0 so denominator is exact
                            for k in 0..k_futures {
                                let (a16, a24, da) = run_rollout_24(
                                    &mut scratch,
                                    geom,
                                    fm.cap,
                                    fm.hand,
                                    &fut_qs[k],
                                    &fut_bs[k],
                                    &fut_hs[k][fm.dd as usize..],
                                );
                                y16.push(fm.dd + a16);
                                y24.push(fm.dd + a24);
                                if da {
                                    dead += 1;
                                }
                            }
                            cands.push(CandAudit {
                                wide_score: sc,
                                prefix_bonus: bonus,
                                credits: root_w_credit[r_idx],
                                d_first: fm.dd,
                                refills: fm.refills,
                                y16,
                                y24,
                                dead,
                            });
                        }

                        out.push((
                            i,
                            BoardAuditResult {
                                seed: dec.seed,
                                lock: dec.lock,
                                rem: dec.rem,
                                g: dec.g,
                                cands,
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
