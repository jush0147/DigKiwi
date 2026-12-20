//! Score the same short race under two different continuation policies.
//! Only the proposed first placement will be played. All chance inputs
//! come from the visible spawn, the residual bag and a fixed quadrature.
use super::*;
use crate::decision::Observation;
use std::sync::OnceLock;

type Route = (FastPlace, Vec<Input>, i32, usize);

pub(super) fn estimates(f: &[i32], dig: i32) -> [i32; 6] {
    static MODELS: OnceLock<[reach::Model; 2]> = OnceLock::new();
    let [mean, curve] = MODELS.get_or_init(|| {
        [
            reach::Model::read(include_str!(
                "../../../../../research/convert/development/mean.txt"
            )),
            reach::Model::read(include_str!(
                "../../../../../research/convert/development/curve.txt"
            )),
        ]
    });
    let mut x = Vec::with_capacity(f.len() + 2);
    x.push(0);
    x.extend_from_slice(f);
    x.push(0);
    let mut out = [0; 6];
    for k in 0..2 {
        x[0] = k as i32;
        out[k] = dig * 1000 + mean.eval(&x);
        for j in 0..2 {
            // The fitted distribution covers 11..13. For the longer
            // proxy clip easier targets at 11 and give harder ones no credit.
            let target = 12 + j as i32 - dig;
            if target > 13 {
                continue;
            }
            *x.last_mut().unwrap() = target.max(11);
            let z = curve.eval(&x) as f64 / 1000.;
            out[2 + 2 * k + j] = (1e6 / (1. + (-z).exp())).round() as i32;
        }
    }
    out
}

fn roll(rng: &mut u64) -> u32 {
    *rng ^= *rng << 13;
    *rng ^= *rng >> 7;
    *rng ^= *rng << 17;
    (*rng >> 32) as u32
}

fn refill(o: &mut Observation, n: usize, rng: &mut u64) {
    for y in (0..n).rev() {
        loop {
            let row = 1023 ^ (1 << (((roll(rng) % 18 + 1) / 2) as u16));
            if row != o.rows[y + 1] {
                o.rows[y] = row;
                break;
            }
        }
    }
}

impl Pilot {
    // A cheap receding-horizon player. Replan after each reveal. The
    // move chooser has no access to the generator or the unrevealed suffix.
    fn follow(&mut self, o: &Observation) -> Option<Move> {
        let g = o.garbage_rows as usize;
        let mut h = [0; 20];
        for d in 0..g {
            h[d] = ROW ^ o.rows[g - 1 - d] as u64;
        }
        let mut cap = 0;
        for &row in o.rows[g..g + 6].iter().rev() {
            cap = cap << 10 | row as u64;
        }
        let id = |p| "IOTSZJL".find(p).unwrap() as u8;
        let mut first = Vec::new();
        let mut layer = vec![Item {
            cap,
            hand: id(o.hold?),
            ..Default::default()
        }];
        let mut tmp = Vec::new();
        let end = g.min(6);
        for depth in 1..=end {
            let c = if depth == 1 {
                o.current
            } else {
                o.next[depth - 2]
            };
            self.work.layer(
                &self.flux,
                &layer,
                &mut tmp,
                &h,
                id(c),
                100,
                depth,
                16,
                &mut first,
                true,
                depth == end,
            );
            if tmp.is_empty() {
                return None;
            }
            std::mem::swap(&mut tmp, &mut layer);
        }
        first.get(layer[0].roots.trailing_zeros() as usize).copied()
    }

    // The two roots consume the same hypothetical piece and hole streams
    // at their own reveal times. Beyond six rows abstain on the whole pair.
    fn forward(
        &mut self,
        mut o: Observation,
        mut holes: u64,
        sample: usize,
        first: u8,
    ) -> Option<[i32; 3]> {
        let mut bag = 0x68d24f213b6ca147u64.wrapping_mul(1 + sample as u64);
        let left = o.remaining;
        for _ in 0..6 {
            let mv = self.follow(&o)?;
            let g = o.garbage_rows as usize;
            let fp = self.placement(mv, g);
            let mut b = FastBoard::empty();
            b.garbage_rows = g as u8;
            for (j, &r) in o.rows.iter().enumerate() {
                if r != 0 {
                    b.data[j] |= r;
                    b.rows = j as u8 + 1;
                }
            }
            let form = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
            let (lines, dig, _) = b.place_and_sift(form, fp.norm_i, fp.norm_j);
            let start = b.garbage_rows as usize;
            if start < 2 || b.rows as usize > start + 6 {
                return None;
            }
            let height = if lines == 0 { 9 } else { start.max(3) };
            let mut bits = o.bag_mask().ok()?;
            for _ in 0..roll(&mut bag) % bits.count_ones() {
                bits &= bits - 1;
            }
            if fp.did_hold {
                o.hold = Some(o.current);
            }
            o.current = o.next[0];
            o.next.rotate_left(1);
            o.next[4] = b"IOTSZJL"[bits.trailing_zeros() as usize] as char;
            o.remaining -= u16::from(dig);
            o.locked += 1;
            o.garbage_rows = height as u16;
            o.rows = [0; 20];
            for j in 0..b.rows as usize {
                o.rows[j + height - start] = b.data[j] & 1023;
            }
            refill(&mut o, height - start, &mut holes);
        }
        let v = estimates(
            &self.reach_features(&o)?,
            i32::from(left - o.remaining) + i32::from(first) - 4,
        );
        Some([v[0], v[2], v[4]])
    }

    pub(super) fn chance(
        &mut self,
        s: &Snapshot,
        ctx: GameContext,
        locks: usize,
        fp: FastPlace,
    ) -> Option<[i32; 7]> {
        let mut b = FastBoard::from_basic_matrix(&s.matrix, ctx.garbage_rows?);
        let form = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (clears, dug, _) = b.place_and_sift(form, fp.norm_i, fp.norm_j);
        let start = b.garbage_rows as usize;
        if start < 2 || b.rows as usize > start + 6 {
            return None;
        }
        let g = if clears == 0 { 9 } else { start.max(3) };
        let mut o = Observation {
            rows: [0; 20],
            locked: locks as u16 + 1,
            remaining: ctx.remaining_garbage? - u16::from(dug),
            garbage_rows: g as u16,
            current: s.queue[1].as_char(),
            hold: Some(if fp.did_hold { s.queue[0] } else { s.hold? }.as_char()),
            next: std::array::from_fn(|j| s.queue[(j + 2).min(5)].as_char()),
        };
        for j in 0..b.rows as usize {
            o.rows[j + g - start] = b.data[j] & 1023;
        }
        let mask = ctx.next_bag_mask?;
        let count = mask.count_ones() as usize;
        let n = count * 7usize.div_ceil(count);
        let mut total = [0; 7];
        for j in 0..n {
            let mut bits = mask;
            for _ in 0..j % count {
                bits &= bits - 1;
            }
            o.next[4] = b"IOTSZJL"[bits.trailing_zeros() as usize] as char;
            let mut rng = 0xac719a53ebd249efu64.wrapping_mul(1 + j as u64);
            refill(&mut o, g - start, &mut rng);
            let v = estimates(&self.reach_features(&o)?, i32::from(dug));
            let [mean, tail, other] = self.forward(o.clone(), rng, j, dug)?;
            let values = [v[0], v[2], v[3], v[4] + 2 * v[5], mean + 4000, tail, other];
            for k in 0..7 {
                total[k] += values[k];
            }
        }
        Some(total.map(|x| x / n as i32))
    }

    pub(super) fn convert(
        &mut self,
        ai: &mut FastAI,
        s: &Snapshot,
        ctx: GameContext,
        locks: usize,
        wide: Route,
    ) -> Route {
        if !(12..120).contains(&locks)
            || s.hold.is_none()
            || ctx.remaining_garbage.unwrap() <= 20
            || ctx.garbage_rows.unwrap() < 3
        {
            return wide;
        }
        let Some(flux) = ai.search_with_ctx(s, ctx) else {
            return wide;
        };
        if wide.1 == flux.inputs {
            return wide;
        }
        #[cfg(feature = "pivotal-audit")]
        {
            self.alternative = Some(flux.inputs.clone());
        }
        let Some(a) = self.chance(s, ctx, locks, wide.0) else {
            return wide;
        };
        let Some(b) = self.chance(s, ctx, locks, flux.best_place) else {
            return wide;
        };
        self.allocation[0] = 1;
        for k in 0..7 {
            self.allocation[k + 1] = b[k] - a[k];
        }
        if prefer(&self.allocation) {
            self.allocation[0] = 2;
            (flux.best_place, flux.inputs, wide.2, wide.3)
        } else {
            wide
        }
    }
}

// Differences are Flux-first minus Wide-first. Probabilities use millionths.
// Require both continuation estimates to improve after replanning. Protect
// against a large loss in the shorter, less model-dependent race.
fn prefer(x: &[i32; 8]) -> bool {
    x[6].min(x[7]) > 1_000 && x[2] + 2 * x[3] >= -50_000
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn both_continuations_and_the_short_guard_are_required() {
        let mut x = [0; 8];
        x[6] = 1_001;
        x[7] = 1_000;
        assert!(!prefer(&x));
        x[7] += 1;
        x[2] = -30_000;
        x[3] = -10_000;
        assert!(prefer(&x));
        x[3] -= 1;
        assert!(!prefer(&x));
    }

    #[test]
    fn sampled_rows_are_single_holes_without_adjacent_repeats() {
        let mut o = Observation {
            rows: [0; 20],
            garbage_rows: 9,
            current: 'Z',
            hold: Some('I'),
            next: ['L', 'T', 'O', 'S', 'J'],
            locked: 10,
            remaining: 95,
        };
        o.rows[6] = 1022;
        for j in 1..=12 {
            let mut rng = 0xac719a53ebd249efu64.wrapping_mul(j);
            refill(&mut o, 6, &mut rng);
            assert!(o.rows[..7].iter().all(|r| r.count_ones() == 9));
            assert!(o.rows[..7].windows(2).all(|w| w[0] != w[1]));
        }
    }
}
