//! versus NET FUTURES LOCKS < lines     The locks of a recorded game against V2 Wide 48 Net, lock by lock, from what the player could see.
//! A line is: name, the ordinary board the recorded lock left, 1 if it dug, then the observation as JSON, with tabs between.
//! versus NET FUTURES LOCKS WIDTH:CHANCE SEED LOCKS2   The same for a player of our own that walks LOCKS2 locks by itself.
//! Prints name, agrees, how much worse V2 Wide rated it beforehand, how many rows more it costs when V2 Wide plays on, the error of that,
//! and the same from each half of the futures.
use blockfish::{ai::exit::{limit::{versus_walk, Elder, Trial2}, Net}, decision::Observation};
use std::{io::BufRead, sync::Arc};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let net = Arc::new(Net::open(&a[0]));
    let x = Trial2 { worlds: 4, lean: 1, value: (64, 32), most: a[1].parse().unwrap(), locks: a[2].parse().unwrap(), fan: 6, gap: 1., trust: 0., sure: 2.5 };
    let show = |name: &str, r: Option<[f64; 6]>| println!("{name},{}", r.map_or(",,,,,".into(), |r| format!("{},{}", r[0], r[1..].iter().map(|x| format!("{x:.4}")).collect::<Vec<_>>().join(","))));
    if a.len() > 3 {
        let (w, c) = a[3].split_once(':').unwrap();
        return versus_walk(&net, &x, (w.parse().unwrap(), c.parse().unwrap()), a[4].parse().unwrap(), a[5].parse().unwrap(), |t, r| show(&format!("{}-{t}", a[4]), r));
    }
    for l in std::io::stdin().lock().lines().map(|x| x.unwrap()) {
        let v: Vec<&str> = l.split('\t').collect();
        let o: Observation = serde_json::from_str(v[3]).unwrap();
        // A fresh player per lock, so that every line stands on its own.
        let salt = v[0].bytes().fold(0x5851f42d4c957f2d, |s: u64, b| (s ^ b as u64).wrapping_mul(0xd1342543de82ef95));
        show(v[0], Elder::new(&net, &x).versus(&net, &o, v[1].parse().unwrap(), v[2] == "1", salt))
    }
}
