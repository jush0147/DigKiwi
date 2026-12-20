//! Compare the sets of reachable prefix endpoints before spending a rollout.
//! Only one challenger is nominated, before seeing any validation worlds.
use super::relay::{Buffers, Race, World};
use super::*;
use crate::decision::Observation;

const STEPS: usize = 7;
const GAP: i32 = 220;
const OVERLAP: i32 = 600;

// Containment in thousandths of the smaller endpoint mass. An Item may
// carry several root bits. It contributes at most once to each set.
pub(super) fn overlap(prefix: &[Item], a: usize, b: usize) -> i32 {
    let mut mass = [0i64; 3];
    for x in prefix {
        let weight = 700 - i64::from(x.cost - prefix[0].cost);
        if weight <= 0 {
            break;
        }
        let p = x.roots & (1u128 << a) != 0;
        let q = x.roots & (1u128 << b) != 0;
        if p {
            mass[0] += weight;
        }
        if q {
            mass[1] += weight;
        }
        if p && q {
            mass[2] += weight;
        }
    }
    let smaller = mass[0].min(mass[1]);
    if smaller == 0 {
        return -1;
    }
    (1000 * mass[2] / smaller) as i32
}

// Freshly generated rows and previews are exposed only as they become
// visible. Crossing scores are for 16 and 17 digs over 7+19 pieces.
fn public(r: Race, w: &World, rem: usize, locks: usize) -> Observation {
    let mut rows = [0u16; 20];
    for d in 0..r.visible {
        rows[r.visible - 1 - d] = (ROW ^ w.holes[r.digs + d]) as u16;
    }
    for i in 0..6 {
        rows[i + r.visible] = ((r.cap >> (10 * i)) & ROW) as u16;
    }
    let c = |id: u8| b"IOTSZJL"[id as usize] as char;
    Observation {
        rows,
        hold: Some(c(r.hand)),
        current: c(w.pieces[STEPS + 1]),
        next: std::array::from_fn(|i| c(w.pieces[STEPS + 2 + i])),
        garbage_rows: r.visible as u16,
        remaining: (rem - r.digs) as u16,
        locked: (locks + STEPS) as u16,
    }
}

#[derive(Default)]
struct Votes {
    total: i64,
    best: i64,
    tail: i64,
    mean: i64,
    active: i32,
    positive: i32,
}

impl Votes {
    fn record(&mut self, mean: i32, tail: i32) {
        let gain = i64::from(mean) + i64::from(tail) / 1000;
        self.mean += i64::from(mean);
        self.tail += i64::from(tail);
        self.total += gain;
        self.best = self.best.max(gain);
        self.positive += i32::from(gain > 0);
        self.active += 1;
    }
    fn accept(&self, n: i32, gap: i32) -> bool {
        // A merge is a genuine paired zero. Retain it in the denominator.
        // Remove the largest favorable utility difference, not both endpoints'
        // individual maxima. This is a sensitivity guard, not a confidence bound.
        self.active >= 3
            && self.positive >= 2
            && self.tail > 0
            && self.mean >= -50 * i64::from(n)
            && self.total - self.best > i64::from((n - 1) * (20 + gap / 4))
    }
}

impl Pilot {
    fn contrast(
        &mut self,
        buf: &mut Buffers,
        w: &World,
        mut state: [Race; 2],
        roots: [Move; 2],
        rem: usize,
        locks: usize,
    ) -> Option<[i32; 3]> {
        for t in 0..STEPS {
            for j in 0..2 {
                let r = &mut state[j];
                let m = if t == 0 {
                    roots[j]
                } else {
                    self.next_move(
                        buf,
                        r,
                        &w.holes[r.digs..r.digs + r.visible],
                        &w.pieces[t + 1..t + 7],
                        rem - r.digs,
                    )?
                };
                r.play(&self.flux, m, w.pieces[t + 1], rem);
            }
            // Both branches share the same stream at the same lock. Equal
            // cap, hold, hole cursor and visible depth therefore imply the
            // same public spawn and all subsequent decisions.
            if state[0] == state[1] {
                return Some([t as i32 + 1, 0, 0]);
            }
        }
        let mut values = [[0; 6]; 2];
        for (j, r) in state.iter().enumerate() {
            let obs = public(*r, w, rem, locks);
            values[j] = convert::estimates(&self.reach_features(&obs)?, r.digs as i32 - 4);
        }
        let [a, b] = values;
        Some([0, b[0] - a[0], 2 * (b[2] - a[2]) + 4 * (b[3] - a[3])])
    }

    pub(super) fn prism(
        &mut self,
        ai: &mut FastAI,
        s: &Snapshot,
        cap: u64,
        rows: &[u64],
        queue: [u8; 7],
        mask: u8,
        rem: usize,
        locks: usize,
        prefix: &[Item],
        first: &[Move],
        order: &[((i64, i64), usize)],
        unit: i64,
    ) -> Option<(FastPlace, Vec<Input>, i32, usize)> {
        let g = rows.len();
        let a = order[0].1;
        let base = self.placement(first[a], g);
        let original = ai.inputs_for_place(&s.matrix, base)?;
        let mut nominee = None;
        for j in 1..order.len().min(6) {
            let b = order[j].1;
            let gap = (((order[0].0).1 - (order[j].0).1) / unit) as i32;
            let shared = overlap(prefix, a, b);
            let place = self.placement(first[b], g);
            #[cfg(feature = "prism-audit")]
            {
                let keys = ai.inputs_for_place(&s.matrix, place);
                self.prism_log
                    .push(serde_json::json!([j, gap, shared, keys]));
            }
            if nominee.is_some() || gap > GAP || !(0..OVERLAP).contains(&shared) {
                continue;
            }
            if let Some(keys) = ai.inputs_for_place(&s.matrix, place) {
                if keys != original {
                    nominee = Some((j, b, gap, place, keys));
                }
            }
        }
        let (j, b, gap, place, keys) = nominee?;
        let count = mask.count_ones() as usize;
        let n = count * 7usize.div_ceil(count);
        let mut buf = Buffers::default();
        let mut votes = Votes::default();
        let nodes = self.work.nodes;
        for i in 0..n {
            // Offset by a complete number of strata. Separate deterministic
            // scenario generator from the Wide nomination stage.
            let w = World::new(rows, queue, mask, 420 + i);
            let r = Race {
                cap,
                hand: queue[0],
                digs: 0,
                visible: g,
            };
            let [merged, mean, tail] =
                self.contrast(&mut buf, &w, [r; 2], [first[a], first[b]], rem, locks)?;
            if merged == 0 {
                votes.record(mean, tail);
            }
            #[cfg(feature = "prism-audit")]
            self.prism_log
                .push(serde_json::json!([0, merged, mean, tail]));
        }
        let change = votes.accept(n as i32, gap);
        self.allocation = [
            if change { 2 } else { 1 },
            j as i32,
            gap,
            n as i32,
            votes.active,
            votes.total as i32,
            votes.best as i32,
            votes.positive,
        ];
        change.then_some((place, keys, prefix[0].cost, nodes))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn item(roots: u128, cost: i32) -> Item {
        Item {
            roots,
            cost,
            ..Default::default()
        }
    }

    #[test]
    fn shared_mass_is_symmetric_and_missing_is_not_diversity() {
        let p = [item(3, 10), item(1, 10), item(2, 360), item(4, 710)];
        assert_eq!(overlap(&p, 0, 1), 666);
        assert_eq!(overlap(&p, 1, 0), 666);
        assert_eq!(overlap(&p, 0, 2), -1);
        assert_eq!(overlap(&p, 1, 1), 1000);
        assert_eq!(overlap(&[item(1, 4), item(2, 7)], 0, 1), 0);
        assert_eq!(overlap(&[item(3, 4), item(2, 7)], 0, 1), 1000);
    }

    #[test]
    fn outlier_or_two_nonzero_worlds_do_not_suffice() {
        let mut v = Votes::default();
        v.record(4000, 500000);
        v.record(10, 0);
        assert!(!v.accept(7, 0));
        v.record(90, 0);
        assert!(!v.accept(7, 0));
        v.record(80, 0);
        assert!(v.accept(7, 0));
        assert!(!v.accept(12, 0));
        assert!(!v.accept(7, 220));
        v.record(1000, -500000);
        assert!(!v.accept(7, 0));
    }

    #[test]
    fn conditional_draws_and_reunion_at_same_depth() {
        let holes = [1, 2, 4, 8, 16, 32, 64, 128, 256];
        let queue = [0, 1, 2, 3, 4, 5, 6];
        let mut pilot = Pilot::new(false);
        let mut buf = Buffers::default();
        let r = Race {
            cap: 0,
            hand: 0,
            digs: 0,
            visible: 9,
        };
        let root = pilot
            .next_move(&mut buf, &r, &holes, &queue[1..], 100)
            .unwrap();
        let mut tally = [0; 7];
        for i in 420..429 {
            let w = World::new(&holes, queue, 0b10101, i);
            tally[w.pieces[7] as usize] += 1;
            assert_eq!(&w.pieces[..7], &queue);
            assert_eq!(&w.holes[..9], &holes);
            assert!(w.holes.windows(2).all(|pair| pair[0] != pair[1]));
            assert_eq!(
                pilot.contrast(&mut buf, &w, [r; 2], [root; 2], 100, 3),
                Some([1, 0, 0])
            );
            let o = public(r, &w, 100, 3);
            // The projected spawn has advanced exactly seven locks.
            assert_eq!(o.locked, 10);
            assert_eq!(o.rows[0], 767);
            assert_eq!(o.rows[8], 1022);
            assert_eq!(o.next.len(), 5);
        }
        assert_eq!(tally, [3, 0, 3, 0, 3, 0, 0]);
    }
}
