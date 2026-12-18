//! Allocate work to disagreements between two evaluations of the SAME leaves.
//! No elapsed time, host draw, private queue or history is used by this policy.
use super::*;

const CREDIT: i32 = 1100;
const BEAM: usize = 256;
const FIRST: usize = 128;

struct Ballot {
    cost: i32,
    value: [i32; FIRST],
    leaders: u128,
}

impl Ballot {
    fn new(layer: &[Item]) -> Self {
        let cost = layer[0].cost;
        let mut value = [0; FIRST];
        let mut leaders = 0;
        let mut seen = 0;
        for x in layer.iter().take_while(|x| x.cost < cost + CREDIT) {
            if x.cost == cost {
                leaders |= x.roots;
            }
            let mut fresh = x.roots & !seen;
            while fresh != 0 {
                let i = fresh.trailing_zeros() as usize;
                fresh &= fresh - 1;
                value[i] = CREDIT - (x.cost - cost);
            }
            seen |= x.roots;
        }
        Self {
            cost,
            value,
            leaders,
        }
    }
}

struct Ranking {
    order: Vec<usize>,
    blend: [i32; FIRST],
    plain: usize,
    tilted: usize,
    gap: i32,
    joint: usize,
}

fn rank(roots: &[usize], prefix: &Ballot, votes: &[(Ballot, Ballot)]) -> Ranking {
    let mut plain = [0i64; FIRST];
    let mut tilted = [0i64; FIRST];
    let mut weights = 0;
    let anchor = votes.iter().map(|v| v.1.cost).min().unwrap_or(0);
    for (a, b) in votes {
        let weight = (1000. * (-1.1 * (b.cost - anchor) as f64 / 1000.).exp())
            .round()
            .max(1.) as i64;
        weights += weight;
        for &i in roots {
            plain[i] += i64::from(a.value[i]);
            tilted[i] += weight * i64::from(b.value[i]);
        }
    }
    let mut blend = [0; FIRST];
    for &i in roots {
        let p = i64::from(prefix.value[i]);
        plain[i] = 100 * plain[i] / (votes.len() as i64).max(1) + 15 * p;
        tilted[i] = 100 * tilted[i] / weights.max(1) + 15 * p;
        blend[i] = ((plain[i] + tilted[i]) / 230) as i32;
    }
    let top = |score: &[i64; FIRST]| *roots.iter().min_by_key(|&&i| -score[i]).unwrap();
    let mut order = roots.to_vec();
    order.sort_by_key(|&i| -blend[i]);
    let mut gap = CREDIT;
    let mut joint = 0;
    if order.len() > 1 {
        let (i, j) = (order[0], order[1]);
        gap = blend[i] - blend[j];
        let pair = (1u128 << i) | (1u128 << j);
        joint = votes
            .iter()
            .filter(|(a, b)| a.leaders & b.leaders & pair == pair)
            .count();
    }
    Ranking {
        plain: top(&plain),
        tilted: top(&tilted),
        order,
        blend,
        gap,
        joint,
    }
}

// Queue and rounded hole kernels are identical to Kite. Start each world from
// the original public mask. Unknowns are never copied between real turns.
struct World {
    q: [u8; 16],
    h: [u64; 20],
    mask: u8,
}
fn world(
    rng: &mut u64,
    sample: usize,
    known: &[u8],
    mask: u8,
    h: &[u64; 20],
    g: usize,
    horizon: usize,
) -> World {
    let mut w = World {
        q: [0; 16],
        h: *h,
        mask,
    };
    w.q[..known.len()].copy_from_slice(known);
    let mut draw = || {
        *rng ^= *rng << 13;
        *rng ^= *rng >> 7;
        *rng ^= *rng << 17;
        (*rng >> 32) as u32
    };
    for j in known.len()..=horizon {
        if w.mask == 0 {
            w.mask = 127;
        }
        let mut p = w.mask;
        let offset = if j == known.len() {
            sample as u32
        } else {
            draw()
        } % p.count_ones();
        for _ in 0..offset {
            p &= p - 1;
        }
        w.q[j] = p.trailing_zeros() as u8;
        w.mask ^= 1 << w.q[j];
    }
    for j in g..w.h.len() {
        loop {
            let x = 1 << ((draw() % 18 + 1) / 2);
            if w.h[j - 1] != x {
                w.h[j] = x;
                break;
            }
        }
    }
    w
}

impl Pilot {
    // Shared sampled suffix. For the scout keep both scores on a single
    // expansion. For the comparison, each candidate gets its own quota.
    fn explore(
        &mut self,
        start: &[Item],
        from: usize,
        w: &World,
        rem: usize,
        horizon: usize,
        width: usize,
    ) -> Option<(Ballot, Ballot)> {
        let mut layer = start[..start.len().min(width)].to_vec();
        let mut tmp = Vec::new();
        for t in from + 1..=horizon {
            self.work.layer(
                &self.flux,
                &layer,
                &mut tmp,
                &w.h,
                w.q[t],
                rem,
                t,
                width,
                &mut Vec::new(),
                true,
                t == horizon,
            );
            if tmp.is_empty() {
                return None;
            }
            std::mem::swap(&mut layer, &mut tmp);
        }
        let a = Ballot::new(&layer);
        tail::rerank(&self.flux, &mut layer, &w.h, w.mask, false);
        Some((a, Ballot::new(&layer)))
    }

    // Rebuild the prefix FORCED to begin with each proposed placement. A
    // root pruned by an unrelated competing root can now recover. Giving
    // both candidates the same unseen draws reduces comparison variance.
    fn challenge(
        &mut self,
        roots: [usize; 2],
        cap: u64,
        rem: usize,
        h: &[u64; 20],
        g: usize,
        known: &[u8],
        mask: u8,
        shared: usize,
        held: bool,
        rng: &mut u64,
    ) -> Option<i32> {
        let begin = Item {
            cap,
            hand: known[0],
            ..Default::default()
        };
        let mut choices = Vec::new();
        self.work.layer(
            &self.flux,
            &[begin],
            &mut choices,
            h,
            known[1],
            rem,
            1,
            768,
            &mut Vec::new(),
            held,
            false,
        );
        let mut starts = [Vec::new(), Vec::new()];
        for (dst, root) in starts.iter_mut().zip(roots.iter()) {
            let x = choices.iter().find(|x| x.roots & (1u128 << root) != 0)?;
            dst.push(*x);
            let mut tmp = Vec::new();
            for t in 2..=shared {
                self.work.layer(
                    &self.flux,
                    dst,
                    &mut tmp,
                    h,
                    known[t],
                    rem,
                    t,
                    240,
                    &mut Vec::new(),
                    true,
                    t == shared,
                );
                if tmp.is_empty() {
                    return None;
                }
                std::mem::swap(dst, &mut tmp);
            }
        }
        let mut advantages = vec![];
        // Compare full-horizon paired values, never a partial depth to a
        // complete one. If the compact search fails, retain the shared vote.
        for j in 0..8 {
            let w = world(rng, j, known, mask, h, g, 12);
            let (a, b) = self.explore(&starts[0], shared, &w, rem, 12, 88)?;
            let (c, d) = self.explore(&starts[1], shared, &w, rem, 12, 88)?;
            let gain = ((a.cost - c.cost) + (b.cost - d.cost)) / 2;
            advantages.push((b.cost.min(d.cost), gain.clamp(-1100, 1100)));
        }
        let best = advantages.iter().map(|v| v.0).min()?;
        let mut sum = 0;
        let mut count = 0;
        for (cost, gain) in advantages {
            // Give favorable futures extra influence without letting a
            // single optimistic world dominate the comparison.
            let weight = 300 + (700. * (-1.1 * (cost - best) as f64 / 1000.).exp()).round() as i32;
            sum += gain * weight;
            count += weight;
        }
        Some(sum / count)
    }

    pub(super) fn pivotal(
        &mut self,
        ai: &mut FastAI,
        s: &Snapshot,
        cap: u64,
        g: usize,
        rem: usize,
        prefix: &[Item],
        first: &[Move],
        shared: usize,
        known: &[u8],
        mask: u8,
        holes: &[u64; 20],
        mut rng: u64,
        #[cfg(feature = "reach-study")] locks: usize,
    ) -> Option<(FastPlace, Vec<Input>, i32, usize)> {
        let mut seen = 0;
        let mut roots = vec![];
        for x in prefix {
            let mut fresh = x.roots & !seen;
            while fresh != 0 {
                roots.push(fresh.trailing_zeros() as usize);
                fresh &= fresh - 1;
            }
            seen |= x.roots;
        }
        if roots.is_empty() {
            return None;
        }
        let prior = Ballot::new(prefix);
        let mut votes = vec![];
        let adaptive = self.study != Some(Strategy::Blend);
        let mut stage = 1;
        if roots.len() > 1 {
            for j in 0..12 {
                let w = world(&mut rng, j, known, mask, holes, g, 10);
                let Some(v) = self.explore(prefix, shared, &w, rem, 10, BEAM) else {
                    break;
                };
                votes.push(v);
                if j == 5 {
                    let r = rank(&roots, &prior, &votes);
                    self.allocation[1] = r.gap;
                    self.allocation[2] = r.joint as i32;
                    self.allocation[3] = i32::from(r.plain != r.tilted);
                    if adaptive && r.plain == r.tilted && (r.gap >= 140 || r.joint >= 5) {
                        stage = 2;
                        break;
                    }
                    stage = 3;
                }
            }
        }
        let mut r = rank(&roots, &prior, &votes);
        let lead = r.order[0];
        self.allocation[4] = r.gap;
        self.allocation[5] = r.joint as i32;
        self.allocation[6] = i32::from(r.plain != r.tilted);
        if adaptive
            && votes.len() == 12
            && r.order.len() >= 2
            && r.joint < 8
            && (r.plain != r.tilted || r.gap < 100)
        {
            let second = r.order[1];
            stage = 4;
            if let Some(delta) = self.challenge(
                [lead, second],
                cap,
                rem,
                holes,
                g,
                known,
                mask,
                shared,
                s.hold.is_some(),
                &mut rng,
            ) {
                self.allocation[7] = delta;
                if delta > 40 + r.gap / 2 {
                    r.order.swap(0, 1);
                    stage = 5;
                }
            }
        }
        self.allocation[0] = stage;
        #[cfg(feature = "reach-study")]
        if self.study == Some(Strategy::Reach)
            && s.hold.is_some()
            && r.order.len() >= 2
            && self.compare_reach(
                [first[r.order[0]], first[r.order[1]]],
                cap,
                holes,
                g,
                known,
                mask,
                rem,
                161usize.saturating_sub(locks),
                r.gap,
            )
        {
            r.order.swap(0, 1);
        }
        // Only the offline probe asks for the runner-up. Do not spend
        // extra pathfinding work or retain input sequences in play builds.
        #[cfg(feature = "pivotal-audit")]
        let alternative = r.order.get(1).map(|&i| self.placement(first[i], g));
        let mut best = None;
        for idx in r.order {
            let haste = self.study == Some(Strategy::Haste);
            let loss = r.blend[lead] - r.blend[idx];
            if best.is_some() && (!haste || stage >= 4 || loss > 75) {
                break;
            }
            let mut fp = self.placement(first[idx], g);
            if haste && s.hold == Some(s.queue[0]) {
                fp.did_hold = false;
            }
            if let Some(keys) = ai.inputs_for_place(&s.matrix, fp) {
                let cost = loss + 24 * keys.len() as i32;
                if best.as_ref().map_or(true, |(v, _)| cost < *v) {
                    best = Some((cost, (fp, keys, prefix[0].cost, self.work.nodes)));
                }
            }
        }
        #[cfg(feature = "pivotal-audit")]
        if self.study == Some(Strategy::Blend) {
            self.alternative = alternative.and_then(|fp| ai.inputs_for_place(&s.matrix, fp));
        }
        best.map(|(_, v)| v)
    }
}
