//! Open league, after opus_c: its large patches gave way to pairs of small things. Numbers in opus_c.txt.
use super::View;

/// Where every group of numbers starts. The groups are named in `index`.
const SIZES: [usize; 31] = [7, 7, 18, 7, 7, 128, 100, 30, 16, 10, 24, 40, 7, 40, 11, 44, 256, 512, 1344, 448, 512, 512, 320, 320, 256, 100, 112, 175, 160, 112, 180];
pub const N: usize = { let (mut n, mut i) = (0, 0); while i < SIZES.len() { n += SIZES[i]; i += 1 } n };
const TABLE: &[u8] = include_bytes!("opus_c.txt");
/// Rows for one step of a character. 'O' is zero.
const STEP: f32 = 0.02;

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
}

pub fn opus_c(v: &View) -> f32 {
    let mut sum = 0;
    index(v, &mut |i| sum += TABLE[i] as i32 - b'O' as i32);
    sum as f32 * STEP
}
