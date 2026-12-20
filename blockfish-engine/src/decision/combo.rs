//! Combo negative proofs from codex/bag-cap-bound (aec483eb, review 5e4c425e).
//! Only the two production relaxations. No future draws, hidden cells or RNG.
//! See deploy/BOUND.md for the invariants.
use super::Observation;
use crate::ai::fast::{color_to_idx, FastShapeTable};
use std::sync::OnceLock;

mod fragments;

const HORIZON: usize = 14;
const NODE_LIMIT: usize = 8192;
const O: u8 = 1;
const ALL: u8 = 127;
const ROW: u16 = 1023;
// At most nine garbage rows. The bottom eleven cap rows therefore
// stay visible even when garbage is replenished below them.
const K: usize = 11;

fn index(c: char) -> u8 {
    "IOTSZJL".find(c).expect("validated tetromino") as u8
}

#[derive(Clone, Copy)]
struct Cap {
    rows: [u16; K],
    len: usize,
}

impl Cap {
    fn new(obs: &Observation) -> Self {
        let g = obs.garbage_rows as usize;
        let mut rows = [0; K];
        rows.copy_from_slice(&obs.rows[g..g + K]);
        Self { rows, len: K }
    }

    // Rows above len are arbitrary, never assumed empty. A cap clear reduces len.
    fn put(mut self, m: &[u16], y: usize) -> Option<Self> {
        let mut clear = false;
        for (r, &mask) in self.rows[y..self.len].iter_mut().zip(m) {
            if *r & mask != 0 {
                return None;
            }
            *r |= mask;
            clear |= *r == ROW;
        }
        if clear {
            let mut dst = y;
            for i in y..self.len {
                if self.rows[i] != ROW {
                    self.rows[dst] = self.rows[i];
                    dst += 1;
                }
            }
            self.rows[dst..self.len].fill(0);
            self.len = dst;
        }
        Some(self)
    }

    fn prep(self, mask: &[u16; 4], y: usize, hole: u16) -> Option<Self> {
        // Ignore support outside the projection. Any unknown contact might support.
        let below = if y == 0 { ROW ^ hole } else { self.rows[y - 1] };
        let supported = below & mask[0] != 0
            || (1..4)
                .any(|i| mask[i] != 0 && (y + i > self.len || self.rows[y + i - 1] & mask[i] != 0));
        if !supported {
            return None;
        }
        self.put(mask, y)
    }
}

#[derive(Default)]
struct Tables {
    digs: [[Vec<[u16; 3]>; 10]; 7],
    preps: [Vec<[u16; 4]>; 7],
    cuts: fragments::Cuts,
}

impl Tables {
    fn new() -> Self {
        let shapes = FastShapeTable::jstris_180();
        let mut t = Tables::default();
        for (p, shape) in shapes.shapes.iter().enumerate() {
            assert_eq!(color_to_idx(shape.color), p);
            assert_eq!(index(shape.color.as_char()) as usize, p);
            for o in &shape.orients {
                for x in 0..=10 - o.mat_cols {
                    let m = o.row_masks.map(|r| r << x);
                    if t.preps[p].contains(&m) {
                        continue;
                    }
                    t.preps[p].push(m);
                    if m[0].count_ones() == 1 {
                        let h = m[0].trailing_zeros() as usize;
                        t.digs[p][h].push([m[1], m[2], m[3]]);
                    }
                }
            }
        }
        assert_eq!(t.digs.each_ref().map(|d| d[4].len()), [1, 0, 3, 1, 1, 2, 2]);
        t.cuts = fragments::Cuts::new(&t.preps);
        t
    }
}

// Private entry after observation validation. Count supply before clamping it
// to the lock budget: the unused carry can itself be a non-O.
pub(super) fn excludes(obs: &Observation, mask: u8, budget: usize, non_o: usize) -> bool {
    let remaining = usize::from(obs.remaining);
    let upper = non_o.min(budget);
    if upper < remaining || upper - remaining > 2 {
        return false;
    }
    static TABLES: OnceLock<Tables> = OnceLock::new();
    let tables = TABLES.get_or_init(Tables::new);
    let mut known = [0u8; 7];
    let n = 6 + usize::from(obs.hold.is_some());
    for (slot, c) in known
        .iter_mut()
        .zip(obs.hold.into_iter().chain(obs.queue()))
    {
        *slot = index(c);
    }
    // Empty Hold: pair Current with Next1. Playing Current leaves Next1 as
    // the next carry. Non-empty Hold: pair Hold with Current instead.
    let state = State {
        cap: Cap::new(obs),
        carry: known[0],
        mask,
        depth: 0,
        dug: 0,
        spare: non_o - remaining,
        stock: Default::default(),
    };
    // Fresh work budget per relaxation. A limit is never a negative proof.
    [true, false].iter().any(|&delayed| {
        let mut query = Query {
            tables,
            obs,
            delayed,
            known: &known[..n],
            budget,
            nodes: 0,
        };
        matches!(query.possible(state), Ok(false))
    })
}

fn hole(obs: &Observation, dug: usize) -> usize {
    (ROW ^ obs.rows[obs.garbage_rows as usize - 1 - dug]).trailing_zeros() as usize
}

#[derive(Clone, Copy)]
struct State {
    cap: Cap,
    carry: u8,
    mask: u8,
    depth: usize,
    dug: usize,
    spare: usize,
    stock: fragments::Stock,
}

struct Query<'a> {
    tables: &'a Tables,
    obs: &'a Observation,
    delayed: bool,
    known: &'a [u8],
    budget: usize,
    nodes: usize,
}

impl Query<'_> {
    // Existential relaxation. A single surviving path OR exhaustion forbids stopping.
    fn possible(&mut self, s: State) -> Result<bool, ()> {
        if s.dug == self.obs.garbage_rows as usize || s.depth >= HORIZON || s.cap.len < 3 {
            return Ok(true);
        }
        if self.nodes >= NODE_LIMIT {
            return Err(());
        }
        self.nodes += 1;
        if let Some(&draw) = self.known.get(s.depth + 1) {
            return self.pair(s, draw);
        }
        // At most one partial bag is cut short at the right budget boundary.
        // Revealing O in that part loses one optimistic non-O.
        let partial = self.budget - s.depth < s.mask.count_ones() as usize;
        let mut choices = s.mask;
        while choices != 0 {
            let draw = choices.trailing_zeros() as u8;
            choices &= choices - 1;
            let extra_o = usize::from(partial && draw == O);
            if extra_o > s.spare {
                continue;
            }
            let rem = s.mask & !(1 << draw);
            let next = State {
                mask: if rem == 0 { ALL } else { rem },
                spare: s.spare - extra_o,
                ..s
            };
            if self.pair(next, draw)? {
                return Ok(true);
            }
        }
        Ok(false)
    }

    fn pair(&mut self, s: State, draw: u8) -> Result<bool, ()> {
        let h = hole(self.obs, s.dug);
        let choices = [(s.carry, draw), (draw, s.carry)];
        let choices = &choices[..if s.carry == draw { 1 } else { 2 }];
        for &(p, carry) in choices {
            let pieces = &self.tables.digs[p as usize][h];
            for m in pieces {
                let dig = State {
                    depth: s.depth + 1,
                    dug: s.dug + 1,
                    carry,
                    ..s
                };
                if self.delayed {
                    if self.fit(dig, m, 0)? {
                        return Ok(true);
                    }
                } else if let Some(cap) = s.cap.put(m, 0) {
                    if self.possible(State { cap, ..dig })? {
                        return Ok(true);
                    }
                }
            }
        }

        // A preparation consumes one lock and, only for non-O, one spare token.
        if self.budget - s.depth == self.obs.remaining as usize - s.dug {
            return Ok(false);
        }
        for &(p, carry) in choices {
            let cost = usize::from(p != O);
            if cost > s.spare {
                continue;
            }
            let base = State {
                depth: s.depth + 1,
                carry,
                spare: s.spare - cost,
                ..s
            };
            if self.delayed {
                let Some(stock) = s.stock.push(p) else {
                    return Ok(true);
                };
                if self.possible(State { stock, ..base })? {
                    return Ok(true);
                }
                continue;
            }
            // Covers placement entirely above the known rows. It can neither
            // fill nor sift any row within our projection.
            if self.possible(base)? {
                return Ok(true);
            }
            for y in 0..s.cap.len {
                for m in &self.tables.preps[p as usize] {
                    if let Some(cap) = s.cap.prep(m, y, 1 << h) {
                        if self.possible(State { cap, ..base })? {
                            return Ok(true);
                        }
                    }
                }
            }
        }
        Ok(false)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn carry_matches_empty_and_filled_hold_for_every_small_word() {
        use std::collections::BTreeSet;
        fn legal(q: &[u8], h: Option<u8>, n: usize, word: u32, out: &mut BTreeSet<u32>) {
            if n == 0 {
                out.insert(word);
                return;
            }
            legal(&q[1..], h, n - 1, word * 4 + q[0] as u32, out);
            let (p, step) = if let Some(p) = h { (p, 1) } else { (q[1], 2) };
            legal(&q[step..], Some(q[0]), n - 1, word * 4 + p as u32, out);
        }
        fn pair(q: &[u8], carry: u8, word: u32, out: &mut BTreeSet<u32>) {
            if q.is_empty() {
                out.insert(word);
                return;
            }
            for (p, h) in [(carry, q[0]), (q[0], carry)] {
                pair(&q[1..], h, word * 4 + p as u32, out);
            }
        }
        for mut id in 0..3usize.pow(7) {
            let mut q = [0; 7];
            for p in &mut q {
                *p = (id % 3) as u8;
                id /= 3;
            }
            for n in 1..=6 {
                let mut expect = BTreeSet::new();
                pair(&q[1..=n], q[0], 0, &mut expect);
                for (start, held) in [(0, None), (1, Some(q[0]))] {
                    let mut paths = BTreeSet::new();
                    legal(&q[start..=n], held, n, 0, &mut paths);
                    assert_eq!(paths, expect);
                }
            }
        }
    }

    #[test]
    fn cap_sifts_simultaneously_and_forgets_top_rows() {
        let mut cap = Cap {
            rows: [0; K],
            len: K,
        };
        cap.rows[0] = 1022;
        cap.rows[1] = 1020;
        cap.rows[2] = 2;
        assert!(cap.put(&[2], 0).is_none());
        let b = cap.put(&[1, 3, 1], 0).unwrap();
        assert_eq!(b.len, K - 2);
        assert_eq!(b.rows[0], 3);
        // Unknown cells can support a piece crossing the upper projection boundary.
        assert!(b.prep(&[1, 1, 1, 1], b.len - 1, 1).is_some());
    }

    #[test]
    fn every_horizontal_slice_order_is_represented() {
        let t = Tables::new();
        t.cuts.audit_all_orders(&t.preps);
    }
}
