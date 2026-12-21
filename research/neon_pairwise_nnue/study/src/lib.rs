//! Shared pure-CPU V2 physics, domain-informed sparse feature extractor,
//! Residual NNUE evaluator, and beam/PIMC searcher for Neon's
//! `research/neon/pairwise-residual-nnue` study.

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::ai::fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable};
use blockfish::ai::{BagTracker, BeamConfig, FastAI};
use blockfish::{Input, Orientation, StackerExt};
use serde::{Deserialize, Serialize};
use std::fs::File;
use std::io::{Read, Write};
use std::time::Instant;

pub const ROW: u64 = 1023;
pub const COL: u64 = 0x4010040100401;
pub const FLUX_SIZE: usize = 4096;
pub const FEAT_DIM: usize = 6000;
pub const HIDDEN: usize = 32;
pub const MAX_ACTIVE: usize = 64;
pub const GOAL: i32 = -1_000_000;

/// Pure-Rust SHA-256 -> u64 for deterministic DEV seed generation.
pub fn sha256_seed(label: &str) -> u64 {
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

#[derive(Clone, Copy, Default)]
pub struct Shape {
    pub mask: u64,
    pub range: u64,
    pub shifts: [u8; 4],
    pub dig: u16,
    pub rot: u8,
}

#[derive(Copy, Clone, Default)]
pub struct Shift {
    pub mask: u64,
    pub columns: u64,
    pub offset: i16,
    pub delta: u32,
}
impl Shift {
    pub fn new(y: i16, x: i16) -> Self {
        let cols = if x >= 0 { ROW >> x } else { (ROW << -x) & ROW };
        let r = if y >= 0 {
            (ROW * COL) >> (10 * y)
        } else {
            ((ROW * COL) << (-10 * y)) & (ROW * COL)
        };
        Self {
            mask: cols * COL & r,
            columns: cols * COL,
            offset: y * 10 + x,
            delta: ((y * 10 + x) as u32) & 63,
        }
    }
    #[inline(always)]
    pub fn apply(self, a: u64) -> u64 {
        (a & self.mask).rotate_left(self.delta)
    }
}

#[derive(Default, Copy, Clone)]
pub struct Turn {
    pub delta: [Shift; 5],
    pub n: usize,
    pub to: usize,
}

pub struct Piece {
    pub forms: Vec<Shape>,
    pub turns: [[Turn; 3]; 4],
    pub ind: [usize; 4],
}
impl Piece {
    pub fn new(piece: &blockfish::ai::fast::FastShape, forms: Vec<Shape>) -> Self {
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

    /// Exact V2 zero-FP landings() ported verbatim from origin/main (4e96b16a),
    /// including horizontal-I y=5 truncation protection `& ((1u64 << 50) - 1)`.
    pub fn landings_v2(&self, a: u64, hole: u64) -> [u64; 4] {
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
        let mut above = [0u128; 4];
        for (r, shape) in self.forms.iter().enumerate() {
            let [u, v, w, z] = shape.shifts;
            let collision = (a >> u) | (a >> v) | (a >> w) | (a >> z);
            let columns = (shape.range & ROW) as u128;
            let grid = ((1u128 << 100) - 1) / ROW as u128;
            above[r] = ((columns * grid)
                & !(((shape.range & ((1u64 << 50) - 1)) | collision) as u128))
                << 10;
        }
        let mut front = self.ind.map(|i| drops[i]);
        let mut seen = front;
        let mut result = drops;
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
                        let upper = above[self.ind[turn.to]];
                        let higher = if shift.offset >= 0 {
                            upper >> shift.offset
                        } else {
                            upper << -shift.offset
                        };
                        let suppressed = higher as u64 & shift.columns;
                        left &= !(hit.rotate_right(shift.delta) | suppressed);
                        if left == 0 { break; }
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
            if changed == 0 { break; }
        }
        result
    }
}

#[inline(always)]
pub fn sift(mut a: u64) -> u64 {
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

pub struct Geom {
    pub shapes: [Piece; 7],
    pub weights: [i16; FLUX_SIZE],
    pub fst: FastShapeTable,
}
impl Geom {
    pub fn new() -> Self {
        let fst = FastShapeTable::jstris_180();
        let shapes = std::array::from_fn(|p| {
            let mut forms = vec![];
            for (r, o) in fst.shapes[p].orients.iter().enumerate() {
                if (o.local_mat_idx as usize) < forms.len() { continue; }
                let mask = o.row_masks.iter().rev().fold(0u64, |x, &v| (x << 10) | v as u64);
                let mut m = mask;
                let shifts = std::array::from_fn(|_| {
                    let s = m.trailing_zeros();
                    m &= m - 1;
                    s as u8
                });
                let range = ((1u64 << (11 - o.mat_cols)) - 1)
                    * (COL & ((1u64 << (10 * (7 - o.mat_rows))) - 1));
                let dig = if o.row_masks[0].count_ones() == 1 { o.row_masks[0] } else { 0 };
                forms.push(Shape { mask, range, shifts, dig, rot: r as u8 });
            }
            Piece::new(&fst.shapes[p], forms)
        });
        let mut weights = [0i16; FLUX_SIZE];
        let txt = include_str!("../../../../models/flux.txt");
        let mut it = txt.split_whitespace();
        for w in &mut weights {
            *w = it.next().unwrap().parse().unwrap();
        }
        assert!(it.next().is_none());
        Self { shapes, weights, fst }
    }
}
impl Default for Geom {
    fn default() -> Self { Self::new() }
}

/// Compute exact Run-Cover maximal empty-run count K and m_min = sum ceil(len/4) for a 10-bit row mask.
#[inline(always)]
fn empty_run_cover(row_occ: u64) -> (usize, usize) {
    let emp = (!row_occ) & ROW;
    let mut k = 0usize;
    let mut m_min = 0usize;
    let mut x = 0usize;
    while x < 10 {
        if (emp & (1 << x)) != 0 {
            let start = x;
            while x < 10 && (emp & (1 << x)) != 0 { x += 1; }
            let len = x - start;
            k += 1;
            m_min += len.div_ceil(4);
        } else {
            x += 1;
        }
    }
    (k.min(5), m_min.min(5))
}

/// Zero-allocation sparse feature extractor combining:
/// - Block A (0..4096): exact Flux features + base score
/// - Block B (4096..4240): Opus #35 Run-Cover sealing features (row 0 & row 1)
/// - Block C (4400..4750): Opus #62 L2->L1 Carryover sculpting features
/// - Block D (5400..5627): Neon #22 Pillar blockage, edge compatibility & parity
#[inline]
pub fn extract_features(
    a: u64,
    hand: u8,
    h: &[u64],
    flux_weights: &[i16; FLUX_SIZE],
    idx_out: &mut [u16; MAX_ACTIVE],
) -> (i32, usize) {
    let mut n = 0usize;
    let mut cost = 0i32;
    let mut emit = |i: usize| {
        debug_assert!(i < FEAT_DIM, "feature index {i} >= {FEAT_DIM}");
        idx_out[n] = i as u16;
        n += 1;
        if i < FLUX_SIZE {
            cost += flux_weights[i] as i32;
        }
    };

    // --- Block A: exact Flux features (0..4096) ---
    let p = a | (a >> 10);
    let p = p | (p >> 20);
    let p = p | (p >> 20);
    let gaps = (p ^ a).count_ones() as usize;
    let t = ((a ^ (a >> 1)) & (COL * 511)).count_ones() as usize;
    emit(gaps.min(9));
    emit(10 + t.min(19));
    emit(30 + (a.count_ones() as usize).min(39));
    emit(70 + hand as usize);
    emit(80 + ((a >> 10).count_ones() as usize).min(29));
    emit(110 + ((a >> 20).count_ones() as usize).min(19));
    let mut blocked = 0usize;
    let mut r_blk = [0usize; 3];
    for i in 0..3 {
        let r = (a >> (10 * i)) & ROW;
        let b = (r & h[0] != 0) as usize
            + 2 * (r & h[1] != 0) as usize
            + 4 * (r & h[2] != 0) as usize
            + 8 * (r & h[3] != 0) as usize;
        r_blk[i] = b;
        blocked |= b;
        emit(160 + 160 * i + 10 * b + r.count_ones() as usize);
    }
    emit(640 + blocked);
    let p0 = (a & ROW) << 1 | 2049;
    let q0 = ((a >> 10) & ROW) << 1 | 2049;
    let r0p = ((a >> 20) & ROW) << 1 | 2049;
    for i in 0..2 {
        let x = h[i].trailing_zeros() & 15;
        let pat = (((p0 >> x) & 7) | (((q0 >> x) & 7) << 3) | (((r0p >> x) & 7) << 6)) as usize;
        emit(672 + i * 512 + pat);
        if i == 0 {
            emit(1696 + hand as usize * 64 + (pat & 63));
        }
    }
    emit(2144 + (a & ROW) as usize);
    let base = (gaps * 260 + t * 85) as i32
        + 70 * (a >> 10).count_ones() as i32
        + 50 * (a >> 20).count_ones() as i32
        + 160 * (a >> 30).count_ones() as i32;
    // flux_score computed after emit closure finishes below

    // --- Block B: Opus #35 Run-Cover sealing (4096..4240) ---
    let row0 = a & ROW;
    let row1 = (a >> 10) & ROW;
    let row2 = (a >> 20) & ROW;
    let blk0 = (row0 & h[0] != 0) as usize;
    let (k0, m0) = empty_run_cover(row0);
    emit(4096 + blk0 * 36 + k0 * 6 + m0);
    let blk1_h0 = (row1 & h[0] != 0) as usize;
    let (k1, m1) = empty_run_cover(row1);
    emit(4168 + blk1_h0 * 36 + k1 * 6 + m1);

    // --- Block C: Opus #62 L2->L1 Carryover sculpting (4400..4750) ---
    let r0_cnt = row0.count_ones() as usize;
    let r0_b = if r0_cnt <= 5 { 0 } else { (r0_cnt - 5).min(4) };
    emit(4400 + r0_b * 16 + r_blk[1]);
    emit(4480 + r0_b * 16 + r_blk[2]);
    let r1_cnt = (row1.count_ones() as usize).min(9);
    emit(4560 + r1_cnt * 2 + blk1_h0);
    emit(4580 + ((row0 & row1).count_ones() as usize).min(9));
    let r0_dense = (r0_cnt >= 7) as usize;
    let q_pad = (row1 << 1) | 2049;
    let r_pad = (row2 << 1) | 2049;
    for i in 0..2 {
        let x = h[i].trailing_zeros() & 15;
        let pat1 = ((q_pad >> x) & 7) as usize;
        let pat2 = ((r_pad >> x) & 7) as usize;
        emit(4590 + (i * 2 + r0_dense) * 8 + pat1);
        emit(4622 + i * 64 + pat1 + (pat2 << 3));
    }

    // --- Block D: Neon #22 Pillar blockage, edge compat & parity (5400..5627) ---
    let mut e0 = 0usize;
    let mut inc = [false; 6];
    let mut y = 0usize;
    while y < 6 && (((a >> (10 * y)) & h[0]) != 0) {
        inc[y] = true;
        e0 += ((!(a >> (10 * y))) & ROW).count_ones() as usize;
        y += 1;
    }
    let mut e1 = e0;
    y = 0;
    while y < 6 && (((a >> (10 * y)) & h[1]) != 0) {
        if !inc[y] {
            e1 += ((!(a >> (10 * y))) & ROW).count_ones() as usize;
        }
        y += 1;
    }
    let w0_min = e0.div_ceil(4).min(6);
    let w1_min = e1.saturating_sub(3).div_ceil(4).min(6);
    emit(5400 + w0_min * 7 + w1_min);
    let h0_col = (h[0].trailing_zeros() as usize).min(9);
    let h1_col = (h[1].trailing_zeros() as usize).min(9);
    let is_edge0 = (h0_col == 0 || h0_col == 9) as usize;
    emit(5449 + is_edge0 * 7 + hand as usize);
    if hand == 1 {
        emit(5463 + blk0 * 5 + r0_b);
    }
    emit(5473 + (hand as usize) * 10 + h0_col);
    emit(5543 + (hand as usize) * 10 + h1_col);
    // Checkerboard parity |B - W|
    const CHECKER: u64 = 0x1555555555555555u64;
    let mut even_mask = 0u64;
    for ry in 0..6 {
        let rm = if ry % 2 == 0 { 0x155u64 } else { 0x2AAu64 };
        even_mask |= rm << (10 * ry);
    }
    let _ = CHECKER;
    let b_cnt = (a & even_mask).count_ones() as i32;
    let w_cnt = a.count_ones() as i32 - b_cnt;
    let par_b = ((b_cnt - w_cnt).abs() as usize / 2).min(6);
    emit(5613 + ((hand == 2) as usize) * 7 + par_b);

    (cost + base, n)
}

#[inline(always)]
pub fn predict_flux(a: u64, hand: u8, h: &[u64], weights: &[i16; FLUX_SIZE]) -> i32 {
    let mut idx = [0u16; MAX_ACTIVE];
    extract_features(a, hand, h, weights, &mut idx).0
}

/// Pure-CPU Sparse Residual NNUE (output in milli-lines, lower is better).
/// `out = flux_base + lin_corr + b2 + sum_j w2[j] * clamp(b1[j] + sum_i w1[i][j], 0, 2)`
#[derive(Clone)]
pub struct ResidualNnue {
    pub w1: Vec<[f32; HIDDEN]>,
    pub b1: [f32; HIDDEN],
    pub w2: [f32; HIDDEN],
    pub b2: f32,
    pub delta_lin: Vec<f32>,
}

impl ResidualNnue {
    pub fn zeros() -> Self {
        Self {
            w1: vec![[0.0; HIDDEN]; FEAT_DIM],
            b1: [0.0; HIDDEN],
            w2: [0.0; HIDDEN],
            b2: 0.0,
            delta_lin: vec![0.0; FEAT_DIM],
        }
    }

    #[inline]
    pub fn forward_from_active(&self, flux_base: i32, active: &[u16]) -> f32 {
        let mut acc = self.b1;
        let mut lin = 0.0f32;
        for &id in active {
            let i = id as usize;
            lin += self.delta_lin[i];
            let row = &self.w1[i];
            for j in 0..HIDDEN {
                acc[j] += row[j];
            }
        }
        let mut h_sum = self.b2;
        for j in 0..HIDDEN {
            let v = acc[j].clamp(0.0, 2.0);
            h_sum += self.w2[j] * v;
        }
        flux_base as f32 + lin + h_sum
    }

    #[inline]
    pub fn predict(&self, a: u64, hand: u8, h: &[u64], flux_weights: &[i16; FLUX_SIZE]) -> i32 {
        let mut idx = [0u16; MAX_ACTIVE];
        let (base, n) = extract_features(a, hand, h, flux_weights, &mut idx);
        self.forward_from_active(base, &idx[..n]).round() as i32
    }

    pub fn save(&self, path: &str) -> std::io::Result<()> {
        let mut f = File::create(path)?;
        f.write_all(b"NNUEv1\0\0")?;
        f.write_all(&(FEAT_DIM as u32).to_le_bytes())?;
        f.write_all(&(HIDDEN as u32).to_le_bytes())?;
        for row in &self.w1 {
            for &v in row { f.write_all(&v.to_le_bytes())?; }
        }
        for &v in &self.b1 { f.write_all(&v.to_le_bytes())?; }
        for &v in &self.w2 { f.write_all(&v.to_le_bytes())?; }
        f.write_all(&self.b2.to_le_bytes())?;
        for &v in &self.delta_lin { f.write_all(&v.to_le_bytes())?; }
        Ok(())
    }

    pub fn load(path: &str) -> std::io::Result<Self> {
        let mut f = File::open(path)?;
        let mut hdr = [0u8; 16];
        f.read_exact(&mut hdr)?;
        assert_eq!(&hdr[0..8], b"NNUEv1\0\0");
        let fd = u32::from_le_bytes(hdr[8..12].try_into().unwrap()) as usize;
        let hd = u32::from_le_bytes(hdr[12..16].try_into().unwrap()) as usize;
        assert_eq!(fd, FEAT_DIM);
        assert_eq!(hd, HIDDEN);
        let read_f32 = |file: &mut File| -> std::io::Result<f32> {
            let mut b = [0u8; 4];
            file.read_exact(&mut b)?;
            Ok(f32::from_le_bytes(b))
        };
        let mut w1 = vec![[0.0f32; HIDDEN]; FEAT_DIM];
        for row in &mut w1 {
            for v in row.iter_mut() { *v = read_f32(&mut f)?; }
        }
        let mut b1 = [0.0f32; HIDDEN];
        for v in &mut b1 { *v = read_f32(&mut f)?; }
        let mut w2 = [0.0f32; HIDDEN];
        for v in &mut w2 { *v = read_f32(&mut f)?; }
        let b2 = read_f32(&mut f)?;
        let mut delta_lin = vec![0.0f32; FEAT_DIM];
        for v in &mut delta_lin { *v = read_f32(&mut f)?; }
        Ok(Self { w1, b1, w2, b2, delta_lin })
    }
}

#[derive(Clone, Copy)]
pub enum EvalMode<'a> {
    Flux,
    Nnue(&'a ResidualNnue),
}

#[derive(Clone, Copy)]
pub enum SearchMode {
    ExactBag,
    PimcH10,
}

#[derive(Clone, Copy, Default)]
pub struct Move {
    pub pos: i8,
    pub rot: u8,
    pub piece: u8,
    pub swap: bool,
}

#[derive(Clone, Copy, Default)]
pub struct Item {
    pub roots: u128,
    pub cap: u64,
    pub cost: i32,
    pub hand: u8,
    pub d: u8,
}

pub struct NnueSearcher {
    pub buf: Vec<Item>,
    pub table: Vec<usize>,
}
impl Default for NnueSearcher {
    fn default() -> Self { Self::new() }
}
impl NnueSearcher {
    pub fn new() -> Self {
        Self { buf: Vec::with_capacity(1024), table: vec![usize::MAX; 16384] }
    }

    #[allow(clippy::too_many_arguments)]
    pub fn layer(
        &mut self,
        geom: &Geom,
        eval: EvalMode<'_>,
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
    ) {
        self.buf.clear();
        let mut bound = i32::MAX;
        for parent in layer {
            let a = parent.cap;
            let d = parent.d as usize;
            let old = parent.hand;
            for (piece, hand, swap) in [(old, c, true), (c, old, false)] {
                if !swap && c == old { continue; }
                let p = &geom.shapes[piece as usize];
                let land = p.landings_v2(a, holes[d]);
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
                            let ev = match eval {
                                EvalMode::Flux => predict_flux(cap, hand, &holes[dd..], &geom.weights),
                                EvalMode::Nnue(m) => m.predict(cap, hand, &holes[dd..], &geom.weights),
                            };
                            let penalty = ev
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
                        if cost > bound { continue; }
                        let roots = if depth == 1 {
                            if first.len() == 128 { continue; }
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
                if y.cap == x.cap && y.hand == x.hand && y.d == x.d {
                    y.roots |= x.roots;
                    continue;
                }
            }
            if dst.len() < w {
                *slot = dst.len();
                dst.push(*x);
                if dst.len() == w || x.cost == GOAL { cutoff = x.cost; }
            }
        }
        for x in dst.iter() {
            let hash = (x.cap | ((1 + x.hand as u64) << 60)).wrapping_mul(0x9e3779b97f4a7c15);
            self.table[(hash >> 50) as usize] = usize::MAX;
        }
    }

    pub fn fallback_place(geom: &Geom, ai: &mut FastAI, snap: &blockfish::ai::Snapshot, g: usize) -> (FastPlace, Vec<Input>) {
        let b = FastBoard::from_basic_matrix(&snap.matrix, g as u16);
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
        legal.into_iter().find_map(|m| ai.inputs_for_place(&snap.matrix, m).map(|k| (m, k))).unwrap()
    }

    pub fn choose_move(
        &mut self,
        geom: &Geom,
        ai: &mut FastAI,
        snap: &blockfish::ai::Snapshot,
        g: usize,
        rem: usize,
        mask0: u8,
        eval: EvalMode<'_>,
        mode: SearchMode,
    ) -> (FastPlace, Vec<Input>) {
        let b = FastBoard::from_basic_matrix(&snap.matrix, g as u16);
        if b.rows as usize > g + 6 {
            return Self::fallback_place(geom, ai, snap, g);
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
        let horizon = match mode {
            SearchMode::ExactBag => n,
            SearchMode::PimcH10 => 10,
        };
        let shared = (n - 1).min(if g == rem { n } else { g }).min(horizon);
        let mut first = Vec::new();
        let mut prefix = vec![Item { cap, hand: q[0], ..Default::default() }];
        let mut tmp = Vec::new();
        for depth in 1..=shared {
            self.layer(geom, eval, &prefix, &mut tmp, &holes, q[depth], rem, depth, 192, &mut first, snap.hold.is_some(), depth == shared);
            std::mem::swap(&mut prefix, &mut tmp);
            if prefix.is_empty() {
                return Self::fallback_place(geom, ai, snap, g);
            }
            if prefix[0].cost == GOAL { break; }
        }
        let mut available = 0u128;
        for x in &prefix { available |= x.roots; }
        let mut prefix_best = [i32::MAX; 128];
        for x in &prefix {
            let mut bits = x.roots;
            while bits != 0 {
                let idx = bits.trailing_zeros() as usize;
                bits &= bits - 1;
                if x.cost < prefix_best[idx] { prefix_best[idx] = x.cost; }
            }
        }

        let mut rng = 0x519633d25dcd4e1u64 ^ cap.wrapping_mul(0x9e3779b97f4a7c15) ^ ((rem as u64) << 8) ^ (g as u64);
        let mut roll = || {
            rng ^= rng << 13;
            rng ^= rng >> 7;
            rng ^= rng << 17;
            (rng >> 32) as u32
        };

        let mut branch_best_costs: Vec<[i32; 128]> = Vec::new();
        let mut branch_globals: Vec<i32> = Vec::new();

        if available.count_ones() > 1 && prefix[0].cost != GOAL && horizon > shared {
            let mut layer = Vec::new();
            match mode {
                SearchMode::ExactBag => {
                    for j in g..24 {
                        loop {
                            let x = (roll() % 18 + 1) / 2;
                            let col = 1u64 << x;
                            if holes[j - 1] != col { holes[j] = col; break; }
                        }
                    }
                    let mut m = mask;
                    while m != 0 {
                        let pb = m.trailing_zeros() as u8;
                        m &= m - 1;
                        let mut ql = q;
                        ql[n] = pb;
                        layer.clear();
                        layer.extend_from_slice(&prefix[..prefix.len().min(64)]);
                        let mut ok = true;
                        for depth in (shared + 1)..=n {
                            self.layer(geom, eval, &layer, &mut tmp, &holes, ql[depth], rem, depth, 64, &mut first, true, depth == n);
                            if tmp.is_empty() { ok = false; break; }
                            std::mem::swap(&mut layer, &mut tmp);
                            if layer[0].cost == GOAL { break; }
                        }
                        if !ok || layer.is_empty() { continue; }
                        let gb = layer[0].cost;
                        let mut rc = [i32::MAX; 128];
                        for x in &layer {
                            let mut bits = x.roots;
                            while bits != 0 {
                                let idx = bits.trailing_zeros() as usize;
                                bits &= bits - 1;
                                if x.cost < rc[idx] { rc[idx] = x.cost; }
                            }
                        }
                        branch_best_costs.push(rc);
                        branch_globals.push(gb);
                    }
                }
                SearchMode::PimcH10 => {
                    let worlds = 8usize;
                    for wi in 0..worlds {
                        let mut m = mask;
                        for j in n..=horizon {
                            if m == 0 { m = 127; }
                            let mut p = m;
                            let idx = if j == n { wi as u32 % m.count_ones() } else { roll() % m.count_ones() };
                            for _ in 0..idx { p &= p - 1; }
                            q[j] = p.trailing_zeros() as u8;
                            m ^= 1 << q[j];
                        }
                        for j in g..24 {
                            loop {
                                let x = (roll() % 18 + 1) / 2;
                                let col = 1u64 << x;
                                if holes[j - 1] != col { holes[j] = col; break; }
                            }
                        }
                        layer.clear();
                        layer.extend_from_slice(&prefix[..prefix.len().min(48)]);
                        let mut ok = true;
                        for depth in (shared + 1)..=horizon {
                            self.layer(geom, eval, &layer, &mut tmp, &holes, q[depth], rem, depth, 48, &mut first, true, depth == horizon);
                            if tmp.is_empty() { ok = false; break; }
                            std::mem::swap(&mut layer, &mut tmp);
                            if layer[0].cost == GOAL { break; }
                        }
                        if !ok || layer.is_empty() { continue; }
                        let gb = layer[0].cost;
                        let mut rc = [i32::MAX; 128];
                        for x in &layer {
                            let mut bits = x.roots;
                            while bits != 0 {
                                let idx = bits.trailing_zeros() as usize;
                                bits &= bits - 1;
                                if x.cost < rc[idx] { rc[idx] = x.cost; }
                            }
                        }
                        branch_best_costs.push(rc);
                        branch_globals.push(gb);
                    }
                }
            }
        }

        let mut order: Vec<(f64, usize)> = Vec::new();
        if branch_best_costs.is_empty() || prefix[0].cost == GOAL {
            let mut bits = available;
            while bits != 0 {
                let idx = bits.trailing_zeros() as usize;
                bits &= bits - 1;
                order.push((-(prefix_best[idx] as f64), idx));
            }
        } else {
            let nb = branch_best_costs.len();
            let mut bits = available;
            while bits != 0 {
                let idx = bits.trailing_zeros() as usize;
                bits &= bits - 1;
                let mut sum_r = 0.0f64;
                let mut any_goal = false;
                for k in 0..nb {
                    let c_rk = branch_best_costs[k][idx];
                    if c_rk == GOAL {
                        any_goal = true;
                        sum_r += 10.0;
                    } else if c_rk == i32::MAX {
                        sum_r += -2.5;
                    } else {
                        sum_r += (-((c_rk - branch_globals[k]) as f64) / 1000.0).clamp(-2.5, 2.5);
                    }
                }
                let score = (if any_goal { 100.0 } else { 0.0 }) + sum_r / nb as f64;
                let tie = -((prefix_best[idx] - prefix[0].cost) as f64) * 1e-6;
                order.push((score + tie, idx));
            }
        }

        order.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap());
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
        Self::fallback_place(geom, ai, snap, g)
    }
}

pub fn apply_keys(st: &mut Stacker, keys: &[Input]) {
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

/// Extract post-placement 6-row cap, hand piece, and next 4 holes strictly for NNUE evaluation.
/// Returns None if cap exceeds 6 rows or no garbage remains.
pub fn extract_afterstate_from_snap(
    geom: &Geom,
    snap: &blockfish::ai::Snapshot,
    g: usize,
    fp: &FastPlace,
) -> Option<(u64, u8, [u64; 4], bool)> {
    let mut b = FastBoard::from_basic_matrix(&snap.matrix, g as u16);
    if b.rows as usize > g + 6 { return None; }
    let orient = &geom.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
    let (_, dug, _) = b.place_and_sift(orient, fp.norm_i, fp.norm_j);
    let ng = b.garbage_rows as usize;
    if ng == 0 || (b.rows as usize) > ng + 6 { return None; }
    let mut cap = 0u64;
    for y in (ng..b.rows as usize).rev() {
        cap = (cap << 10) | (b.data[y] as u64 & ROW);
    }
    let mut holes = [0u64; 4];
    for d in 0..4 {
        holes[d] = if d < ng { (!b.data[ng - 1 - d]) as u64 & ROW } else { 1u64 << ((d * 3 + 2) % 10) };
    }
    let hand_c = if fp.did_hold { snap.queue[0] } else { snap.hold.unwrap_or(snap.queue[1]) };
    Some((cap, color_to_idx(hand_c) as u8, holes, dug > 0))
}

#[derive(Serialize, Deserialize, Clone, Debug)]
pub struct CrnBoard {
    pub seed_idx: usize,
    pub seed: u64,
    pub turn: usize,
    pub rem: usize,
    pub cap1: u64,
    pub hand1: u8,
    pub holes1: [u64; 4],
    pub dug1: bool,
    pub cap2: u64,
    pub hand2: u8,
    pub holes2: [u64; 4],
    pub dug2: bool,
    pub mean_digs_a1: f64,
    pub mean_digs_a2: f64,
    pub crn_diff: f64, // mean_digs_a1 - mean_digs_a2
    pub crn_se: f64,
}

#[derive(Clone, Debug)]
pub struct GameOutcome {
    pub pieces: usize,
    pub finished: bool,
    pub top_out: bool,
    pub o_locks: usize,
    pub non_o_z: usize,
    pub max_cap_h: usize,
    pub cpu_ms: u64,
    pub p50_us: u64,
    pub p95_us: u64,
    pub p99_us: u64,
}

pub fn play_100l(geom: &Geom, seed: u64, eval: EvalMode<'_>, mode: SearchMode) -> GameOutcome {
    let t0 = Instant::now();
    let mut ai = FastAI::new(BeamConfig { jstris_official_rules: true, ..Default::default() });
    let mut sr = NnueSearcher::new();
    let mut bag = BagTracker::new();
    let mut st = Stacker::new(Ruleset::jstris_180().into(), Config::jstris_100l(Some(seed)));
    let mut rem = 100usize;
    let mut locks = 0usize;
    let mut o_locks = 0usize;
    let mut non_o_z = 0usize;
    let mut max_cap_h = 0usize;
    let mut move_us = Vec::with_capacity(220);

    while rem > 0 && locks < 260 && !st.is_top_out() {
        let Some(snap) = st.snapshot() else { break };
        let g = st.garbage_rows();
        let cap_h = (snap.matrix.rows() as usize).saturating_sub(g);
        if cap_h > max_cap_h { max_cap_h = cap_h; }
        let mask = bag.observe(snap.hold, &snap.queue);
        let tm = Instant::now();
        let (_, keys) = sr.choose_move(geom, &mut ai, &snap, g, rem, mask, eval, mode);
        move_us.push(tm.elapsed().as_micros() as u64);
        let did_hold = keys.first() == Some(&Input::Hold);
        let used = if did_hold { snap.hold.unwrap_or(snap.queue[1]) } else { snap.queue[0] };
        let is_o = used.as_char() == 'O';
        if is_o { o_locks += 1; }
        apply_keys(&mut st, &keys);
        let (_, ds) = st.hard_drop();
        if ds == 0 && !is_o { non_o_z += 1; }
        rem = rem.saturating_sub(ds);
        locks += 1;
    }
    move_us.sort_unstable();
    let q = |p: f64| if move_us.is_empty() { 0 } else { move_us[((move_us.len() - 1) as f64 * p) as usize] };
    GameOutcome {
        pieces: locks,
        finished: rem == 0 && !st.is_top_out(),
        top_out: st.is_top_out(),
        o_locks,
        non_o_z,
        max_cap_h,
        cpu_ms: t0.elapsed().as_millis() as u64,
        p50_us: q(0.50),
        p95_us: q(0.95),
        p99_us: q(0.99),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_v2_landings_zero_fp() {
        let geom = Geom::new();
        let mut gen = FastPlaceGen::new();
        let mut rng = 0x2026_1221_DEAD_BEEFu64;
        let mut next = || { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; rng };
        let mut checked = 0usize;
        for _ in 0..2_000 {
            let hole_col = (next() % 10) as usize;
            let hole = 1u64 << hole_col;
            let density_pct = 15 + (next() % 65);
            let mut cap = 0u64;
            for y in 0..6 {
                let mut r = 0u64;
                for x in 0..10 {
                    if (next() % 100) < density_pct { r |= 1 << x; }
                }
                if r == ROW { r &= !(1 << (next() % 10)); }
                cap |= r << (y * 10);
            }
            let mut mat = blockfish::BasicMatrix::with_cols(10);
            for x in 0..10 {
                if x != hole_col { mat.set((0, x as u16)); }
            }
            for y in 0..6 {
                let rm = (cap >> (y * 10)) & ROW;
                for x in 0..10 {
                    if (rm & (1 << x)) != 0 { mat.set(((y + 1) as u16, x as u16)); }
                }
            }
            let fb = FastBoard::from_basic_matrix(&mat, 1);
            for p in 0..7usize {
                let v2 = geom.shapes[p].landings_v2(cap, hole);
                let mut legal = Vec::new();
                gen.generate_for_state(&geom.fst, &fb, Some(p as u8), None, &mut legal);
                let mut truth = [0u64; 4];
                for m in &legal {
                    let y = m.norm_i;
                    let x = m.norm_j;
                    if y >= 0 && y < 6 && x >= 0 && x < 10 {
                        let bit = (y as u32) * 10 + (x as u32);
                        let li = geom.shapes[p].ind[m.tf.2 as usize];
                        truth[li] |= 1u64 << bit;
                    }
                }
                for li in 0..geom.shapes[p].forms.len() {
                    let fp = v2[li] & !truth[li];
                    assert_eq!(fp, 0, "FP in landings_v2! p={p} li={li} hole={hole_col} cap={cap:#x}");
                }
                checked += 1;
            }
        }
        assert_eq!(checked, 14_000);
    }

    #[test]
    fn test_zero_init_matches_flux_exact() {
        let geom = Geom::new();
        let nnue = ResidualNnue::zeros();
        let mut rng = 0x1234_5678_9ABC_DEF0u64;
        let mut next = || { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; rng };
        for _ in 0..500 {
            let mut cap = 0u64;
            for y in 0..4 {
                let mut r = 0u64;
                for x in 0..10 {
                    if (next() % 100) < 45 { r |= 1 << x; }
                }
                if r == ROW { r &= !(1 << (next() % 10)); }
                cap |= r << (y * 10);
            }
            let hand = (next() % 7) as u8;
            let mut h = [0u64; 4];
            let mut prev = 99usize;
            for item in &mut h {
                loop {
                    let c = (next() % 10) as usize;
                    if c != prev { *item = 1u64 << c; prev = c; break; }
                }
            }
            let f = predict_flux(cap, hand, &h, &geom.weights);
            let n = nnue.predict(cap, hand, &h, &geom.weights);
            assert_eq!(f, n, "zero-init NNUE must match Flux exactly!");
        }
    }

    #[test]
    fn test_feature_bounds_and_determinism() {
        let geom = Geom::new();
        let mut idx1 = [0u16; MAX_ACTIVE];
        let mut idx2 = [0u16; MAX_ACTIVE];
        let h = [1u64 << 0, 1u64 << 9, 1u64 << 4, 1u64 << 5];
        let (s1, n1) = extract_features(0x0015_3FEF_03FD, 1, &h, &geom.weights, &mut idx1);
        let (s2, n2) = extract_features(0x0015_3FEF_03FD, 1, &h, &geom.weights, &mut idx2);
        assert_eq!(s1, s2);
        assert_eq!(n1, n2);
        assert!(n1 <= MAX_ACTIVE);
        assert_eq!(&idx1[..n1], &idx2[..n2]);
        for &id in &idx1[..n1] {
            assert!((id as usize) < FEAT_DIM, "idx {id} out of bounds");
        }
    }
}
