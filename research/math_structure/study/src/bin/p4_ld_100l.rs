//! Pillar 4B: Empirical Large-Deviations Analysis & Dynamic Adaptive-Tilt Test on 10-Col 100L.
//!
//! Exp 4B-1:
//!   Runs 500 fresh paired Official Jstris 100L games (jstris_100l, jstris_180, reject first-bag,
//!   Bound OFF so every game finishes all 100 lines) for frozen Flux, Kite, and Tilt policies via
//!   blockfish's public decision interface. Records total pieces, O_locks, nonO_Z, nds, max cap_h,
//!   CPU ms, and all ten 10-line block increments (X_1..X_10).
//!
//! Exp 4B-2:
//!   Tests Dynamic Adaptive-Tilt theta_t = theta(b_t / r_t) vs Static Risk-Averse (theta=+0.5),
//!   Neutral (theta=0), and Static Risk-Seeking (theta=-0.5) using exact LogSumExp world aggregation
//!   on top of the standalone 6-row bitboard Kite-style searcher across 200 fresh paired Official
//!   Jstris 100L seeds (strict legal Next-5), targeting B=175 (directly observable) and B=161.

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::ai::fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable};
use blockfish::ai::{BagTracker, BeamConfig, FastAI};
use blockfish::decision::{Decision, Engine, Observation, Strategy};
use blockfish::{Input, Orientation, StackerExt};
use std::fs::File;
use std::io::Write;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::Instant;

const ROW: u64 = 1023;
const COL: u64 = 0x4010040100401;
const SIZE: usize = 4096;
const GOAL: i32 = -1_000_000;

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
    while (msg.len() % 64) != 56 { msg.push(0); }
    msg.extend_from_slice(&bit_len.to_be_bytes());
    for chunk in msg.chunks_exact(64) {
        let mut w = [0u32; 64];
        for i in 0..16 { w[i] = u32::from_be_bytes([chunk[4*i], chunk[4*i+1], chunk[4*i+2], chunk[4*i+3]]); }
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
        h[0] = h[0].wrapping_add(a); h[1] = h[1].wrapping_add(b);
        h[2] = h[2].wrapping_add(c); h[3] = h[3].wrapping_add(d);
        h[4] = h[4].wrapping_add(e); h[5] = h[5].wrapping_add(f);
        h[6] = h[6].wrapping_add(g); h[7] = h[7].wrapping_add(hh);
    }
    ((h[0] as u64) << 32) | (h[1] as u64)
}

fn exec_keys(st: &mut Stacker, keys: &[Input]) {
    for &k in keys {
        match k {
            Input::Hold => { st.hold(); }
            Input::Left => { st.move_horizontal(-1); }
            Input::Right => { st.move_horizontal(1); }
            Input::CW => { st.rotate(1); }
            Input::CCW => { st.rotate(-1); }
            Input::Rot180 => { st.rotate(2); }
            Input::SD => { st.sonic_drop(); }
            Input::HD => {}
        }
    }
}

#[derive(Clone, Debug)]
struct LdRecord {
    seed_idx: usize,
    seed: u64,
    strategy: &'static str,
    pieces: usize,
    finished: bool,
    o_locks: usize,
    non_o_z: usize,
    nds: usize,
    max_cap_h: usize,
    cpu_ms: u64,
    blocks: [usize; 10], // pieces to clear lines (0..10), (10..20), ..., (90..100)
}

fn run_frozen_game(engine: &mut Engine, seed_idx: usize, seed: u64, strat: &'static str) -> LdRecord {
    let t0 = Instant::now();
    let mut st = Stacker::new(Ruleset::jstris_180().into(), Config::jstris_100l(Some(seed)));
    let mut rem = 100usize;
    let mut locks = 0usize;
    let mut o_locks = 0usize;
    let mut non_o_z = 0usize;
    let mut nds = 0usize;
    let mut max_cap_h = 0usize;
    let mut blocks = [0usize; 10];
    let mut prev_block_lock = 0usize;
    let mut prev_dug = 0usize;

    while rem > 0 && locks < 320 && !st.is_top_out() {
        let Some(snap) = st.snapshot() else { break };
        let g = st.garbage_rows();
        let cap_h = (snap.matrix.rows() as usize).saturating_sub(g);
        if cap_h > max_cap_h { max_cap_h = cap_h; }
        let mut rows = [0u16; 20];
        for ((r, c), _) in st.matrix() {
            if r < 20 && c < 10 {
                rows[r as usize] |= 1 << c;
            }
        }
        let obs = Observation {
            rows,
            current: snap.queue[0].as_char(),
            hold: snap.hold.map(|c| c.as_char()),
            next: [
                snap.queue[1].as_char(),
                snap.queue[2].as_char(),
                snap.queue[3].as_char(),
                snap.queue[4].as_char(),
                snap.queue[5].as_char(),
            ],
            garbage_rows: g as u16,
            remaining: rem as u16,
            locked: locks as u16,
        };
        let dec = engine.decide(&obs, None).expect("engine.decide");
        let (keys, did_hold) = match dec {
            Decision::Play { inputs, .. } => {
                let dh = inputs.first() == Some(&Input::Hold);
                (inputs, dh)
            }
            _ => break,
        };
        let used = if did_hold { snap.hold.unwrap_or(snap.queue[1]) } else { snap.queue[0] };
        let is_o = used.as_char() == 'O';
        if is_o { o_locks += 1; }
        exec_keys(&mut st, &keys);
        let (lc, ds) = st.hard_drop();
        if ds == 0 && !is_o { non_o_z += 1; }
        if lc > 0 && ds == 0 { nds += 1; }
        rem = rem.saturating_sub(ds);
        locks += 1;
        let dug_total = 100 - rem;
        let prev_b = prev_dug / 10;
        let cur_b = dug_total / 10;
        if cur_b > prev_b && prev_b < 10 {
            blocks[prev_b] = locks - prev_block_lock;
            prev_block_lock = locks;
        }
        prev_dug = dug_total;
    }

    LdRecord {
        seed_idx,
        seed,
        strategy: strat,
        pieces: locks,
        finished: rem == 0 && !st.is_top_out(),
        o_locks,
        non_o_z,
        nds,
        max_cap_h,
        cpu_ms: t0.elapsed().as_millis() as u64,
        blocks,
    }
}

// =========================================================================
// Exp 4B-2: Standalone Adaptive-Tilt Bitboard Searcher (LogSumExp Aggregation)
// =========================================================================

#[derive(Clone, Copy, Default)]
struct Shape { mask: u64, range: u64, shifts: [u8; 4], dig: u16, rot: u8 }
#[derive(Copy, Clone, Default)]
struct Shift { mask: u64, delta: u32 }
impl Shift {
    fn new(y: i16, x: i16) -> Self {
        let cols = if x >= 0 { ROW >> x } else { (ROW << -x) & ROW };
        let r = if y >= 0 { (ROW * COL) >> (10 * y) } else { ((ROW * COL) << (-10 * y)) & (ROW * COL) };
        Self { mask: cols * COL & r, delta: ((y * 10 + x) as u32) & 63 }
    }
    #[inline(always)]
    fn apply(self, a: u64) -> u64 { (a & self.mask).rotate_left(self.delta) }
}
#[derive(Default, Copy, Clone)]
struct Turn { delta: [Shift; 5], n: usize, to: usize }
struct Piece { forms: Vec<Shape>, turns: [[Turn; 3]; 4], ind: [usize; 4] }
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
            ].iter().copied().enumerate() {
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
        let mut valid = [0; 4]; let mut rest = [0; 4]; let mut drops = [0; 4]; let mut tucks = 0;
        for (r, shape) in self.forms.iter().enumerate() {
            let [u, v, w, z] = shape.shifts;
            let collision = (a >> u) | (a >> v) | (a >> w) | (a >> z);
            let dig = if shape.dig == 0 { 0 } else {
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
        if tucks == 0 { return drops; }
        let mut front = self.ind.map(|i| drops[i]);
        let mut seen = front; let mut result = drops;
        loop {
            let mut next = [0; 4];
            for r in 0..4 {
                let src = front[r];
                if src == 0 { continue; }
                next[r] |= ((src & !(COL * 512)) << 1) | ((src & !COL) >> 1);
                for turn in &self.turns[r] {
                    let target = valid[self.ind[turn.to]];
                    let mut left = src;
                    for shift in &turn.delta[..turn.n] {
                        let hit = shift.apply(left) & target;
                        next[turn.to] |= hit;
                        left &= !hit.rotate_right(shift.delta);
                        if left == 0 { break; }
                    }
                }
            }
            let mut changed = 0;
            for r in 0..4 {
                let i = self.ind[r];
                let mut moved = next[r] & valid[i];
                let mut fall = moved & !rest[i];
                while fall != 0 { fall >>= 10; moved |= fall; fall &= !rest[i]; }
                let add = moved & rest[i] & !seen[r];
                seen[r] |= add; front[r] = add; changed |= add; result[i] |= add;
            }
            if changed == 0 { break; }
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
fn predict(a: u64, hand: u8, h: &[u64], weights: &[i16; SIZE]) -> i32 {
    let mut cost = 0i32;
    let mut emit = |i: usize| cost += weights[i] as i32;
    let p = a | (a >> 10); let p = p | (p >> 20); let p = p | (p >> 20);
    let gaps = (p ^ a).count_ones() as usize;
    let t = ((a ^ (a >> 1)) & (COL * 511)).count_ones() as usize;
    emit(gaps.min(9)); emit(10 + t.min(19)); emit(30 + a.count_ones().min(39) as usize);
    emit(70 + hand as usize); emit(80 + ((a >> 10).count_ones() as usize).min(29));
    emit(110 + ((a >> 20).count_ones() as usize).min(19));
    let mut blocked = 0;
    for i in 0..3 {
        let r = (a >> (10 * i)) & ROW;
        let b = (r & h[0] != 0) as usize + 2 * (r & h[1] != 0) as usize
            + 4 * (r & h[2] != 0) as usize + 8 * (r & h[3] != 0) as usize;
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
        if i == 0 { emit(1696 + hand as usize * 64 + (pat & 63)); }
    }
    emit(2144 + (a & ROW) as usize);
    cost + (gaps * 260 + t * 85) as i32
        + 70 * (a >> 10).count_ones() as i32
        + 50 * (a >> 20).count_ones() as i32
        + 160 * (a >> 30).count_ones() as i32
}

struct Geom { shapes: [Piece; 7], weights: [i16; SIZE], fst: FastShapeTable }
impl Geom {
    fn new() -> Self {
        let fst = FastShapeTable::jstris_180();
        let shapes = std::array::from_fn(|p| {
            let mut forms = vec![];
            for (r, o) in fst.shapes[p].orients.iter().enumerate() {
                if (o.local_mat_idx as usize) < forms.len() { continue; }
                let mask = o.row_masks.iter().rev().fold(0u64, |x, &v| (x << 10) | v as u64);
                let mut m = mask;
                let shifts = std::array::from_fn(|_| { let s = m.trailing_zeros(); m &= m - 1; s as u8 });
                let range = ((1u64 << (11 - o.mat_cols)) - 1) * (COL & ((1u64 << (10 * (7 - o.mat_rows))) - 1));
                let dig = if o.row_masks[0].count_ones() == 1 { o.row_masks[0] } else { 0 };
                forms.push(Shape { mask, range, shifts, dig, rot: r as u8 });
            }
            Piece::new(&fst.shapes[p], forms)
        });
        let mut weights = [0i16; SIZE];
        let txt = include_str!("../../../../../models/flux.txt");
        let mut it = txt.split_whitespace();
        for w in &mut weights { *w = it.next().unwrap().parse().unwrap(); }
        Self { shapes, weights, fst }
    }
}

#[derive(Clone, Copy, Default)]
struct Move { pos: i8, rot: u8, piece: u8, swap: bool }
#[derive(Clone, Copy, Default)]
struct Item { roots: u128, cap: u64, cost: i32, hand: u8, d: u8 }

#[derive(Clone, Copy)]
enum TiltMode {
    Static(f64),      // theta in LogSumExp: theta < 0 risk-seeking, theta > 0 risk-averse, 0 neutral
    Dynamic(usize),   // target deadline B in {175, 161}
}

struct AdaptiveSearcher { buf: Vec<Item>, table: Vec<usize> }
impl AdaptiveSearcher {
    fn new() -> Self { Self { buf: Vec::with_capacity(1024), table: vec![usize::MAX; 16384] } }
    fn layer(&mut self, geom: &Geom, layer: &[Item], dst: &mut Vec<Item>, h: &[u64; 20], c: u8, rem: usize, depth: usize, w: usize, first: &mut Vec<Move>, held: bool, final_layer: bool) {
        self.buf.clear();
        let mut bound = i32::MAX;
        for parent in layer {
            let a = parent.cap; let d = parent.d as usize; let old = parent.hand;
            for (piece, hand, swap) in [(old, c, true), (c, old, false)] {
                if !swap && c == old { continue; }
                let p = &geom.shapes[piece as usize];
                let land = p.landings(a, h[d]);
                for (shape, &bits) in p.forms.iter().zip(land.iter()) {
                    let mut spots = bits;
                    while spots != 0 {
                        let i = spots.trailing_zeros(); spots &= spots - 1;
                        let (placed, dd) = if i < 10 { (a | ((shape.mask >> 10) << i), d + 1) } else { (a | (shape.mask << (i - 10)), d) };
                        let cap = sift(placed);
                        let cost = if dd == rem { GOAL } else {
                            let pen = predict(cap, hand, &h[dd..], &geom.weights)
                                + 50 * (cap >> 30).count_ones() as i32
                                + 5 * cap.count_ones() as i32;
                            let factor = if final_layer { 1000 } else { 920 };
                            let tail = match rem - dd { 1 => 24, 2 => 16, 3 => 8, _ => 0 };
                            pen - factor * dd as i32 - tail * cap.count_ones() as i32
                        };
                        if cost > bound { continue; }
                        let roots = if depth == 1 {
                            if first.len() == 128 { continue; }
                            let bit = 1 << first.len();
                            first.push(Move { pos: i as i8 - 10, piece, rot: shape.rot, swap: swap == held });
                            bit
                        } else { parent.roots };
                        self.buf.push(Item { cap, d: dd as u8, hand, cost, roots });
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
            if x.cost > cutoff { break; }
            let hash = (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
            let slot = &mut self.table[(hash >> 50) as usize];
            if let Some(y) = dst.get_mut(*slot) {
                if y.cap == x.cap && y.hand == x.hand && y.d == x.d { y.roots |= x.roots; continue; }
            }
            if dst.len() < w {
                *slot = dst.len(); dst.push(*x);
                if dst.len() == w || x.cost == GOAL { cutoff = x.cost; }
            }
        }
        for x in dst.iter() {
            let hash = (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
            self.table[(hash >> 50) as usize] = usize::MAX;
        }
    }

    fn play_100l(&mut self, geom: &Geom, seed: u64, mode: TiltMode) -> (usize, bool) {
        let mut ai = FastAI::new(BeamConfig { jstris_official_rules: true, ..Default::default() });
        let mut bag = BagTracker::new();
        let mut st = Stacker::new(Ruleset::jstris_180().into(), Config::jstris_100l(Some(seed)));
        let mut rem = 100usize;
        let mut locks = 0usize;
        while rem > 0 && locks < 260 && !st.is_top_out() {
            let Some(snap) = st.snapshot() else { break };
            let g = st.garbage_rows();
            let mask0 = bag.observe(snap.hold, &snap.queue);
            let b = FastBoard::from_basic_matrix(&snap.matrix, g as u16);
            let fallback = |ai: &mut FastAI| {
                let mut legal = vec![];
                FastPlaceGen::new().generate_for_state(&geom.fst, &b, Some(color_to_idx(snap.queue[0]) as u8), Some(color_to_idx(snap.hold.unwrap_or(snap.queue[1])) as u8), &mut legal);
                legal.sort_by_key(|m| {
                    let mut bd = b;
                    let (_, dug, _) = bd.place_and_sift(&geom.fst.shapes[m.color_idx as usize].orients[m.tf.2 as usize], m.norm_i, m.norm_j);
                    let vol: i32 = bd.col_heights().iter().map(|h| *h as i32).sum();
                    vol + bd.rows as i32 * 6 - dug as i32 * 12
                });
                legal.into_iter().find_map(|m| ai.inputs_for_place(&snap.matrix, m)).unwrap()
            };
            let keys = if b.rows as usize > g + 6 {
                fallback(&mut ai)
            } else {
                let mut cap = 0u64;
                for y in (g..b.rows as usize).rev() { cap = (cap << 10) | (b.data[y] as u64 & ROW); }
                let mut holes = [0u64; 20];
                for d in 0..g { holes[d] = (!b.data[g - 1 - d]) as u64 & ROW; }
                let mut q = [0u8; 16];
                let mut n = 0usize;
                for &c in snap.hold.iter().chain(snap.queue.iter()) { q[n] = color_to_idx(c) as u8; n += 1; }
                let mut mask = mask0;
                if mask.count_ones() == 1 { q[n] = mask.trailing_zeros() as u8; n += 1; mask = 127; }
                let w_pre = if rem <= 12 { 512 } else { 256 };
                let worlds = if rem <= 12 { 20 } else { 12 };
                let width = if rem <= 12 { 128 } else { 80 };
                let horizon = if rem <= 12 { 12 } else { 10 };
                let shared = (n - 1).min(if g == rem { n } else { g }).min(horizon);
                let mut first = Vec::new();
                let mut prefix = vec![Item { cap, hand: q[0], ..Default::default() }];
                let mut tmp = Vec::new();
                for depth in 1..=shared {
                    self.layer(geom, &prefix, &mut tmp, &holes, q[depth], rem, depth, w_pre, &mut first, snap.hold.is_some(), depth == shared);
                    std::mem::swap(&mut prefix, &mut tmp);
                    if prefix.is_empty() || prefix[0].cost == GOAL { break; }
                }
                if prefix.is_empty() {
                    fallback(&mut ai)
                } else {
                    // Compute effective theta for LogSumExp world weighting
                    // Remember: `cost` is in milli-lines (1000 per line), so 1.0 in cost/1000 units = 1 line.
                    // Exponential tilt on world `top` cost: weight_w = exp(theta * (top_w - anchor) / 1000)
                    // So theta < 0 favors GOOD (low cost) worlds (risk-seeking)!
                    // theta > 0 favors BAD (high cost) worlds (risk-averse)!
                    let theta = match mode {
                        TiltMode::Static(th) => th,
                        TiltMode::Dynamic(target_b) => {
                            let left = target_b as f64 - locks as f64;
                            let pace = left / rem as f64;
                            // mu_hat ~ 1.87 pieces/line; ahead of pace (pace > 1.87) -> risk-averse (+), behind (< 1.87) -> risk-seeking (-)
                            let raw = 3.0 * (pace - 1.87);
                            raw.clamp(-1.5, 1.0)
                        }
                    };
                    let mut scores = [0.0f64; 128];
                    let mut available = 0u128;
                    for x in &prefix { available |= x.roots; }
                    let mut rng = 0x519633d25dcd4e1u64 ^ cap.wrapping_mul(0x9e3779b97f4a7c15) ^ (rem as u64);
                    let mut layer = Vec::new();
                    let mut outcomes = Vec::with_capacity(worlds);
                    if available.count_ones() > 1 && prefix[0].cost != GOAL {
                        for i in 0..worlds {
                            let mut roll = || { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; (rng >> 32) as u32 };
                            let mut m = mask;
                            for j in n..=horizon {
                                if m == 0 { m = 127; }
                                let mut p = m;
                                let idx = if j == n { i as u32 % m.count_ones() } else { roll() % m.count_ones() };
                                for _ in 0..idx { p &= p - 1; }
                                q[j] = p.trailing_zeros() as u8;
                                m ^= 1 << q[j];
                            }
                            for j in g..20 {
                                loop {
                                    let x = (roll() % 18 + 1) / 2;
                                    let col = 1u64 << x;
                                    if holes[j - 1] != col { holes[j] = col; break; }
                                }
                            }
                            layer.clear();
                            layer.extend_from_slice(&prefix[..prefix.len().min(width)]);
                            for depth in (shared + 1)..=horizon {
                                self.layer(geom, &layer, &mut tmp, &holes, q[depth], rem, depth, width, &mut first, true, depth == horizon);
                                if tmp.is_empty() { break; }
                                std::mem::swap(&mut tmp, &mut layer);
                                if layer[0].cost == GOAL { break; }
                            }
                            if layer.is_empty() { continue; }
                            let best = layer[0].cost;
                            const MARGIN: i32 = 1100;
                            outcomes.push((best, layer.iter().take_while(|x| x.cost < best + MARGIN).map(|x| (x.cost, x.roots)).collect::<Vec<_>>()));
                        }
                        if !outcomes.is_empty() {
                            let anchor = outcomes.iter().map(|(c, _)| *c).min().unwrap();
                            let raw_w: Vec<f64> = outcomes
                                .iter()
                                .map(|(top, _)| {
                                    if anchor != GOAL {
                                        (theta * (top - anchor) as f64 / 1000.0).clamp(-10.0, 10.0).exp()
                                    } else {
                                        1.0
                                    }
                                })
                                .collect();
                            let w_sum: f64 = raw_w.iter().sum();
                            let scale = outcomes.len() as f64 / w_sum.max(1e-12);
                            for ((top, moves), rw) in outcomes.into_iter().zip(raw_w) {
                                let w_val = rw * scale;
                                let mut seen = 0u128;
                                const MARGIN: i32 = 1100;
                                for (cost, roots) in moves {
                                    let credit = (MARGIN - (cost - top)) as f64;
                                    let mut fresh = roots & !seen;
                                    while fresh != 0 {
                                        let idx = fresh.trailing_zeros() as usize;
                                        fresh &= fresh - 1;
                                        scores[idx] += w_val * credit;
                                    }
                                    seen |= roots;
                                }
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
                            let bonus = (MARGIN - (x.cost - prefix[0].cost)).max(0) as f64;
                            order.push((scores[idx] * 100.0 + bonus * (1.0 + worlds as f64 * 15.0), idx));
                        }
                        seen |= x.roots;
                    }
                    order.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap());
                    let mut chosen = None;
                    for (_, idx) in order {
                        let m = first[idx];
                        let o = &geom.fst.shapes[m.piece as usize].orients[m.rot as usize];
                        let y = (m.pos + 10) as i16 / 10 + g as i16 - 1;
                        let x = (m.pos + 10) as i16 % 10;
                        let fp = FastPlace { norm_i: y, norm_j: x, color_idx: m.piece, did_hold: m.swap, tf: (y - o.offset.0, x - o.offset.1, Orientation::from_u8(m.rot).unwrap()) };
                        if let Some(ks) = ai.inputs_for_place(&snap.matrix, fp) { chosen = Some(ks); break; }
                    }
                    chosen.unwrap_or_else(|| fallback(&mut ai))
                }
            };
            exec_keys(&mut st, &keys);
            let (_, ds) = st.hard_drop();
            rem = rem.saturating_sub(ds);
            locks += 1;
        }
        (locks, rem == 0 && !st.is_top_out())
    }
}

fn main() {
    let t0 = Instant::now();
    let only = std::env::var("P4_ONLY").unwrap_or_else(|_| "all".to_string());
    let run_4b1 = only == "all" || only == "4b1";
    let run_4b2 = only == "all" || only == "4b2";
    let n_ld: usize = std::env::var("P4_N_LD").ok().and_then(|s| s.parse().ok()).unwrap_or(500);
    let n_ad: usize = std::env::var("P4_N_AD").ok().and_then(|s| s.parse().ok()).unwrap_or(200);

    if run_4b1 {
        println!("=== Pillar 4B-1: {n_ld} Fresh Paired 100L Games (Frozen Flux, Kite, Tilt) ===");
        let seeds_ld: Vec<u64> = (0..n_ld).map(|i| sha256_seed(&format!("DigKiwi/math-ld/v1/{i}"))).collect();
        let strats = ["flux", "kite", "tilt"];
        let jobs: Vec<(usize, u64, usize)> = seeds_ld
            .iter()
            .enumerate()
            .flat_map(|(i, &s)| (0..3).map(move |si| (i, s, si)))
            .collect();
        let total_jobs = jobs.len();
        let jobs_arc = Arc::new(jobs);
        let next = Arc::new(AtomicUsize::new(0));
        let done = Arc::new(AtomicUsize::new(0));
        let out = Arc::new(std::sync::Mutex::new(Vec::with_capacity(jobs_arc.len())));
        let mut handles = Vec::new();
        for _ in 0..4 {
            let j = Arc::clone(&jobs_arc);
            let n = Arc::clone(&next);
            let d = Arc::clone(&done);
            let o = Arc::clone(&out);
            handles.push(std::thread::spawn(move || {
                let mut engines = [
                    Engine::new(Strategy::Flux).expect("Engine::new(Flux)"),
                    Engine::new(Strategy::Kite).expect("Engine::new(Kite)"),
                    Engine::new(Strategy::Tilt).expect("Engine::new(Tilt)"),
                ];
                loop {
                    let idx = n.fetch_add(1, Ordering::Relaxed);
                    if idx >= j.len() { break; }
                    let (seed_i, sd, st_i) = j[idx];
                    let rec = run_frozen_game(&mut engines[st_i], seed_i, sd, strats[st_i]);
                    let ms = rec.cpu_ms;
                    o.lock().unwrap().push(rec);
                    let c = d.fetch_add(1, Ordering::Relaxed) + 1;
                    if c <= 6 || c % 100 == 0 || c == total_jobs {
                        eprintln!("  Exp 4B-1 progress: {c}/{total_jobs} (last: {} {ms}ms)", strats[st_i]);
                    }
                }
            }));
        }
        for h in handles { h.join().unwrap(); }
        let mut recs = out.lock().unwrap().clone();
        recs.sort_by_key(|r| (r.strategy, r.seed_idx));
        let mut csv1 = File::create(format!("research/math_structure/results/p4_ld_{n_ld}g.csv")).unwrap();
        writeln!(csv1, "seed_idx,seed,strategy,pieces,finished,o_locks,non_o_z,nds,max_cap_h,cpu_ms,b0,b1,b2,b3,b4,b5,b6,b7,b8,b9").unwrap();
        for r in &recs {
            writeln!(
                csv1,
                "{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{}",
                r.seed_idx, r.seed, r.strategy, r.pieces, r.finished as u8, r.o_locks, r.non_o_z, r.nds, r.max_cap_h, r.cpu_ms,
                r.blocks[0], r.blocks[1], r.blocks[2], r.blocks[3], r.blocks[4],
                r.blocks[5], r.blocks[6], r.blocks[7], r.blocks[8], r.blocks[9]
            ).unwrap();
        }
        for st in strats {
            let sub: Vec<_> = recs.iter().filter(|r| r.strategy == st && r.finished).collect();
            let vals: Vec<f64> = sub.iter().map(|r| r.pieces as f64).collect();
            let mean = vals.iter().sum::<f64>() / vals.len() as f64;
            let sd = (vals.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / (vals.len() - 1).max(1) as f64).sqrt();
            let mut sv = vals.clone(); sv.sort_by(|a, b| a.partial_cmp(b).unwrap());
            let ms = sub.iter().map(|r| r.cpu_ms as f64).sum::<f64>() / sub.len().max(1) as f64;
            println!("  {st:5}: {}/{} fin | mean={mean:.2} sd={sd:.2} min={:.0} p5={:.0} p10={:.0} med={:.0} max={:.0} | {ms:.1} ms/g",
                sub.len(), n_ld, sv[0], sv[sv.len()/20], sv[sv.len()/10], sv[sv.len()/2], sv[sv.len()-1]);
        }
        println!("Exp 4B-1 done in {:.1}s", t0.elapsed().as_secs_f64());
    }

    // -------------------------------------------------------------------------
    // Exp 4B-2: Dynamic Adaptive-Tilt vs Static Tilt on Fresh Paired Seeds
    // -------------------------------------------------------------------------
    if run_4b2 {
        println!("\n=== Pillar 4B-2: Dynamic Adaptive-Tilt on {n_ad} Fresh Paired 100L Seeds ===");
        let t1 = Instant::now();
        let geom = Arc::new(Geom::new());
        let seeds_ad: Vec<u64> = (0..n_ad).map(|i| sha256_seed(&format!("DigKiwi/math-adapt/v1/{i}"))).collect();
        let modes: Vec<(&'static str, TiltMode)> = vec![
            ("averse_p0.5", TiltMode::Static(0.5)),
            ("neutral_0.0", TiltMode::Static(0.0)),
            ("seek_m0.5", TiltMode::Static(-0.5)),
            ("dyn_B175", TiltMode::Dynamic(175)),
            ("dyn_B161", TiltMode::Dynamic(161)),
        ];
        let ajobs: Vec<(usize, u64, &'static str, TiltMode)> = seeds_ad
            .iter()
            .enumerate()
            .flat_map(|(i, &s)| modes.iter().map(move |&(nm, m)| (i, s, nm, m)))
            .collect();
        let total_ajobs = ajobs.len();
        let ajobs_arc = Arc::new(ajobs);
        let anext = Arc::new(AtomicUsize::new(0));
        let adone = Arc::new(AtomicUsize::new(0));
        let aout = Arc::new(std::sync::Mutex::new(Vec::with_capacity(ajobs_arc.len())));
        let mut ahandles = Vec::new();
        for _ in 0..4 {
            let g = Arc::clone(&geom);
            let j = Arc::clone(&ajobs_arc);
            let n = Arc::clone(&anext);
            let d = Arc::clone(&adone);
            let o = Arc::clone(&aout);
            ahandles.push(std::thread::spawn(move || {
                let mut searcher = AdaptiveSearcher::new();
                loop {
                    let idx = n.fetch_add(1, Ordering::Relaxed);
                    if idx >= j.len() { break; }
                    let (si, sd, nm, m) = j[idx];
                    let (pcs, ok) = searcher.play_100l(&g, sd, m);
                    o.lock().unwrap().push((si, sd, nm, pcs, ok));
                    let c = d.fetch_add(1, Ordering::Relaxed) + 1;
                    if c % 100 == 0 || c == total_ajobs {
                        eprintln!("  Exp 4B-2 progress: {c}/{total_ajobs}");
                    }
                }
            }));
        }
        for h in ahandles { h.join().unwrap(); }
        let mut arecs = aout.lock().unwrap().clone();
        arecs.sort_by_key(|r| (r.2, r.0));
        let mut csv2 = File::create(format!("research/math_structure/results/p4_adaptive_{n_ad}g.csv")).unwrap();
        writeln!(csv2, "seed_idx,seed,mode,pieces,finished").unwrap();
        for r in &arecs {
            writeln!(csv2, "{},{},{},{},{}", r.0, r.1, r.2, r.3, r.4 as u8).unwrap();
        }
        for &(nm, _) in &modes {
            let sub: Vec<_> = arecs.iter().filter(|r| r.2 == nm && r.4).collect();
            let vals: Vec<f64> = sub.iter().map(|r| r.3 as f64).collect();
            let mean = vals.iter().sum::<f64>() / vals.len() as f64;
            let sd = (vals.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / (vals.len() - 1).max(1) as f64).sqrt();
            let skew = vals.iter().map(|x| ((x - mean) / sd).powi(3)).sum::<f64>() / vals.len() as f64;
            let hit175 = vals.iter().filter(|&&x| x <= 175.0).count();
            let hit178 = vals.iter().filter(|&&x| x <= 178.0).count();
            let mut sv = vals.clone(); sv.sort_by(|a, b| a.partial_cmp(b).unwrap());
            println!("  {nm:12}: {}/{} fin | mean={mean:.2} sd={sd:.2} skew={skew:+.2} | p5={:.0} min={:.0} | <=175:{hit175:2} <=178:{hit178:2}",
                sub.len(), n_ad, sv[sv.len()/20], sv[0]);
        }
        println!("Exp 4B-2 done in {:.1}s | Total {:.1}s", t1.elapsed().as_secs_f64(), t0.elapsed().as_secs_f64());
    }
}
