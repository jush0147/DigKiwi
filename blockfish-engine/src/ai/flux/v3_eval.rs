//! V3 Leaf Evaluator: combines Opus #109 `narrow` (with lossless Q14 i16 quantization
//! and exact per-depth bag mask) + Neon #105 `V2Eval` structural residual features.
//! Pure CPU, thread-safe (`Send + Sync`, zero Atomics in inference), strict Next-5.
use super::{COL, ROW};
use std::sync::Arc;

pub const V2_ORIG_SIZE: usize = 4096;
pub const V2_EXTRA_SIZE: usize = 4096;
pub const V2_TOTAL_SIZE: usize = V2_ORIG_SIZE + V2_EXTRA_SIZE;

const NONE: usize = 10;
const WIN: usize = 1 << 15;
const NARROW_TABLES: [usize; 24] = [
    1024 * 11, 1024 * 11, 1024 * 11, 1024 * 11, 1024 * 11, 1024 * 11,
    WIN * 11, WIN * 11, WIN * 11,
    7 << 16,
    1024 * 11, 1024 * 11,
    7 * 512 * 11, 7 * 512 * 11,
    7 * 128 * 16,
    64 * 16, 1331 * 16,
    7 * 1024, 7 * 1024,
    128 * 512,
    64 * 200,
    1024 * 11, 1024 * 11,
    64 * 128,
];
pub const NARROW_SIZE: usize = 1_869_104;

/// Compile-time precomputed bottom-row gap structure: runs | (odd_runs << 4).
const R0_TABLE: [u8; 1024] = {
    let mut t = [0u8; 1024];
    let mut r = 0usize;
    while r < 1024 {
        let open = (!r) & 1023;
        let mut runs = 0u8;
        let mut odd = 0u8;
        let mut x = 0;
        while x < 10 {
            if (open >> x) & 1 != 0 {
                let mut len = 0;
                while x < 10 && ((open >> x) & 1 != 0) {
                    len += 1;
                    x += 1;
                }
                if runs < 5 {
                    runs += 1;
                }
                if (len & 1) == 1 && odd < 5 {
                    odd += 1;
                }
            } else {
                x += 1;
            }
        }
        t[r] = runs | (odd << 4);
        r += 1;
    }
    t
};

/// Read-only thread-safe narrow table (f32 exact or Q14 i16 quantized).
pub enum NarrowWeights {
    F32(Vec<f32>),
    /// Stored as round(w * 16384.0) in i16 (max |w| < 0.80 -> max |q| < 13107 < 32767).
    /// Halves memory footprint (7.2 MB -> 3.6 MB) and eliminates float ops & Atomics.
    Q14(Vec<i16>),
}

impl NarrowWeights {
    pub fn load_f32(path: &str) -> Self {
        let bytes = std::fs::read(path).unwrap_or_else(|e| panic!("read {}: {}", path, e));
        assert_eq!(bytes.len(), NARROW_SIZE * 4);
        let mut w = Vec::with_capacity(NARROW_SIZE);
        for c in bytes.chunks_exact(4) {
            w.push(f32::from_le_bytes([c[0], c[1], c[2], c[3]]));
        }
        Self::F32(w)
    }

    pub fn load_q14(path: &str) -> Self {
        let bytes = std::fs::read(path).unwrap_or_else(|e| panic!("read {}: {}", path, e));
        assert_eq!(bytes.len(), NARROW_SIZE * 4);
        let mut w = Vec::with_capacity(NARROW_SIZE);
        for c in bytes.chunks_exact(4) {
            let f = f32::from_le_bytes([c[0], c[1], c[2], c[3]]);
            let q = (f * 16384.0).round().clamp(-32767.0, 32767.0) as i16;
            w.push(q);
        }
        Self::Q14(w)
    }

    #[inline(always)]
    fn emit_indices(a: u64, hand: u8, bag: u8, h: &[u64], mut emit: impl FnMut(usize)) {
        let col = |i: usize| match h.get(i) {
            Some(&x) if x != 0 => x.trailing_zeros() as usize,
            _ => NONE,
        };
        let c = [col(0), col(1), col(2), col(3)];
        let row = |i: u32| ((a >> (10 * i)) & ROW) as usize;
        let (r0, r1, r2) = (row(0), row(1), row(2));
        let (hand, bag) = (hand as usize, bag as usize);
        let cells = a.count_ones() as usize;
        let any = r0 | r1 | r2 | row(3) | row(4) | row(5);
        let mut covered = 0;
        for i in 0..4 {
            if c[i] < NONE && (any >> c[i]) & 1 != 0 {
                covered |= 1 << i;
            }
        }
        let wall = |r: usize| (r << 2) | 0x7003;
        let (w0, w1, w2) = (wall(r0), wall(r1), wall(r2));
        let five = |i: usize| {
            if c[i] == NONE {
                return 0;
            }
            ((w0 >> c[i]) & 31) | (((w1 >> c[i]) & 31) << 5) | (((w2 >> c[i]) & 31) << 10)
        };
        let three = |i: usize| {
            if c[i] == NONE {
                return 0;
            }
            let s = c[i] + 1;
            ((w0 >> s) & 7) | (((w1 >> s) & 7) << 3) | (((w2 >> s) & 7) << 6)
        };
        let mut t = 0;
        let mut base = 0;
        let mut put = |i: usize, last: bool| {
            debug_assert!(i < NARROW_TABLES[t]);
            emit(base + i);
            if last {
                base += NARROW_TABLES[t];
                t += 1;
            }
        };
        put(r0 * 11 + c[0], true);
        put(r0 * 11 + c[1], true);
        put(r1 * 11 + c[0], true);
        put(r1 * 11 + c[1], true);
        put(r0 * 11 + c[2], true);
        put(r2 * 11 + c[0], true);
        for i in 0..3 {
            put(five(i) * 11 + c[i], true);
        }
        for x in 0..7 {
            let f = |r: u32| ((a >> (10 * r + x)) as usize) & 15;
            put(
                (x as usize) << 16 | f(0) | (f(1) << 4) | (f(2) << 8) | (f(3) << 12),
                x == 6,
            );
        }
        put(((r0 & 31) | ((r1 & 31) << 5)) * 11 + c[0], true);
        put(((r0 >> 5) | ((r1 >> 5) << 5)) * 11 + c[0], true);
        put((hand * 512 + three(0)) * 11 + c[0], true);
        put((hand * 512 + three(1)) * 11 + c[1], true);
        put((hand * 128 + bag) * 16 + covered, true);
        put(cells * 16 + covered, true);
        put(((c[0] * 11 + c[1]) * 11 + c[2]) * 16 + covered, true);
        put(hand * 1024 + r0, true);
        put(hand * 1024 + r1, true);
        put(bag * 512 + three(0), true);
        let p = a | (a >> 10);
        let p = p | (p >> 20);
        let p = p | (p >> 20);
        let gaps = (p ^ a).count_ones().min(9) as usize;
        let turns = ((a ^ (a >> 1)) & (COL * 511)).count_ones().min(19) as usize;
        put(cells * 200 + gaps * 20 + turns, true);
        put(r1 * 11 + c[2], true);
        put(r0 * 11 + c[3], true);
        put(bag * 64 + cells, true);
        debug_assert_eq!(t, NARROW_TABLES.len());
    }

    /// Evaluates `round(1000 * fade * scale * v)` where `fade = min(1, (rem - dd) / fade_rows)`.
    #[inline(always)]
    pub fn eval_milli(
        &self,
        a: u64,
        hand: u8,
        bag: u8,
        h: &[u64],
        rem_left: usize,
        fade_rows: usize,
        scale_pct: i32,
    ) -> i32 {
        match self {
            Self::F32(w) => {
                let mut s = 0.0f32;
                Self::emit_indices(a, hand, bag, h, |i| {
                    s += unsafe { *w.get_unchecked(i) };
                });
                let fade = if fade_rows == 0 {
                    1.0
                } else {
                    (rem_left as f32 / fade_rows as f32).min(1.0)
                };
                ((1000.0 * fade * (scale_pct as f32 / 100.0) * s) as i32)
            }
            Self::Q14(w) => {
                let mut s = 0i32;
                Self::emit_indices(a, hand, bag, h, |i| {
                    s += unsafe { *w.get_unchecked(i) } as i32;
                });
                let mult = if fade_rows == 0 || rem_left >= fade_rows {
                    10 * scale_pct
                } else {
                    (10 * scale_pct * rem_left as i32) / fade_rows as i32
                };
                ((s as i64 * mult as i64) >> 14) as i32
            }
        }
    }
}

#[inline(always)]
fn col_mask_6(cap: u64, x: usize) -> usize {
    if x >= 10 {
        return 0;
    }
    let c = cap >> x;
    ((c & 1)
        | ((c >> 9) & 2)
        | ((c >> 18) & 4)
        | ((c >> 27) & 8)
        | ((c >> 36) & 16)
        | ((c >> 45) & 32)) as usize
}

#[inline(always)]
fn wall_bucket(x: usize) -> usize {
    match x {
        0 | 9 => 0,
        1 | 8 => 1,
        _ => 2,
    }
}

#[inline(always)]
pub fn emit_v2_extra(a: u64, hand: u8, h: &[u64], mut emit: impl FnMut(usize)) {
    let r0 = (a & ROW) as usize;
    let r1 = ((a >> 10) & ROW) as usize;
    let r2 = ((a >> 20) & ROW) as usize;
    let r3 = ((a >> 30) & ROW) as usize;
    let r4 = ((a >> 40) & ROW) as usize;
    let r5 = ((a >> 50) & ROW) as usize;

    let h0 = h.get(0).copied().unwrap_or(0);
    let h1 = h.get(1).copied().unwrap_or(0);
    let h2 = h.get(2).copied().unwrap_or(0);
    let h3 = h.get(3).copied().unwrap_or(0);

    let x0 = if h0 != 0 { h0.trailing_zeros() as usize } else { 10 };
    let x1 = if h1 != 0 { h1.trailing_zeros() as usize } else { 10 };
    let x2 = if h2 != 0 { h2.trailing_zeros() as usize } else { 10 };
    let x3 = if h3 != 0 { h3.trailing_zeros() as usize } else { 10 };

    let col0 = col_mask_6(a, x0);
    let col1 = col_mask_6(a, x1);
    let col2_pop = (col_mask_6(a, x2).count_ones() as usize).min(6);
    let col3_pop = (col_mask_6(a, x3).count_ones() as usize).min(6);

    emit(wall_bucket(x0) * 64 + col0);
    emit(192 + wall_bucket(x1) * 64 + col1);
    emit(384 + col2_pop * 7 + col3_pop);

    let r0_cnt = (r0.count_ones() as usize).min(9);
    let r1_cnt = (r1.count_ones() as usize).min(9);
    let c0_r0 = (col0 & 1) != 0;
    let c0_r1 = (col0 & 2) != 0;
    let c1_r0 = (col1 & 1) != 0;
    let c1_r1 = (col1 & 2) != 0;
    let dx01 = if x0 < 10 && x1 < 10 {
        ((x0 as i32 - x1 as i32).abs() as usize).min(5)
    } else {
        0
    };
    let g_idx = (((dx01 * 2 + (!c0_r0 as usize)) * 2 + (c1_r0 as usize)) * 2 + (c1_r1 as usize)) * 5
        + (r0_cnt / 2);
    emit(433 + g_idx);

    let r0_info = R0_TABLE[r0];
    let r0_runs = (r0_info & 15) as usize;
    let r0_odd = (r0_info >> 4) as usize;
    let h_idx = (hand as usize).min(6);
    emit(673 + ((r0_cnt * 6 + r0_runs) * 2 + c0_r0 as usize) * 2 + c0_r1 as usize);
    emit(913 + (r0_odd * 7 + h_idx) * 2 + c0_r0 as usize);

    let r0_pad = (r0 << 2) | 0b11 | (0b11 << 12);
    let r1_pad = (r1 << 2) | 0b11 | (0b11 << 12);
    let sx0 = x0.min(9);
    let w5_r0 = (r0_pad >> sx0) & 31;
    let w5_r1 = (r1_pad >> sx0) & 31;
    let r0_bkt = match r0_cnt {
        0..=2 => 0,
        3..=5 => 1,
        6..=7 => 2,
        _ => 3,
    };
    emit(997 + w5_r0 * 4 + r0_bkt);
    emit(1125 + w5_r1 * 2 + c0_r0 as usize);

    emit(1189 + (((h_idx * 8 + (col0 & 7)) * 3 + wall_bucket(x0)) * 4 + r0_bkt));
    emit(1861 + (h_idx * 8 + (col1 & 7)) * 2 + c0_r0 as usize);

    let cap_h = if r5 != 0 {
        6
    } else if r4 != 0 {
        5
    } else if r3 != 0 {
        4
    } else if r2 != 0 {
        3
    } else if r1 != 0 {
        2
    } else if r0 != 0 {
        1
    } else {
        0
    };
    let p = a | (a >> 10);
    let p = p | (p >> 20);
    let p = p | (p >> 20);
    let gaps = ((p ^ a).count_ones() as usize).min(7);
    let upper_bkt = (((a >> 20).count_ones() as usize) / 3).min(9);
    emit(1973 + (cap_h * 10 + upper_bkt) * 8 + gaps);

    let cover01 = ((col0.count_ones() + col1.count_ones()) as usize).min(12);
    emit(2533 + cover01 * 7 + cap_h);

    emit(2624 + r0_cnt * 10 + r1_cnt);
    emit(2724 + r1);

    emit(3748 + (x0 * 2 + c0_r0 as usize) * 2 + c0_r1 as usize);
    emit(3792 + x1 * 2 + c1_r0 as usize);
    emit(3814 + (r3.count_ones() as usize).min(9));
    emit(3824 + (r4.count_ones() as usize).min(9));
    emit(3834 + (r5.count_ones() as usize).min(9));
}

#[inline(always)]
pub fn predict_v2_extra(a: u64, hand: u8, h: &[u64], extra: &[i16; V2_EXTRA_SIZE]) -> i32 {
    let mut d = 0i32;
    emit_v2_extra(a, hand, h, |i| {
        d += unsafe { *extra.get_unchecked(i) } as i32;
    });
    d
}

pub fn load_v2_delta(path: &str) -> Box<[i16; V2_TOTAL_SIZE]> {
    let text = std::fs::read_to_string(path).unwrap_or_else(|e| panic!("read {}: {}", path, e));
    let mut arr = Box::new([0i16; V2_TOTAL_SIZE]);
    let mut n = 0;
    for tok in text.split_whitespace() {
        arr[n] = tok.parse().unwrap();
        n += 1;
    }
    assert_eq!(n, V2_TOTAL_SIZE);
    arr
}

#[derive(Clone)]
pub struct V3Spec {
    pub narrow: Option<Arc<NarrowWeights>>,
    pub narrow_scale_pct: i32,
    pub fade_rows: usize,
    pub exact_depth_bag: bool,
    pub v2_delta: Option<Arc<[i16; V2_TOTAL_SIZE]>>,
    pub v2_scale_pct: i32,
    pub grouped_d1: bool,
    /// If > 0, skip narrow lookup when `bound < i32::MAX` and `base_cost > bound + prune_margin`.
    pub prune_margin: i32,
}
