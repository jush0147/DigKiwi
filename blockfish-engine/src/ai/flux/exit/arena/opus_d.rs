//! Open league: opus_c together with two ideas of Neon's neon_short (af0cfc30): the cells still missing in the rows that
//! block a hole, and how clean a board a dig leaves behind. `core` is Neon's. Numbers in opus_d.txt.
use super::{View, I, O};

/// Where every group of numbers starts. The groups are named in `index`.
const SIZES: [usize; 42] = [7, 7, 18, 7, 7, 128, 100, 30, 16, 10, 24, 40, 7, 40, 11, 44, 256, 512, 1344, 448, 512, 512, 320, 320, 256, 100, 112, 175, 160, 112, 180, 128, 96, 16, 14, 32, 32, 48, 48, 112, 64, 8];
pub const N: usize = { let (mut n, mut i) = (0, 0); while i < SIZES.len() { n += SIZES[i]; i += 1 } n };
const TABLE: &[u8] = include_bytes!("opus_d.txt");
/// Rows for one step of a character. 'O' is zero.
const STEP: f32 = 0.02;

/// Neon's: covered cells, broken rows, narrow gaps and work above the first two holes, in rows.
fn core(v: &View) -> f32 {
    let r = v.rows();
    let mut above = [0u16; 7];
    for y in (0..6).rev() {
        above[y] = above[y + 1] | r[y]
    }
    let (mut below, mut sum) = (0u16, 0.);
    for y in 0..6 {
        let cave = !r[y] & 1023 & above[y + 1];
        let w = r[y] << 1 | 1 | 1 << 11;
        sum += 0.3861 * (cave != 0) as u8 as f32 + 0.0989 * (r[y] & below).count_ones() as f32 + 0.0926 * ((w ^ w >> 1) & 0x7ff).count_ones() as f32;
        if y < 3 {
            sum += 0.1552 * (!r[y] & 1023 & (r[y] << 1 | 1) & (r[y] >> 1 | 512)).count_ones() as f32
        }
        below |= cave
    }
    sum + 0.0431 * work(v, 0) as f32 + 0.0419 * work(v, 1) as f32 + 0.4097 * v.hole(0).map_or(true, |c| v.at(c, 0)) as u8 as f32
}
/// Neon's: cells missing in the rows that block a hole.
fn work(v: &View, i: usize) -> usize {
    let r = v.rows();
    v.hole(i).map_or(0, |c| (0..6).filter(|&y| v.at(c, y)).map(|y| 10 - r[y].count_ones() as usize).sum())
}

pub fn index(v: &View, each: &mut dyn FnMut(usize)) {
    let (mut group, mut base) = (0, 0);
    let mut next = |used: &mut dyn FnMut(&mut dyn FnMut(usize))| {
        used(&mut |i| { debug_assert!(i < SIZES[group]); each(base + i) });
        base += SIZES[group];
        group += 1
    };
    let r = v.rows();
    let h = v.heights();
    let c: [Option<usize>; 4] = std::array::from_fn(|i| v.hole(i));
    let over = |i: usize| c[i].map_or(6, |c| h[c]);
    let digs: [bool; 7] = std::array::from_fn(|p| v.digs(p));
    let come: [bool; 7] = std::array::from_fn(|p| v.may_come(p));
    let count = |f: &dyn Fn(usize) -> bool| (0..7).filter(|&p| f(p)).count();
    // A border of full cells on both sides: column x is bit x + 2.
    let wide: [usize; 6] = std::array::from_fn(|y| (r[y] as usize) << 2 | 3 << 12 | 3);
    let patch = |x: usize, y: usize, w: usize| (wide[y] >> x & ((1 << w) - 1)) | (wide[y + 1] >> x & ((1 << w) - 1)) << w;
    let runs = |y: usize| { let e = !r[y] & 1023; (e & !(e << 1)).count_ones() as usize };
    let mut under = [0u16; 6];
    let mut roof = 0;
    for y in (0..6).rev() {
        under[y] = roof & !r[y];
        roof |= r[y]
    }
    let covered = under.iter().map(|x| x.count_ones() as usize).sum::<usize>();
    let column = |c: usize| (0..5).map(|y| (v.at(c, y) as usize) << y).sum::<usize>();

    // Hold. Pieces to come that dig now. The chance to dig at once, by whether Hold does.
    next(&mut |f| f(v.hold));
    next(&mut |f| (0..7).filter(|&p| come[p] && digs[p]).for_each(f));
    next(&mut |f| f((count(&|p| come[p] && digs[p]) * 8 / count(&|p| come[p]).max(1)) * 2 + digs[v.hold] as usize));
    next(&mut |f| if digs[v.hold] { f(v.hold) });
    next(&mut |f| (0..7).filter(|&p| digs[p]).for_each(f));
    // Cells straight above each hole. Heights there together.
    next(&mut |f| (0..4).for_each(|i| if let Some(c) = c[i] { f(i * 32 + column(c)) }));
    next(&mut |f| f(over(0).min(3) * 25 + over(1).min(4) * 5 + over(2).min(4)));
    // Covered cells: how many, in which rows, in which columns.
    next(&mut |f| f(covered.min(5) * 5 + over(0).min(4)));
    next(&mut |f| (0..4).for_each(|y| f(y * 4 + (under[y].count_ones() as usize).min(3))));
    next(&mut |f| (0..10).filter(|c| under.iter().any(|u| u >> c & 1 != 0)).for_each(f));
    // Each row: empty stretches and cells. The whole: tallest column, cells, steps between columns.
    next(&mut |f| (0..4).for_each(|y| f(y * 6 + runs(y))));
    next(&mut |f| (0..4).for_each(|y| f(y * 10 + r[y].count_ones() as usize)));
    next(&mut |f| f(*h.iter().max().unwrap()));
    next(&mut |f| f((v.cells() as usize).min(39)));
    next(&mut |f| h.windows(2).for_each(|x| f((x[1] + 5 - x[0].min(x[1] + 5)).min(10))));
    // How far apart the holes are.
    next(&mut |f| [(0, 1), (1, 2), (2, 3), (0, 2)].iter().enumerate().for_each(|(k, &(i, j))| f(k * 11 + c[i].zip(c[j]).map_or(10, |(a, b)| a.abs_diff(b)))));
    // Three columns by two rows, anywhere. Four by two, anywhere, without the walls.
    next(&mut |f| (0..4).for_each(|y| (1..11).for_each(|x| f(y * 64 + patch(x, y, 3)))));
    next(&mut |f| (0..2).for_each(|y| (2..9).for_each(|x| f(y * 256 + patch(x, y, 4)))));
    // Hold with three by two around each hole. The same for every piece that may come.
    next(&mut |f| (0..3).for_each(|i| if let Some(c) = c[i] { f((i * 7 + v.hold) * 64 + patch(c + 1, 0, 3)) }));
    next(&mut |f| if let Some(c) = c[0] { (0..7).filter(|&p| come[p]).for_each(|p| f(p * 64 + patch(c + 1, 0, 3))) });
    // Three by three around the first two holes.
    for i in 0..2 {
        next(&mut |f| if let Some(c) = c[i] { f(patch(c + 1, 0, 3) | (wide[2] >> (c + 1) & 7) << 6) })
    }
    // Every column by its height and lowest cells, by the distance to the first and to the second hole.
    for i in 0..2 {
        next(&mut |f| if let Some(a) = c[i] { (0..10).for_each(|x| f((x + 10 - a) / 2 * 32 + h[x].min(3) * 8 + v.at(x, 0) as usize * 4 + v.at(x, 1) as usize * 2 + (c[1 - i] == Some(x)) as usize)) });
    }
    // Pairs: what lies above the first two holes, how far apart they are by what covers them, Hold by the heights there.
    next(&mut |f| if let (Some(a), Some(b)) = (c[0], c[1]) { f((column(a) & 15) * 16 + (column(b) & 15)) });
    next(&mut |f| if let (Some(a), Some(b)) = (c[0], c[1]) { f((a.abs_diff(b).min(4) * 4 + h[a].min(3)) * 5 + h[b].min(4)) });
    next(&mut |f| f((v.hold * 4 + over(0).min(3)) * 4 + over(1).min(3)));
    next(&mut |f| f((v.hold * 5 + runs(0).min(4)) * 5 + runs(1).min(4)));
    next(&mut |f| f((over(0).min(3) * 8 + count(&|p| come[p] && digs[p]) * 7 / count(&|p| come[p]).max(1)) * 5 + over(1).min(4)));
    // Holes that touch: the same column, neighbours or not, for three in a row, by Hold.
    next(&mut |f| if let (Some(a), Some(b), Some(d)) = (c[0], c[1], c[2]) { f((a.abs_diff(b).min(3) * 4 + b.abs_diff(d).min(3)) * 7 + v.hold) });
    // The bottom row and the next one: cells in each by empty stretches.
    next(&mut |f| (0..3).for_each(|y| f((y * 10 + r[y].count_ones() as usize) * 6 + runs(y))));
    // Neon's work, for each hole and for two at once. Cells on top of covered ones, rows with covered cells.
    let w: [usize; 4] = std::array::from_fn(|i| work(v, i));
    next(&mut |f| (0..4).for_each(|i| f(i * 32 + w[i].min(31))));
    next(&mut |f| { f((w[0] / 3).min(6) * 7 + (w[1] / 3).min(6)); f(49 + ((w[0] + w[1]) / 2).min(23)); f(73 + ((w[0] + w[1] + w[2]) / 3).min(22)) });
    let load = (0..5).map(|y| (r[y + 1..].iter().fold(0, |a, x| a | x) != 0) as usize * (0..10).filter(|&c| v.at(c, y) && (0..y).any(|z| !v.at(c, z))).count()).sum::<usize>();
    next(&mut |f| f(load.min(15)));
    next(&mut |f| f(under.iter().filter(|x| **x != 0).count() * 2 + (over(0) > 0) as usize));
    // Neon's one dig ahead: what is gained at best by Hold, and by the average piece to come, and the level left behind.
    let here = core(v);
    let after: [f32; 7] = std::array::from_fn(|p| {
        let mut best = f32::MAX;
        if digs[p] && (come[p] || p == v.hold) {
            v.digging(p, |w| best = best.min(core(&w) - 1.))
        }
        best
    });
    let hold = here.min(after[v.hold]);
    let bag = (0..7).filter(|&p| come[p]).map(|p| here.min(after[p])).sum::<f32>() / count(&|p| come[p]) as f32;
    let step = |x: f32, size: f32, most: usize| ((x / size) as usize).min(most);
    next(&mut |f| f(step(here - hold, 0.1, 31)));
    next(&mut |f| f(step(here - bag, 0.06, 31)));
    next(&mut |f| f(step(hold + 1., 0.12, 47)));
    next(&mut |f| f(step(bag + 1., 0.12, 47)));
    // Each piece to come by what it gains.
    next(&mut |f| (0..7).filter(|&p| come[p]).for_each(|p| f(p * 16 + step(here - here.min(after[p]), 0.15, 15))));
    next(&mut |f| f(step(here - hold, 0.25, 7) * 8 + step(here - bag, 0.2, 7)));
    next(&mut |f| f(come[O] as usize * 2 + come[I] as usize + 4 * (v.hold == I) as usize));
}

pub fn opus_d(v: &View) -> f32 {
    let mut sum = 0;
    index(v, &mut |i| sum += TABLE[i] as i32 - b'O' as i32);
    sum as f32 * STEP
}
