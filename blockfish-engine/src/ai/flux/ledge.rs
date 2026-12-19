//! Expand temporary positions above the search cap. The persistent beam, its
//! keys, the move encoding and its legal first-action check remain unchanged.
use super::*;

// Normalized bottom y is encoded at bit (y+1)*10+x, including y=-1 for digs.
// The highest resting bottom is 6. A kick can move a normalized bottom by
// at most four rows for the pinned shapes, checked below.
const COLUMN: u128 = ((1u128 << 110) - 1) / 1023;

impl Piece {
    #[inline]
    pub(super) fn traverse(&self, a: u64, compact: [u64; 4]) -> [u64; 4] {
        let mut valid = [0u128; 4];
        let mut rest = [0u128; 4];
        let mut drops = [0u128; 4];
        for (i, shape) in self.forms.iter().enumerate() {
            let [u, v, w, z] = shape.shifts;
            let collision = (a >> u) | (a >> v) | (a >> w) | (a >> z);
            let open = ((shape.range & ROW) as u128 * COLUMN) & !(collision as u128);
            valid[i] = (open << 10) | (compact[i] & ROW) as u128;
            rest[i] = valid[i] & !(valid[i] << 10);
            let roof = collision | (collision >> 10);
            let roof = roof | (roof >> 20);
            let roof = roof | (roof >> 20);
            drops[i] = rest[i] & !(roof as u128);
        }
        let mut front = self.ind.map(|i| drops[i]);
        let mut seen = front;
        let mut found = drops;
        loop {
            let mut next = [0u128; 4];
            for r in 0..4 {
                let src = front[r];
                if src == 0 {
                    continue;
                }
                next[r] |= ((src & !(COLUMN * 512)) << 1) | ((src & !COLUMN) >> 1);
                for turn in &self.turns[r] {
                    let target = valid[self.ind[turn.to]];
                    let mut left = src;
                    for shift in &turn.delta[..turn.n] {
                        // Map targets back to sources. A high kick consumes
                        // its source even if its final landing must be pruned.
                        let d = shift.offset;
                        let back = if d >= 0 { target >> d } else { target << -d };
                        let columns = (shift.columns & ROW) as u128 * COLUMN;
                        let sources = left & columns & back;
                        next[turn.to] |= if d >= 0 { sources << d } else { sources >> -d };
                        left ^= sources;
                        if left == 0 {
                            break;
                        }
                    }
                }
            }
            let mut changed = 0;
            for r in 0..4 {
                let i = self.ind[r];
                let mut moved = next[r] & valid[i];
                let mut fall = moved & !rest[i];
                while fall != 0 {
                    fall >>= 10;
                    moved |= fall;
                    fall &= !rest[i];
                }
                let add = moved & rest[i] & !seen[r];
                seen[r] |= add;
                front[r] = add;
                changed |= add;
                found[i] |= add;
            }
            if changed == 0 {
                break;
            }
        }
        std::array::from_fn(|i| found[i] as u64 & compact[i])
    }
}

#[cfg(feature = "ledge-audit")]
pub struct LandingAudit(Search);
#[cfg(feature = "ledge-audit")]
impl LandingAudit {
    pub fn new(fst: &FastShapeTable) -> Self {
        let s = Search::new(fst);
        for p in &s.shapes {
            for turns in &p.turns {
                for turn in turns {
                    for k in &turn.delta[..turn.n] {
                        assert!(k.offset.abs() <= 44);
                    }
                }
            }
        }
        Self(s)
    }
    pub fn compare(&self, piece: usize, cap: u64, hole: u64) -> [[u64; 4]; 2] {
        let p = &self.0.shapes[piece];
        [
            p.reachable::<false>(cap, hole),
            p.reachable::<true>(cap, hole),
        ]
    }
}
