//! Readable League entry (40 constants, <= 95 lines):
//! Self-consistent 1-ply Clean-Dig Bellman backup over 12 static burial/clear-work/roughness terms,
//! plus 28 geometric, well/gap, dependency, Hold, and unseen-bag terms.
use super::{k, View, I, O, S, T, Z};

const C: [f32; 40] = [
    0.0174, 0.0876, -0.0285, 0.1914, 0.0177, 0.0925, 0.1853, 0.0600, 0.0509, 0.0191,
    0.3585, -0.0622, 0.0536, 0.1923, -0.0740, -0.1162, 0.0748, -0.0232, -0.0730, -0.1297,
    -0.1330, -0.1118, -0.0395, 0.0263, -0.2229, 0.0850, -0.0337, 0.0483, 0.3797, -0.2998,
    0.3387, -0.2381, -0.3310, -0.0444, 0.4020, 0.0181, 0.2717, -0.2379, 0.2680, 0.0611,
];

fn static_score(v: &View) -> f32 {
    let r = v.rows();
    let mut above = [0u16; 7];
    for y in (0..6).rev() { above[y] = above[y + 1] | r[y]; }
    let (mut cav_rows, mut cav_total, mut cav_below, mut cover_blocks, mut cav_work, mut row_trans) = (0u32, 0u32, 0u16, 0u32, 0u32, 0u32);
    for y in 0..6 {
        let cav = !r[y] & 1023 & above[y + 1];
        if cav != 0 { cav_rows += 1; cav_total += cav.count_ones(); }
        let blk = r[y] & cav_below;
        if blk != 0 { cover_blocks += blk.count_ones(); cav_work += 10 - r[y].count_ones(); }
        cav_below |= cav;
        let w = (r[y] << 1) | 1 | (1 << 11);
        row_trans += ((w ^ (w >> 1)) & 0x7ff).count_ones();
    }
    let pinholes: u32 = (0..3).map(|y| (!r[y] & 1023 & ((r[y] << 1) | 1) & ((r[y] >> 1) | 512)).count_ones()).sum();
    let work = |i: usize| v.hole(i).map_or(0., |c| (0..6).filter(|&y| v.at(c, y)).map(|y| 10 - r[y].count_ones()).sum::<u32>() as f32);
    let plug0 = v.hole(0).map_or(true, |c| v.at(c, 0)) as u8 as f32;
    let plug1 = v.hole(1).map_or(true, |c| v.at(c, 0)) as u8 as f32;
    k(0, C[0]) * v.cells() as f32 + k(1, C[1]) * cav_total as f32 + k(2, C[2]) * cover_blocks as f32
        + k(3, C[3]) * cav_rows as f32 + k(4, C[4]) * cav_work as f32 + k(5, C[5]) * row_trans as f32
        + k(6, C[6]) * pinholes as f32 + k(7, C[7]) * work(0) + k(8, C[8]) * work(1)
        + k(9, C[9]) * work(2) + k(10, C[10]) * plug0 + k(11, C[11]) * plug1
}

pub fn neon_read(v: &View) -> f32 {
    let r = v.rows();
    let h = v.heights();
    let mut above = [0u16; 7];
    for y in (0..6).rev() { above[y] = above[y + 1] | r[y]; }
    let (mut cav_below, mut col_trans) = (0u16, r[5].count_ones());
    for y in 0..6 {
        cav_below |= !r[y] & 1023 & above[y + 1];
        let prev = if y == 0 { 1023 } else { r[y - 1] };
        col_trans += (r[y] ^ prev).count_ones();
    }
    let well = |c: usize| {
        let l = if c > 0 { h[c - 1] } else { 6 };
        let ri = if c < 9 { h[c + 1] } else { 6 };
        l.min(ri).saturating_sub(h[c])
    };
    let wells_3 = (0..10).filter(|&c| well(c) >= 3).count();
    let no_i = (v.hold != I && !v.may_come(I)) as usize;
    let gaps = |row: u16| ((!row & 1023) & !((!row & 1023) << 1)).count_ones() as f32;
    let over_b = |i: usize| v.hole(i).map_or(0., |c| (0..6).filter(|&y| v.at(c, y)).count() as f32);
    let dep0 = v.hole(0).map_or(0., |c| (0..6).filter(|&y| v.at(c, y)).map(|y| (!r[y] & 1023 & above[y + 1]).count_ones()).sum::<u32>() as f32);
    let (c0, c1) = (v.hole(0), v.hole(1));
    let plug0 = c0.map_or(true, |c| v.at(c, 0));
    let plug1 = c1.map_or(true, |c| v.at(c, 0));
    let h0_well = c0.map_or(0, |c| if plug0 { 0 } else { well(c) });
    let adj01 = c0.zip(c1).map_or(0., |(a, b)| (a.abs_diff(b) == 1) as u8 as f32);
    let s0 = static_score(v);
    let (mut hold_dig, mut hold_gain, mut bag_dig, mut bag_gain, mut best_gain) = (0.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32);
    if !plug0 {
        let (mut bn, mut bd, mut bg) = (0u32, 0u32, 0.0f32);
        for p in 0..7 {
            let (is_h, in_b) = (p == v.hold, v.may_come(p));
            if !is_h && !in_b { continue; }
            let mut best = f32::INFINITY;
            v.digging(p, |w| best = best.min(static_score(&w)));
            let gain = if best.is_finite() { (s0 - best).clamp(-4., 4.) } else { 0. };
            if best.is_finite() { best_gain = best_gain.max(gain); }
            if is_h && best.is_finite() { hold_dig = 1.; hold_gain = gain; }
            if in_b { bn += 1; if best.is_finite() { bd += 1; bg += gain; } }
        }
        let n = bn.max(1) as f32;
        bag_dig = bd as f32 / n;
        bag_gain = bg / n;
    }
    let extra = [
        *h.iter().max().unwrap() as f32, cav_below.count_ones() as f32, col_trans as f32, wells_3 as f32,
        (wells_3 * no_i) as f32, gaps(r[0]), gaps(r[1]), gaps(r[2]),
        over_b(0), over_b(1), over_b(2), dep0,
        (!plug0 && !plug1) as u8 as f32, (h0_well >= 2) as u8 as f32, (h0_well >= 3) as u8 as f32, adj01,
        1. - hold_dig, hold_gain, 1. - bag_dig, bag_gain,
        best_gain, (v.hold == I) as u8 as f32, (v.hold == O) as u8 as f32, (v.hold == T) as u8 as f32,
        (v.hold == S || v.hold == Z) as u8 as f32, v.may_come(I) as u8 as f32, v.may_come(O) as u8 as f32,
        (v.may_come(S) as u8 + v.may_come(Z) as u8) as f32,
    ];
    s0 + extra.iter().enumerate().map(|(i, x)| k(12 + i, C[12 + i]) * x).sum::<f32>()
}
