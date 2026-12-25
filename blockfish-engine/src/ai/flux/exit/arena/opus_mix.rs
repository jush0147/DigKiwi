//! A bench for the short league: Neon's frame (neon_short, af0cfc30: a board is worth what a dig by Hold or by a piece to
//! come would leave) around fourteen things that can be counted. Which ten numbers to keep is found with `arena fit`.
use super::{k, View, I, O, S, Z};

fn core(v: &View) -> f32 {
    let r = v.rows();
    let h = v.heights();
    let mut above = [0u16; 7];
    for y in (0..6).rev() {
        above[y] = above[y + 1] | r[y]
    }
    let left = |y: usize| (r[y] << 1 | 1) & 1023;
    let right = |y: usize| r[y] >> 1 | 512;
    let n = |x: u16| (x & 1023).count_ones() as f32;
    let sum = |f: &dyn Fn(usize) -> f32| (0..6).map(f).sum::<f32>();
    let cave = |y: usize| !r[y] & 1023 & above[y + 1];
    let work = |i: usize| v.hole(i).map_or(0., |c| (0..6).filter(|&y| v.at(c, y)).map(|y| 10. - n(r[y])).sum::<f32>());
    let lid = |i: usize| v.hole(i).map_or(false, |c| h[c] > 0) as u8 as f32;
    k(0, 0.) * sum(&|y| n(cave(y)))
        + k(1, 0.) * sum(&|y| (cave(y) != 0) as u8 as f32)
        + k(2, 0.) * sum(&|y| n(r[y] & (0..y).fold(0, |a, z| a | cave(z))))
        + k(3, 0.) * sum(&|y| n(!r[y] & left(y) & right(y)))
        + k(4, 0.) * sum(&|y| n(!r[y] & (left(y) ^ right(y)))) / 2.
        + k(5, 0.) * work(0)
        + k(6, 0.) * work(1)
        + k(7, 0.) * work(2)
        + k(8, 0.) * lid(0)
        + k(9, 0.) * lid(1)
        + k(10, 0.) * (*h.iter().max().unwrap() as f32 - 3.).max(0.)
        + k(11, 0.) * v.cells() as f32
        + k(12, 0.) * v.hole(1).map_or(1, |c| h[c]).max(v.hole(0).map_or(1, |c| h[c])) as f32
        + k(13, 0.) * h.windows(2).map(|x| x[0].abs_diff(x[1]).saturating_sub(1)).sum::<usize>() as f32
}

pub fn opus_mix(v: &View) -> f32 {
    let here = core(v);
    let (mut hold, mut bag, mut n) = (here, 0., 0.);
    for p in 0..7 {
        if p != v.hold && !v.may_come(p) {
            continue;
        }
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
    k(14, 0.5) * hold + k(15, 0.5) * bag / n + k(16, 0.) * bad + k(17, 0.) * (v.may_come(O) as i32 - v.may_come(I) as i32) as f32
}
