//! Finite cheese scorer. No spatial model or inherited feature transforms.
use super::fast::FastBoard;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, serde::Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Preview {
    #[default]
    Legacy,
    Sorted,
    Ordered,
}

impl Preview {
    // The first unconsumed piece becomes current. Never invent padding or
    // look past five unconsumed entries in the supplied search branch.
    pub fn encode(self, held: bool, queue: &[u8], mut emit: impl FnMut(usize)) {
        if self == Self::Legacy {
            return;
        }
        let n = queue.len().min(5);
        let mut pieces = [0; 5];
        pieces[..n].copy_from_slice(&queue[..n]);
        if self == Self::Sorted {
            pieces[..n].sort_unstable();
        }
        emit(1952 + usize::from(held));
        for (i, &p) in pieces[..n].iter().enumerate() {
            debug_assert!(p < 7);
            emit(1954 + 7 * i + p as usize);
        }
    }
}

#[derive(Debug, serde::Deserialize)]
pub struct Nine {
    #[serde(default)]
    pub preview: Preview,
    pub embeddings: Vec<[f32; 16]>,
    #[serde(skip)]
    pub salt: u64,
    #[serde(skip)]
    pub extra_worlds: usize,
    pub head: [f32; 16],
}

// The longest rollout is 10 locks, at most one dig per lock, at most 9 visible.
// This counter cannot bind and is reset on each real decision.
pub const SUPPLY: u16 = 32;
pub const SIZE: usize = 2048;

// IDs may repeat: the embedding sum includes multiplicity. Each garbage
// hole is indexed from the surface; upper cells use surface-relative rows.
#[inline]
pub fn encode(b: &FastBoard, hand: Option<u8>, avail: u8, mut emit: impl FnMut(usize)) {
    let g = b.garbage_rows as usize;
    assert!((1..=9).contains(&g));
    emit(0);
    emit(g);
    emit(10 + hand.unwrap_or(7) as usize);
    for p in 0..7 {
        if avail & (1 << p) != 0 {
            emit(18 + p);
        }
    }
    let mut cap = [0u16; 10];
    let mut roof = 0;
    let mut empty = 0;
    let mut cells = 0;
    for y in (g..b.rows as usize).rev() {
        let row = b.data[y] & 1023;
        empty += (!row & roof).count_ones() as usize;
        roof |= row;
        cells += row.count_ones() as usize;
        emit(25 + row.count_ones() as usize);
        let mut bits = row;
        while bits != 0 {
            let col = bits.trailing_zeros() as usize;
            bits &= bits - 1;
            cap[col] |= 1 << (y - g).min(15);
            emit(40 + 10 * (y - g).min(9) + col);
        }
    }
    emit(140 + empty.min(19));
    emit(160 + cells.min(39));
    let mut prev = 0;
    for (col, &mask) in cap.iter().enumerate() {
        let height = 16 - mask.leading_zeros() as usize;
        emit(200 + height);
        if col != 0 {
            emit(220 + 16 + height - prev);
        }
        prev = height;
    }
    let mut above = 0;
    for i in 0..g {
        let col = (!b.data[g - 1 - i] & 1023).trailing_zeros() as usize;
        assert!(col < 10);
        emit(260 + 10 * i + col);
        if i > 0 {
            emit(350 + 20 * (i - 1) + 9 + col - above);
        }
        above = col;
        let mask = cap[col];
        emit(510 + 10 * i + (mask.count_ones() as usize).min(9));
        if i < 3 {
            emit(600 + 32 * i + (mask & 31) as usize);
            let left = if col == 0 { 7 } else { cap[col - 1] & 7 };
            let right = if col == 9 { 7 } else { cap[col + 1] & 7 };
            // Two-bit vertical slices around the next three holes.
            emit(700 + 64 * i + ((left & 3) | ((mask & 3) << 2) | ((right & 3) << 4)) as usize);
            if i == 0 {
                emit(900 + (left | ((mask & 7) << 3) | (right << 6)) as usize);
                emit(
                    1420 + 64 * hand.unwrap_or(7) as usize
                        + ((left & 3) | ((mask & 3) << 2) | ((right & 3) << 4)) as usize,
                );
                for y in g..b.rows as usize {
                    if b.data[y] & (1 << col) != 0 {
                        emit(1940 + (!b.data[y] & 1023).count_ones() as usize);
                    }
                }
            }
        }
    }
}

impl Nine {
    pub fn predict(&self, b: &FastBoard, hand: Option<u8>, avail: u8) -> f32 {
        self.predict_queue(b, hand, avail, false, &[])
    }

    pub fn predict_queue(
        &self,
        b: &FastBoard,
        hand: Option<u8>,
        avail: u8,
        held: bool,
        queue: &[u8],
    ) -> f32 {
        let mut state = [0f32; 16];
        let mut add = |id: usize| {
            for (a, v) in state.iter_mut().zip(&self.embeddings[id]) {
                *a += v;
            }
        };
        encode(b, hand, avail, &mut add);
        self.preview.encode(held, queue, add);
        let mut cost = b.garbage_rows as f32 + state[0];
        for i in 1..16 {
            cost += self.head[i] * state[i] / (1. + state[i].abs());
        }
        cost
    }

    // Keep the visible-board predictor unchanged. Moving a row from the
    // reserve to the board must not be charged a second time.
    pub fn continuing(
        &self,
        b: &FastBoard,
        reserve_plus_visible: u16,
        hand: Option<u8>,
        avail: u8,
    ) -> i64 {
        let score = self.evaluate(b, b.garbage_rows.into(), hand, avail);
        Self::reserve_cost(b,reserve_plus_visible,score)
    }

    #[inline]
    pub(super) fn reserve_cost(b: &FastBoard, reserve_plus_visible: u16, score: i64) -> i64 {
        let g = u16::from(b.garbage_rows);
        assert!((1..=9).contains(&g) && (g..=SUPPLY).contains(&reserve_plus_visible));
        if score >= 5_000_000 {
            score
        } else {
            score + 185 * i64::from(reserve_plus_visible - g)
        }
    }

    pub fn evaluate(&self, b: &FastBoard, rem: u16, hand: Option<u8>, avail: u8) -> i64 {
        self.evaluate_queue(b, rem, hand, avail, false, &[])
    }

    pub fn evaluate_queue(
        &self,
        b: &FastBoard,
        rem: u16,
        hand: Option<u8>,
        avail: u8,
        held: bool,
        queue: &[u8],
    ) -> i64 {
        if b.rows >= 20 || (b.rows == 19 && b.data[18] & 0x78 != 0) {
            return 5_000_000;
        }
        if rem == 0 {
            return -10_000_000 + 5 * b.rows as i64;
        }
        assert_eq!(b.garbage_rows as u16, rem);
        (100. * self.predict_queue(b, hand, avail, held, queue)).round() as i64
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn preview_scope_and_order() {
        let ids = |mode: Preview, held, q: &[u8]| {
            let mut v = vec![];
            mode.encode(held, q, |id| v.push(id));
            v
        };
        let a = &[1, 2, 1, 4, 6, 3];
        let b = &[2, 1, 1, 4, 6, 0];
        assert_eq!(ids(Preview::Legacy, true, a), Vec::<usize>::new());
        assert_eq!(ids(Preview::Sorted, true, a), ids(Preview::Sorted, true, b));
        assert_ne!(
            ids(Preview::Ordered, true, a),
            ids(Preview::Ordered, true, b)
        );
        assert_eq!(
            ids(Preview::Ordered, true, a),
            ids(Preview::Ordered, true, &a[..5])
        );
        assert_eq!(
            ids(Preview::Ordered, false, &a[..2]),
            vec![1952, 1955, 1963]
        );
        assert_eq!(ids(Preview::Sorted, true, &[]), vec![1953]);
    }

    #[test]
    fn full_stack_and_deep_hole() {
        let mut b = FastBoard::empty();
        b.garbage_rows = 9;
        b.rows = 11;
        for i in 0..9 {
            b.data[i] = !(1 << (9 * (i % 2)));
        }
        b.data[10] |= 1;
        b.data[9] |= 2;
        let ids = |b: &FastBoard| {
            let mut ids = vec![];
            encode(b, None, 127, |id| ids.push(id));
            assert!(ids.iter().all(|&id| id < SIZE));
            ids
        };
        let orig = ids(&b);
        assert!(orig.contains(&141));
        assert!(orig.contains(&340));
        b.data[0] = !(1 << 8);
        assert!(ids(&b).contains(&348));
        assert_ne!(orig, ids(&b));
    }

    #[test]
    fn hand_cost_and_finish() {
        let mut b = FastBoard::empty();
        let mut net = Nine {
            embeddings: vec![[0.; 16]; SIZE],
            head: [0.; 16],
            preview: Preview::Legacy,
            salt: 0,
            extra_worlds: 0,
        };
        assert_eq!(net.evaluate(&b, 0, None, 0), -10_000_000);
        b.garbage_rows = 1;
        b.rows = 1;
        b.data[0] = !1;
        net.embeddings[10][1] = 1.;
        net.head[1] = 3.;
        assert_eq!(net.evaluate(&b, 1, None, 0), 100);
        assert_eq!(net.evaluate(&b, 1, Some(0), 0), 250);
        assert_eq!(net.continuing(&b, SUPPLY, Some(0), 0), 250 + 31 * 185);
        assert_eq!(net.continuing(&b, SUPPLY - 1, Some(0), 0), 250 + 30 * 185);
        b.rows = 20;
        assert_eq!(net.continuing(&b, SUPPLY, None, 0), 5_000_000);
    }
}
