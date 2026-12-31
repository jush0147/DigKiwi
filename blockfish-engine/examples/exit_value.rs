//! Train or measure the value of the board a short window leaves behind.
//! exit_value train OUT width chance rate lambda locks_per_thread rounds seed [IN]
//! KIND=big, KIND=mix or KIND=cells trains a larger second part. IN may be a small net.
//! CLEAN=1 takes the luck of every reveal out of the training targets.
//! exit_value log OUT NET width locks_per_thread seed   (CLEAN=1 takes the luck off)
//! exit_value rejected OUT NET width locks_per_thread seed reveals [own]   (boards that a search turns down too; `aim` with MEAN=0)
//! exit_value pilot NET BASE_WIDTH:CHANCE EYE:FUTURES:LOCKS FAN:GAP:SURE locks FROM-TO   (tries its best locks out in a few short playouts without luck)
//! exit_value backup NET width seed chains reveals < BOARDS   (what `rejected` would teach about boards: two columns that name the question, cells in two halves, Hold, bag, columns of four holes)
//! KIND=.. exit_value fit OUT START lambda rate epochs NET=LOG..   (NET made the LOG; its last twentieth is held out)
//! exit_value aim START lambda NET=LOG..   (writes LOG.aim: what a second part on top of the tables of START should say)
//! exit_value miss lambda NET=LOG.. (error of the NET that made the LOG, then of NET2, on the last twentieth, NET2 from OTHER)
//! exit_value measure NET|flux width chance locks_per_thread seed
//! exit_value level NET   (mean price of the boards it steers toward)
//! exit_value disagree NET width locks_per_thread seed NET NET..   (squared disagreement on the last boards of a search)
use blockfish::ai::exit::{disagree, limit, log, measure, targets, train, Kind, Net, Rec, Tally};
use std::{sync::atomic::{AtomicU32, Ordering::Relaxed}, time::Instant};

const THREADS: u64 = 4;
fn report(name: &str, ts: &[Tally], start: Instant) {
    let r: Vec<f64> = ts.iter().map(|t| t.digs as f64 / t.locks as f64).collect();
    let m = r.iter().sum::<f64>() / r.len() as f64;
    let se = (r.iter().map(|x| (x - m).powi(2)).sum::<f64>() / (r.len() * (r.len() - 1)) as f64).sqrt();
    println!("{} rows/lock {:.5} se {:.5} pieces/100 {:.2} se {:.2} resets {} tax {:.4} secs {:.0}", name, m, se, 100. / m, 100. * se / m / m, ts.iter().map(|t| t.resets).sum::<u64>(), ts.iter().map(|t| t.tax).sum::<f64>() / ts.iter().map(|t| t.locks).sum::<u64>() as f64, start.elapsed().as_secs_f64());
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let n = |i: usize| a[i].parse::<f64>().unwrap();
    let start = Instant::now();
    let kind = match std::env::var("KIND").as_deref() {
        Ok("big") => Kind::Big,
        Ok("mix") => Kind::Mix,
        Ok("cells") => Kind::Cells,
        _ => Kind::Small,
    };
    let clean = std::env::var("CLEAN").is_ok();
    if a[0] == "disagree" {
        let (net, nets) = (&Net::open(&a[1]), &a[5..].iter().map(|x| Net::open(x)).collect::<Vec<_>>());
        let ts: Vec<_> = std::thread::scope(|s| {
            let hs: Vec<_> = (0..THREADS).map(|k| s.spawn({ let (w, m, sd) = (n(2) as usize, n(3) as u64, n(4) as u64); move || disagree(net, nets, (sd << 32 | k).wrapping_mul(0x9fb21c651e98df25), m, w) })).collect();
            hs.into_iter().map(|h| h.join().unwrap()).collect()
        });
        for (g, name) in ["all last boards", "eight best"].into_iter().enumerate() {
            let boards: u64 = ts.iter().map(|t| t[g].0).sum();
            println!("{name}: {boards} boards");
            for i in 0..nets.len() {
                println!("{}", (0..nets.len()).map(|j| format!("{:.5}", ts.iter().map(|t| t[g].1[i * nets.len() + j]).sum::<f64>() / boards as f64)).collect::<Vec<_>>().join(" "))
            }
        }
        return;
    }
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
    if a[0] == "rejected" {
        let net = &Net::open(&a[2]);
        let pace = std::env::var("PACE").map_or(0.5076, |x| x.parse().unwrap());
        let recs: Vec<Vec<Rec>> = std::thread::scope(|s| {
            let hs: Vec<_> = (0..THREADS).map(|k| s.spawn({ let (w, m, sd, r, own) = (n(3) as usize, n(4) as usize, n(5) as u64, n(6) as usize, a.len() > 7); move || limit::rejected(net, (sd << 32 | k).wrapping_mul(0x9fb21c651e98df25), m, w, pace, r, own) })).collect();
            hs.into_iter().map(|h| h.join().unwrap()).collect()
        });
        let recs = recs.concat();
        let bytes = unsafe { std::slice::from_raw_parts(recs.as_ptr() as *const u8, std::mem::size_of_val(&recs[..])) };
        std::fs::write(&a[1], bytes).unwrap();
        println!("{} boards in {:.0}s", recs.len(), start.elapsed().as_secs_f64());
        return;
    }
    if a[0] == "pilot" {
        let net = &Net::open(&a[1]);
        let f = |i: usize| -> Vec<f64> { a[i].split(':').map(|x| x.parse().unwrap()).collect() };
        let (b, r, c) = (f(2), f(3), f(4));
        let x = limit::Pilot { base: (b[0] as usize, b[1] as usize), eye: r[0] as usize, most: r[1] as usize, locks: r[2] as usize, fan: c[0] as usize, gap: c[1] as f32, sure: c[2] };
        let (next, count) = (&AtomicU32::new(0), n(5) as usize);
        let (from, to) = a[6].split_once('-').map(|(a, b)| (a.parse::<u64>().unwrap(), b.parse::<u64>().unwrap())).unwrap();
        std::thread::scope(|s| for _ in 0..THREADS {
            s.spawn({ let a = &a; move || loop {
                let seed = from + next.fetch_add(1, Relaxed) as u64;
                if seed > to {
                    break;
                }
                let clock = Instant::now();
                let (y, won) = limit::pilot(net, seed, &x, count);
                println!("{} {} {},{seed},{},{},{},{},{},{won:.3},{:.1}", a[2], a[3], a[4], y[0], y[1], y[2], y[3], y[4], clock.elapsed().as_secs_f64())
            } });
        });
        return;
    }
    if a[0] == "backup" {
        let net = &Net::open(&a[1]);
        let pace = std::env::var("PACE").map_or(0.5076, |x| x.parse().unwrap());
        // Lines with the same first two columns are one question, and go through the same futures.
        let mut asked: Vec<(usize, Vec<(u64, u8, u8, [u8; 4])>)> = vec![];
        let mut last = String::new();
        for (i, l) in std::io::stdin().lines().enumerate() {
            let l = l.unwrap();
            let v: Vec<&str> = l.split(',').collect();
            let n = |i: usize| v[i].parse::<f64>().unwrap() as u64;
            let who = format!("{},{}", v[0], v[1]);
            if who != last || std::env::var("FOURS").is_ok() && i % 4 == 0 {
                asked.push((i, vec![]));
                last = who
            }
            asked.last_mut().unwrap().1.push((n(2) | n(3) << 30, n(4) as u8, n(5) as u8, std::array::from_fn(|j| n(6 + j) as u8)))
        }
        let (next, done) = (AtomicU32::new(0), std::sync::Mutex::new(vec![]));
        std::thread::scope(|s| for _ in 0..THREADS {
            s.spawn({ let (w, sd, c, r, asked, next, done) = (n(2) as usize, n(3) as u64, n(4) as usize, n(5) as usize, &asked, &next, &done); move || while let Some((i, some)) = asked.get(next.fetch_add(1, Relaxed) as usize) {
                let x = limit::backup(net, some, (sd << 48) ^ (*i as u64) << 20, c, w, pace, r);
                done.lock().unwrap().push((*i, x))
            } });
        });
        let mut all = done.into_inner().unwrap();
        all.sort_by_key(|x| x.0);
        let all = all.into_iter().flat_map(|x| x.1);
        for x in all {
            println!("{}", x.iter().flatten().map(|v| format!("{v:.5}")).collect::<Vec<_>>().join(","))
        }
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
    if a[0] == "level" {
        println!("{:.3}", blockfish::ai::exit::fresh::level(&Net::open(&a[1]), 7, 5000, 8));
        return;
    }
    let training = a[0] == "train";
    let net = &if training { Net::sized(true, kind) } else if a[1] == "flux" { Net::new(false) } else { Net::open(&a[1]) };
    if training {
        if let Some(x) = a.get(9) { net.load(x) }
        let pace = &AtomicU32::new(std::env::var("PACE").map_or(0.53f32, |x| x.parse().unwrap()).to_bits());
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
