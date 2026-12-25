//! Readable and short league. The words were picked from 189 by how much of the network's judgement they explain, best
//! first, and are written in that order: research/arena/opus/words.py.
use super::{k, View, I, O, S, Z};

/// Things to count on a board, each with its name.
struct Board {
    /// Rows: cells, and per column whether the left and the right neighbour is filled. Walls are.
    full: [u16; 6],
    left: [u16; 6],
    right: [u16; 6],
    h: [usize; 10],
}
impl Board {
    fn new(v: &View) -> Self {
        let full = v.rows();
        Self { full, left: full.map(|r| (r << 1 | 1) & 1023), right: full.map(|r| r >> 1 | 512), h: v.heights() }
    }
    /// Empty cells with nothing to the left and right but cells.
    fn slots(&self, y: usize) -> u16 {
        !self.full[y] & self.left[y] & self.right[y]
    }
    /// Empty stretches of two or more.
    fn openings(&self, y: usize) -> f32 {
        n(!self.full[y] & (self.left[y] ^ self.right[y])) / 2.
    }
    /// Cells in the lowest five rows of a column.
    fn above(&self, c: Option<usize>) -> f32 {
        c.map_or(0, |c| (0..5).filter(|&y| self.full[y] >> c & 1 != 0).count()) as f32
    }
    fn height(&self, c: Option<usize>) -> f32 {
        c.map_or(0, |c| self.h[c].min(5)) as f32
    }
}
fn n(x: u16) -> f32 {
    (x & 1023).count_ones() as f32
}
fn yes(x: bool) -> f32 {
    x as u8 as f32
}

/// Ten numbers.
pub fn opus_short(v: &View) -> f32 {
    let b = Board::new(v);
    let covered = (b.h.iter().sum::<usize>() as f32 - v.cells() as f32).min(5.);
    let (first, second) = (v.hole(0), v.hole(1));
    let rows = |f: &dyn Fn(usize) -> f32| (0..4).map(f).sum::<f32>();
    k(0, 0.26) * covered
        + k(1, -0.8) * yes(v.digs(v.hold))
        + k(2, 0.28) * b.height(first).max(b.height(second))
        + k(3, 0.25) * (*b.h.iter().max().unwrap() as f32 - 3.).max(0.)
        + k(4, 0.35) * rows(&|y| n(b.slots(y)))
        + k(5, 0.2) * rows(&|y| b.openings(y))
        + k(6, 0.24) * yes([O, S, Z].contains(&v.hold))
        + k(7, 0.5) * b.above(first)
        + k(8, -0.3) * b.height(first)
        + k(9, 0.35) * yes(covered > 0.)
}

/// Thirty-six numbers.
pub fn opus_words(v: &View) -> f32 {
    let b = Board::new(v);
    let covered = (b.h.iter().sum::<usize>() as f32 - v.cells() as f32).min(5.);
    let c: [Option<usize>; 4] = std::array::from_fn(|i| v.hole(i));
    let rows = |f: &dyn Fn(usize) -> f32| (0..4).map(f).sum::<f32>();
    let deep = |f: &dyn Fn(usize) -> f32| (0..4).map(|y| f(y) / (1 + y) as f32).sum::<f32>();
    let up = |y: usize| b.full[y + 1];
    let apart = |i: usize, j: usize, d: usize| yes(c[i].zip(c[j]).map_or(false, |(a, b)| a.abs_diff(b) == d));
    let over = |i: usize, most: usize| c[i].map_or(most, |c| b.h[c].min(most)) as f32;
    let hold = yes(v.digs(v.hold));
    let digs: [bool; 7] = std::array::from_fn(|p| v.digs(p));
    let come = (0..7).filter(|&p| v.may_come(p)).count() as f32;
    let chance = (0..7).filter(|&p| v.may_come(p) && digs[p]).count() as f32 / come;
    let words = [
        covered,
        hold,
        over(0, 3).max(over(1, 4)),
        (*b.h.iter().max().unwrap() as f32 - 3.).max(0.),
        rows(&|y| n(b.slots(y))),
        yes([O, S, Z].contains(&v.hold)),
        b.above(c[0]),
        b.height(c[0]),
        rows(&|y| b.openings(y)),
        yes(covered > 0.),
        b.height(c[2]).powi(2),
        // Two cells side by side with nothing on them.
        rows(&|y| n(b.full[y] & b.right[y] & !up(y) & !b.right[y + 1])),
        // Empty cells below the top of the column above the second hole.
        b.height(c[1]) - b.above(c[1]),
        yes(n(b.full[1]) >= 8.),
        apart(0, 1, 1),
        n(b.full[2]),
        // Empty right below a cell.
        deep(&|y| n(!b.full[y] & up(y))),
        // Slots without a roof.
        rows(&|y| n(b.slots(y) & !up(y))),
        yes(chance == 0. && hold == 0.),
        digs.iter().filter(|x| **x).count() as f32,
        yes(n(b.full[3]) == 0.),
        n(b.slots(0)),
        b.height(c[3]).powi(2),
        yes(v.hold == O),
        apart(0, 2, 0),
        b.above(c[2]),
        n(b.full[3]),
        apart(1, 2, 1),
        chance * (1. - hold),
        yes(v.hold == I && over(0, 3) == 0.),
        n(b.full[1]),
        // Wide empty floor.
        n(!b.full[0] & !b.left[0] & !b.right[0] & !up(0)),
        yes(n(b.full[0]) >= 8.),
        // Slots two deep.
        deep(&|y| n(b.slots(y) & b.slots(y + 1))),
        apart(0, 2, 1),
        (b.height(c[1]) - 1.).max(0.),
    ];
    const C: [f32; 36] = [
        0.2577, -0.7501, 0.2915, 0.2668, 0.3536, 0.2390, 0.5086, -0.3104, 0.1270, 0.3726, 0.0109, -0.0653, -0.2966, -0.2233, 0.1589, -0.0399, -0.1624, -0.1030,
        0.1410, 0.1000, 0.2854, 0.0697, 0.0082, 0.1289, 0.1119, 0.0719, 0.0509, 0.1024, -0.6677, 0.1210, -0.0276, -0.0418, -0.0688, -0.0740, 0.0764, 0.0308,
    ];
    words.iter().enumerate().map(|(i, x)| k(i, C[i]) * x).sum()
}
