//! Two starting points that everything else should beat.
use super::{k, View};

/// Nothing at all: the search alone.
pub fn zero(_: &View) -> f32 {
    0.
}

/// The usual advice: stay low, stay flat, cover nothing, keep the next hole open.
pub fn plain(v: &View) -> f32 {
    let h = v.heights();
    let bumps: usize = h.windows(2).map(|x| x[0].abs_diff(x[1])).sum();
    let covered = h.iter().sum::<usize>() as f32 - v.cells() as f32;
    let above = v.hole(0).map_or(0, |c| h[c]);
    k(0, 0.01) * v.cells() as f32 + k(1, 0.164) * bumps as f32 + k(2, 0.9) * covered + k(3, 0.56) * above as f32
}
