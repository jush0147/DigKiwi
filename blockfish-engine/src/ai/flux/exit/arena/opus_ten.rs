//! Short league: ten tuned numbers. Neon's frame (neon_short, af0cfc30: a board is worth what a dig by Hold or by a piece to come
//! would leave) around six things that can be counted. `arena tune` found the numbers in 160 minutes, starting from `arena fit`.
use super::{k, View, I, O, S, Z};

const C: [f32; 10] = [0.7064, 0.3872, 0.2039, 0.1338, 0.0530, 0.1395, 0.4326, 0.6408, 0.3358, 0.5013];
/// How dirty a board is.
fn core(v: &View) -> f32 {
    let (r, h) = (v.rows(), v.heights());
    let mut above = [0u16; 7];
    for y in (0..6).rev() {
        above[y] = above[y + 1] | r[y]
    }
    let empty = |y: usize| !r[y] & 1023;
    let left = |y: usize| r[y] << 1 | 1;
    let right = |y: usize| r[y] >> 1 | 512;
    let sum = |f: &dyn Fn(usize) -> u32| (0..6).map(f).sum::<u32>() as f32;
    // Empty cells of the rows that cover a hole: what has to be filled before it is free.
    let work = |i: usize| v.hole(i).map_or(0., |c| (0..6).filter(|&y| v.at(c, y)).map(|y| empty(y).count_ones()).sum::<u32>() as f32);
    // Rows with a covered cell, slots one cell wide, ends of blocks along a row.
    k(0, C[0]) * sum(&|y| (empty(y) & above[y + 1] != 0) as u32)
        + k(1, C[1]) * sum(&|y| (empty(y) & left(y) & right(y)).count_ones())
        + k(2, C[2]) * sum(&|y| (empty(y) & (left(y) ^ right(y))).count_ones()) / 2.
        + k(3, C[3]) * work(0)
        + k(4, C[4]) * work(1)
        + k(5, C[5]) * (*h.iter().max().unwrap() as f32 - 3.).max(0.)
}
/// The best dig by Hold, the usual best dig by the pieces that may come, and awkward pieces.
pub fn opus_ten(v: &View) -> f32 {
    let here = core(v);
    let (mut hold, mut bag, mut n) = (here, 0., 0.);
    for p in (0..7).filter(|&p| p == v.hold || v.may_come(p)) {
        let mut best = here;
        v.digging(p, |w| best = best.min(core(&w) - 1.));
        if p == v.hold {
            hold = best
        }
        if v.may_come(p) {
            bag += best;
            n += 1.
        }
    }
    let bad = (v.hold == O || v.hold == S || v.hold == Z) as i32 as f32;
    k(6, C[6]) * hold + k(7, C[7]) * bag / n + k(8, C[8]) * bad + k(9, C[9]) * (v.may_come(O) as i32 - v.may_come(I) as i32) as f32
}
