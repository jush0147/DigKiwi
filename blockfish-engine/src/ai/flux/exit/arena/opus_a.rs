//! Many simple terms at once, to see which of them matter. A notebook, not an entry.
use super::{k, View};

/// Fitted to the network with `arena fit`, 3,000 locks, not tuned by play.
const C: [f32; 26] = [
    0.0009, 0.0496, -0.0148, 0.0043, 0.1956, -0.0074, 0.1144, 0.0932, -0.0124, 0.0100, 0.0876, 0.2901, 0.2532,
    0.1646, 0.2155, 0.6771, -0.1236, 0.4756, 0.0888, 0.0387, 0.3069, 0.0177, 0.2301, 0.0282, 0.4561, -0.0002,
];

pub fn opus_a(v: &View) -> f32 {
    let h = v.heights();
    let rows = v.rows();
    let covered = h.iter().sum::<usize>() as f32 - v.cells() as f32;
    let bump = |f: &dyn Fn(usize) -> bool| h.windows(2).filter(|x| f(x[0].abs_diff(x[1]))).count() as f32;
    let over = |i: usize| v.hole(i).map_or(0., |c| h[c] as f32);
    let far = |i: usize, j: usize| v.hole(i).zip(v.hole(j)).map_or(3.3, |(a, b)| a.abs_diff(b) as f32);
    // Empty stretches of a row, broken by cells: how many pieces it takes to fill it.
    let gaps = |r: u16| ((!r & 1023) & !((!r & 1023) << 1)).count_ones() as f32;
    let wait = |v: &View| (0..7).filter(|&p| v.may_come(p) && v.digs(p)).count() as f32 / (0..7).filter(|&p| v.may_come(p)).count() as f32;
    let all = (0..7).filter(|&p| v.digs(p)).count() as f32;
    let now = v.digs(v.hold) as u8 as f32;
    let next = v.hole(1).map_or(0., |b| h[b] as f32 - v.hole(0).map_or(0, |a| h[a]) as f32);
    let t = [
        v.cells() as f32, bump(&|d| d == 1), bump(&|d| d == 2), bump(&|d| d > 2), covered, over(0), over(1), over(2),
        far(0, 1), (far(0, 1) == 0.) as u8 as f32, (far(0, 1) == 1.) as u8 as f32, gaps(rows[0]), gaps(rows[1]), gaps(rows[2]),
        *h.iter().max().unwrap() as f32, 1. - wait(v), 7. - all, 1. - now, next.abs(), (v.hold == super::I) as u8 as f32, (v.hold == super::O) as u8 as f32,
        (v.hold == super::T) as u8 as f32, (v.hold == super::S || v.hold == super::Z) as u8 as f32, over(3), (over(0) > 0.) as u8 as f32, (over(1) > 0.) as u8 as f32,
    ];
    t.iter().enumerate().map(|(i, x)| k(i, C[i]) * x).sum()
}
