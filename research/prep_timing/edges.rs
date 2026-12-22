// Derived from ../visible_bridges/moves.rs. Allow ordinary clears on non-digs.
// Limit ordinary cells to rows 1..9 on lock, before line clears.
// Occupied rows just above the top garbage, represented bottom first.
// Relative y = 0 is that garbage row. We never enter a lower row.
use block_stacker::Ruleset;

use std::collections::{BTreeMap, BTreeSet};
type Cap = [u16; 9];
const FULL: u16 = 1023;
const KEYS: &[u8] = b"lr><2v";
const TYPES: &str = "IJLOSTZ";

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
struct Pos(i16, i16, i32);
struct Shape {
    spawn: (i16, i16),
    cells: [Vec<(i16, i16)>; 4],
    kicks: [[Vec<(i16, i16)>; 3]; 4],
}
impl Shape {
    fn new(r: &Ruleset, p: char) -> Self {
        let cells = std::array::from_fn(|a| {
            r.coords(p, a as i32)
                .map(|(y, x)| (y as i16, x as i16))
                .collect()
        });
        let kicks = std::array::from_fn(|a| {
            std::array::from_fn(|d| r.kicks(p, a as i32, a as i32 + [1, -1, 2][d]).collect())
        });
        Self {
            spawn: r.spawn(p),
            cells,
            kicks,
        }
    }
    fn ok(&self, b: &Cap, h: u8, Pos(y, x, r): Pos) -> bool {
        for &(dy, dx) in &self.cells[r as usize] {
            let yy = y + dy;
            let xx = x + dx;
            if yy < 0 || !(0..10).contains(&xx) {
                return false;
            }
            if yy == 0 && xx != h as i16 {
                return false;
            }
            if (1..=9).contains(&yy) && b[yy as usize - 1] & (1 << xx) != 0 {
                return false;
            }
        }
        true
    }
    fn drop(&self, b: &Cap, h: u8, mut u: Pos) -> Pos {
        while self.ok(b, h, Pos(u.0 - 1, u.1, u.2)) {
            u.0 -= 1;
        }
        u
    }
    fn apply(&self, b: &Cap, h: u8, Pos(y, x, r): Pos, k: usize) -> Option<Pos> {
        let v = match k {
            0 => Pos(y, x - 1, r),
            1 => Pos(y, x + 1, r),
            2..=4 => {
                let next = (r + [1, -1, 2][k - 2]).rem_euclid(4);
                return self.kicks[r as usize][k - 2]
                    .iter()
                    .map(|&(i, j)| Pos(y + i, x + j, next))
                    .find(|&w| self.ok(b, h, w));
            }
            5 => return Some(self.drop(b, h, Pos(y, x, r))),
            _ => unreachable!(),
        };
        self.ok(b, h, v).then_some(v)
    }
    fn moves(&self, b: &Cap, h: u8, g: usize, dig: bool) -> BTreeMap<Cap, String> {
        let mut out = BTreeMap::new();
        if dig && b[0] & (1 << h) != 0 {
            return out;
        }
        if dig {
            let fits = self.cells.iter().any(|cells| {
                let (low, x0) = *cells.iter().min().unwrap();
                if cells.iter().filter(|c| c.0 == low).count() != 1 {
                    return false;
                }
                cells.iter().all(|&(dy, dx)| {
                    let x = h as i16 + dx - x0;
                    (0..10).contains(&x)
                        && (dy == low || b[(dy - low - 1) as usize] & (1 << x) == 0)
                })
            });
            if !fits {
                return out;
            }
        }
        let start = Pos(self.spawn.0 + 1 - g as i16, self.spawn.1, 0);
        assert!(self.ok(b, h, start));
        let mut queue = vec![(start, String::new())];
        let mut seen = BTreeSet::from([start]);
        let mut locked = BTreeSet::new();
        let mut i = 0;
        while i < queue.len() {
            let (u, path) = queue[i].clone();
            i += 1;
            let end = self.drop(b, h, u);
            if locked.insert(end) {
                let coords = &self.cells[end.2 as usize];
                let dug = coords.iter().any(|(dy, _)| end.0 + dy == 0);
                if dug == dig && coords.iter().all(|&(dy, _)| end.0 + dy <= 9) {
                    let mut next = *b;
                    for &(dy, dx) in coords {
                        let y = end.0 + dy;
                        if y == 0 {
                            continue;
                        }
                        assert!((1..=9).contains(&y));
                        next[y as usize - 1] |= 1 << (end.1 + dx);
                    }
                    {
                        let mut clear = [0; 9];
                        let mut j = 0;
                        for v in next {
                            if v != FULL {
                                clear[j] = v;
                                j += 1;
                            }
                        }
                        out.entry(clear).or_insert_with(|| format!("{path}!"));
                    }
                }
            }
            for (k, &key) in KEYS.iter().enumerate() {
                if let Some(v) = self.apply(b, h, u, k) {
                    assert!(v.0 <= 40, "upper guard reached");
                    if seen.insert(v) {
                        let mut s = path.clone();
                        s.push(key as char);
                        queue.push((v, s));
                    }
                }
            }
        }
        out
    }
}
