//! Short Formula League entry (10 constants, <= 48 lines):
//! Self-consistent 1-ply Clean-Dig Bellman backup over 7 static burial/clear-work/roughness terms,
//! combined with Hold & unseen-bag dig expectations and piece-quality balance.
use super::{k, View, I, O, S, Z};

const C: [f32; 10] = [0.0989, 0.3861, 0.0926, 0.1552, 0.0431, 0.0419, 0.4097, 0.4561, 0.4546, 0.2666];

fn core(v: &View) -> f32 {
    let r = v.rows();
    let mut above = [0u16; 7];
    for y in (0..6).rev() { above[y] = above[y + 1] | r[y]; }
    let (mut cav_rows, mut cav_below, mut cover_blocks, mut row_trans) = (0u32, 0u16, 0u32, 0u32);
    for y in 0..6 {
        let cav = !r[y] & 1023 & above[y + 1];
        cav_rows += (cav != 0) as u32;
        cover_blocks += (r[y] & cav_below).count_ones();
        cav_below |= cav;
        let w = (r[y] << 1) | 1 | (1 << 11);
        row_trans += ((w ^ (w >> 1)) & 0x7ff).count_ones();
    }
    let pinholes: u32 = (0..3).map(|y| (!r[y] & 1023 & ((r[y] << 1) | 1) & ((r[y] >> 1) | 512)).count_ones()).sum();
    let work = |i: usize| v.hole(i).map_or(0., |c| (0..6).filter(|&y| v.at(c, y)).map(|y| 10 - r[y].count_ones()).sum::<u32>() as f32);
    let plug0 = v.hole(0).map_or(true, |c| v.at(c, 0)) as u8 as f32;
    k(0, C[0]) * cover_blocks as f32 + k(1, C[1]) * cav_rows as f32 + k(2, C[2]) * row_trans as f32
        + k(3, C[3]) * pinholes as f32 + k(4, C[4]) * work(0) + k(5, C[5]) * work(1) + k(6, C[6]) * plug0
}

pub fn neon_short(v: &View) -> f32 {
    let s0 = core(v);
    let plug0 = v.hole(0).map_or(true, |c| v.at(c, 0));
    let (mut hold_best, mut bag_best) = (s0, s0);
    if !plug0 {
        let (mut bn, mut bsum) = (0u32, 0.0f32);
        for p in 0..7 {
            let (is_h, in_b) = (p == v.hold, v.may_come(p));
            if !is_h && !in_b { continue; }
            let mut best = f32::INFINITY;
            v.digging(p, |w| best = best.min(core(&w) - 1.));
            if is_h && best.is_finite() { hold_best = hold_best.min(best); }
            if in_b { bn += 1; bsum += if best.is_finite() { best.min(s0) } else { s0 }; }
        }
        bag_best = bsum / bn.max(1) as f32;
    }
    let piece_pen = (v.hold == O || v.hold == S || v.hold == Z) as i32
        + v.may_come(O) as i32 - v.may_come(I) as i32;
    k(7, C[7]) * hold_best + k(8, C[8]) * bag_best + k(9, C[9]) * piece_pen as f32
}
