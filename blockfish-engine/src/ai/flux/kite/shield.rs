//! Necessary conditions only. Test the current root with relaxed continuation
//! geometry, including even unreachable locks. Never use sampled suffixes.
use super::{Move, Search, ROW};

fn clear(mut cap: u128) -> u128 {
    let mut kept = 0;
    let mut shift = 0;
    while cap != 0 {
        let r = cap & ROW as u128;
        if r != ROW as u128 {
            kept |= r << shift;
            shift += 10;
        }
        cap >>= 10;
    }
    kept
}

struct Probe<'a> {
    geom: &'a Search,
    holes: &'a [u64],
    queue: &'a [u8],
    left: usize,
    rem: usize,
    budget: usize,
}

impl Probe<'_> {
    fn feasible(&mut self, i: usize, hand: u8, cap: u128, digs: usize, credit: usize) -> bool {
        if self.rem - digs > self.left - i {
            return false;
        }
        if i == self.left || i + 1 == self.queue.len() || digs == self.holes.len() || cap >> 70 != 0
        {
            return true;
        }
        let current = self.queue[i + 1];
        let hole = self.holes[digs] as u128;
        let floor = (cap << 10) | (ROW as u128 ^ hole);
        for (piece, carry) in [(hand, current), (current, hand)] {
            let forms = &self.geom.shapes[piece as usize].forms;
            let loss = usize::from(piece != 1); // I O T S Z J L
                                                // y=0 is a dig. y=1 is directly on top of garbage.
            for y in 0..=1 + (128 - cap.leading_zeros()).div_ceil(10) {
                if y > 0 && credit < loss {
                    break;
                }
                for form in forms {
                    for x in 0..10 {
                        if form.range & (1 << x) == 0 {
                            continue;
                        }
                        let m = (form.mask as u128) << x;
                        let (placed, next_digs, next_credit) = if y == 0 {
                            if m & ROW as u128 != hole {
                                continue;
                            }
                            (m >> 10, digs + 1, credit)
                        } else {
                            let placed = m << (10 * (y - 1));
                            if placed & floor == 0 {
                                continue;
                            }
                            (placed, digs, credit - loss)
                        };
                        if placed & cap != 0 {
                            continue;
                        }
                        if self.budget == 0 {
                            return true;
                        }
                        self.budget -= 1;
                        if self.feasible(i + 1, carry, clear(cap | placed), next_digs, next_credit)
                        {
                            return true;
                        }
                    }
                }
            }
            if hand == current {
                break;
            }
        }
        false
    }
}

// The actual first move already passed FinesseFinder. If ALL alternatives
// are ruled out, the caller keeps the original action.
pub(super) fn rejects(
    geom: &Search,
    m: Move,
    held: bool,
    cap: u64,
    holes: &[u64],
    queue: &[u8],
    left: usize,
    rem: usize,
    upper: usize,
) -> bool {
    if !(rem..=rem + 4).contains(&upper) || left == 0 {
        return false;
    }
    let digs = usize::from(m.pos < 0);
    let credit = upper - rem;
    let loss = usize::from(digs == 0 && m.piece != 1);
    if loss > credit {
        return true;
    }
    let form = geom.shapes[m.piece as usize]
        .forms
        .iter()
        .find(|f| f.rot == m.rot)
        .unwrap();
    let placed = ((form.mask as u128) << (m.pos + 10)) >> 10;
    let carry = queue[usize::from(m.swap == held)];
    let mut p = Probe {
        geom,
        holes,
        queue,
        left,
        rem,
        budget: 1024,
    };
    !p.feasible(1, carry, clear(cap as u128 | placed), digs, credit - loss)
}
