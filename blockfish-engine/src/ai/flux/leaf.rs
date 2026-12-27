//! First part of the learned correction to the Flux score of a board, from the self-play of study #113.
//! Thirty table lookups: rows by hole, windows around the holes, and a few counts.
//!
//! Optimized for CPU cache latency hiding:
//! - Quantized at load time to Q15 i16 (halves table footprint from 7.5 MB to 3.7 MB, <0.05 milli-row error).
//! - Latency-hiding 10-LFB prefetch schedule: prefetches the 10 large L3-bound tables (3x 5x3 + 7x 4x4 = 3.1 MB)
//!   first, computes and sums the 20 small L2-resident tables (~660 KB) while those 10 fills are in flight,
//!   and sums the 10 large tables last.
use super::*;

const NONE: usize = 10;
/// Five columns by three rows.
const WIN: usize = 1 << 15;
const TABLES: [usize; 24] = [
    1024 * 11, 1024 * 11, 1024 * 11, 1024 * 11, 1024 * 11, 1024 * 11, // rows by hole
    WIN * 11, WIN * 11, WIN * 11, // 5x3 patch above each of three holes
    7 << 16, // 4x4 windows, seven positions
    1024 * 11, 1024 * 11, // two rows, left and right half
    7 * 512 * 11, 7 * 512 * 11, // hand by 3x3 patch
    7 * 128 * 16, // hand, unseen bag, covered holes
    64 * 16, 1331 * 16, // cells and hole order by covered holes
    7 * 1024, 7 * 1024, // hand by row
    128 * 512, // unseen bag by 3x3 patch
    64 * 200, // cells by enclosed gaps and transitions
    1024 * 11, 1024 * 11, // rows by third and fourth hole
    64 * 128, // unseen bag by cells
];
const OFFSETS: [usize; 24] = {
    let mut off = [0usize; 24];
    let mut n = 0;
    let mut i = 0;
    while i < 24 {
        off[i] = n;
        n += TABLES[i];
        i += 1;
    }
    off
};
const SIZE: usize = OFFSETS[23] + TABLES[23];
pub(super) static WEIGHTS: &[u8; 4 * SIZE] = include_bytes!("leaf.bin");

pub struct Leaf(Box<[i16]>);
impl Leaf {
    pub fn new() -> Self {
        let q15: Box<[i16]> = WEIGHTS
            .chunks_exact(4)
            .map(|b| {
                let f = f32::from_le_bytes([b[0], b[1], b[2], b[3]]);
                (f * 32768.0).round().max(-32767.0).min(32767.0) as i16
            })
            .collect();
        assert_eq!(q15.len(), SIZE);
        Self(q15)
    }

    /// Returns the learned correction in milli-rows (scaled by `fade_milli` in `0..=1000`).
    #[inline(always)]
    pub fn value_milli(&self, a: u64, hand: u8, bag: u8, h: &[u64], fade_milli: i64) -> i32 {
        let col = |i: usize| match h.get(i) {
            Some(&x) if x != 0 => x.trailing_zeros() as usize,
            _ => NONE,
        };
        let c = [col(0), col(1), col(2), col(3)];
        let row = |i: u32| ((a >> (10 * i)) & ROW) as usize;
        let (r0, r1, r2) = (row(0), row(1), row(2));
        let wall = |r: usize| (r << 2) | 0x7003;
        let (w0, w1, w2) = (wall(r0), wall(r1), wall(r2));
        let five = |i: usize| {
            if c[i] == NONE {
                return 0;
            }
            (w0 >> c[i] & 31) | (w1 >> c[i] & 31) << 5 | (w2 >> c[i] & 31) << 10
        };
        let win4 = |x: u32| -> usize {
            let f = |r: u32| ((a >> (10 * r + x)) as usize) & 15;
            ((x as usize) << 16) | f(0) | (f(1) << 4) | (f(2) << 8) | (f(3) << 12)
        };

        // 1. Compute and prefetch the 10 large L3-resident table lookups first (fits in 10 LFBs).
        let big: [usize; 10] = [
            OFFSETS[6] + five(0) * 11 + c[0],
            OFFSETS[7] + five(1) * 11 + c[1],
            OFFSETS[8] + five(2) * 11 + c[2],
            OFFSETS[9] + win4(0),
            OFFSETS[9] + win4(1),
            OFFSETS[9] + win4(2),
            OFFSETS[9] + win4(3),
            OFFSETS[9] + win4(4),
            OFFSETS[9] + win4(5),
            OFFSETS[9] + win4(6),
        ];
        let w = &self.0;
        #[cfg(target_arch = "x86_64")]
        unsafe {
            use std::arch::x86_64::{_mm_prefetch, _MM_HINT_T0};
            let ptr = w.as_ptr();
            for &i in &big {
                debug_assert!(i < SIZE);
                _mm_prefetch(ptr.add(i) as *const i8, _MM_HINT_T0);
            }
        }

        // 2. While those 10 L3 fills are in flight, compute and sum the 20 smaller tables.
        let hand = (hand as usize).min(6);
        let bag = (bag as usize) & 127;
        let cells = (a.count_ones() as usize).min(63);
        let any = r0 | r1 | r2 | row(3) | row(4) | row(5);
        let mut covered = 0usize;
        for i in 0..4 {
            if c[i] < NONE && (any >> c[i]) & 1 != 0 {
                covered |= 1 << i;
            }
        }
        let three = |i: usize| {
            if c[i] == NONE {
                return 0;
            }
            let s = c[i] + 1;
            (w0 >> s & 7) | (w1 >> s & 7) << 3 | (w2 >> s & 7) << 6
        };
        let p = a | (a >> 10);
        let p = p | (p >> 20);
        let p = p | (p >> 20);
        let gaps = (p ^ a).count_ones().min(9) as usize;
        let turns = ((a ^ (a >> 1)) & (COL * 511)).count_ones().min(19) as usize;
        let t0 = three(0);
        let t1 = three(1);

        let small: [usize; 20] = [
            OFFSETS[0] + r0 * 11 + c[0],
            OFFSETS[1] + r0 * 11 + c[1],
            OFFSETS[2] + r1 * 11 + c[0],
            OFFSETS[3] + r1 * 11 + c[1],
            OFFSETS[4] + r0 * 11 + c[2],
            OFFSETS[5] + r2 * 11 + c[0],
            OFFSETS[10] + ((r0 & 31) | ((r1 & 31) << 5)) * 11 + c[0],
            OFFSETS[11] + ((r0 >> 5) | ((r1 >> 5) << 5)) * 11 + c[0],
            OFFSETS[12] + (hand * 512 + t0) * 11 + c[0],
            OFFSETS[13] + (hand * 512 + t1) * 11 + c[1],
            OFFSETS[14] + (hand * 128 + bag) * 16 + covered,
            OFFSETS[15] + cells * 16 + covered,
            OFFSETS[16] + ((c[0] * 11 + c[1]) * 11 + c[2]) * 16 + covered,
            OFFSETS[17] + hand * 1024 + r0,
            OFFSETS[18] + hand * 1024 + r1,
            OFFSETS[19] + bag * 512 + t0,
            OFFSETS[20] + cells * 200 + gaps * 20 + turns,
            OFFSETS[21] + r1 * 11 + c[2],
            OFFSETS[22] + r0 * 11 + c[3],
            OFFSETS[23] + bag * 64 + cells,
        ];

        let mut s = 0i32;
        for &i in &small {
            debug_assert!(i < SIZE);
            s += unsafe { *w.get_unchecked(i) as i32 };
        }
        // 3. Sum the 10 prefetched large-table entries last.
        for &i in &big {
            debug_assert!(i < SIZE);
            s += unsafe { *w.get_unchecked(i) as i32 };
        }
        ((s as i64 * fade_milli) / 32768) as i32
    }
}
