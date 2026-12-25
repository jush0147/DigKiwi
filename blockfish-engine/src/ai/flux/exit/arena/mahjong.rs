//! Mahjong counts how many tiles are still missing and how many different tiles would help. Here: which pieces dig the
//! next row at once, and with how many pieces the row after it can go on.
use super::{k, View};

/// The chance that Hold or the next unseen piece digs the top garbage row.
fn waits(v: &View) -> f32 {
    if v.digs(v.hold) {
        return 1.;
    }
    let come = (0..7).filter(|&p| v.may_come(p));
    come.clone().filter(|&p| v.digs(p)).count() as f32 / come.count() as f32
}

pub fn mahjong(v: &View) -> f32 {
    let h = v.heights();
    let covered = h.iter().sum::<usize>() as f32 - v.cells() as f32;
    let bumps: usize = h.windows(2).map(|x| x[0].abs_diff(x[1])).sum();
    let first = waits(v);
    // For every piece that digs: the best wait for the second row that it can leave behind.
    let (mut second, mut n) = (0., 0.);
    for p in 0..7 {
        let mut best: Option<f32> = None;
        v.digging(p, |w| best = Some(best.unwrap_or(0.).max(waits(&w))));
        second += best.unwrap_or(0.);
        n += best.is_some() as u8 as f32
    }
    let second = second / f32::max(n, 1.);
    k(0, 0.005) * v.cells() as f32 + k(1, 0.31) * covered + k(2, 0.11) * bumps as f32 + k(3, 0.94) * (1. - first) + k(4, -0.04) * (7. - n) + k(5, 0.58) * (1. - second)
}
