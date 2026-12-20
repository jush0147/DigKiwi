//! Multi-round Fitted Value Iteration (stable SGD) trainer for FluxV2Eval (8,192 i16 weights).
//! Uses exact V2 landings, official JstrisRounded hole transitions, true 7-bag tracking,
//! exact left-right reflection augmentation, and proven-stable SGD contraction.
use blockfish::ai::kite::{
    fp::{FpConfig, FpPilot},
    rich::{mirror_bag, rich_features, save_rich_weights, RICH_SIZE},
};
use std::{sync::Arc, thread, time::Instant};

const ROW: u64 = 1023;

#[derive(Clone)]
struct Encoded {
    ids: [u16; 28],
    len: u8,
    base: f32,
}

impl Encoded {
    fn from_state(cap: u64, hand: u8, bag: u8, holes: &[u64; 4], flip: bool) -> Self {
        let (c, hnd, bg, hs) = if flip {
            let mut fc = 0u64;
            for i in 0..6 {
                fc |= (((cap >> (10 * i)) & ROW).reverse_bits() >> 54) << (10 * i);
            }
            let mut fh = [0u64; 4];
            for k in 0..4 {
                fh[k] = holes[k].reverse_bits() >> 54;
            }
            let fhand = [0, 1, 2, 4, 3, 6, 5][hand as usize];
            (fc, fhand, mirror_bag(bag), fh)
        } else {
            (cap, hand, bag, *holes)
        };
        let mut ids = [0u16; 28];
        let mut len = 0usize;
        let base = rich_features(c, hnd, bg, &hs, |i| {
            ids[len] = i as u16;
            len += 1;
        }) as f32;
        Self {
            ids,
            len: len as u8,
            base,
        }
    }

    #[inline(always)]
    fn eval(&self, w: &[f32]) -> f32 {
        let mut y = self.base;
        for &i in &self.ids[..self.len as usize] {
            y += w[i as usize];
        }
        y
    }

    #[inline(always)]
    fn add(&self, w: &mut [f32], delta: f32) {
        for &i in &self.ids[..self.len as usize] {
            w[i as usize] += delta;
        }
    }
}

struct Sample {
    s0: Encoded,
    s1: Encoded,
    digs: u8,
}

fn next_u32(rng: &mut u64) -> u32 {
    *rng ^= *rng << 13;
    *rng ^= *rng >> 7;
    *rng ^= *rng << 17;
    (*rng >> 32) as u32
}

fn draw_bag(rng: &mut u64, mask: &mut u8) -> u8 {
    if *mask == 0 {
        *mask = 127;
    }
    let mut m = *mask;
    let idx = next_u32(rng) % m.count_ones();
    for _ in 0..idx {
        m &= m - 1;
    }
    let p = m.trailing_zeros() as u8;
    *mask ^= 1 << p;
    if *mask == 0 {
        *mask = 127;
    }
    p
}

fn fill_jstris_holes(rng: &mut u64, holes: &mut [u64; 40], from: usize) {
    for j in from..40 {
        loop {
            let x = (next_u32(rng) % 18 + 1) / 2;
            let col = 1u64 << x;
            if j == 0 || holes[j - 1] != col {
                holes[j] = col;
                break;
            }
        }
    }
}

fn collect_worker(
    seed: u64,
    steps: usize,
    width: usize,
    block_len: usize,
    rich_w: Option<Arc<[i16; RICH_SIZE]>>,
) -> (Vec<Sample>, f64) {
    let mut pilot = FpPilot::with_rich(FpConfig::default(), rich_w);
    let mut rng = seed ^ 0x9e3779b97f4a7c15;
    let mut cap = 0u64;
    let mut bag = 127u8;
    let mut hand = draw_bag(&mut rng, &mut bag);
    let mut holes = [0u64; 40];
    fill_jstris_holes(&mut rng, &mut holes, 0);

    let mut samples = Vec::with_capacity(steps * 2);
    let mut total_digs = 0usize;
    let mut total_blocks = 0usize;

    for t in 0..steps {
        if t % 16 == 0 || (cap >> 40) != 0 {
            cap = 0;
            bag = 127;
            hand = draw_bag(&mut rng, &mut bag);
            fill_jstris_holes(&mut rng, &mut holes, 0);
        }
        let s0_bag = bag;
        let mut q = vec![0u8; block_len];
        let mut bags = vec![0u8; block_len];
        for k in 0..block_len {
            q[k] = draw_bag(&mut rng, &mut bag);
            bags[k] = bag;
        }
        let beam = pilot.rollout_block(cap, hand, &holes, &q, &bags, width);
        if beam.is_empty() {
            cap = 0;
            continue;
        }
        let (b_cap, b_hand, b_digs, _) = beam[0];
        let s1_bag = bags[block_len - 1];
        total_digs += b_digs as usize;
        total_blocks += 1;

        if (b_cap >> 44) == 0 && (b_digs as usize) + 4 < 40 {
            let h0: [u64; 4] = [holes[0], holes[1], holes[2], holes[3]];
            let d = b_digs as usize;
            let h1: [u64; 4] = [holes[d], holes[d + 1], holes[d + 2], holes[d + 3]];
            for flip in [false, true] {
                samples.push(Sample {
                    s0: Encoded::from_state(cap, hand, s0_bag, &h0, flip),
                    s1: Encoded::from_state(b_cap, b_hand, s1_bag, &h1, flip),
                    digs: b_digs,
                });
            }
        }

        // On-policy with mild exploration
        let pick = match next_u32(&mut rng) % 10 {
            0..=5 => 0,
            6..=7 => (next_u32(&mut rng) as usize) % beam.len().min(4),
            _ => (next_u32(&mut rng) as usize) % beam.len().min(20),
        };
        let (ncap, nhand, ndigs, _) = beam[pick];
        cap = ncap;
        hand = nhand;
        let d = ndigs as usize;
        if d > 0 {
            holes.copy_within(d.., 0);
            fill_jstris_holes(&mut rng, &mut holes, 40 - d);
        }
    }
    let avg_digs = total_digs as f64 / total_blocks.max(1) as f64;
    (samples, avg_digs)
}

fn fit_td_sgd(
    samples: &[Sample],
    init: &[f32; RICH_SIZE],
    mean_digs: f64,
    gamma: f32,
    epochs: usize,
    base_lr: f32,
) -> [f32; RICH_SIZE] {
    let mut w = *init;
    let mut last = w;
    let reward_center = (mean_digs * 1000.0) as f32;
    for ep in 0..epochs {
        let lr = base_lr / (1.0 + 0.25 * ep as f32);
        let mut sq_err = 0.0f64;
        for (idx, s) in samples.iter().enumerate() {
            let err = reward_center - 1000.0 * s.digs as f32 + gamma * s.s1.eval(&last)
                - s.s0.eval(&w);
            let clamped = err.clamp(-2400.0, 2400.0);
            sq_err += (clamped as f64) * (clamped as f64);
            s.s0.add(&mut w, lr * clamped);
            if idx % 10000 == 0 && idx > 0 {
                let decay = 1.0 - lr * 1.5;
                for v in w.iter_mut() {
                    *v *= decay;
                }
            }
        }
        let rmse = (sq_err / samples.len().max(1) as f64).sqrt();
        if ep == 0 || ep == epochs / 2 || ep + 1 == epochs {
            eprintln!("    epoch {:2}/{:2} | lr={:.5} | rmse={:.1}", ep + 1, epochs, lr, rmse);
        }
        last = w;
    }
    w
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let out_path = args
        .get(1)
        .cloned()
        .unwrap_or_else(|| "research/first_principles/models/fast_v2.txt".to_string());
    let threads: usize = 4;

    // 4 rounds of stable SGD Fitted Value Iteration (400k-480k mirrored samples/round)
    let schedule: [(usize, usize, usize, f32, usize, f32); 4] = [
        (50_000, 48, 6, 0.95, 16, 0.0010),
        (50_000, 64, 6, 0.96, 18, 0.0008),
        (55_000, 96, 6, 0.965, 20, 0.0007),
        (60_000, 128, 6, 0.97, 22, 0.0006),
    ];

    let mut w_f32 = [0.0f32; RICH_SIZE];
    let mut cur_rich: Option<Arc<[i16; RICH_SIZE]>> = None;

    for (round, &(steps_per_thread, width, block_len, gamma, epochs, base_lr)) in
        schedule.iter().enumerate()
    {
        let t0 = Instant::now();
        eprintln!(
            "=== FVI Round {} (steps={}x{}, width={}, block={}, gamma={}) ===",
            round, steps_per_thread, threads, width, block_len, gamma
        );
        let mut handles = Vec::new();
        for tid in 0..threads {
            let rw = cur_rich.clone();
            let seed = 0x72a1_0000_0000_0000u64 ^ ((round as u64) << 16) ^ (tid as u64 + 1);
            handles.push(thread::spawn(move || {
                collect_worker(seed, steps_per_thread, width, block_len, rw)
            }));
        }
        let mut all_samples = Vec::new();
        let mut dig_sum = 0.0;
        for h in handles {
            let (s, avg_d) = h.join().unwrap();
            all_samples.extend(s);
            dig_sum += avg_d;
        }
        let mean_digs = dig_sum / threads as f64;
        eprintln!(
            "  collected {} mirrored samples in {:.1}s | avg_digs/{}p = {:.4} ({:.2} pieces/100L)",
            all_samples.len(),
            t0.elapsed().as_secs_f64(),
            block_len,
            mean_digs,
            100.0 * block_len as f64 / mean_digs
        );
        w_f32 = fit_td_sgd(&all_samples, &w_f32, mean_digs, gamma, epochs, base_lr);
        let mut w_i16 = [0i16; RICH_SIZE];
        for i in 0..RICH_SIZE {
            w_i16[i] = w_f32[i].round().clamp(-30000.0, 30000.0) as i16;
        }
        let round_path = format!("{}.r{}", out_path, round);
        save_rich_weights(&round_path, &w_i16);
        eprintln!("  saved {}", round_path);
        cur_rich = Some(Arc::new(w_i16));
    }

    if let Some(final_w) = cur_rich {
        save_rich_weights(&out_path, &final_w);
        eprintln!("Saved final FluxV2Eval weights to {}", out_path);
    }
}
