//! Train or measure the value of the board a short window leaves behind.
//! exit_value train OUT width chance rate lambda locks_per_thread rounds seed [IN]
//! KIND=big, KIND=mix or KIND=cells trains a larger second part. IN may be a small net.
//! CLEAN=1 takes the luck of every reveal out of the training targets.
//! exit_value log OUT NET width locks_per_thread seed   (CLEAN=1 takes the luck off)
//! KIND=.. exit_value fit OUT START lambda rate epochs NET=LOG..   (NET made the LOG; its last twentieth is held out)
//! exit_value aim START lambda NET=LOG..   (writes LOG.aim: what a second part on top of the tables of START should say)
//! exit_value miss lambda NET=LOG.. (error of the NET that made the LOG, then of NET2, on the last twentieth, NET2 from OTHER)
//! exit_value measure NET|flux width chance locks_per_thread seed
use blockfish::ai::exit::{limit, log, measure, mistake_audit, targets, train, Kind, Net, Rec, Tally};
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
    if a[0] == "mistake-audit" {
        // exit_value mistake-audit NET walker_w walker_c walker_replan(0|1) player_w player_c samples_per_thread futures horizon seed
        let net = &Net::open(&a[1]);
        let walker = (n(2) as usize, n(3) as usize, n(4) as usize != 0);
        let player = (n(5) as usize, n(6) as usize);
        let samples = n(7) as usize;
        let futures = n(8) as usize;
        let horizon = n(9) as usize;
        let seed = n(10) as u64;
        let all: Vec<(f64, bool, f64, f64, f64)> = std::thread::scope(|s| {
            let hs: Vec<_> = (0..THREADS)
                .map(|k| {
                    s.spawn(move || {
                        let sd = (seed << 32 | k).wrapping_mul(0x9fb21c651e98df25);
                        mistake_audit(net, walker, player, sd, samples, futures, horizon)
                    })
                })
                .collect();
            hs.into_iter().flat_map(|h| h.join().unwrap()).collect()
        });
        let total = all.len() as f64;
        let mean_m = all.iter().map(|x| x.0).sum::<f64>() / total;
        let se_m = (all.iter().map(|x| (x.0 - mean_m).powi(2)).sum::<f64>() / (total * (total - 1.0))).sqrt();
        let dis = all.iter().filter(|x| x.1).count();
        let dis_rate = dis as f64 / total;
        let cond_m = if dis > 0 { all.iter().filter(|x| x.1).map(|x| x.0).sum::<f64>() / dis as f64 } else { 0.0 };
        let mean_cells = all.iter().map(|x| x.2).sum::<f64>() / total;
        let mean_gaps = all.iter().map(|x| x.3).sum::<f64>() / total;
        let mean_h = all.iter().map(|x| x.4).sum::<f64>() / total;
        println!(
            "walker={}:{}:{} player={}:{} N={} mistake={:+.5} se={:.5} disagree={:.3} cond_mistake={:+.5} cells={:.2} gaps={:.3} max_h={:.2} secs={:.0}",
            walker.0, walker.1, walker.2 as u8, player.0, player.1, all.len(), mean_m, se_m, dis_rate, cond_m, mean_cells, mean_gaps, mean_h, start.elapsed().as_secs_f64()
        );
        return;
    }
    let kind = match std::env::var("KIND").as_deref() {
        Ok("big") => Kind::Big,
        Ok("mix") => Kind::Mix,
        Ok("cells") => Kind::Cells,
        _ => Kind::Small,
    };
    let clean = std::env::var("CLEAN").is_ok();
    if a[0] == "log" {
        let net = &Net::open(&a[2]);
        let recs: Vec<Vec<Rec>> = std::thread::scope(|s| {
            let hs: Vec<_> = (0..THREADS).map(|k| s.spawn({ let (w, m, sd) = (n(3) as usize, n(4) as u64, n(5) as u64); move || { let sd = (sd << 32 | k).wrapping_mul(0x9fb21c651e98df25); if clean { limit::clean_log(net, sd, m as usize, w, 0.525) } else { log(net, sd, m, w, 0, 0.525, false) } } })).collect();
            hs.into_iter().map(|h| h.join().unwrap()).collect()
        });
        let recs = recs.concat();
        let bytes = unsafe { std::slice::from_raw_parts(recs.as_ptr() as *const u8, std::mem::size_of_val(&recs[..])) };
        std::fs::write(&a[1], bytes).unwrap();
        println!("{} boards in {:.0}s", recs.len(), start.elapsed().as_secs_f64());
        return;
    }
    let read = |f: &str| {
        let v = std::fs::read(f).unwrap();
        let mut log: Vec<Rec> = Vec::with_capacity(v.len() / 16);
        unsafe {
            std::ptr::copy_nonoverlapping(v.as_ptr(), log.as_mut_ptr() as *mut u8, v.len() / 16 * 16);
            log.set_len(v.len() / 16)
        }
        log
    };
    if a[0] == "aim" {
        // Of the kind Mix, so that only its tables count as said.
        let net = Net::sized(false, Kind::Mix);
        net.load(&a[1]);
        for x in &a[3..] {
            let (by, f) = x.split_once('=').unwrap();
            let log = read(f);
            let mut aim = net.wants(&Net::open(by), &log, &targets(&log, n(2) as f32)).1;
            // For a network that gives the whole value.
            if std::env::var("WHOLE").is_ok() {
                aim.iter_mut().zip(net.first(&log)).for_each(|(a, x)| *a += x)
            }
            std::fs::write(format!("{f}.aim"), aim.iter().flat_map(|x| x.to_le_bytes()).collect::<Vec<_>>()).unwrap()
        }
        return;
    }
    if a[0] == "miss" {
        let other = Net::open(&std::env::var("OTHER").unwrap());
        for x in &a[2..] {
            let (by, f) = x.split_once('=').unwrap();
            let log = read(f);
            let aim = targets(&log, n(1) as f32);
            let cut = log.len() / 20 * 19;
            let by = Net::open(by);
            let said = |net: &Net| -> Vec<f32> { net.says(&log[cut..], true).iter().zip(net.says(&log[cut..], false)).map(|(a, b)| a + b).collect() };
            let (old, new) = (said(&by), said(&other));
            let d: Vec<[f64; 2]> = (0..old.len()).filter(|&i| !aim[cut + i].is_nan()).map(|i| {
                let want = old[i] + aim[cut + i];
                [((old[i] - want) as f64).powi(2), ((new[i] - want) as f64).powi(2)]
            }).collect();
            let mean = |k: usize| d.iter().map(|x| x[k]).sum::<f64>() / d.len() as f64;
            println!("{f} {:.5} {:.5}", mean(0), mean(1));
        }
        return;
    }
    if a[0] == "fit" {
        let net = Net::sized(true, kind);
        net.load(&a[2]);
        let (mut recs, mut want, mut tests) = (vec![], vec![], vec![]);
        for x in &a[6..] {
            let (by, f) = x.split_once('=').unwrap();
            let log = read(f);
            let (said, aim) = net.wants(&Net::open(by), &log, &targets(&log, n(3) as f32));
            let cut = log.len() / 20 * 19;
            recs.extend_from_slice(&log[..cut]);
            want.extend_from_slice(&aim[..cut]);
            tests.push((log[cut..].to_vec(), said[cut..].to_vec(), aim[cut..].to_vec()));
        }
        let miss = |x: &[f32], y: &[f32]| {
            let d: Vec<f64> = x.iter().zip(y).filter(|x| !x.1.is_nan()).map(|(a, b)| (a - b) as f64).collect();
            d.iter().map(|x| x * x).sum::<f64>() / d.len() as f64
        };
        let show = |name: String| {
            let each: Vec<[f64; 2]> = tests.iter().map(|(r, old, y)| [miss(old, y), miss(&net.says(r, kind == Kind::Small), y)]).collect();
            let mean = |i: usize| each.iter().map(|x| x[i]).sum::<f64>() / each.len() as f64;
            println!("{name} of {} boards, held out {:.5} -> {:.5}, {:.0}s", recs.len(), mean(0), mean(1), start.elapsed().as_secs_f64());
        };
        const PARTS: usize = 8;
        for epoch in 0..n(5) as usize {
            for part in 0..PARTS {
                net.fit(&recs, &want, n(4) as f32, THREADS as usize, recs.len() * part / PARTS..recs.len() * (part + 1) / PARTS);
                show(format!("pass {epoch} part {}", part + 1));
            }
            net.save(&a[1]);
        }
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
                    let seed = seed.wrapping_mul(0xd1342543de82ef95);
                    s.spawn(move || if clean { limit::clean_train(net, pace, seed, m as usize, w, r, l) } else { train(net, pace, seed, m, w, c, r, l) })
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
