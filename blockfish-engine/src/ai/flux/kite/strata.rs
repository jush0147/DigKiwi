//! Public-state rollout budgets. A step costs one width-12 replan or one
//! width-12 terminal profile. All leaves estimate the same 20-lock target.
use super::relay::{Buffers, Race, World};
use super::*;
use crate::decision::Observation;
use std::sync::OnceLock;

#[cfg(feature = "strata-grid")]
const BUDGET: usize = 192;
type Value = [i32; 3]; // milli-digs and two crossings in thousandths

fn mix(mut x: u64) -> u64 {
    x = (x ^ (x >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94d049bb133111eb);
    x ^ (x >> 31)
}

struct Frame<'a> {
    cap: u64,
    rows: &'a [u64],
    q: [u8; 7],
    mask: u8,
    rem: usize,
    locks: usize,
}

impl Frame<'_> {
    // Domain separation depends only on the observation and fixed scenario
    // index. Common random numbers across actions. Neither game ID nor clock.
    fn world(&self, index: usize) -> World {
        let mut state = mix(self.cap ^ ((self.locks as u64) << 56) ^ self.rem as u64);
        for &hole in self.rows {
            state = mix(state ^ hole);
        }
        for &v in &self.q {
            state = mix(state ^ u64::from(v));
        }
        state = mix(state ^ mix(index as u64 + 0x4315c25));
        let mut next = |n: u64| {
            state = state.wrapping_add(0x9e3779b97f4a7c15);
            (mix(state) % n) as u32
        };
        let mut w = World {
            pieces: [0; 27],
            holes: [0; 30],
        };
        w.pieces[..7].copy_from_slice(&self.q);
        w.holes[..self.rows.len()].copy_from_slice(self.rows);
        let mut mask = self.mask;
        for piece in &mut w.pieces[7..] {
            if mask == 0 {
                mask = 127;
            }
            let mut bits = mask;
            for _ in 0..next(mask.count_ones().into()) {
                bits &= bits - 1;
            }
            *piece = bits.trailing_zeros() as u8;
            mask ^= 1 << *piece;
        }
        for j in self.rows.len()..w.holes.len() {
            loop {
                let v = 1 << ((next(18) + 1) / 2);
                if v != w.holes[j - 1] {
                    w.holes[j] = v;
                    break;
                }
            }
        }
        w
    }

    fn observation(&self, r: Race, w: &World, d: usize) -> Observation {
        let mut rows = [0; 20];
        for j in 0..r.visible {
            rows[r.visible - 1 - j] = (ROW ^ w.holes[r.digs + j]) as u16;
        }
        for i in 0..6 {
            rows[r.visible + i] = ((r.cap >> (10 * i)) & ROW) as u16;
        }
        let c = |i: u8| b"IOTSZJL"[i as usize] as char;
        Observation {
            rows,
            hold: Some(c(r.hand)),
            current: c(w.pieces[d + 1]),
            next: std::array::from_fn(|j| c(w.pieces[d + 2 + j])),
            garbage_rows: r.visible as u16,
            remaining: (self.rem - r.digs) as u16,
            locked: (self.locks + d) as u16,
        }
    }
}

fn estimate(x: Vec<i32>, digs: usize, depth: usize) -> Value {
    static FIT: OnceLock<[reach::Model; 2]> = OnceLock::new();
    let [mean, tail] = FIT.get_or_init(|| {
        [
            reach::Model::read(include_str!(
                "../../../../../research/strata/development/mean.txt"
            )),
            reach::Model::read(include_str!(
                "../../../../../research/strata/development/tail.txt"
            )),
        ]
    });
    let mut f = Vec::with_capacity(x.len() + 2);
    f.push(depth as i32);
    f.extend(x);
    let left = 20 - depth;
    let avg = 1000 * (digs + 54 * left / 100) as i32 + mean.eval(&f);
    let mut chance = |k: usize| {
        if digs >= k {
            return 1000;
        }
        if digs + left < k {
            return 0;
        }
        f.push((k - digs) as i32);
        let logit = tail.eval(&f) as f64 / 1000.;
        f.pop();
        (1000. / (1. + (-logit).exp())).round() as i32
    };
    let low = chance(12);
    [avg, low, chance(13).min(low)]
}

struct Candidate {
    mv: Move,
    rank: usize,
    gap: i32,
    shared: i32,
    place: FastPlace,
    keys: Vec<Input>,
}

impl Pilot {
    fn sample_value(
        &mut self,
        b: &mut Buffers,
        fr: &Frame<'_>,
        w: &World,
        root: Move,
        depth: usize,
    ) -> Option<Value> {
        let mut r = Race {
            cap: fr.cap,
            hand: fr.q[0],
            visible: fr.rows.len(),
            digs: 0,
        };
        r.play(&self.flux, root, w.pieces[1], fr.rem);
        for t in 1..depth {
            // The continuation policy only sees its own current public spawn.
            let rows = &w.holes[r.digs..r.digs + r.visible];
            let m = self.next_move(b, &r, rows, &w.pieces[t + 1..t + 7], fr.rem - r.digs)?;
            r.play(&self.flux, m, w.pieces[t + 1], fr.rem);
        }
        if depth == 20 {
            let d = r.digs as i32;
            return Some([
                d * 1000,
                1000 * i32::from(d >= 12),
                1000 * i32::from(d >= 13),
            ]);
        }
        let obs = fr.observation(r, w, depth);
        Some(estimate(self.strata_features(&obs)?, r.digs, depth))
    }

    pub(super) fn strata(
        &mut self,
        ai: &mut FastAI,
        s: &Snapshot,
        cap: u64,
        rows: &[u64],
        q: [u8; 7],
        mask: u8,
        rem: usize,
        locks: usize,
        prefix: &[Item],
        first: &[Move],
        order: &[((i64, i64), usize)],
        unit: i64,
    ) -> Option<(FastPlace, Vec<Input>, i32, usize)> {
        let fr = Frame {
            cap,
            rows,
            q,
            mask,
            rem,
            locks,
        };
        let mut pool = vec![];
        for j in 0..order.len().min(9) {
            let gap = (((order[0].0).1 - (order[j].0).1) / unit) as i32;
            if gap > 700 {
                break;
            }
            let idx = order[j].1;
            let shared = prism::overlap(prefix, order[0].1, idx);
            let place = self.placement(first[idx], rows.len());
            if let Some(keys) = ai.inputs_for_place(&s.matrix, place) {
                if !pool.iter().any(|v: &Candidate| v.keys == keys) {
                    pool.push(Candidate {
                        mv: first[idx],
                        rank: j,
                        gap,
                        shared,
                        place,
                        keys,
                    });
                }
            } else if j == 0 {
                return None;
            }
        }
        if pool.len() < 4 {
            return None;
        }
        // Respect Wide order within a tier. Keep a strong but overlapping
        // fallback when few distinct low-deficit proposals exist.
        pool[1..].sort_by_key(|c| (!(c.gap <= 280 && (0..600).contains(&c.shared)), c.rank));
        if pool[1].gap > 280 || !(0..600).contains(&pool[1].shared) {
            return None;
        }
        pool.truncate(4);
        #[cfg(feature = "strata-audit")]
        for c in &pool {
            self.strata_log
                .push(serde_json::json!([c.rank, c.gap, c.shared, c.keys]));
        }
        #[cfg(feature = "strata-grid")]
        self.grid(&fr, &pool)?;
        #[cfg(feature = "strata-bag-audit")]
        self.bag_review(&fr, &pool)?;
        let nodes = self.work.nodes;
        let chosen = self.allocate(&fr, &pool)?;
        if chosen == 0 {
            return None;
        }
        let c = pool.swap_remove(chosen);
        Some((c.place, c.keys, prefix[0].cost, nodes))
    }

    #[cfg(feature = "strata-grid")]
    fn grid(&mut self, fr: &Frame<'_>, pool: &[Candidate]) -> Option<()> {
        let mut b = Buffers::default();
        for d in [2, 4, 8, 16, 20] {
            // All policies at a given depth use nested prefixes of the same
            // selection draws. A separate range measures 20 actual locks.
            let n = if d == 20 { 64 } else { 4 * BUDGET / (2 * d) };
            let mut matrix = vec![];
            for i in 0..n {
                let w = fr.world(if d == 20 { 65536 + i } else { i });
                let mut row = vec![];
                for c in pool {
                    let nodes = self.work.nodes;
                    let time = std::time::Instant::now();
                    let v = self.sample_value(&mut b, fr, &w, c.mv, d)?;
                    let ns = time.elapsed().as_nanos() as u64;
                    row.push((v, self.work.nodes - nodes, ns));
                }
                matrix.push(row);
            }
            self.strata_log.push(serde_json::json!([d, matrix]));
        }
        Some(())
    }

    #[cfg(feature = "strata-bag-audit")]
    fn bag_review(&mut self, fr: &Frame<'_>, pool: &[Candidate]) -> Option<()> {
        let mut buf = Buffers::default();
        for d in [2, 8] {
            let mut pairs = vec![];
            for i in 0..24 {
                let mut w = fr.world(i);
                let k = fr.mask.count_ones() as usize;
                let raw = w.pieces[7..7 + k].to_vec();
                // Rotate first digit too for incomplete cycles. Never change
                // a newly sampled bag, visible cells or any hypothetical hole.
                let phase = fr.cap ^ fr.rem as u64;
                balance(
                    &mut w.pieces[7..],
                    fr.mask,
                    i + (mix(phase) % k as u64) as usize,
                    phase,
                );
                let mut values = vec![];
                for c in pool {
                    values.push(self.sample_value(&mut buf, fr, &w, c.mv, d)?);
                }
                pairs.push((raw, w.pieces[7..7 + k].to_vec(), values));
            }
            self.strata_log.push(serde_json::json!([d, pairs]));
        }
        Some(())
    }

    fn allocate(&mut self, fr: &Frame<'_>, pool: &[Candidate]) -> Option<usize> {
        let mut buf = Buffers::default();
        let mut scores = [0i32; 4];
        for i in 0..8 {
            let w = fr.world(i);
            let mut values = [[0; 3]; 4];
            for j in 0..4 {
                values[j] = self.sample_value(&mut buf, fr, &w, pool[j].mv, 2)?;
                scores[j] += utility(values[j]);
            }
            #[cfg(feature = "strata-audit")]
            self.strata_log.push(serde_json::json!(values));
        }
        let margin = |j: usize| 20 + pool[j].gap / 4;
        let j = (1..4).max_by_key(|&j| (scores[j] - 8 * margin(j), std::cmp::Reverse(j)))?;
        let first = scores[j] - scores[0];
        let mut check = 0;
        let mut verdict = 0;
        let mut spent = 64;
        let mut deep = 0;
        let mut best = 0;
        if first > 8 * margin(j) {
            for i in 8..40 {
                let w = fr.world(i);
                let a = self.sample_value(&mut buf, fr, &w, pool[0].mv, 2)?;
                let b = self.sample_value(&mut buf, fr, &w, pool[j].mv, 2)?;
                check += utility(b) - utility(a);
                #[cfg(feature = "strata-audit")]
                self.strata_log.push(serde_json::json!([a, b]));
            }
            spent = 192;
            if check > 32 * margin(j) {
                verdict = j;
                if self.study == Some(Strategy::StrataXL) {
                    let mut progress = 0;
                    for i in 40..76 {
                        let w = fr.world(i);
                        let a = self.sample_value(&mut buf, fr, &w, pool[0].mv, 8)?;
                        let b = self.sample_value(&mut buf, fr, &w, pool[j].mv, 8)?;
                        let v = utility(b) - utility(a);
                        best = best.max(v);
                        progress += b[0] - a[0];
                        deep += v;
                        #[cfg(feature = "strata-audit")]
                        self.strata_log.push(serde_json::json!([a, b]));
                    }
                    spent = 768;
                    if progress < -50 * 36 || deep <= progress || deep - best <= 35 * margin(j) {
                        verdict = 0;
                    }
                }
            }
        }
        self.allocation = [
            spent,
            j as i32,
            first,
            check,
            deep,
            best,
            margin(j),
            verdict as i32,
        ];
        Some(verdict)
    }
}

fn utility(v: Value) -> i32 {
    v[0] + 2 * v[1] + 4 * v[2]
}

// Mixed-radix ranks. The first digit runs fastest so all prefixes are
// balanced to within one occurrence, even with a partial final cycle.
// Phase rotates later digits only and is fixed across scenarios at a spawn.
pub(super) fn balance(out: &mut [u8], mut mask: u8, index: usize, phase: u64) {
    let n = mask.count_ones() as usize;
    let mut code = index as u64;
    for (j, draw) in out.iter_mut().take(n).enumerate() {
        let radix = mask.count_ones() as u64;
        let shift = if j == 0 {
            0
        } else {
            mix(phase ^ j as u64) % radix
        };
        let mut bits = mask;
        for _ in 0..((code % radix + shift) % radix) {
            bits &= bits - 1;
        }
        *draw = bits.trailing_zeros() as u8;
        mask ^= 1 << *draw;
        code /= radix;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::BTreeSet;

    #[test]
    fn every_residual_permutation_and_truncated_prefix() {
        for mask in 1u8..128 {
            let k = mask.count_ones() as usize;
            let cycle = (1..=k).product::<usize>();
            let mut seen = BTreeSet::new();
            for i in 0..cycle {
                let mut q = [77; 8];
                balance(&mut q, mask, i, 1045);
                assert_eq!(q[k], 77);
                assert_eq!(q[..k].iter().fold(0u8, |m, &c| m | (1 << c)), mask);
                assert!(seen.insert(q));
                let mut prefix = [0; 2];
                balance(&mut prefix, mask, i, 1045);
                assert_eq!(&q[..k.min(2)], &prefix[..k.min(2)]);
            }
        }
    }

    #[test]
    fn twelve_worlds_cover_prefixes() {
        for mask in 1u8..128 {
            let k = mask.count_ones() as usize;
            if !(2..=4).contains(&k) {
                continue;
            }
            let mut counts = [[0; 7]; 7];
            for i in 0..12 {
                let mut q = [0; 2];
                balance(&mut q, mask, i, 903);
                assert_eq!((mask & ((1 << q[0]) - 1)).count_ones() as usize, i % k);
                counts[q[0] as usize][q[1] as usize] += 1;
            }
            assert!(counts
                .iter()
                .flatten()
                .all(|&v| v == 0 || v == 12 / (k * (k - 1))));
        }
    }

    #[test]
    fn world_keeps_public_window_and_rejects_repeated_holes() {
        let fr = Frame {
            cap: 0,
            rows: &[1, 4, 16],
            q: [0, 1, 2, 3, 4, 5, 6],
            mask: 0b1001010,
            rem: 47,
            locks: 53,
        };
        for i in 0..76 {
            let w = fr.world(i);
            assert_eq!(&w.pieces[..7], &fr.q);
            assert_eq!(&w.holes[..3], fr.rows);
            assert!(w.holes.windows(2).all(|v| v[0] != v[1]));
            let mut m = fr.mask;
            for &p in &w.pieces[7..] {
                if m == 0 {
                    m = 127;
                }
                assert!(m & (1 << p) != 0);
                m ^= 1 << p;
            }
        }
    }
}
