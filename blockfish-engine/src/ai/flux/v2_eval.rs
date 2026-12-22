//! V2 Leaf Evaluator: L1-cache-resident (8192 x i16 = 16 KB) regularized residual
//! feature table on top of stock `flux.txt` (`predict`), capturing structural
//! blind spots: 6-row column cover over h[0..3], r0 x h[0] global/odd-run alignment,
//! 5-col windows, h[0]-h[1] relative geometry, hand x h[1] synergy, and upper-cap shape.
use super::ROW;

pub const V2_ORIG_SIZE: usize = 4096;
pub const V2_EXTRA_SIZE: usize = 4096;
pub const V2_TOTAL_SIZE: usize = V2_ORIG_SIZE + V2_EXTRA_SIZE;

// Compile-time precomputed bottom-row gap structure: runs | (odd_runs << 4).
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

/// Emits extra V2 structural feature indices in `[V2_ORIG_SIZE .. V2_TOTAL_SIZE)`.
/// Reads ONLY `(a, hand, h[0..4])` — identical public-info signature to `flux::features`.
#[inline(always)]
pub fn emit_extra_features(a: u64, hand: u8, h: &[u64], mut emit: impl FnMut(usize)) {
    let base = V2_ORIG_SIZE;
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

    // 1. [0..192) 6-row column cover over h0 x wall_bucket(x0)
    emit(base + wall_bucket(x0) * 64 + col0);

    // 2. [192..384) 6-row column cover over h1 x wall_bucket(x1)
    emit(base + 192 + wall_bucket(x1) * 64 + col1);

    // 3. [384..433) cover popcount over h2 x h3
    emit(base + 384 + col2_pop * 7 + col3_pop);

    // 4. [433..673) h0-h1 relative geometry & openness (6 * 2 * 2 * 2 * 5 = 240)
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
    emit(base + 433 + g_idx);

    // 5. [673..913) r0_cnt x r0_runs x c0_r0 x c0_r1 (10 * 6 * 2 * 2 = 240)
    //    [913..997) r0_odd_runs x hand x c0_r0 (6 * 7 * 2 = 84)
    let r0_info = R0_TABLE[r0];
    let r0_runs = (r0_info & 15) as usize;
    let r0_odd = (r0_info >> 4) as usize;
    let h_idx = (hand as usize).min(6);
    emit(base + 673 + ((r0_cnt * 6 + r0_runs) * 2 + c0_r0 as usize) * 2 + c0_r1 as usize);
    emit(base + 913 + (r0_odd * 7 + h_idx) * 2 + c0_r0 as usize);

    // 6. [997..1125) 5-col window of r0 around h0 x r0_cnt_bucket (32 * 4 = 128)
    //    [1125..1189) 5-col window of r1 around h0 x c0_r0 (32 * 2 = 64)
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
    emit(base + 997 + w5_r0 * 4 + r0_bkt);
    emit(base + 1125 + w5_r1 * 2 + c0_r0 as usize);

    // 7. [1189..1861) hand x col0_low3 x wall_bucket(x0) x r0_bkt (7 * 8 * 3 * 4 = 672)
    emit(base + 1189 + (((h_idx * 8 + (col0 & 7)) * 3 + wall_bucket(x0)) * 4 + r0_bkt));

    // 8. [1861..1973) hand x col1_low3 x c0_r0 (7 * 8 * 2 = 112)
    emit(base + 1861 + (h_idx * 8 + (col1 & 7)) * 2 + c0_r0 as usize);

    // 9. [1973..2533) cap_height x upper_cells_bucket x total_gaps_bucket (7 * 10 * 8 = 560)
    //    [2533..2624) total_cover_h01(0..=12) x cap_height(0..=6) (13 * 7 = 91)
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
    emit(base + 1973 + (cap_h * 10 + upper_bkt) * 8 + gaps);

    let cover01 = ((col0.count_ones() + col1.count_ones()) as usize).min(12);
    emit(base + 2533 + cover01 * 7 + cap_h);

    // 10. [2624..2724) r0_cnt x r1_cnt (10 * 10 = 100)
    //     [2724..3748) exact 10-bit r1 (1024)
    emit(base + 2624 + r0_cnt * 10 + r1_cnt);
    emit(base + 2724 + r1);

    // 11. [3748..3792) x0(0..=10) x c0_r0 x c0_r1 (11 * 4 = 44)
    //     [3792..3814) x1(0..=10) x c1_r0 (11 * 2 = 22)
    //     [3814..3844) r3_cnt, r4_cnt, r5_cnt (30)
    emit(base + 3748 + (x0 * 2 + c0_r0 as usize) * 2 + c0_r1 as usize);
    emit(base + 3792 + x1 * 2 + c1_r0 as usize);
    emit(base + 3814 + (r3.count_ones() as usize).min(9));
    emit(base + 3824 + (r4.count_ones() as usize).min(9));
    emit(base + 3834 + (r5.count_ones() as usize).min(9));
}

#[inline(always)]
pub fn emit_all_v2_features(a: u64, hand: u8, h: &[u64], mut emit: impl FnMut(usize)) -> i32 {
    let base = super::features(a, hand, h, &mut emit);
    emit_extra_features(a, hand, h, emit);
    base
}

#[inline(always)]
pub fn predict_v2_residual(a: u64, hand: u8, h: &[u64], delta: &[i16; V2_TOTAL_SIZE]) -> i32 {
    let mut d = 0i32;
    let _ = super::features(a, hand, h, |i| d += delta[i] as i32);
    emit_extra_features(a, hand, h, |i| d += delta[i] as i32);
    d
}

/// Fast path when `delta[0..4096]` has already been folded into `Search.weights`
/// and `extra[0..4096]` is pre-scaled. Zero redundant `flux::features` calls!
#[inline(always)]
pub fn predict_extra_only(a: u64, hand: u8, h: &[u64], extra: &[i16; V2_EXTRA_SIZE]) -> i32 {
    let mut d = 0i32;
    emit_extra_features(a, hand, h, |i| {
        d += unsafe { *extra.get_unchecked(i - V2_ORIG_SIZE) } as i32;
    });
    d
}
