//! Observable-state value. The feature encoder never sees a trajectory, its
//! progress, its origin, or an actual unrevealed piece or hole.
use super::*;
use crate::decision::Observation;

#[derive(Clone, Copy)]
struct State {
    cap: u64,
    q: [u8; 7],
    mask: u8,
    h: [u64; 20],
    g: usize,
}

fn board(cap: u64, h: &[u64], hand: u8, geom: &Search) -> [i32; 6] {
    let mut shadow = cap;
    for _ in 0..5 {
        shadow |= shadow >> 10;
    }
    let voids = shadow ^ cap;
    [
        cap.count_ones() as i32,
        voids.count_ones() as i32,
        ((shadow & ROW) & h[0] != 0) as i32,
        (cap >> 20).count_ones() as i32,
        (cap & ROW).count_ones() as i32,
        predict(cap, hand, h, &geom.weights),
    ]
}

impl Pilot {
    /// This offline entry point extracts exactly the features used at play.
    pub fn reach_features(&mut self, o: &Observation) -> Option<Vec<i32>> {
        self.profile_observation(o, 64)
    }

    fn profile_observation(&mut self, o: &Observation, width: usize) -> Option<Vec<i32>> {
        let g = o.garbage_rows as usize;
        if !(3..=9).contains(&g) || o.rows[g + 6..].iter().any(|&r| r != 0) {
            return None;
        }
        let mut st = State {
            cap: 0,
            q: [0; 7],
            mask: o.bag_mask().ok()?,
            g,
            h: [0; 20],
        };
        for &r in o.rows[g..g + 6].iter().rev() {
            st.cap = (st.cap << 10) | u64::from(r);
        }
        for j in 0..g {
            st.h[j] = ROW ^ u64::from(o.rows[g - 1 - j]);
        }
        for (j, c) in [o.hold?, o.current].iter().chain(o.next.iter()).enumerate() {
            st.q[j] = "IOTSZJL".find(*c)? as u8;
        }
        self.profile(&st, width)
    }

    #[cfg(feature = "strata-study")]
    pub fn strata_features(&mut self, o: &Observation) -> Option<Vec<i32>> {
        self.profile_observation(o, 12)
    }

    // At most six locks, all seven source pieces already visible. Unknown
    // holes are zero masks and cannot earn any extra digs in this feature.
    // Beam widths and scores are features, never a proof of impossibility.
    fn profile(&mut self, st: &State, width: usize) -> Option<Vec<i32>> {
        self.prefix_profile(st, width, 6)
    }

    // Pre-reveal afterstate of a proposed lock. Only cap geometry and the
    // chosen swap come from the checked input route. Unseen holes stay zero.
    #[cfg(feature = "reserve-study")]
    pub fn reserve_features(
        &mut self,
        o: &Observation,
        swap: bool,
        dig: usize,
        cap: [u16; 6],
    ) -> Option<Vec<i32>> {
        let g = o.garbage_rows as usize;
        if !(3..=9).contains(&g) || dig > 1 || cap.iter().any(|&r| r >= 1023) {
            return None;
        }
        let mut st = State {
            cap: 0,
            q: [0; 7],
            mask: o.bag_mask().ok()?,
            g: g - dig,
            h: [0; 20],
        };
        for row in cap.iter().rev() {
            st.cap = (st.cap << 10) | u64::from(*row);
        }
        for j in 0..st.g {
            st.h[j] = ROW ^ u64::from(o.rows[st.g - 1 - j]);
        }
        let held = o.hold?;
        let hand = if swap { o.current } else { held };
        for (j, c) in std::iter::once(hand).chain(o.next.iter().copied()).enumerate() {
            st.q[j] = "IOTSZJL".find(c)? as u8;
        }
        self.prefix_profile(&st, 12, 5)
    }

    fn prefix_profile(&mut self, st: &State, width: usize, depth: usize) -> Option<Vec<i32>> {
        let mut x = Vec::with_capacity(150);
        let State { cap, q, h, g, mask } = *st;
        x.extend(board(cap, &h, q[0], &self.flux));
        x.push(g as i32);
        x.push(mask.count_ones() as i32);
        for c in 0..7 {
            x.push(q[..=depth].iter().position(|&p| p == c).map_or(8, |v| v as i32));
            x.push(i32::from(mask & (1 << c) != 0));
        }
        for i in 0..7 {
            if i >= g {
                x.extend([-1; 4]);
                continue;
            }
            let pos = h[i].trailing_zeros() as i32;
            x.extend([
                pos.min(9 - pos),
                (cap & (h[i] * COL)).count_ones() as i32,
                if i == 0 {
                    0
                } else {
                    (pos - h[i - 1].trailing_zeros() as i32).abs()
                },
                i32::from(i > 1 && h[i] == h[i - 2]),
            ]);
        }
        let mut layer = vec![Item {
            cap,
            hand: q[0],
            ..Default::default()
        }];
        let mut tmp = Vec::new();
        for t in 1..=depth {
            self.work.layer(
                &self.flux,
                &layer,
                &mut tmp,
                &h,
                q[t],
                100,
                t,
                width,
                &mut Vec::new(),
                true,
                true,
            );
            std::mem::swap(&mut layer, &mut tmp);
            let best = *layer.first()?;
            let peak = layer.iter().map(|a| a.d).max()?;
            let mut roots = 0u128;
            let mut hands = 0u8;
            let mut near = 0;
            let mut high = 0;
            for a in &layer {
                if a.d == peak {
                    high += 1;
                }
                if a.cost <= best.cost + 450 {
                    roots |= a.roots;
                    hands |= 1 << a.hand;
                    near += 1;
                }
            }
            x.extend([
                best.cost,
                best.d as i32,
                peak as i32,
                high,
                near,
                roots.count_ones() as i32,
                hands.count_ones() as i32,
                layer[8.min(layer.len() - 1)].cost - best.cost,
            ]);
            x.extend(board(
                best.cap,
                &h[best.d as usize..],
                best.hand,
                &self.flux,
            ));
        }
        Some(x)
    }
}

use std::sync::OnceLock;

pub(super) struct Model {
    base: i32,
    trees: Vec<Vec<[i32; 4]>>,
}
impl Model {
    pub(super) fn read(text: &str) -> Self {
        let mut lines = text.lines();
        let base = lines.next().unwrap().parse().unwrap();
        let mut trees = vec![];
        while let Some(size) = lines.next() {
            let mut tree = Vec::new();
            for _ in 0..size.parse::<usize>().unwrap() {
                let mut row = lines.next().unwrap().split_whitespace();
                tree.push(std::array::from_fn(|_| {
                    row.next().unwrap().parse().unwrap()
                }));
                assert!(row.next().is_none());
            }
            trees.push(tree);
        }
        assert_eq!(trees.len(), 180);
        Self { base, trees }
    }
    pub(super) fn eval(&self, x: &[i32]) -> i32 {
        let mut value = self.base;
        for tree in &self.trees {
            let mut i = 0;
            loop {
                let [k, t, l, r] = tree[i];
                if k < 0 {
                    value += t;
                    break;
                }
                i = if x[k as usize] <= t { l } else { r } as usize;
            }
        }
        value / 1000
    }
}

pub fn estimates(x: &[i32]) -> [i32; 2] {
    static FIT: OnceLock<[Model; 2]> = OnceLock::new();
    let m = FIT.get_or_init(|| {
        [
            Model::read(include_str!("../../../../../research/reach/mean.txt")),
            Model::read(include_str!("../../../../../research/reach/moment.txt")),
        ]
    });
    [m[0].eval(x), m[1].eval(x)]
}

// Given a proposed placement, enumerate every possible NEXT public piece.
// A newly visible hole is synthesized only if the public refill rule calls
// for it. The same draw index uses the same hole stream for both actions.
impl Pilot {
    fn after_value(&mut self, old: &State, m: Move) -> Option<[i32; 2]> {
        let form = self.flux.shapes[m.piece as usize]
            .forms
            .iter()
            .find(|s| s.rot == m.rot)?;
        let dug = usize::from(m.pos < 0);
        let raw = old.cap | (((form.mask as u128) << (m.pos + 10)) >> 10) as u64;
        let cap = sift(raw);
        let mut st = *old;
        st.cap = cap;
        st.q[0] = old.q[usize::from(m.swap)];
        st.q[1..6].copy_from_slice(&old.q[2..]);
        st.h.copy_within(dug.., 0);
        let start = old.g - dug;
        st.g = if dug == 0 && cap == raw {
            9
        } else {
            start.max(3)
        };
        let count = old.mask.count_ones() as usize;
        let n = if st.g > start {
            count * (6usize.div_ceil(count))
        } else {
            count
        };
        let mut values = [0; 2];
        for j in 0..n {
            let mut bits = old.mask;
            for _ in 0..j % count {
                bits &= bits - 1;
            }
            st.q[6] = bits.trailing_zeros() as u8;
            st.mask = old.mask ^ (1 << st.q[6]);
            if st.mask == 0 {
                st.mask = 127;
            }
            let mut rng = 0xac719a53ebd249efu64.wrapping_mul(1 + j as u64);
            for k in start..st.g {
                loop {
                    rng ^= rng << 13;
                    rng ^= rng >> 7;
                    rng ^= rng << 17;
                    let hole = 1 << (((rng >> 32) % 18 + 1) / 2);
                    if st.h[k - 1] != hole {
                        st.h[k] = hole;
                        break;
                    }
                }
            }
            let f = self.profile(&st, 64)?;
            let v = estimates(&f);
            for i in 0..2 {
                values[i] += v[i];
            }
        }
        Some(values.map(|v| v / (n as i32) + 1000 * dug as i32))
    }

    pub(super) fn compare_reach(
        &mut self,
        choices: [Move; 2],
        cap: u64,
        h: &[u64; 20],
        g: usize,
        known: &[u8],
        mask: u8,
        rem: usize,
        left: usize,
        gap: i32,
    ) -> bool {
        if !(7..=8).contains(&known.len()) || g < 3 || gap > 360 {
            return false;
        }
        let bag = if known.len() == 8 {
            1 << known[7]
        } else {
            mask
        };
        let st = State {
            cap,
            g,
            h: *h,
            q: std::array::from_fn(|i| known[i]),
            mask: bag,
        };
        // A one-sided relaxed test can reject a first placement when the
        // public supply margin is tiny. Never reject both and invent a move.
        let upper = crate::decision::supply(
            left,
            st.q.iter().map(|&c| b"IOTSZJL"[c as usize] as char),
            bag,
        );
        let blocked = choices
            .map(|m| shield::rejects(&self.flux, m, true, cap, &h[..g], known, left, rem, upper));
        if blocked[1] {
            return false;
        }
        if blocked[0] {
            self.allocation[0] = 8;
            return true;
        }
        let Some(a) = self.after_value(&st, choices[0]) else {
            return false;
        };
        let Some(b) = self.after_value(&st, choices[1]) else {
            return false;
        };
        let gain = ((b[0] - a[0]) + (b[1] - a[1])) / 2;
        self.allocation[0] = 6;
        self.allocation[1] = b[0] - a[0];
        self.allocation[2] = b[1] - a[1];
        self.allocation[3] = gap;
        if gain > 100 + gap / 2 {
            self.allocation[0] = 7;
            true
        } else {
            false
        }
    }
}
