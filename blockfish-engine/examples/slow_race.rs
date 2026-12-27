//! slow_race NET SEED LOCKS PLAYER..     V2 Wide 48 Net against itself trying locks out first, in endless garbage: LOCKS locks each, the last player until stopped.
//! PLAYER: plain, or MOST:STEP:SURE (see `Slow`). Prints for every ten locks: player, seed, rows dug, rows won by luck, locks other than V2 Wide's own, games
//! lost, plays so far, seconds. With `boards` for SEED: the choice of PLAYER on the first LOCKS boards of `headroom_boards` on stdin (seed, lock, choice, plays, seconds);
//! there PLAYER may also be MOST:STEP:CAP:LEAST:MS:THREADS:UNTIL (see `Spend`),
//! and with PRICE=1 that player chooses by the price of lucky games (`Slowly::lucky`).
use blockfish::ai::{exit::{limit::{slow_choice, slow_race, Slow, Slowly, Spend}, Net}, Quick};
use std::{io::BufRead, sync::Arc, time::Instant};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let quick = Quick::new(&a[0]).expect("not the shipped networks");
    // OLD=1 plays with the study's own code for the network.
    let net = Net::open(&a[0]);
    let net = Arc::new(if std::env::var("OLD").is_ok() { net } else { net.hurry(&quick) });
    let slow = |p: &str| (p != "plain").then(|| {
        let v: Vec<f64> = p.split(':').map(|x| x.parse().unwrap()).collect();
        Slow { most: v[0] as usize, step: v[1] as usize, sure: v[2] }
    });
    let n: usize = a[2].parse().unwrap();
    let mut t0 = Instant::now();
    if a[1] == "boards" {
        let lines: Vec<String> = std::io::stdin().lock().lines().map(|x| x.unwrap()).take(n).collect();
        let part = |l: &String, i: usize| l.split('\t').nth(i).unwrap().to_string();
        let mut boards = lines.iter().map(|l| {
            let tried: Vec<(u64, u8, bool, f64)> = part(l, 2).split(';').map(|x| {
                let v: Vec<&str> = x.split(',').collect();
                (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1", v[3].parse().unwrap())
            }).collect();
            (serde_json::from_str(&part(l, 3)).unwrap(), tried)
        });
        let v: Vec<f64> = a[3].split(':').map(|x| x.parse().unwrap()).collect();
        if v.len() > 3 {
            let made = if std::env::var("PRICE").is_ok() { Slowly::lucky } else { Slowly::new };
            let mut e = made(&net, &quick, Spend { most: v[0] as usize, step: v[1] as usize, cap: v[2] as usize, least: v[3], ms: v[4] as u64, threads: v[5] as usize, until: v[6] as u16 });
            for (n, (l, (o, tried))) in lines.iter().zip(boards).enumerate() {
                let (j, plays) = e.choice(&net, &o, &tried, 0x6a09e667f3bcc909 ^ (n as u64) << 32);
                println!("{}\t{}\t{j}\t{plays}\t{:.2}", part(l, 0), part(l, 1), t0.elapsed().as_secs_f64());
                t0 = Instant::now()
            }
            return;
        }
        let mut i = 0;
        return slow_choice(&net, &quick, &slow(&a[3]).unwrap(), &mut boards, |j, plays| {
            println!("{}\t{}\t{j}\t{plays}\t{:.2}", part(&lines[i], 0), part(&lines[i], 1), t0.elapsed().as_secs_f64());
            i += 1;
            t0 = Instant::now()
        });
    }
    for (j, p) in a[3..].iter().enumerate() {
        let s = a[1].parse::<u64>().unwrap().wrapping_mul(1_000_003) + j as u64;
        // The last player goes on until it is stopped.
        slow_race(&net, &quick, slow(p), s, if j + 1 < a[3..].len() { n } else { 10_000_000 }, |x, plays| {
            println!("{p}\t{s}\t{}\t{:.3}\t{}\t{}\t{plays}\t{:.1}", x[0], x[1], x[2], x[3], t0.elapsed().as_secs_f64());
            t0 = Instant::now()
        })
    }
}
