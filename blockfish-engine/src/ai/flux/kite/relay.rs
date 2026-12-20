//! First-move comparisons on paired, receding-horizon races. The cheap
//! continuation sees only the rows and previews revealed at its own turn.
use super::*;

const STEPS: usize = 21;
const BEAM: usize = 12;
const MAX_GAP: i32 = 260;

pub(super) struct World {
    pub(super) pieces: [u8; STEPS + 6], // held, current, five previews, hypothetical draws
    pub(super) holes: [u64; STEPS + 9], // indexed by row, not by the time of its reveal
}

fn roll(r: &mut u64) -> u32 {
    *r ^= *r << 13;
    *r ^= *r >> 7;
    *r ^= *r << 17;
    (*r >> 32) as u32
}

impl World {
    pub(super) fn new(visible: &[u64], queue: [u8; 7], mut mask: u8, i: usize) -> Self {
        let mut pieces = [0; STEPS + 6];
        let mut holes = [0; STEPS + 9];
        pieces[..7].copy_from_slice(&queue);
        holes[..visible.len()].copy_from_slice(visible);
        let mut r = 0xadbc67d5eaf10379u64.wrapping_mul(i as u64 + 1);
        for (j, piece) in pieces[7..].iter_mut().enumerate() {
            if mask == 0 {
                mask = 127;
            }
            let rank = if j == 0 { i as u32 } else { roll(&mut r) } % mask.count_ones();
            let mut bits = mask;
            for _ in 0..rank {
                bits &= bits - 1;
            }
            *piece = bits.trailing_zeros() as u8;
            mask ^= 1 << *piece;
        }
        for j in visible.len()..holes.len() {
            loop {
                let hole = 1u64 << ((roll(&mut r) % 18 + 1) / 2);
                if hole != holes[j - 1] {
                    holes[j] = hole;
                    break;
                }
            }
        }
        Self { pieces, holes }
    }
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) struct Race {
    pub(super) cap: u64,
    pub(super) hand: u8,
    pub(super) digs: usize,
    pub(super) visible: usize,
}

impl Race {
    pub(super) fn play(&mut self, geom: &Search, mv: Move, current: u8, rem: usize) {
        debug_assert_eq!(mv.piece, if mv.swap { self.hand } else { current });
        if mv.swap {
            self.hand = current;
        }
        let p = &geom.shapes[mv.piece as usize];
        let shape = &p.forms[p.ind[mv.rot as usize]];
        let before = self.cap;
        if mv.pos < 0 {
            self.cap |= (shape.mask >> 10) << (mv.pos + 10);
            self.digs += 1;
            self.visible = (self.visible - 1).max(3).min(rem - self.digs);
        } else {
            self.cap |= shape.mask << mv.pos;
        }
        self.cap = sift(self.cap);
        if self.cap.count_ones() == before.count_ones() + 4 {
            // A clear of only non-garbage rows does not trigger a refill.
            self.visible = 9.min(rem - self.digs);
        }
    }
}

#[derive(Default)]
pub(super) struct Buffers {
    layer: Vec<Item>,
    tmp: Vec<Item>,
    moves: Vec<Move>,
}

impl Pilot {
    pub(super) fn next_move(
        &mut self,
        b: &mut Buffers,
        state: &Race,
        rows: &[u64],
        queue: &[u8],
        rem: usize,
    ) -> Option<Move> {
        let mut holes = [0; 20];
        holes[..rows.len()].copy_from_slice(rows);
        b.moves.clear();
        b.layer.clear();
        b.layer.push(Item {
            cap: state.cap,
            hand: state.hand,
            ..Default::default()
        });
        let end = queue.len().min(rows.len());
        for depth in 1..=end {
            self.work.layer(
                &self.flux,
                &b.layer,
                &mut b.tmp,
                &holes,
                queue[depth - 1],
                rem,
                depth,
                BEAM,
                &mut b.moves,
                true,
                depth == end,
            );
            std::mem::swap(&mut b.layer, &mut b.tmp);
            if b.layer.first()?.cost == GOAL {
                break;
            }
        }
        b.moves
            .get(b.layer[0].roots.trailing_zeros() as usize)
            .copied()
    }

    fn race(
        &mut self,
        b: &mut Buffers,
        mut state: Race,
        world: &World,
        root: Move,
        rem: usize,
        steps: usize,
    ) -> Option<i32> {
        for t in 0..steps {
            let mv = if t == 0 {
                root
            } else {
                let rows = &world.holes[state.digs..state.digs + state.visible];
                let queue = &world.pieces[t + 1..t + 7];
                self.next_move(b, &state, rows, queue, rem - state.digs)?
            };
            state.play(&self.flux, mv, world.pieces[t + 1], rem);
            if state.digs == rem {
                break;
            }
        }
        Some(state.digs as i32)
    }

    // Use fixed work rather than a clock cutoff. A failed simulation
    // disqualifies the entire comparison, never just a bad outcome.
    pub(super) fn relay(
        &mut self,
        cap: u64,
        rows: &[u64],
        queue: [u8; 7],
        mask: u8,
        rem: usize,
        left: usize,
        first: &[Move],
        order: &[((i64, i64), usize)],
        unit: i64,
    ) -> Option<usize> {
        let score = |j: usize| {
            let ((_, score), _) = order[j];
            score
        };
        let gap = |j: usize| ((score(0) - score(j)) / unit) as i32;
        let n = (0..order.len().min(3))
            .take_while(|&j| gap(j) <= MAX_GAP)
            .count();
        if n < 2 {
            return None;
        }
        let count = mask.count_ones() as usize;
        let worlds = count * 6usize.div_ceil(count);
        let steps = STEPS.min(left);
        let target = if left <= STEPS { rem as i32 } else { 13 };
        let mut hits = [0; 3];
        let mut total = [0; 3];
        let mut b = Buffers::default();
        let mut run = |i: usize, indices: &[usize], hits: &mut [i32; 3], total: &mut [i32; 3]| {
            let world = World::new(rows, queue, mask, i);
            for &j in indices {
                let state = Race {
                    cap,
                    hand: queue[0],
                    digs: 0,
                    visible: rows.len(),
                };
                let d = self.race(&mut b, state, &world, first[order[j].1], rem, steps)?;
                hits[j] += i32::from(d >= target);
                total[j] += d;
            }
            Some(())
        };
        for i in 0..worlds {
            run(i, &[0, 1, 2][..n], &mut hits, &mut total)?;
        }
        let best = (1..n).max_by_key(|&j| (hits[j], total[j], std::cmp::Reverse(j)))?;
        let gain = hits[best] - hits[0];
        let delta = total[best] - total[0];
        let proposed = gain >= 1 + gap(best) / 130 && delta >= 0;
        // Check only the nominated pair on a second balanced batch. Never
        // promote the runner-up after a veto. Keep the two margins separate.
        let mut check = [0; 3];
        let mut progress = [0; 3];
        if proposed {
            for i in worlds..2 * worlds {
                run(i, &[0, best], &mut check, &mut progress)?;
            }
        }
        let again = check[best] - check[0];
        let extra = progress[best] - progress[0];
        let change = proposed && confirm(again, extra);
        self.allocation = [
            if change {
                2
            } else if proposed {
                3
            } else {
                1
            },
            n as i32,
            worlds as i32,
            gain,
            delta,
            again,
            extra,
            best as i32,
        ];
        change.then_some(best)
    }
}

fn confirm(gain: i32, progress: i32) -> bool {
    gain > 0 || (gain == 0 && progress >= 0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn balanced_batches_and_legal_suffixes() {
        for mask in 1u8..128 {
            let count = mask.count_ones() as usize;
            let n = count * 6usize.div_ceil(count);
            for start in [0, n] {
                let mut freq = [0; 7];
                for i in start..start + n {
                    let world = World::new(&[1, 2, 1], [2, 5, 3, 1, 6, 4, 0], mask, i);
                    assert_eq!(world.pieces[..7], [2, 5, 3, 1, 6, 4, 0]);
                    assert_eq!(world.holes[..3], [1, 2, 1]);
                    assert!(world.holes.iter().all(|&h| h.count_ones() == 1 && h <= 512));
                    assert!(world.holes.windows(2).all(|w| w[0] != w[1]));
                    freq[world.pieces[7] as usize] += 1;
                    let mut seen = mask;
                    for p in &world.pieces[7..] {
                        if seen == 0 {
                            seen = 127;
                        }
                        assert_ne!(seen & (1 << p), 0);
                        seen ^= 1 << p;
                    }
                }
                for (j, &f) in freq.iter().enumerate() {
                    assert_eq!(f, if mask & (1 << j) != 0 { n / count } else { 0 });
                }
            }
        }
        assert!(!confirm(-1, 4));
        assert!(!confirm(0, -1));
        assert!(confirm(0, 0));
        assert!(confirm(1, -1));
    }

    #[test]
    fn rollout_transitions_match_full_board() {
        let mut pilot = Pilot::new(false);
        let mut b = Buffers::default();
        let mut counts = [0; 3];
        for i in 0..64 {
            let world = World::new(&[2, 128, 1], [3, 1, 2, 6, 5, 4, 0], 127, i);
            let mut state = Race {
                cap: 0,
                hand: 3,
                digs: 0,
                visible: 3,
            };
            let rem = if i % 2 == 0 { 13 } else { 40 };
            for t in 0..STEPS {
                if state.digs == rem {
                    break;
                }
                let g = state.visible;
                let rows = &world.holes[state.digs..state.digs + g];
                let queue = &world.pieces[t + 1..t + 7];
                let mv = pilot
                    .next_move(&mut b, &state, rows, queue, rem - state.digs)
                    .unwrap();
                let mut full = FastBoard::empty();
                full.garbage_rows = g as u8;
                full.rows = g as u8;
                for (j, &r) in rows.iter().rev().enumerate() {
                    full.data[j] |= (ROW ^ r) as u16;
                }
                for j in 0..6 {
                    let row = (state.cap >> (10 * j)) & ROW;
                    if row != 0 {
                        full.data[g + j] |= row as u16;
                        full.rows = (g + j + 1) as u8;
                    }
                }
                let place = pilot.placement(mv, g);
                let form = &pilot.fst.shapes[mv.piece as usize].orients[mv.rot as usize];
                let (clears, digs, _) = full.place_and_sift(form, place.norm_i, place.norm_j);
                let old = state.digs;
                let hand = if mv.swap { queue[0] } else { state.hand };
                state.play(&pilot.flux, mv, queue[0], rem);
                assert_eq!(state.digs, old + digs as usize);
                assert_eq!(state.hand, hand);
                let start = full.garbage_rows as usize;
                let expected = if clears == 0 {
                    counts[0] += 1;
                    9
                } else if digs == 0 {
                    counts[1] += 1;
                    start
                } else {
                    counts[2] += 1;
                    start.max(3)
                };
                assert_eq!(state.visible, expected.min(rem - state.digs));
                let cap = (start..full.rows as usize)
                    .rev()
                    .fold(0u64, |a, k| a << 10 | full.data[k] as u64 & ROW);
                assert_eq!(state.cap, cap);
            }
        }
        assert!(counts.iter().all(|&n| n > 0));
    }
}
