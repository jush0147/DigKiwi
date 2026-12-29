//! Selective non-clairvoyant CRN rollout verifier for 4-PPS study.
//! Strict observability: inner rollout steps and terminal settle only ever read
//! visible (cap, hand, Next-5, remaining bag mask, visible garbage holes).
use super::*;
use std::time::Instant;

#[derive(Clone, Copy, Debug)]
pub struct RolloutSpec {
    pub steps: usize,
    pub worlds: usize,
    pub inner_w: usize,
    pub inner_worlds: usize,
    pub inner_width: usize,
    pub inner_h: usize,
    pub inner_final: usize,
    pub settle_w: usize,
    pub settle_worlds: usize,
    pub settle_width: usize,
    pub settle_h: usize,
    pub settle_final: usize,
    pub seed_salt: u64,
}

pub const FROZEN_V2_SPEC: RolloutSpec = RolloutSpec {
    steps: 2,
    worlds: 16,
    inner_w: 64,
    inner_worlds: 6,
    inner_width: 28,
    inner_h: 7,
    inner_final: 8,
    settle_w: 96,
    settle_worlds: 8,
    settle_width: 48,
    settle_h: 9,
    settle_final: 12,
    seed_salt: 0x4444_5555_6666_7777,
};

#[derive(Clone, Copy, Debug)]
pub struct Top2Context {
    pub rem: usize,
    pub g: usize,
    pub q_vis: [u8; 7],
    pub raw_mask: u8,
    pub holes_vis: [u64; 10],
    pub m1_after: (u64, u8, u8),
    pub m2_after: (u64, u8, u8),
    pub gap_milli: f64,
    pub base_ms: f64,
}

#[derive(Clone, Copy, Debug)]
pub struct RolloutPairResult {
    pub mean_diff_milli: f64,
    pub se_diff_milli: f64,
    pub overflows: usize,
    pub elapsed_ms: f64,
}

struct FutureWorld {
    q: [u8; 32],
    mask_after: [u8; 32],
    holes: [u64; 32],
    settle_seed: u64,
}

#[inline]
fn xorshift(rng: &mut u64) -> u32 {
    *rng ^= *rng << 13;
    *rng ^= *rng >> 7;
    *rng ^= *rng << 17;
    (*rng >> 32) as u32
}

#[inline]
fn funnel_width(base_width: usize, step_idx: usize) -> usize {
    // Same proportional taper as #246 [192, 128, 96, 64, 48] = [1, 2/3, 1/2, 1/3, 1/4].
    let scaled = match step_idx {
        0 => base_width,
        1 => (base_width * 2) / 3,
        2 => base_width / 2,
        3 => base_width / 3,
        _ => base_width / 4,
    };
    scaled.max(16)
}

fn fill_future_holes(holes: &mut [u64], start: usize, rng: &mut u64) {
    for j in start..holes.len() {
        let prev = if j > 0 { holes[j - 1] } else { 0 };
        loop {
            let x = (xorshift(rng) % 18 + 1) / 2;
            let col = 1u64 << x;
            if prev != col {
                holes[j] = col;
                break;
            }
        }
    }
}

/// Strictly visible single-step non-clairvoyant inner planner.
/// Returns `(next_cap, next_hand, delta_d)` of the chosen move, or `None` on compact overflow.
fn plan_compact_step(
    flux: &Search,
    work: &mut Scratch,
    cap: u64,
    hand: u8,
    vis_q_six: &[u8], // length 6: [cur, n0, n1, n2, n3, n4]
    raw_mask: u8,
    vis_holes: &[u64],
    rem: usize,
    spec: &RolloutSpec,
    rng_seed: u64,
) -> Option<(u64, u8, u8)> {
    let g = vis_holes.len();
    let mut holes = [0u64; 20];
    holes[..g].copy_from_slice(vis_holes);

    let mut q = [0u8; 16];
    q[0] = hand;
    q[1..7].copy_from_slice(vis_q_six);
    let mut n = 7usize;
    let mut mask = if raw_mask == 0 { 127 } else { raw_mask };
    if mask.count_ones() == 1 {
        q[n] = mask.trailing_zeros() as u8;
        n += 1;
        mask = 127;
    }
    work.bag = mask;

    let horizon = spec.inner_h.min(rem.max(1));
    let shared = (n - 1).min(if g == rem { n } else { g }).min(horizon);
    let mut first = Vec::new();
    let mut first_after: Vec<(u64, u8, u8)> = Vec::new();
    let mut prefix = vec![Item {
        cap,
        hand: q[0],
        ..Default::default()
    }];
    let mut tmp = Vec::new();

    for depth in 1..=shared {
        if depth == 1 {
            work.layer_with_after(
                flux,
                &prefix,
                &mut tmp,
                &holes,
                q[depth],
                rem,
                depth,
                spec.inner_w,
                &mut first,
                &mut first_after,
                true,
                depth == shared,
            );
        } else {
            work.layer(
                flux,
                &prefix,
                &mut tmp,
                &holes,
                q[depth],
                rem,
                depth,
                spec.inner_w,
                &mut vec![],
                true,
                depth == shared,
            );
        }
        std::mem::swap(&mut prefix, &mut tmp);
        if prefix.is_empty() {
            return None;
        }
        if prefix[0].cost == GOAL {
            break;
        }
    }

    let mut available = 0u128;
    for x in &prefix {
        available |= x.roots;
    }
    if available == 0 {
        return None;
    }
    if available.count_ones() == 1 {
        let idx = available.trailing_zeros() as usize;
        return first_after.get(idx).copied();
    }

    const MARGIN: i32 = 1100;
    const PRIOR: i64 = 15;
    let mut scores = [0i64; 128];
    let mut samples = 0i64;

    if prefix[0].cost != GOAL && horizon > shared {
        let mut rng = rng_seed ^ cap.wrapping_mul(0x9e3779b97f4a7c15) ^ (rem as u64);
        if rng == 0 {
            rng = 0x519633d25dcd4e1u64;
        }
        let mut layer = Vec::with_capacity(spec.inner_width);
        let mut w_tmp = Vec::with_capacity(spec.inner_width);
        let mut w_holes = holes;
        let mut w_q = q;

        for i in 0..spec.inner_worlds {
            let mut m = mask;
            for j in n..=horizon {
                if m == 0 {
                    m = 127;
                }
                let mut p = m;
                let idx = if j == n {
                    i as u32 % m.count_ones()
                } else {
                    xorshift(&mut rng) % m.count_ones()
                };
                for _ in 0..idx {
                    p &= p - 1;
                }
                w_q[j] = p.trailing_zeros() as u8;
                m ^= 1 << w_q[j];
            }
            fill_future_holes(&mut w_holes, g, &mut rng);
            work.bag = if m == 0 { 127 } else { m };

            layer.clear();
            let w0 = funnel_width(spec.inner_width, 0);
            layer.extend_from_slice(&prefix[..prefix.len().min(w0)]);
            for (step_idx, depth) in (shared + 1..=horizon).enumerate() {
                let cur_w = funnel_width(spec.inner_width, step_idx);
                work.layer(
                    flux,
                    &layer,
                    &mut w_tmp,
                    &w_holes,
                    w_q[depth],
                    rem,
                    depth,
                    cur_w,
                    &mut vec![],
                    true,
                    depth == horizon,
                );
                if w_tmp.is_empty() {
                    break;
                }
                std::mem::swap(&mut w_tmp, &mut layer);
                if layer[0].cost == GOAL {
                    break;
                }
            }
            if let (Some(net), true) = (&flux.net, !layer.is_empty() && layer[0].cost != GOAL) {
                layer.truncate(spec.inner_final);
                let r0 = layer[0].roots;
                let same_roots = layer.iter().all(|x| x.roots == r0);
                if !same_roots {
                    let boards: Vec<_> = layer
                        .iter()
                        .map(|x| (x.cap, x.hand, &w_holes[x.d as usize..x.d as usize + 4]))
                        .collect();
                    net.values(&mut work.room, &boards, work.bag, |k, v| {
                        let x = &mut layer[k];
                        let fade = ((rem - x.d as usize) as f32 / 10.).min(1.);
                        x.cost += (1000. * fade * v) as i32;
                    });
                    layer.sort_unstable_by_key(|x| x.cost);
                }
            }
            if !layer.is_empty() {
                let top = layer[0].cost;
                samples += 1000;
                let mut seen = 0u128;
                for x in layer.iter().take_while(|x| x.cost < top + MARGIN) {
                    let credit = MARGIN - (x.cost - top);
                    let mut fresh = x.roots & !seen;
                    while fresh != 0 {
                        let idx = fresh.trailing_zeros() as usize;
                        fresh &= fresh - 1;
                        scores[idx] += 1000 * i64::from(credit);
                    }
                    seen |= x.roots;
                }
            }
        }
    }

    let mut best_score = i64::MIN;
    let mut best_idx = 0usize;
    let mut seen = 0u128;
    for x in &prefix {
        let mut fresh = x.roots & !seen;
        while fresh != 0 {
            let idx = fresh.trailing_zeros() as usize;
            fresh &= fresh - 1;
            let bonus = (i64::from(MARGIN) - (x.cost - prefix[0].cost) as i64).max(0);
            let score = scores[idx] * 100 + bonus * (1 + samples * PRIOR);
            if score > best_score {
                best_score = score;
                best_idx = idx;
            }
        }
        seen |= x.roots;
    }
    first_after.get(best_idx).copied()
}

/// Strictly visible terminal evaluator: returns mean post-net.bin cost (milli-rows)
/// over `spec.settle_worlds` freshly imagined worlds.
fn settle_compact(
    flux: &Search,
    work: &mut Scratch,
    cap: u64,
    hand: u8,
    vis_q_six: &[u8],
    raw_mask: u8,
    vis_holes: &[u64],
    rem: usize,
    spec: &RolloutSpec,
    rng_seed: u64,
) -> Option<f64> {
    let g = vis_holes.len();
    let mut holes = [0u64; 20];
    holes[..g].copy_from_slice(vis_holes);

    let mut q = [0u8; 16];
    q[0] = hand;
    q[1..7].copy_from_slice(vis_q_six);
    let mut n = 7usize;
    let mut mask = if raw_mask == 0 { 127 } else { raw_mask };
    if mask.count_ones() == 1 {
        q[n] = mask.trailing_zeros() as u8;
        n += 1;
        mask = 127;
    }
    work.bag = mask;

    let horizon = spec.settle_h.min(rem.max(1));
    let shared = (n - 1).min(if g == rem { n } else { g }).min(horizon);
    let mut prefix = vec![Item {
        cap,
        hand: q[0],
        ..Default::default()
    }];
    let mut tmp = Vec::new();
    for depth in 1..=shared {
        work.layer(
            flux,
            &prefix,
            &mut tmp,
            &holes,
            q[depth],
            rem,
            depth,
            spec.settle_w,
            &mut vec![],
            true,
            depth == shared,
        );
        std::mem::swap(&mut prefix, &mut tmp);
        if prefix.is_empty() {
            return None;
        }
        if prefix[0].cost == GOAL {
            return Some(-1000.0 * rem as f64);
        }
    }

    let mut rng = rng_seed ^ 0xA5A5_5A5A_F0F0_0F0Fu64;
    if rng == 0 {
        rng = 0x1234_5678_9ABC_DEF0u64;
    }
    let mut layer = Vec::with_capacity(spec.settle_width);
    let mut w_tmp = Vec::with_capacity(spec.settle_width);
    let mut w_holes = holes;
    let mut w_q = q;
    let mut sum_cost = 0.0f64;
    let mut count = 0usize;

    for i in 0..spec.settle_worlds {
        let mut m = mask;
        for j in n..=horizon {
            if m == 0 {
                m = 127;
            }
            let mut p = m;
            let idx = if j == n {
                i as u32 % m.count_ones()
            } else {
                xorshift(&mut rng) % m.count_ones()
            };
            for _ in 0..idx {
                p &= p - 1;
            }
            w_q[j] = p.trailing_zeros() as u8;
            m ^= 1 << w_q[j];
        }
        fill_future_holes(&mut w_holes, g, &mut rng);
        work.bag = if m == 0 { 127 } else { m };

        layer.clear();
        let w0 = funnel_width(spec.settle_width, 0);
        layer.extend_from_slice(&prefix[..prefix.len().min(w0)]);
        for (step_idx, depth) in (shared + 1..=horizon).enumerate() {
            let cur_w = funnel_width(spec.settle_width, step_idx);
            work.layer(
                flux,
                &layer,
                &mut w_tmp,
                &w_holes,
                w_q[depth],
                rem,
                depth,
                cur_w,
                &mut vec![],
                true,
                depth == horizon,
            );
            if w_tmp.is_empty() {
                break;
            }
            std::mem::swap(&mut w_tmp, &mut layer);
            if layer[0].cost == GOAL {
                break;
            }
        }
        if !layer.is_empty() {
            if let (Some(net), true) = (&flux.net, layer[0].cost != GOAL) {
                layer.truncate(spec.settle_final);
                let boards: Vec<_> = layer
                    .iter()
                    .map(|x| (x.cap, x.hand, &w_holes[x.d as usize..x.d as usize + 4]))
                    .collect();
                net.values(&mut work.room, &boards, work.bag, |k, v| {
                    let x = &mut layer[k];
                    let fade = ((rem - x.d as usize) as f32 / 10.).min(1.);
                    x.cost += (1000. * fade * v) as i32;
                });
                layer.sort_unstable_by_key(|x| x.cost);
            }
            let c = if layer[0].cost == GOAL {
                -1000.0 * rem as f64
            } else {
                layer[0].cost as f64
            };
            sum_cost += c;
            count += 1;
        }
    }
    if count == 0 {
        None
    } else {
        Some(sum_cost / count as f64)
    }
}

fn rollout_one(
    flux: &Search,
    work: &mut Scratch,
    start: (u64, u8, u8),
    rem_root: usize,
    future: &FutureWorld,
    spec: &RolloutSpec,
) -> (f64, bool) {
    let (mut cap, mut hand, d0) = start;
    let mut dug = d0 as usize;
    let mut rem_now = rem_root.saturating_sub(dug);
    if rem_now == 0 {
        return (-1000.0 * dug as f64, false);
    }

    for t in 1..=spec.steps {
        let vis_g = rem_now.min(9);
        let vis_q = &future.q[t + 1..t + 7];
        let vis_mask = future.mask_after[t + 6];
        let vis_holes = &future.holes[dug..dug + vis_g];
        let step_seed = future.settle_seed.wrapping_add((t as u64) * 0x9e3779b97f4a7c15);
        match plan_compact_step(
            flux, work, cap, hand, vis_q, vis_mask, vis_holes, rem_now, spec, step_seed,
        ) {
            Some((nc, nh, dd)) => {
                cap = nc;
                hand = nh;
                dug += dd as usize;
                rem_now = rem_root.saturating_sub(dug);
                if rem_now == 0 {
                    return (-1000.0 * dug as f64, false);
                }
            }
            None => {
                return (30_000.0 - 1000.0 * dug as f64, true);
            }
        }
    }

    let t_settle = spec.steps + 1;
    let vis_g = rem_now.min(9);
    let vis_q = &future.q[t_settle + 1..t_settle + 7];
    let vis_mask = future.mask_after[t_settle + 6];
    let vis_holes = &future.holes[dug..dug + vis_g];
    match settle_compact(
        flux,
        work,
        cap,
        hand,
        vis_q,
        vis_mask,
        vis_holes,
        rem_now,
        spec,
        future.settle_seed,
    ) {
        Some(sc) => (sc - 1000.0 * dug as f64, false),
        None => (30_000.0 - 1000.0 * dug as f64, true),
    }
}

impl Pilot {
    pub fn eval_rollout_pair(
        &mut self,
        ctx: &Top2Context,
        spec: &RolloutSpec,
    ) -> RolloutPairResult {
        let t0 = Instant::now();
        let mut rng = 0x519633d25dcd4e1u64
            ^ ctx.m1_after.0.wrapping_mul(0x9e3779b97f4a7c15)
            ^ ctx.m2_after.0.wrapping_mul(0xbf58476d1ce4e5b9)
            ^ (ctx.rem as u64)
            ^ spec.seed_salt;
        if rng == 0 {
            rng = 0x94d049bb133111ebu64;
        }

        let mut futures = Vec::with_capacity(spec.worlds);
        for i in 0..spec.worlds {
            let mut q = [0u8; 32];
            let mut mask_after = [0u8; 32];
            q[..7].copy_from_slice(&ctx.q_vis);
            let mut m = if ctx.raw_mask == 0 { 127 } else { ctx.raw_mask };
            mask_after[6] = m;
            for j in 7..32 {
                if m == 0 {
                    m = 127;
                }
                let mut p = m;
                let idx = if j == 7 {
                    i as u32 % m.count_ones()
                } else {
                    xorshift(&mut rng) % m.count_ones()
                };
                for _ in 0..idx {
                    p &= p - 1;
                }
                q[j] = p.trailing_zeros() as u8;
                m ^= 1 << q[j];
                mask_after[j] = if m == 0 { 127 } else { m };
            }
            let mut holes = [0u64; 32];
            holes[..ctx.g].copy_from_slice(&ctx.holes_vis[..ctx.g]);
            fill_future_holes(&mut holes, ctx.g, &mut rng);
            let settle_seed = ((xorshift(&mut rng) as u64) << 32) | (xorshift(&mut rng) as u64);
            futures.push(FutureWorld {
                q,
                mask_after,
                holes,
                settle_seed,
            });
        }

        let flux = &self.flux;
        let m1 = ctx.m1_after;
        let m2 = ctx.m2_after;
        let rem = ctx.rem;
        let results = spread(&mut self.work, &mut self.crew, &futures, |work, fut| {
            let (c1, o1) = rollout_one(flux, work, m1, rem, fut, spec);
            let (c2, o2) = rollout_one(flux, work, m2, rem, fut, spec);
            (c2 - c1, usize::from(o1) + usize::from(o2))
        });

        let n = results.len() as f64;
        let mean = results.iter().map(|(d, _)| *d).sum::<f64>() / n;
        let var = if results.len() > 1 {
            results
                .iter()
                .map(|(d, _)| (d - mean) * (d - mean))
                .sum::<f64>()
                / (n - 1.0)
        } else {
            0.0
        };
        let se = (var / n).sqrt();
        let overflows: usize = results.iter().map(|(_, o)| *o).sum();
        let elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
        RolloutPairResult {
            mean_diff_milli: mean,
            se_diff_milli: se,
            overflows,
            elapsed_ms,
        }
    }

    /// Exact-completion non-clairvoyant endgame CRN rollout (`rem <= 14`).
    /// Rolls out both m1 and m2 strictly using visible Next-5 + visible holes until `dug == rem`
    /// (exact 100L finish, zero terminal heuristic/settle bias).
    /// Returns `(mean_lock_diff, se_lock_diff, overflows, elapsed_ms)` where `diff = locks(m2) - locks(m1)`.
    pub fn eval_endgame_finish_pair(
        &mut self,
        ctx: &Top2Context,
        worlds: usize,
    ) -> RolloutPairResult {
        struct EgFuture {
            q: [u8; 48],
            mask_after: [u8; 48],
            holes: [u64; 24],
            seed: u64,
        }

        const EG_INNER: RolloutSpec = RolloutSpec {
            steps: 0,
            worlds: 16,
            inner_w: 48,
            inner_worlds: 4,
            inner_width: 24,
            inner_h: 8,
            inner_final: 8,
            settle_w: 48,
            settle_worlds: 4,
            settle_width: 24,
            settle_h: 8,
            settle_final: 8,
            seed_salt: 0xE6E6_1234_5678_9ABC,
        };

        let t0 = Instant::now();
        let mut rng = 0x519633d25dcd4e1u64
            ^ ctx.m1_after.0.wrapping_mul(0x9e3779b97f4a7c15)
            ^ ctx.m2_after.0.wrapping_mul(0xbf58476d1ce4e5b9)
            ^ (ctx.rem as u64)
            ^ EG_INNER.seed_salt;
        if rng == 0 {
            rng = 0x94d049bb133111ebu64;
        }

        let mut futures = Vec::with_capacity(worlds);
        for i in 0..worlds {
            let mut q = [0u8; 48];
            let mut mask_after = [0u8; 48];
            q[..7].copy_from_slice(&ctx.q_vis);
            let mut m = if ctx.raw_mask == 0 { 127 } else { ctx.raw_mask };
            mask_after[6] = m;
            for j in 7..48 {
                if m == 0 {
                    m = 127;
                }
                let mut p = m;
                let idx = if j == 7 {
                    i as u32 % m.count_ones()
                } else {
                    xorshift(&mut rng) % m.count_ones()
                };
                for _ in 0..idx {
                    p &= p - 1;
                }
                q[j] = p.trailing_zeros() as u8;
                m ^= 1 << q[j];
                mask_after[j] = if m == 0 { 127 } else { m };
            }
            let mut holes = [0u64; 24];
            holes[..ctx.g].copy_from_slice(&ctx.holes_vis[..ctx.g]);
            fill_future_holes(&mut holes, ctx.g, &mut rng);
            let seed = ((xorshift(&mut rng) as u64) << 32) | (xorshift(&mut rng) as u64);
            futures.push(EgFuture {
                q,
                mask_after,
                holes,
                seed,
            });
        }

        fn rollout_to_finish(
            flux: &Search,
            work: &mut Scratch,
            start: (u64, u8, u8),
            rem_root: usize,
            fut: &EgFuture,
        ) -> (f64, bool) {
            const MAX_STEPS: usize = 28;
            let (mut cap, mut hand, d0) = start;
            let mut dug = d0 as usize;
            let mut rem_now = rem_root.saturating_sub(dug);
            if rem_now == 0 {
                return (1.0, false);
            }
            for t in 1..=MAX_STEPS {
                let vis_g = rem_now.min(9);
                let vis_q = &fut.q[t + 1..t + 7];
                let vis_mask = fut.mask_after[t + 6];
                let vis_holes = &fut.holes[dug..dug + vis_g];
                let step_seed = fut.seed.wrapping_add((t as u64) * 0x9e3779b97f4a7c15);
                match plan_compact_step(
                    flux, work, cap, hand, vis_q, vis_mask, vis_holes, rem_now, &EG_INNER,
                    step_seed,
                ) {
                    Some((nc, nh, dd)) => {
                        cap = nc;
                        hand = nh;
                        dug += dd as usize;
                        rem_now = rem_root.saturating_sub(dug);
                        if rem_now == 0 {
                            return ((t + 1) as f64, false);
                        }
                    }
                    None => {
                        return ((t + 1) as f64 + 1.8 * rem_now as f64 + 4.0, true);
                    }
                }
            }
            ((MAX_STEPS + 1) as f64 + 1.8 * rem_now as f64, true)
        }

        let flux = &self.flux;
        let m1 = ctx.m1_after;
        let m2 = ctx.m2_after;
        let rem = ctx.rem;
        let results = spread(&mut self.work, &mut self.crew, &futures, |work, fut| {
            let (l1, o1) = rollout_to_finish(flux, work, m1, rem, fut);
            let (l2, o2) = rollout_to_finish(flux, work, m2, rem, fut);
            (l2 - l1, usize::from(o1) + usize::from(o2))
        });

        let n = results.len() as f64;
        let mean = results.iter().map(|(d, _)| *d).sum::<f64>() / n;
        let var = if results.len() > 1 {
            results
                .iter()
                .map(|(d, _)| (d - mean) * (d - mean))
                .sum::<f64>()
                / (n - 1.0)
        } else {
            0.0
        };
        let se = (var / n).sqrt();
        let overflows: usize = results.iter().map(|(_, o)| *o).sum();
        let elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
        RolloutPairResult {
            mean_diff_milli: mean,
            se_diff_milli: se,
            overflows,
            elapsed_ms,
        }
    }
}
