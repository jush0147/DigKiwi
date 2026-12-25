//! Open league, four kilobytes: fourteen tables of opus_d that are worth their bytes, 1,584 numbers in opus_e.txt.
//! `core` and `work` are Neon's (neon_short, af0cfc30). Which tables: research/arena/opus/pick4.txt.
use super::View;
pub const N: usize = 1584;
fn n(x: u16) -> usize { x.count_ones() as usize }
// Cells missing in the rows that block a hole.
fn work(v: &View, i: usize) -> usize {
    v.hole(i).map_or(0, |c| v.rows().iter().filter(|r| *r >> c & 1 != 0).map(|r| 10 - n(*r)).sum())
}
// Covered cells, and how much work the board is.
fn core(v: &View) -> (usize, f32) {
    let r = v.rows();
    let (mut low, mut a, mut s) = (0, 0, 0.0431 * work(v, 0) as f32 + 0.0419 * work(v, 1) as f32);
    for y in 0..6 {
        let c = !r[y] & r[y + 1..].iter().fold(0, |a, x| a | x);
        let w = r[y] << 1 | 2049;
        a += n(c);
        s += 0.386 * n(c).min(1) as f32 + 0.0989 * n(r[y] & low) as f32 + 0.0926 * n((w ^ w >> 1) & 2047) as f32;
        if y < 3 { s += 0.155 * n(!r[y] & w & w >> 2 & 1023) as f32 }
        low |= c
    }
    (a, s + 0.41 * v.hole(0).map_or(true, |c| v.at(c, 0)) as u8 as f32)
}
pub fn index(v: &View, f: &mut dyn FnMut(usize)) {
    let (h, r) = (v.heights(), v.rows());
    let c: [_; 4] = std::array::from_fn(|i| v.hole(i));
    let over = |i: usize, m| c[i].map_or(m, |c| h[c].min(m));
    let (lid, here) = core(v);
    let to = |x: f32, s: f32, m| ((x / s) as usize).min(m);
    // One dig ahead, by Hold and by the pieces to come.
    let (mut hold, mut bag, mut k) = (here, 0., 0.);
    for p in 0..7 {
        let mut b = here;
        v.digging(p, |w| b = b.min(core(&w).1 - 1.));
        if p == v.hold { hold = b }
        if v.may_come(p) {
            bag += b;
            k += 1.;
            f(860 + p * 16 + to(here - b, 0.15, 15))
        }
    }
    bag /= k;
    f(to(hold + 1., 0.12, 47));
    f(48 + h.iter().max().unwrap());
    f(55 + to(bag + 1., 0.12, 47));
    f(103 + v.hold);
    f(752 + to(here - hold, 0.25, 7) * 8 + to(here - bag, 0.2, 7));
    f(722 + lid.min(5) * 5 + over(0, 4));
    f(972 + over(0, 3) * 25 + over(1, 4) * 5 + over(2, 4));
    // Three columns by two rows, anywhere, and by three rows around the first hole. Walls are cells.
    let at = |x: usize, y: usize| (r[y] as usize * 2 + 2049) >> x & 7;
    for y in 0..4 { for x in 0..10 { f(238 + y * 64 + at(x, y) + at(x, y + 1) * 8) } }
    if let Some(c) = c[0] { f(1072 + at(c, 0) + at(c, 1) * 8 + at(c, 2) * 64) }
    // Each hole: the cells above it and the work. Pairs: how far apart.
    for i in 0..4 {
        f(594 + i * 32 + work(v, i).min(31));
        if let Some(c) = c[i] { f(110 + i * 32 + (0..5).map(|y| (v.at(c, y) as usize) << y).sum::<usize>()) }
        let d = c[i % 3].zip(c[[1, 2, 3, 2][i]]).map_or(10, |(a, b)| a.abs_diff(b));
        f(816 + i * 11 + d);
        if i == 0 { f(494 + (d.min(4) * 4 + over(0, 3)) * 5 + over(1, 4)) }
    }
}
pub fn opus_e(v: &View) -> f32 {
    let mut s = 0;
    index(v, &mut |i| s += include_bytes!("opus_e.txt")[i] as i32 - 79);
    s as f32 * 0.02
}
