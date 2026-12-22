//! A five-column cheese race small enough to solve exactly.
//! Hold, a preview, a bag of four pieces and the next holes are all public.
use std::collections::HashMap;

pub const W: usize = 5;
pub const H: usize = 3;
pub const P: usize = 4;
const FULL: u64 = (1 << W) - 1;

/// Cells of every rotation, as (x, y) from the lower left corner.
fn rotations(cells: &[(i32, i32)]) -> Vec<Vec<(i32, i32)>> {
    let mut out: Vec<Vec<(i32, i32)>> = vec![];
    let mut c = cells.to_vec();
    for _ in 0..4 {
        let (mx, my) = (c.iter().map(|p| p.0).min().unwrap(), c.iter().map(|p| p.1).min().unwrap());
        let mut n: Vec<_> = c.iter().map(|p| (p.0 - mx, p.1 - my)).collect();
        n.sort();
        out.push(n);
        c = c.iter().map(|p| (p.1, -p.0)).collect();
    }
    out
}

pub fn pieces(set: &str) -> Vec<Vec<(i32, i32)>> {
    set.chars().map(|c| match c {
        'i' => vec![(0, 0), (0, 1)],
        'I' => vec![(0, 0), (0, 1), (0, 2)],
        'V' => vec![(0, 0), (1, 0), (0, 1)],
        'O' => vec![(0, 0), (1, 0), (0, 1), (1, 1)],
        'T' => vec![(0, 0), (1, 0), (2, 0), (1, 1)],
        'S' => vec![(0, 0), (1, 0), (1, 1), (2, 1)],
        'Z' => vec![(1, 0), (2, 0), (0, 1), (1, 1)],
        'L' => vec![(0, 0), (1, 0), (2, 0), (2, 1)],
        'J' => vec![(0, 0), (1, 0), (2, 0), (0, 1)],
        _ => panic!("piece"),
    }).collect()
}

/// Public order of pieces: Current and previews, then the unseen part of the bag.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
pub struct Queue {
    pub line: [u8; 4],
    pub bag: u8,
}

pub struct Game {
    pub caps: Vec<u32>,
    pub id: HashMap<u32, u32>,
    /// Distinct results of one lock, per cap, hole and piece: (cap, dug a row).
    pub moves: Vec<Vec<(u32, bool)>>,
    /// Window length: Current plus previews.
    pub m: usize,
    pub k: usize,
    /// Windows of m pieces and of m - 1 pieces.
    pub full: Vec<Queue>,
    pub post: Vec<Queue>,
    /// Post index after Current leaves, and full index after a piece arrives.
    pub drop: Vec<u32>,
    pub draw: Vec<Vec<(u8, u32)>>,
    /// Hole sequences of length k and k - 1.
    pub holes: Vec<Vec<u8>>,
    pub tails: Vec<Vec<u8>>,
    pub tail: Vec<u32>,
    pub fill: Vec<Vec<u32>>,
}

pub fn locks(cap: u32, hole: usize, rots: &[Vec<(i32, i32)>]) -> Vec<(u32, bool)> {
    let board = (cap as u64) << W | (FULL & !(1 << hole));
    let top = H as i32 + 2;
    let mask = |r: usize, x: i32, y: i32| -> Option<u64> {
        let mut b = 0u64;
        for &(cx, cy) in &rots[r] {
            let (x, y) = (x + cx, y + cy);
            if x < 0 || x >= W as i32 || y < 0 {
                return None;
            }
            b |= 1 << (y as usize * W + x as usize);
        }
        (b & board == 0).then_some(b)
    };
    let mut seen = std::collections::HashSet::new();
    let mut todo = vec![];
    for r in 0..rots.len() {
        for x in 0..W as i32 {
            if mask(r, x, top).is_some() && seen.insert((r, x, top)) {
                todo.push((r, x, top))
            }
        }
    }
    let mut out: Vec<(u32, bool)> = vec![];
    while let Some((r, x, y)) = todo.pop() {
        for (r2, x2, y2) in [(r, x - 1, y), (r, x + 1, y), (r, x, y - 1), ((r + 1) % 4, x, y), ((r + 3) % 4, x, y)] {
            if mask(r2, x2, y2).is_some() && seen.insert((r2, x2, y2)) {
                todo.push((r2, x2, y2))
            }
        }
        if mask(r, x, y - 1).is_some() {
            continue;
        }
        let b = board | mask(r, x, y).unwrap();
        let dug = b & FULL == FULL;
        let (mut next, mut n) = (0u64, 0);
        for i in 1..12 {
            let row = b >> (i * W) & FULL;
            if row != FULL && row != 0 {
                next |= row << (n * W);
            }
            if row != FULL {
                n += 1
            }
        }
        if next >> (H * W) == 0 && !out.contains(&(next as u32, dug)) {
            out.push((next as u32, dug))
        }
    }
    out.sort();
    out
}

fn windows(m: usize) -> Vec<Queue> {
    // Every window of m draws that a stream of shuffled bags can show.
    let mut out = vec![];
    fn grow(q: Queue, n: usize, m: usize, out: &mut Vec<Queue>) {
        if n == m {
            if !out.contains(&q) {
                out.push(q)
            }
            return;
        }
        for p in 0..P {
            if q.bag >> p & 1 != 0 {
                let mut r = q;
                r.line[n] = p as u8;
                r.bag ^= 1 << p;
                if r.bag == 0 {
                    r.bag = (1 << P) - 1
                }
                grow(r, n + 1, m, out)
            }
        }
    }
    for bag in 1..1u8 << P {
        grow(Queue { line: [9; 4], bag }, 0, m, &mut out)
    }
    out.sort_by_key(|q| (q.line, q.bag));
    out
}

fn sequences(n: usize) -> Vec<Vec<u8>> {
    let mut out = vec![vec![]];
    for _ in 0..n {
        out = out.iter().flat_map(|s: &Vec<u8>| (0..W as u8).filter(|h| s.last() != Some(h)).map(|h| [&s[..], &[h]].concat()).collect::<Vec<_>>()).collect();
    }
    out
}

impl Game {
    pub fn new(set: &str, m: usize, k: usize) -> Self {
        let rots: Vec<_> = pieces(set).iter().map(|p| rotations(p)).collect();
        assert_eq!(rots.len(), P);
        let (mut caps, mut id, mut moves) = (vec![0u32], HashMap::from([(0u32, 0u32)]), vec![]);
        let mut i = 0;
        while i < caps.len() {
            for h in 0..W {
                for r in &rots {
                    let v = locks(caps[i], h, r).into_iter().map(|(c, d)| {
                        let j = *id.entry(c).or_insert_with(|| {
                            caps.push(c);
                            caps.len() as u32 - 1
                        });
                        (j, d)
                    }).collect();
                    moves.push(v)
                }
            }
            i += 1
        }
        let (full, post) = (windows(m), windows(m - 1));
        let find = |set: &[Queue], q: Queue| set.iter().position(|x| *x == q).unwrap() as u32;
        let drop = full.iter().map(|q| {
            let mut r = *q;
            r.line.rotate_left(1);
            r.line[3] = 9;
            find(&post, r)
        }).collect();
        let draw = post.iter().map(|q| (0..P as u8).filter(|p| q.bag >> p & 1 != 0).map(|p| {
            let mut r = *q;
            r.line[m - 1] = p;
            r.bag ^= 1 << p;
            if r.bag == 0 {
                r.bag = (1 << P) - 1
            }
            (p, find(&full, r))
        }).collect()).collect();
        let (holes, tails) = (sequences(k), sequences(k - 1));
        let tail = holes.iter().map(|h| tails.iter().position(|t| t[..] == h[1..]).unwrap() as u32).collect();
        let fill = tails.iter().map(|t| (0..holes.len() as u32).filter(|&i| holes[i as usize][..k - 1] == t[..]).collect()).collect();
        Self { caps, id, moves, m, k, full, post, drop, draw, holes, tails, tail, fill }
    }
    #[inline(always)]
    pub fn at(&self, cap: usize, hole: usize, piece: usize) -> &[(u32, bool)] {
        &self.moves[(cap * W + hole) * P + piece]
    }
}
