//! Train or measure the value of the board a short window leaves behind.
//! exit_value train OUT width chance rate lambda locks_per_thread rounds seed [IN]
//! exit_value measure NET|flux width chance locks_per_thread seed
use blockfish::ai::exit::{measure, train, Net, Tally};
use std::{sync::atomic::{AtomicU32, Ordering::Relaxed}, time::Instant};

const THREADS: u64 = 4;
fn report(name: &str, ts: &[Tally], start: Instant) {
    let r: Vec<f64> = ts.iter().map(|t| t.digs as f64 / t.locks as f64).collect();
    let m = r.iter().sum::<f64>() / r.len() as f64;
    let se = (r.iter().map(|x| (x - m).powi(2)).sum::<f64>() / (r.len() * (r.len() - 1)) as f64).sqrt();
    println!("{} rows/lock {:.5} se {:.5} pieces/100 {:.2} se {:.2} resets {} secs {:.0}", name, m, se, 100. / m, 100. * se / m / m, ts.iter().map(|t| t.resets).sum::<u64>(), start.elapsed().as_secs_f64());
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let n = |i: usize| a[i].parse::<f64>().unwrap();
    let start = Instant::now();
    let training = a[0] == "train";
    let net = &Net::new(training);
    if training {
        if let Some(x) = a.get(9) { net.load(x) }
        let pace = &AtomicU32::new(0.53f32.to_bits());
        for round in 0..n(7) as u64 {
            let ts: Vec<Tally> = std::thread::scope(|s| {
                let hs: Vec<_> = (0..THREADS).map(|k| {
                    let seed = (n(8) as u64) << 32 | round << 8 | k;
                    let (w, c, r, l, m) = (n(2) as usize, n(3) as usize, n(4) as f32, n(5) as f32, n(6) as u64);
                    s.spawn(move || train(net, pace, seed.wrapping_mul(0xd1342543de82ef95), m, w, c, r, l))
                }).collect();
                hs.into_iter().map(|h| h.join().unwrap()).collect()
            });
            report(&format!("round {} pace {:.4}", round, f32::from_bits(pace.load(Relaxed))), &ts, start);
            net.save(&a[1]);
        }
    } else {
        if a[1] != "flux" { net.load(&a[1]) }
        let chunks = 5;
        let ts: Vec<Tally> = std::thread::scope(|s| {
            let hs: Vec<_> = (0..THREADS).map(|k| s.spawn({ let (w, ch, m, sd) = (n(2) as usize, n(3) as usize, n(4) as u64, n(5) as u64); move || {
                (0..chunks).map(|c| measure(net, (sd << 32 | k << 8 | c).wrapping_mul(0x9fb21c651e98df25), m / chunks, w, ch, 0.535)).collect::<Vec<_>>()
            }})).collect();
            hs.into_iter().flat_map(|h| h.join().unwrap()).collect()
        });
        report(&format!("{} width {} chance {}", a[1], a[2], a[3]), &ts, start);
    }
}
