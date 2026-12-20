//! Ultra-fast 16KB L1-cache-resident sparse value function (FluxV2Eval, 8,192 i16 weights).
//! Uses ONLY O(1) bitwise operations (~25 emissions per node, ~same speed as flux.txt),
//! adding Row 1 exact 10-bit pattern, Row 3 cover, h[2] 3x3 local pattern, JstrisRounded
//! hole column & jump features, checkerboard parity, hand x h[0..2], and O(1) 7-bag summary.
use super::{COL, ROW};

pub const RICH_SIZE: usize = 8192;

const CHECKER_A: u64 = 0x155
    | (0x2AA << 10)
    | (0x155 << 20)
    | (0x2AA << 30)
    | (0x155 << 40)
    | (0x2AA << 50);

#[inline(always)]
pub fn rich_features(
    a: u64,
    hand: u8,
    bag: u8,
    h: &[u64],
    mut emit: impl FnMut(usize),
) -> i32 {
    let p = a | (a >> 10);
    let p = p | (p >> 20);
    let p = p | (p >> 20);
    let gaps = (p ^ a).count_ones() as usize;
    let t = ((a ^ (a >> 1)) & (COL * 511)).count_ones() as usize;
    let pop = a.count_ones() as usize;
    let pop1 = (a >> 10).count_ones() as usize;
    let pop2 = (a >> 20).count_ones() as usize;
    let pop3 = (a >> 30).count_ones() as usize;

    emit(gaps.min(9));
    emit(10 + t.min(19));
    emit(30 + pop.min(39));
    emit(70 + hand as usize);
    emit(80 + pop1.min(29));
    emit(110 + pop2.min(19));
    emit(130 + pop3.min(19));

    let black = (a & CHECKER_A).count_ones() as i32;
    emit(150 + (2 * black - pop as i32).abs().min(9) as usize);

    let h0 = h[0];
    let h1 = h[1];
    let h2 = h[2];
    let h3 = h[3];

    let mut blocked = 0usize;
    for i in 0..4 {
        let r = (a >> (10 * i)) & ROW;
        let b = (r & h0 != 0) as usize
            + 2 * (r & h1 != 0) as usize
            + 4 * (r & h2 != 0) as usize
            + 8 * (r & h3 != 0) as usize;
        blocked |= b;
        emit(160 + 160 * i + 10 * b + r.count_ones() as usize);
    }
    emit(800 + blocked);

    let c0 = (h0.trailing_zeros() as usize).min(9);
    let c1 = (h1.trailing_zeros() as usize).min(9);
    let c2 = (h2.trailing_zeros() as usize).min(9);
    emit(816 + c0);
    emit(826 + c1);
    emit(836 + c2);
    emit(846 + (c1 + 9 - c0));
    emit(865 + (c2 + 9 - c1));

    // O(1) 7-bag summary: has_I (bit 0), has_O (bit 1), has_T (bit 2), bag>=4 (bit 3), h0_covered (bit 4)
    let bmask = if bag == 0 { 127u8 } else { bag };
    let bag_feat = (bmask & 7) as usize
        | (usize::from(bmask.count_ones() >= 4) << 3)
        | (usize::from((p & h0) != 0) << 4);
    emit(884 + bag_feat);

    // Cover counts directly over h0 and h1
    let cov0 = (a & (h0 * COL)).count_ones() as usize;
    let cov1 = (a & (h1 * COL)).count_ones() as usize;
    emit(920 + 7 * (hand as usize) + cov0.min(6));
    emit(969 + 7 * usize::from(cov0 > 0) + cov1.min(6));

    // Exact 10-bit patterns for Row 0 and Row 1
    let r0 = (a & ROW) as usize;
    let r1 = ((a >> 10) & ROW) as usize;
    let r2 = ((a >> 20) & ROW) as usize;
    emit(1024 + r0);
    emit(2048 + r1);

    // Local 3x3 patterns around h[0], h[1], h[2]
    let p0 = (r0 << 1) | 2049;
    let p1 = (r1 << 1) | 2049;
    let p2 = (r2 << 1) | 2049;
    let pat0 = ((p0 >> c0) & 7) | (((p1 >> c0) & 7) << 3) | (((p2 >> c0) & 7) << 6);
    let pat1 = ((p0 >> c1) & 7) | (((p1 >> c1) & 7) << 3) | (((p2 >> c1) & 7) << 6);
    let pat2 = ((p0 >> c2) & 7) | (((p1 >> c2) & 7) << 3) | (((p2 >> c2) & 7) << 6);
    emit(3072 + pat0);
    emit(3584 + pat1);
    emit(4096 + pat2);

    // Hand x local 3x2 patterns around h[0] and h[1]
    emit(4608 + 64 * (hand as usize) + (pat0 & 63));
    emit(5056 + 64 * (hand as usize) + (pat1 & 63));

    // Same clean base prior as flux.rs
    (gaps * 260 + t * 85) as i32
        + 70 * pop1 as i32
        + 50 * pop2 as i32
        + 160 * pop3 as i32
}

#[inline(always)]
pub fn rich_predict(a: u64, hand: u8, bag: u8, h: &[u64], weights: &[i16; RICH_SIZE]) -> i32 {
    let mut cost = 0i32;
    let base = rich_features(a, hand, bag, h, |i| cost += weights[i] as i32);
    cost + base
}

pub fn load_rich_weights(path: &str) -> [i16; RICH_SIZE] {
    let text = std::fs::read_to_string(path).expect("failed to read rich weights");
    let mut w = [0i16; RICH_SIZE];
    let mut n = 0;
    for tok in text.split_whitespace() {
        if n < RICH_SIZE {
            w[n] = tok.parse::<i16>().expect("invalid i16 weight");
            n += 1;
        }
    }
    assert_eq!(n, RICH_SIZE, "expected {} rich weights, got {}", RICH_SIZE, n);
    w
}

pub fn save_rich_weights(path: &str, w: &[i16; RICH_SIZE]) {
    let mut out = String::with_capacity(RICH_SIZE * 6);
    for chunk in w.chunks(16) {
        for (j, v) in chunk.iter().enumerate() {
            if j > 0 {
                out.push(' ');
            }
            out.push_str(&v.to_string());
        }
        out.push('\n');
    }
    std::fs::write(path, out).expect("failed to write rich weights");
}

#[inline]
pub fn mirror_bag(bag: u8) -> u8 {
    let keep = bag & 0b0000_0111;
    let s = (bag >> 3) & 1;
    let z = (bag >> 4) & 1;
    let j = (bag >> 5) & 1;
    let l = (bag >> 6) & 1;
    keep | (z << 3) | (s << 4) | (l << 5) | (j << 6)
}
