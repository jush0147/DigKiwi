//! First part of the learned correction to the Flux score of a board, from the self-play of study #113.
//! Thirty table lookups: rows by hole, windows around the holes, and a few counts.
use super::*;

const NONE: usize = 10;
/// Five columns by three rows.
const WIN: usize = 1 << 15;
const TABLES: [usize; 24] = [
    1024 * 11, 1024 * 11, 1024 * 11, 1024 * 11, 1024 * 11, 1024 * 11, // rows by hole
    WIN * 11, WIN * 11, WIN * 11, // 5x3 patch above each of three holes
    7 << 16, // 4x4 windows, seven positions
    1024 * 11, 1024 * 11, // two rows, left and right half
    7 * 512 * 11, 7 * 512 * 11, // hand by 3x3 patch
    7 * 128 * 16, // hand, unseen bag, covered holes
    64 * 16, 1331 * 16, // cells and hole order by covered holes
    7 * 1024, 7 * 1024, // hand by row
    128 * 512, // unseen bag by 3x3 patch
    64 * 200, // cells by enclosed gaps and transitions
    1024 * 11, 1024 * 11, // rows by third and fourth hole
    64 * 128, // unseen bag by cells
];
const SIZE: usize = {
    let (mut n, mut i) = (0, 0);
    while i < TABLES.len() {
        n += TABLES[i];
        i += 1
    }
    n
};
static WEIGHTS: &[u8; 4 * SIZE] = include_bytes!("leaf.bin");

pub(super) struct Leaf(Box<[f32]>);
impl Leaf {
    pub fn new() -> Self {
        Self(WEIGHTS.chunks_exact(4).map(|b| f32::from_le_bytes([b[0], b[1], b[2], b[3]])).collect())
    }
    /// Rows to add to the cost of a board. `bag` holds the pieces not seen yet.
    #[inline(always)]
    pub fn value(&self, a: u64, hand: u8, bag: u8, h: &[u64]) -> f32 {
        let mut s = 0.;
        Self::index(a, hand, bag, h, |i| s += self.0[i]);
        s
    }
    #[inline(always)]
    fn index(a: u64, hand: u8, bag: u8, h: &[u64], mut emit: impl FnMut(usize)) {
        let col = |i: usize| match h.get(i) {
            Some(&x) if x != 0 => x.trailing_zeros() as usize,
            _ => NONE,
        };
        let c = [col(0), col(1), col(2), col(3)];
        let row = |i: u32| ((a >> (10 * i)) & ROW) as usize;
        let (r0, r1, r2) = (row(0), row(1), row(2));
        let (hand, bag) = (hand as usize, bag as usize);
        let cells = a.count_ones() as usize;
        let any = r0 | r1 | r2 | row(3) | row(4) | row(5);
        let mut covered = 0;
        for i in 0..4 {
            if c[i] < NONE && any >> c[i] & 1 != 0 {
                covered |= 1 << i
            }
        }
        // Walls count as filled. An unknown hole has an empty patch.
        let wall = |r: usize| r << 2 | 0x7003;
        let (w0, w1, w2) = (wall(r0), wall(r1), wall(r2));
        let five = |i: usize| {
            if c[i] == NONE { return 0 }
            (w0 >> c[i] & 31) | (w1 >> c[i] & 31) << 5 | (w2 >> c[i] & 31) << 10
        };
        let three = |i: usize| {
            if c[i] == NONE { return 0 }
            let s = c[i] + 1;
            (w0 >> s & 7) | (w1 >> s & 7) << 3 | (w2 >> s & 7) << 6
        };
        let mut t = 0;
        let mut base = 0;
        let mut put = |i: usize, last: bool| {
            debug_assert!(i < TABLES[t]);
            emit(base + i);
            if last {
                base += TABLES[t];
                t += 1
            }
        };
        put(r0 * 11 + c[0], true);
        put(r0 * 11 + c[1], true);
        put(r1 * 11 + c[0], true);
        put(r1 * 11 + c[1], true);
        put(r0 * 11 + c[2], true);
        put(r2 * 11 + c[0], true);
        for i in 0..3 {
            put(five(i) * 11 + c[i], true);
        }
        for x in 0..7 {
            let f = |r: u32| (a >> (10 * r + x)) as usize & 15;
            put((x as usize) << 16 | f(0) | f(1) << 4 | f(2) << 8 | f(3) << 12, x == 6);
        }
        put((r0 & 31 | (r1 & 31) << 5) * 11 + c[0], true);
        put((r0 >> 5 | (r1 >> 5) << 5) * 11 + c[0], true);
        put((hand * 512 + three(0)) * 11 + c[0], true);
        put((hand * 512 + three(1)) * 11 + c[1], true);
        put((hand * 128 + bag) * 16 + covered, true);
        put(cells * 16 + covered, true);
        put(((c[0] * 11 + c[1]) * 11 + c[2]) * 16 + covered, true);
        put(hand * 1024 + r0, true);
        put(hand * 1024 + r1, true);
        put(bag * 512 + three(0), true);
        let p = a | a >> 10;
        let p = p | p >> 20;
        let p = p | p >> 20;
        let gaps = (p ^ a).count_ones().min(9) as usize;
        let turns = ((a ^ a >> 1) & (COL * 511)).count_ones().min(19) as usize;
        put(cells * 200 + gaps * 20 + turns, true);
        put(r1 * 11 + c[2], true);
        put(r0 * 11 + c[3], true);
        put(bag * 64 + cells, true);
        debug_assert_eq!(t, TABLES.len());
    }
}
