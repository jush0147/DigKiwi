//! Convert features and model reader from bcabc724. The feature encoder never sees a trajectory, its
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
        self.profile(&st)
    }

    // At most six locks, all seven source pieces already visible. Unknown
    // holes are zero masks and cannot earn any extra digs in this feature.
    // Beam widths and scores are features, never a proof of impossibility.
    fn profile(&mut self, st: &State) -> Option<Vec<i32>> {
        let mut x = Vec::with_capacity(150);
        let State { cap, q, h, g, mask } = *st;
        x.extend(board(cap, &h, q[0], &self.flux));
        x.push(g as i32);
        x.push(mask.count_ones() as i32);
        for c in 0..7 {
            x.push(q.iter().position(|&p| p == c).map_or(8, |v| v as i32));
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
        for t in 1..=6 {
            self.work.layer(
                &self.flux,
                &layer,
                &mut tmp,
                &h,
                q[t],
                100,
                t,
                64,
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
