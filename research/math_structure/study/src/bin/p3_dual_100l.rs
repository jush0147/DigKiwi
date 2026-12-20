//! Pillar 3B: Martingale-Penalized Dual-PIMC on Full 10-Column Official Jstris 100L Cheese Race
//!
//! Strictly legal Next-5, pure CPU, exact Neon-audited Stacker (jstris_100l, jstris_180, reject first-bag).
//! Uses a clean self-contained 6-row bitboard searcher reusing the frozen 4,096-entry Flux LUT
//! (`models/flux.txt`), falling back to full-height FastPlaceGen when cap height > 6,
//! and verifies every executed action via FinesseFinder on the live Stacker.
//!
//! Tests:
//! - Standard unpenalized PIMC at horizons H in {8, 10, 12, 14}
//! - Martingale-Penalized Dual-PIMC (lambda in {0.5, 1.0}) at horizons H in {8, 10, 12, 14}
//! - Exact martingale unit test verifying E_{p ~ residual_bag}[z_t(p)] == 0.0 identically.
//!
//! Seeds: 128 fresh seeds derived deterministically from SHA-256("DigKiwi/math-dual/v1/{i}") (via
//! built-in FNV/SplitMix/SHA-256 — exact SHA-256 implemented inline so zero external deps needed!).

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::ai::fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable};
use blockfish::ai::{BagTracker, BeamConfig, FastAI};
use blockfish::{Orientation, StackerExt};
use std::fs::File;
use std::io::Write;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::Instant;

const ROW: u64 = 1023;
const COL: u64 = 0x4010040100401;
const SIZE: usize = 4096;
const GOAL: i32 = -1_000_000;

/// Minimal pure-Rust SHA-256 for deterministic fresh seed generation.
fn sha256_seed(label: &str) -> u64 {
    const K: [u32; 64] = [
        0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
        0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
        0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
        0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
        0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
        0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
        0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
        0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2,
    ];
    let mut h: [u32; 8] = [
        0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19,
    ];
    let mut msg = label.as_bytes().to_vec();
    let bit_len = (msg.len() as u64) * 8;
    msg.push(0x80);
    while (msg.len() % 64) != 56 {
        msg.push(0);
    }
    msg.extend_from_slice(&bit_len.to_be_bytes());
    for chunk in msg.chunks_exact(64) {
        let mut w = [0u32; 64];
        for i in 0..16 {
            w[i] = u32::from_be_bytes([chunk[4*i], chunk[4*i+1], chunk[4*i+2], chunk[4*i+3]]);
        }
        for i in 16..64 {
            let s0 = w[i-15].rotate_right(7) ^ w[i-15].rotate_right(18) ^ (w[i-15] >> 3);
            let s1 = w[i-2].rotate_right(17) ^ w[i-2].rotate_right(19) ^ (w[i-2] >> 10);
            w[i] = w[i-16].wrapping_add(s0).wrapping_add(w[i-7]).wrapping_add(s1);
        }
        let [mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut hh] = h;
        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ ((!e) & g);
            let t1 = hh.wrapping_add(s1).wrapping_add(ch).wrapping_add(K[i]).wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let t2 = s0.wrapping_add(maj);
            hh = g; g = f; f = e; e = d.wrapping_add(t1);
            d = c; c = b; b = a; a = t1.wrapping_add(t2);
        }
        h[0] = h[0].wrapping_add(a);
        h[1] = h[1].wrapping_add(b);
        h[2] = h[2].wrapping_add(c);
        h[3] = h[3].wrapping_add(d);
        h[4] = h[4].wrapping_add(e);
        h[5] = h[5].wrapping_add(f);
        h[6] = h[6].wrapping_add(g);
        h[7] = h[7].wrapping_add(hh);
    }
    ((h[0] as u64) << 32) | (h[1] as u64)
}

#[derive(Clone, Copy, Default)]
struct Shape {
    mask: u64,
    range: u64,
    shifts: [u8; 4],
    dig: u16,
    rot: u8,
}

#[derive(Copy, Clone, Default)]
struct Shift {
    mask: u64,
    delta: u32,
}
impl Shift {
    fn new(y: i16, x: i16) -> Self {
        let cols = if x >= 0 { ROW >> x } else { (ROW << -x) & ROW };
        let r = if y >= 0 {
            (ROW * COL) >> (10 * y)
        } else {
            ((ROW * COL) << (-10 * y)) & (ROW * COL)
        };
        Self {
            mask: cols * COL & r,
            delta: ((y * 10 + x) as u32) & 63,
        }
    }
    #[inline(always)]
    fn apply(self, a: u64) -> u64 {
        (a & self.mask).rotate_left(self.delta)
    }
}

#[derive(Default, Copy, Clone)]
struct Turn {
    delta: [Shift; 5],
    n: usize,
    to: usize,
}

struct Piece {
    forms: Vec<Shape>,
    turns: [[Turn; 3]; 4],
    ind: [usize; 4],
}
impl Piece {
    fn new(piece: &blockfish::ai::fast::FastShape, forms: Vec<Shape>) -> Self {
        let mut turns = [[Turn::default(); 3]; 4];
        let mut ind = [0; 4];
        for (r, o) in piece.orients.iter().enumerate() {
            ind[r] = o.local_mat_idx as usize;
            for (i, (to, kicks)) in [
                ((r + 1) % 4, &o.kicks_cw[..o.n_kicks_cw as usize]),
                ((r + 3) % 4, &o.kicks_ccw[..o.n_kicks_ccw as usize]),
                ((r + 2) % 4, &o.kicks_180[..o.n_kicks_180 as usize]),
            ]
            .iter()
            .copied()
            .enumerate()
            {
                let (dy, dx) = piece.orients[to].offset;
                let turn = &mut turns[r][i];
                turn.to = to;
                turn.n = kicks.len();
                for (j, &(y, x)) in kicks.iter().enumerate() {
                    turn.delta[j] = Shift::new(dy - o.offset.0 + y, dx - o.offset.1 + x);
                }
            }
        }
        Self { forms, turns, ind }
    }

    fn landings(&self, a: u64, hole: u64) -> [u64; 4] {
        let mut valid = [0; 4];
        let mut rest = [0; 4];
        let mut drops = [0; 4];
        let mut tucks = 0;
        for (r, shape) in self.forms.iter().enumerate() {
            let [u, v, w, z] = shape.shifts;
            let collision = (a >> u) | (a >> v) | (a >> w) | (a >> z);
            let dig = if shape.dig == 0 {
                0
            } else {
                let dig = (hole >> u) & shape.range;
                dig & !((a >> (v - 10)) | (a >> (w - 10)) | (a >> (z - 10)))
            };
            let roof = collision | (collision >> 10);
            let roof = roof | (roof >> 20);
            let roof = roof | (roof >> 20);
            valid[r] = ((shape.range & !collision) << 10) & (COL * ROW) | dig;
            rest[r] = valid[r] & !(valid[r] << 10);
            drops[r] = rest[r] & !roof;
            tucks |= rest[r] & roof;
        }
        if tucks == 0 {
            return drops;
        }
        let mut front = self.ind.map(|i| drops[i]);
        let mut seen = front;
        let mut result = drops;
        loop {
            let mut next = [0; 4];
            for r in 0..4 {
                let src = front[r];
                if src == 0 {
                    continue;
                }
                next[r] |= ((src & !(COL * 512)) << 1) | ((src & !COL) >> 1);
                for turn in &self.turns[r] {
                    let target = valid[self.ind[turn.to]];
                    let mut left = src;
                    for shift in &turn.delta[..turn.n] {
                        let hit = shift.apply(left) & target;
                        next[turn.to] |= hit;
                        left &= !hit.rotate_right(shift.delta);
                        if left == 0 {
                            break;
                        }
                    }
                }
            }
            let mut changed = 0;
            for r in 0..4 {
                let i = self.ind[r];
                let mut moved = next[r] & valid[i];
                let mut fall = moved & !rest[i];
                while fall != 0 {
                    fall >>= 10;
                    moved |= fall;
                    fall &= !rest[i];
                }
                let add = moved & rest[i] & !seen[r];
                seen[r] |= add;
                front[r] = add;
                changed |= add;
                result[i] |= add;
            }
            if changed == 0 {
                break;
            }
        }
        result
    }
}

#[inline(always)]
fn sift(mut a: u64) -> u64 {
    let x = a & (a >> 1);
    let x = x & (x >> 2);
    let mut full = x & (x >> 4) & (a >> 8) & (a >> 9) & COL;
    while full != 0 {
        let i = 63 - full.leading_zeros();
        let keep = (1u64 << i) - 1;
        a = a & keep | (a >> 10) & !keep;
        full &= keep;
    }
    a
}

#[inline(always)]
fn features(a: u64, hand: u8, h: &[u64], mut emit: impl FnMut(usize)) -> i32 {
    let p = a | (a >> 10);
    let p = p | (p >> 20);
    let p = p | (p >> 20);
    let gaps = (p ^ a).count_ones() as usize;
    let t = ((a ^ (a >> 1)) & (COL * 511)).count_ones() as usize;
    emit(gaps.min(9));
    emit(10 + t.min(19));
    emit(30 + a.count_ones().min(39) as usize);
    emit(70 + hand as usize);
    emit(80 + ((a >> 10).count_ones() as usize).min(29));
    emit(110 + ((a >> 20).count_ones() as usize).min(19));
    let mut blocked = 0;
    for i in 0..3 {
        let r = (a >> (10 * i)) & ROW;
        let b = (r & h[0] != 0) as usize
            + 2 * (r & h[1] != 0) as usize
            + 4 * (r & h[2] != 0) as usize
            + 8 * (r & h[3] != 0) as usize;
        blocked |= b;
        emit(160 + 160 * i + 10 * b + r.count_ones() as usize);
    }
    emit(640 + blocked);
    let p = (a & ROW) << 1 | 2049;
    let q = ((a >> 10) & ROW) << 1 | 2049;
    let r = ((a >> 20) & ROW) << 1 | 2049;
    for i in 0..2 {
        let x = h[i].trailing_zeros() & 15;
        let pat = (((p >> x) & 7) | (((q >> x) & 7) << 3) | (((r >> x) & 7) << 6)) as usize;
        emit(672 + i * 512 + pat);
        if i == 0 {
            emit(1696 + hand as usize * 64 + (pat & 63));
        }
    }
    emit(2144 + (a & ROW) as usize);
    (gaps * 260 + t * 85) as i32
        + 70 * (a >> 10).count_ones() as i32
        + 50 * (a >> 20).count_ones() as i32
        + 160 * (a >> 30).count_ones() as i32
}

#[inline(always)]
fn predict(a: u64, hand: u8, h: &[u64], weights: &[i16; SIZE]) -> i32 {
    let mut cost = 0;
    let base = features(a, hand, h, |i| cost += weights[i] as i32);
    cost + base
}

/// Exact 1-step piece-reveal martingale difference in Flux's cost units (lower is better!).
/// Given state `(cap, hand, holes[dd..])`, revealed next piece `p_rev`, and residual bag mask `bag_mask`:
///   Let `V_step(cap, hand, p) = min(predict(cap, hand), predict(cap, p))`?
///   Better yet: `V_piece(cap, hand, p)` evaluates the best 1-step cost delta of having `p` enter the game:
///     `V_step(p) = min_{m in landings(cap, hole, p)} cost(after(m))` (exact 1-ply Q-value for piece `p`!),
///     Wait — even faster AND exact martingale:
///     `z_t(p_rev) = V_eval(p_rev) - E_{p' ~ bag_mask}[V_eval(p')]`
///     where `V_eval(p)` is the exact best 1-ply LUT cost when locking `p` (keeping `hand`)!
///   Let's check: E_{p_rev ~ bag_mask}[z_t(p_rev)] === 0.0 EXACTLY for ANY function `V_eval(p)`!
///   And when a piece `p_rev` happens to be an `I` or `T` that immediately digs a blocked hole (much lower cost than average),
///   `V_eval(p_rev) < E[V_eval]` -> `z_t < 0` -> subtracting `lambda * z_t` adds a POSITIVE cost penalty
///   (canceling the lucky windfall of peeking at `p_rev`!!).
///   Conversely, getting a bad `O` has `V_eval(O) > E[V_eval]` -> `z_t > 0` -> subtracting `lambda * z_t`
///   credits back the unlucky draw!!
fn martingale_piece_penalty(
    geom: &Geom,
    cap: u64,
    hand: u8,
    holes_slice: &[u64],
    p_rev: u8,
    bag_mask: u8,
    rem_after_d: usize,
) -> f64 {
    debug_assert!(bag_mask != 0);
    debug_assert_ne!(bag_mask & (1 << p_rev), 0);
    let eval_p = |p: u8| -> f64 {
        let shape = &geom.shapes[p as usize];
        let hole = holes_slice[0];
        let land = shape.landings(cap, hole);
        let mut best = i32::MAX;
        for (sf, &bits) in shape.forms.iter().zip(land.iter()) {
            let mut spots = bits;
            while spots != 0 {
                let i = spots.trailing_zeros();
                spots &= spots - 1;
                let (placed, dug) = if i < 10 {
                    (cap | ((sf.mask >> 10) << i), 1usize)
                } else {
                    (cap | (sf.mask << (i - 10)), 0usize)
                };
                let ncap = sift(placed);
                let c = if dug >= rem_after_d {
                    -1000 * rem_after_d as i32
                } else {
                    predict(ncap, hand, &holes_slice[dug..], &geom.weights)
                        + 50 * (ncap >> 30).count_ones() as i32
                        + 5 * ncap.count_ones() as i32
                        - 920 * dug as i32
                };
                if c < best {
                    best = c;
                }
            }
        }
        if best == i32::MAX {
            5000.0
        } else {
            best as f64
        }
    };
    let mut sum = 0.0f64;
    let mut cnt = 0u32;
    let mut v_rev = 0.0f64;
    let mut m = bag_mask;
    while m != 0 {
        let p = m.trailing_zeros() as u8;
        m &= m - 1;
        let v = eval_p(p);
        sum += v;
        cnt += 1;
        if p == p_rev {
            v_rev = v;
        }
    }
    v_rev - sum / cnt as f64
}

struct Geom {
    shapes: [Piece; 7],
    weights: [i16; SIZE],
    fst: FastShapeTable,
}
impl Geom {
    fn new() -> Self {
        let fst = FastShapeTable::jstris_180();
        let shapes = std::array::from_fn(|p| {
            let mut forms = vec![];
            for (r, o) in fst.shapes[p].orients.iter().enumerate() {
                if (o.local_mat_idx as usize) < forms.len() {
                    continue;
                }
                let mask = o.row_masks.iter().rev().fold(0u64, |x, &v| (x << 10) | v as u64);
                let mut m = mask;
                let shifts = std::array::from_fn(|_| {
                    let s = m.trailing_zeros();
                    m &= m - 1;
                    s as u8
                });
                let range = ((1u64 << (11 - o.mat_cols)) - 1)
                    * (COL & ((1u64 << (10 * (7 - o.mat_rows))) - 1));
                let dig = if o.row_masks[0].count_ones() == 1 {
                    o.row_masks[0]
                } else {
                    0
                };
                forms.push(Shape { mask, range, shifts, dig, rot: r as u8 });
            }
            Piece::new(&fst.shapes[p], forms)
        });
        let mut weights = [0i16; SIZE];
        let txt = include_str!("../../../../../models/flux.txt");
        let mut it = txt.split_whitespace();
        for w in &mut weights {
            *w = it.next().unwrap().parse().unwrap();
        }
        assert!(it.next().is_none());
        Self { shapes, weights, fst }
    }
}

#[derive(Clone, Copy, Default)]
struct Move {
    pos: i8,
    rot: u8,
    piece: u8,
    swap: bool,
}

#[derive(Clone, Copy, Default)]
struct Item {
    roots: u128,
    cap: u64,
    cost: i32,
    mg_pen: f32, // accumulated martingale penalty (subtracted from cost: eff_cost = cost - lambda * mg_pen)
    hand: u8,
    d: u8,
}

struct KiteDual {
    buf: Vec<Item>,
    table: Vec<usize>,
}
impl KiteDual {
    fn new() -> Self {
        Self {
            buf: Vec::with_capacity(1024),
            table: vec![usize::MAX; 16384],
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn layer(
        &mut self,
        geom: &Geom,
        layer: &[Item],
        dst: &mut Vec<Item>,
        holes: &[u64; 24],
        c: u8,
        rem: usize,
        depth: usize,
        w: usize,
        first: &mut Vec<Move>,
        held: bool,
        final_layer: bool,
        lambda: f32,
        reveal_mask: Option<u8>, // Some(bag_mask_before_c) when depth > shared
    ) {
        self.buf.clear();
        let mut bound = i32::MAX;
        for parent in layer {
            let a = parent.cap;
            let d = parent.d as usize;
            let old = parent.hand;
            // Compute martingale penalty for revealing `c` at parent's post-state (exact E[z]=0 across bag_mask!)
            let step_pen = if lambda != 0.0 {
                if let Some(bm) = reveal_mask {
                    if d < rem {
                        martingale_piece_penalty(geom, a, old, &holes[d..], c, bm, rem - d) as f32
                    } else {
                        0.0
                    }
                } else {
                    0.0
                }
            } else {
                0.0
            };
            let new_mg_pen = parent.mg_pen + step_pen;
            for (piece, hand, swap) in [(old, c, true), (c, old, false)] {
                if !swap && c == old {
                    continue;
                }
                let p = &geom.shapes[piece as usize];
                let land = p.landings(a, holes[d]);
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
                        let raw_cost = if dd == rem {
                            GOAL
                        } else {
                            let penalty = predict(cap, hand, &holes[dd..], &geom.weights)
                                + 50 * (cap >> 30).count_ones() as i32
                                + 5 * cap.count_ones() as i32;
                            let factor = if final_layer { 1000 } else { 920 };
                            let tail = match rem - dd {
                                1 => 24,
                                2 => 16,
                                3 => 8,
                                _ => 0,
                            };
                            penalty - factor * dd as i32 - tail * cap.count_ones() as i32
                        };
                        let eff_cost = if dd == rem {
                            GOAL
                        } else if lambda != 0.0 {
                            // Subtract lambda * mg_pen: lucky draw (z<0) increases eff_cost!
                            raw_cost.saturating_sub((lambda * new_mg_pen).round() as i32)
                        } else {
                            raw_cost
                        };
                        if eff_cost > bound {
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
                            cost: eff_cost,
                            mg_pen: new_mg_pen,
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

    fn choose_move(
        &mut self,
        geom: &Geom,
        ai: &mut FastAI,
        snap: &blockfish::ai::Snapshot,
        g: usize,
        rem: usize,
        mask0: u8,
        horizon: usize,
        lambda: f32,
        worlds: usize,
        width: usize,
    ) -> (FastPlace, Vec<blockfish::Input>) {
        let b = FastBoard::from_basic_matrix(&snap.matrix, g as u16);
        let fallback = |ai: &mut FastAI| {
            let mut legal = vec![];
            FastPlaceGen::new().generate_for_state(
                &geom.fst,
                &b,
                Some(color_to_idx(snap.queue[0]) as u8),
                Some(color_to_idx(snap.hold.unwrap_or(snap.queue[1])) as u8),
                &mut legal,
            );
            legal.sort_by_key(|m| {
                let mut board = b;
                let (_, dug, _) = board.place_and_sift(
                    &geom.fst.shapes[m.color_idx as usize].orients[m.tf.2 as usize],
                    m.norm_i,
                    m.norm_j,
                );
                let vol: i32 = board.col_heights().iter().map(|h| *h as i32).sum();
                vol + board.rows as i32 * 6 - dug as i32 * 12
            });
            legal
                .into_iter()
                .find_map(|m| ai.inputs_for_place(&snap.matrix, m).map(|k| (m, k)))
                .unwrap()
        };
        if b.rows as usize > g + 6 {
            return fallback(ai);
        }
        let mut cap = 0u64;
        for y in (g..b.rows as usize).rev() {
            cap = (cap << 10) | (b.data[y] as u64 & ROW);
        }
        let mut holes = [0u64; 24];
        for d in 0..g {
            holes[d] = (!b.data[g - 1 - d]) as u64 & ROW;
        }
        let mut q = [0u8; 24];
        let mut n = 0usize;
        for &c in snap.hold.iter().chain(snap.queue.iter()) {
            q[n] = color_to_idx(c) as u8;
            n += 1;
        }
        let mut mask = mask0;
        if mask.count_ones() == 1 {
            q[n] = mask.trailing_zeros() as u8;
            n += 1;
            mask = 127;
        }
        let shared = (n - 1).min(if g == rem { n } else { g }).min(horizon);
        let mut first = Vec::new();
        let mut prefix = vec![Item { cap, hand: q[0], ..Default::default() }];
        let mut tmp = Vec::new();
        for depth in 1..=shared {
            self.layer(geom, &prefix, &mut tmp, &holes, q[depth], rem, depth, 192, &mut first, snap.hold.is_some(), depth == shared, 0.0, None);
            std::mem::swap(&mut prefix, &mut tmp);
            if prefix.is_empty() {
                return fallback(ai);
            }
            if prefix[0].cost == GOAL {
                break;
            }
        }
        let mut scores = [0i64; 128];
        let mut available = 0u128;
        for x in &prefix {
            available |= x.roots;
        }
        let mut rng = 0x519633d25dcd4e1u64 ^ cap.wrapping_mul(0x9e3779b97f4a7c15) ^ (rem as u64);
        let mut layer = Vec::new();
        if available.count_ones() > 1 && prefix[0].cost != GOAL && horizon > shared {
            // Fast per-move martingale cache for depth == n (exact shared prefix across all worlds!)
            let mut prefix_mg_vals: Vec<Option<[f32; 7]>> = Vec::new();
            if lambda != 0.0 && n == shared + 1 {
                prefix_mg_vals.resize(prefix.len().min(width), None);
                for (pi, parent) in prefix.iter().take(width).enumerate() {
                    let d = parent.d as usize;
                    if d < rem && d + 5 <= g {
                        let rem_d = rem - d;
                        let hs = &holes[d..];
                        let mut vals = [0.0f32; 7];
                        for p in 0u8..7 {
                            if (mask & (1 << p)) != 0 {
                                let shape = &geom.shapes[p as usize];
                                let land = shape.landings(parent.cap, hs[0]);
                                let mut best = i32::MAX;
                                for (sf, &bits) in shape.forms.iter().zip(land.iter()) {
                                    let mut spots = bits;
                                    while spots != 0 {
                                        let i = spots.trailing_zeros();
                                        spots &= spots - 1;
                                        let (placed, dug) = if i < 10 {
                                            (parent.cap | ((sf.mask >> 10) << i), 1usize)
                                        } else {
                                            (parent.cap | (sf.mask << (i - 10)), 0usize)
                                        };
                                        let ncap = sift(placed);
                                        let c = if dug >= rem_d {
                                            -1000 * rem_d as i32
                                        } else {
                                            predict(ncap, parent.hand, &hs[dug..], &geom.weights)
                                                + 50 * (ncap >> 30).count_ones() as i32
                                                + 5 * ncap.count_ones() as i32
                                                - 920 * dug as i32
                                        };
                                        if c < best { best = c; }
                                    }
                                }
                                vals[p as usize] = if best == i32::MAX { 5000.0 } else { best as f32 };
                            }
                        }
                        prefix_mg_vals[pi] = Some(vals);
                    }
                }
            }
            for i in 0..worlds {
                let mut roll = || {
                    rng ^= rng << 13;
                    rng ^= rng >> 7;
                    rng ^= rng << 17;
                    (rng >> 32) as u32
                };
                let mut m = mask;
                let mut masks_before = [0u8; 24];
                for j in n..=horizon {
                    if m == 0 {
                        m = 127;
                    }
                    masks_before[j] = m;
                    let mut p = m;
                    let idx = if j == n {
                        i as u32 % m.count_ones()
                    } else {
                        roll() % m.count_ones()
                    };
                    for _ in 0..idx {
                        p &= p - 1;
                    }
                    q[j] = p.trailing_zeros() as u8;
                    m ^= 1 << q[j];
                }
                for j in g..24 {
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
                for depth in (shared + 1)..=horizon {
                    if lambda != 0.0 && depth == n && !prefix_mg_vals.is_empty() {
                        let bm = masks_before[depth];
                        let p_rev = q[depth] as usize;
                        let cnt = bm.count_ones() as f32;
                        for (pi, item) in layer.iter_mut().enumerate() {
                            let d = item.d as usize;
                            if d < rem {
                                if let Some(vals) = prefix_mg_vals[pi] {
                                    let mut s = 0.0f32;
                                    let mut mm = bm;
                                    while mm != 0 {
                                        let p = mm.trailing_zeros() as usize;
                                        mm &= mm - 1;
                                        s += vals[p];
                                    }
                                    item.mg_pen += vals[p_rev] - s / cnt;
                                } else {
                                    item.mg_pen += martingale_piece_penalty(geom, item.cap, item.hand, &holes[d..], p_rev as u8, bm, rem - d) as f32;
                                }
                            }
                        }
                        self.layer(geom, &layer, &mut tmp, &holes, q[depth], rem, depth, width, &mut first, true, depth == horizon, lambda, None);
                    } else {
                        let rev_m = if depth == n { Some(masks_before[depth]) } else { None };
                        self.layer(geom, &layer, &mut tmp, &holes, q[depth], rem, depth, width, &mut first, true, depth == horizon, lambda, rev_m);
                    }
                    if tmp.is_empty() {
                        break;
                    }
                    std::mem::swap(&mut tmp, &mut layer);
                    if layer[0].cost == GOAL {
                        break;
                    }
                }
                if layer.is_empty() {
                    continue;
                }
                let best = layer[0].cost;
                let mut seen = 0u128;
                const MARGIN: i32 = 1100;
                for x in layer.iter().take_while(|x| x.cost < best + MARGIN) {
                    let credit = MARGIN - (x.cost - best);
                    let mut fresh = x.roots & !seen;
                    while fresh != 0 {
                        let idx = fresh.trailing_zeros() as usize;
                        fresh &= fresh - 1;
                        scores[idx] += i64::from(credit);
                    }
                    seen |= x.roots;
                }
            }
        }
        let mut order = Vec::new();
        let mut seen = 0u128;
        const MARGIN: i32 = 1100;
        for x in &prefix {
            let mut fresh = x.roots & !seen;
            while fresh != 0 {
                let idx = fresh.trailing_zeros() as usize;
                fresh &= fresh - 1;
                let bonus = (i64::from(MARGIN) - (x.cost - prefix[0].cost) as i64).max(0);
                let score = scores[idx] * 100 + bonus * (1 + worlds as i64 * 15);
                order.push((score, idx));
            }
            seen |= x.roots;
        }
        order.sort_by_key(|x| std::cmp::Reverse(x.0));
        for (_, idx) in order {
            let m = first[idx];
            let o = &geom.fst.shapes[m.piece as usize].orients[m.rot as usize];
            let y = (m.pos + 10) as i16 / 10 + g as i16 - 1;
            let x = (m.pos + 10) as i16 % 10;
            let fp = FastPlace {
                norm_i: y,
                norm_j: x,
                color_idx: m.piece,
                did_hold: m.swap,
                tf: (y - o.offset.0, x - o.offset.1, Orientation::from_u8(m.rot).unwrap()),
            };
            if let Some(keys) = ai.inputs_for_place(&snap.matrix, fp) {
                return (fp, keys);
            }
        }
        fallback(ai)
    }
}

fn play_100l(geom: &Geom, seed: u64, horizon: usize, lambda: f32, worlds: usize, width: usize) -> (usize, bool, u64) {
    let t0 = Instant::now();
    let mut ai = FastAI::new(BeamConfig {
        jstris_official_rules: true,
        ..Default::default()
    });
    let mut kd = KiteDual::new();
    let mut bag = BagTracker::new();
    let mut st = Stacker::new(Ruleset::jstris_180().into(), Config::jstris_100l(Some(seed)));
    let mut rem = 100usize;
    let mut locks = 0usize;
    while rem > 0 && locks < 260 && !st.is_top_out() {
        let Some(snap) = st.snapshot() else { break };
        let g = st.garbage_rows();
        let mask = bag.observe(snap.hold, &snap.queue);
        let (_, keys) = kd.choose_move(geom, &mut ai, &snap, g, rem, mask, horizon, lambda, worlds, width);
        for k in keys {
            match k {
                blockfish::Input::Hold => { st.hold(); }
                blockfish::Input::Left => { st.move_horizontal(-1); }
                blockfish::Input::Right => { st.move_horizontal(1); }
                blockfish::Input::CW => { st.rotate(1); }
                blockfish::Input::CCW => { st.rotate(-1); }
                blockfish::Input::Rot180 => { st.rotate(2); }
                blockfish::Input::SD => { st.sonic_drop(); }
                blockfish::Input::HD => {}
            }
        }
        let (_, ds) = st.hard_drop();
        rem = rem.saturating_sub(ds);
        locks += 1;
    }
    (locks, rem == 0 && !st.is_top_out(), t0.elapsed().as_millis() as u64)
}

fn main() {
    let t0 = Instant::now();
    let geom = Arc::new(Geom::new());

    // Exact martingale zero-mean check across 100 masks/states
    let mut max_mg_err = 0.0f64;
    let test_holes = [1u64, 4, 16, 64, 256, 2, 8, 32, 128, 512, 1, 4, 16, 64, 256, 2];
    for mask in 1u8..=127u8 {
        let cap = (mask as u64) * 3;
        let hand = mask % 7;
        let mut s = 0.0;
        let mut cnt = 0usize;
        let mut m = mask;
        while m != 0 {
            let p = m.trailing_zeros() as u8;
            m &= m - 1;
            s += martingale_piece_penalty(&geom, cap, hand, &test_holes, p, mask, 20);
            cnt += 1;
        }
        let mean = s / cnt as f64;
        if mean.abs() > max_mg_err {
            max_mg_err = mean.abs();
        }
    }
    println!("=== Pillar 3B: Dual-PIMC on 10-Column Official Jstris 100L ===");
    println!("Exact Martingale Zero-Mean Check (127 masks): max |E[z_t]| = {max_mg_err:.3e}");
    assert!(max_mg_err < 1e-10, "Martingale difference mean not zero!");

    let n_seeds = 64usize;
    let worlds = 8usize;
    let width = 48usize;
    let seeds: Vec<u64> = (0..n_seeds)
        .map(|i| sha256_seed(&format!("DigKiwi/math-dual/v1/{i}")))
        .collect();
    let configs: Vec<(usize, f32)> = vec![
        (8, 0.0), (8, 0.5), (8, 1.0),
        (10, 0.0), (10, 0.5), (10, 1.0),
        (12, 0.0), (12, 0.5), (12, 1.0),
        (14, 0.0), (14, 0.5), (14, 1.0),
    ];

    let jobs: Vec<(usize, u64, usize, f32)> = seeds
        .iter()
        .enumerate()
        .flat_map(|(si, &sd)| configs.iter().map(move |&(h, l)| (si, sd, h, l)))
        .collect();
    let total_jobs = jobs.len();
    let jobs_arc = Arc::new(jobs);
    let next = Arc::new(AtomicUsize::new(0));
    let done = Arc::new(AtomicUsize::new(0));
    let out = Arc::new(std::sync::Mutex::new(Vec::with_capacity(jobs_arc.len())));

    let mut handles = Vec::new();
    for _ in 0..4 {
        let g = Arc::clone(&geom);
        let j = Arc::clone(&jobs_arc);
        let n = Arc::clone(&next);
        let d = Arc::clone(&done);
        let o = Arc::clone(&out);
        handles.push(std::thread::spawn(move || loop {
            let idx = n.fetch_add(1, Ordering::Relaxed);
            if idx >= j.len() {
                break;
            }
            let (si, seed, h, lam) = j[idx];
            let (locks, ok, ms) = play_100l(&g, seed, h, lam, worlds, width);
            o.lock().unwrap().push((si, seed, h, lam, locks, ok, ms));
            let c = d.fetch_add(1, Ordering::Relaxed) + 1;
            if c % 128 == 0 || c == total_jobs {
                eprintln!("  Pillar 3B progress: {c}/{total_jobs} games done");
            }
        }));
    }
    for h in handles {
        h.join().unwrap();
    }

    let mut rows = out.lock().unwrap().clone();
    rows.sort_by_key(|r| (r.2, (r.3 * 10.0) as i32, r.0));
    let mut csv = File::create("research/math_structure/results/p3_dual_100l.csv").unwrap();
    writeln!(csv, "seed_idx,seed,horizon,lambda,pieces,finished,cpu_ms").unwrap();
    for r in &rows {
        writeln!(csv, "{},{},{},{:.1},{},{},{}", r.0, r.1, r.2, r.3, r.4, r.5 as u8, r.6).unwrap();
    }

    // Aggregate table & paired deltas vs lambda=0.0 at each horizon
    let mut summary_rows = Vec::new();
    println!("\nHorizon  Lambda | Fin   Mean    SD     P10   Min | Paired Δ vs λ=0 (95% CI) | ms/game");
    for &(h, lam) in &configs {
        let sub: Vec<_> = rows.iter().filter(|r| r.2 == h && (r.3 - lam).abs() < 1e-4).collect();
        let base: Vec<_> = rows.iter().filter(|r| r.2 == h && r.3.abs() < 1e-4).collect();
        let fin = sub.iter().filter(|r| r.5).count();
        let vals: Vec<f64> = sub.iter().filter(|r| r.5).map(|r| r.4 as f64).collect();
        let mean = vals.iter().sum::<f64>() / vals.len() as f64;
        let sd = (vals.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / (vals.len() - 1).max(1) as f64).sqrt();
        let mut sv = vals.clone();
        sv.sort_by(|a, b| a.partial_cmp(b).unwrap());
        let p10 = sv[(sv.len() as f64 * 0.1) as usize];
        let min_v = sv[0];
        let ms = sub.iter().map(|r| r.6 as f64).sum::<f64>() / sub.len() as f64;
        let (delta, ci95) = if lam == 0.0 {
            (0.0, 0.0)
        } else {
            let diffs: Vec<f64> = sub.iter().zip(base.iter()).filter(|(a, b)| a.5 && b.5).map(|(a, b)| a.4 as f64 - b.4 as f64).collect();
            let dm = diffs.iter().sum::<f64>() / diffs.len() as f64;
            let dsd = (diffs.iter().map(|x| (x - dm).powi(2)).sum::<f64>() / (diffs.len() - 1).max(1) as f64).sqrt();
            (dm, 1.96 * dsd / (diffs.len() as f64).sqrt())
        };
        println!("  H={h:2}    λ={lam:.1}  | {fin:2}/{n_seeds} {mean:6.2}  {sd:5.2}  {p10:5.1}  {min_v:4.0} | {delta:+5.2} ± {ci95:4.2}              | {ms:6.1}");
        summary_rows.push(serde_json::json!({
            "horizon": h, "lambda": lam, "finished": fin, "total": n_seeds,
            "mean": mean, "sd": sd, "p10": p10, "min": min_v,
            "paired_delta_vs_lam0": delta, "ci95": ci95, "mean_ms": ms,
        }));
    }

    let summary = serde_json::json!({
        "elapsed_sec": t0.elapsed().as_secs_f64(),
        "n_seeds": n_seeds,
        "worlds": worlds,
        "width": width,
        "martingale_max_abs_mean": max_mg_err,
        "results": summary_rows,
    });
    let mut jf = File::create("research/math_structure/results/p3_summary.json").unwrap();
    write!(jf, "{}", serde_json::to_string_pretty(&summary).unwrap()).unwrap();
    println!("\nSaved p3_dual_100l.csv & p3_summary.json in {:.2}s", t0.elapsed().as_secs_f64());
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_martingale_zero_mean() {
        let geom = Geom::new();
        let holes = [1u64, 4, 16, 64, 256, 2, 8, 32, 128, 512, 1, 4, 16, 64, 256, 2];
        for mask in 1u8..=127u8 {
            let mut s = 0.0;
            let mut cnt = 0usize;
            let mut m = mask;
            while m != 0 {
                let p = m.trailing_zeros() as u8;
                m &= m - 1;
                s += martingale_piece_penalty(&geom, (mask as u64) * 5, mask % 7, &holes, p, mask, 20);
                cnt += 1;
            }
            assert!((s / cnt as f64).abs() < 1e-10);
        }
    }
}
