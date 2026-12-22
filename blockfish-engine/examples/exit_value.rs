//! Train or measure the value of the board a short window leaves behind.
//! exit_value train OUT width chance rate lambda locks_per_thread rounds seed [IN]
//! KIND=big or KIND=mix trains a larger second part. IN may be a small net.
//! exit_value log OUT NET width locks_per_thread seed   (CLEAN=1 takes the luck off)
//! KIND=.. exit_value fit OUT NET lambda rate epochs LOG..   (the last tenth of each log is held out)
//! exit_value measure NET|flux width chance locks_per_thread seed
use blockfish::ai::exit::{limit, log, measure, targets, train, Kind, Net, Rec, Tally};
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
    let kind = match std::env::var("KIND").as_deref() {
        Ok("big") => Kind::Big,
        Ok("mix") => Kind::Mix,
        _ => Kind::Small,
    };
    if a[0] == "log" {
        let net = &Net::open(&a[2]);
        let recs: Vec<Vec<Rec>> = std::thread::scope(|s| {
            let hs: Vec<_> = (0..THREADS).map(|k| s.spawn({ let (w, m, sd) = (n(3) as usize, n(4) as u64, n(5) as u64); let clean = std::env::var("CLEAN").is_ok(); move || { let sd = (sd << 32 | k).wrapping_mul(0x9fb21c651e98df25); if clean { limit::clean(net, sd, m as usize, w, 0.525) } else { log(net, sd, m, w, 0, 0.525, false) } } })).collect();
            hs.into_iter().map(|h| h.join().unwrap()).collect()
        });
        let recs = recs.concat();
        let bytes = unsafe { std::slice::from_raw_parts(recs.as_ptr() as *const u8, std::mem::size_of_val(&recs[..])) };
        std::fs::write(&a[1], bytes).unwrap();
        println!("{} boards in {:.0}s", recs.len(), start.elapsed().as_secs_f64());
        return;
    }
    if a[0] == "fit" {
        let old = Net::open(&a[2]);
        let net = Net::sized(true, kind);
        net.load(&a[2]);
        let (mut fit, mut test) = ((vec![], vec![]), (vec![], vec![]));
        for f in &a[6..] {
            let v = std::fs::read(f).unwrap();
            let mut recs: Vec<Rec> = Vec::with_capacity(v.len() / 16);
            unsafe {
                std::ptr::copy_nonoverlapping(v.as_ptr(), recs.as_mut_ptr() as *mut u8, v.len() / 16 * 16);
                recs.set_len(v.len() / 16)
            }
            let y = targets(&recs, n(3) as f32);
            let cut = recs.len() / 10 * 9;
            for (to, r) in [(&mut fit, 0..cut), (&mut test, cut..recs.len())] {
                to.0.extend_from_slice(&recs[r.clone()]);
                to.1.extend_from_slice(&y[r])
            }
        }
        for epoch in 0..n(5) as usize {
            net.fit(&old, &fit.0, &fit.1, n(4) as f32, THREADS as usize);
            let (before, after) = net.miss(&old, &test.0, &test.1);
            println!("epoch {epoch} held out {before:.4} -> {after:.4} rows^2, {:.0}s", start.elapsed().as_secs_f64());
        }
        net.save(&a[1]);
        return;
    }
    let training = a[0] == "train";
    let net = &if training { Net::sized(true, kind) } else if a[1] == "flux" { Net::new(false) } else { Net::open(&a[1]) };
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
