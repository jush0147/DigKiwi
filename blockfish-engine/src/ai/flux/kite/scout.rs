//! Generate legal first placements without deciding who wins. The ranking
//! stage sees differences against the same Wide root and the same reveals.
use super::*;

type Route = (FastPlace, Vec<Input>, i32, usize);
const FLUX: u8 = 1;
const SHORT: u8 = 2;
const SECOND: u8 = 4;

struct Offer {
    sources: u8,
    place: FastPlace,
    inputs: Vec<Input>,
}

fn add(pool: &mut Vec<Offer>, place: FastPlace, inputs: Vec<Input>, sources: u8) {
    if let Some(old) = pool.iter_mut().find(|x| x.inputs == inputs) {
        old.sources |= sources;
    } else if pool.len() < 3 {
        pool.push(Offer {
            sources,
            place,
            inputs,
        });
    }
}

// Frozen nonnegative ridge fit on paired action differences. Quantize to
// thousandths, saturate outliers, and require a margin over the incumbent.
fn rank(x: [i32; 9]) -> i64 {
    static MODEL: std::sync::OnceLock<[i64; 19]> = std::sync::OnceLock::new();
    let theta = MODEL.get_or_init(|| {
        let mut words = include_str!("../../../../../research/scout/development/weights.txt")
            .split_whitespace()
            .map(|s| s.parse::<i64>().unwrap());
        let parameters = std::array::from_fn(|_| words.next().unwrap());
        assert!(words.next().is_none());
        parameters
    });
    x.iter().enumerate().fold(-theta[18], |total, (i, &v)| {
        total + (1000 * i64::from(v) / theta[i]).clamp(-1800, 1800) * theta[9 + i]
    })
}

impl Pilot {
    pub(super) fn scout(
        &mut self,
        ai: &mut FastAI,
        s: &Snapshot,
        ctx: GameContext,
        locks: usize,
        cap: u64,
        rows: &[u64],
        known: &[u8],
        first: &[Move],
        order: &[((i64, i64), usize)],
        unit: i64,
        headroom: &[i32; 128],
        cost: i32,
    ) -> Option<Route> {
        let g = rows.len();
        let rem = ctx.remaining_garbage? as usize;
        let mut pool = Vec::with_capacity(3);
        let base = self.placement(first[order[0].1], g);
        let keys = ai.inputs_for_place(&s.matrix, base)?;
        let nodes = self.work.nodes;
        add(&mut pool, base, keys, 0);
        if let Some(flux) = ai.search_with_ctx(s, ctx) {
            add(&mut pool, flux.best_place, flux.inputs, FLUX);
        }
        let width = match locks {
            8..=19 => 24,
            20..=35 => 48,
            _ => 96,
        };
        let mut holes = [0; 16];
        holes[..g].copy_from_slice(rows);
        let moves = self.flux.run(cap, &holes, known, rem, g, true, width, true);
        for node in moves {
            let fp = self.placement(node.first, g);
            if let Some(keys) = ai.inputs_for_place(&s.matrix, fp) {
                add(&mut pool, fp, keys, SHORT);
                break;
            }
        }
        let score = |i: usize| (order[i].0).1;
        if order.len() > 1 && score(0) - score(1) <= 180 * unit {
            let fp = self.placement(first[order[1].1], g);
            if let Some(keys) = ai.inputs_for_place(&s.matrix, fp) {
                add(&mut pool, fp, keys, SECOND);
            }
        }
        #[cfg(feature = "scout-audit")]
        self.offers
            .push(serde_json::json!([pool[0].sources, pool[0].inputs]));
        let mut chosen = 0;
        let mut best = 0;
        if pool.len() > 1 {
            let baseline = self.chance(s, ctx, locks, base);
            for (k, item) in pool.iter().enumerate().skip(1) {
                let p = item.place;
                let index = order.iter().position(|&(_, i)| {
                    let a = self.placement(first[i], g);
                    (a.color_idx, a.norm_i, a.norm_j, a.tf.2, a.did_hold)
                        == (p.color_idx, p.norm_i, p.norm_j, p.tf.2, p.did_hold)
                });
                let (deficit, upside) = index.map_or((-1100, -1100), |i| {
                    (
                        ((score(i) - score(0)) / unit) as i32,
                        (headroom[order[i].1] - headroom[order[0].1]) / 12,
                    )
                });
                let features = baseline.and_then(|a| {
                    let b = self.chance(s, ctx, locks, p)?;
                    let mut v = [0; 9];
                    for j in 0..7 {
                        v[j] = b[j] - a[j];
                    }
                    v[7] = deficit;
                    v[8] = upside;
                    Some(v)
                });
                #[cfg(feature = "scout-audit")]
                self.offers
                    .push(serde_json::json!([item.sources, item.inputs, features]));
                if let Some(x) = features {
                    let gain = rank(x);
                    if gain > best {
                        best = gain;
                        chosen = k;
                    }
                }
            }
        }
        let pick = pool.swap_remove(chosen);
        Some((pick.place, pick.inputs, cost, nodes))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ties_and_unfavorable_evidence_keep_the_incumbent() {
        assert!(rank([0; 9]) < 0);
        assert!(rank([i32::MIN; 9]) < rank([0; 9]));
        assert!(rank([i32::MAX; 9]) > 0);
        for i in 0..9 {
            let mut v = [0; 9];
            v[i] = i32::MAX;
            assert!(rank(v) >= rank([0; 9]));
        }
    }

    #[test]
    fn clipping_and_signed_division_are_symmetric() {
        let x = [332, -49075, -45, 118, 990, 15557, 67001, -54, 1277];
        assert_eq!(rank(x) + rank(x.map(|a| -a)), 2 * rank([0; 9]));
        assert_eq!(rank([i32::MAX; 9]), rank([10_000_000; 9]));
    }
}
