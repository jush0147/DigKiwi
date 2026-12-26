//! settle NET WIDTH:CHANCE LOCKS FROM TO < lines of "id garbage remaining locked HOLDCURRENTNEXT rows(20) first.." with first as board:hold:dig.
//! What the first locks cost in rows when the player goes on by itself, luck taken off. id, future, one cost per first lock; the
//! future "word" is what the search says.
use blockfish::{
    ai::exit::{limit::settle, Net},
    decision::Observation,
};
use std::{convert::TryInto, io::BufRead};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let net = Net::open(&a[0]);
    let (w, c) = a[1].split_once(':').unwrap();
    let base = (w.parse().unwrap(), c.parse().unwrap());
    let n = |i: usize| a[i].parse::<usize>().unwrap();
    for line in std::io::stdin().lock().lines() {
        let line = line.unwrap();
        let v: Vec<&str> = line.split_whitespace().collect();
        let q: Vec<char> = v[4].chars().collect();
        let mut rows = [0u16; 20];
        rows.iter_mut().zip(&v[5..25]).for_each(|(r, x)| *r = x.parse().unwrap());
        let o = Observation { hold: Some(q[0]), current: q[1], next: q[2..7].try_into().unwrap(), garbage_rows: v[1].parse().unwrap(), remaining: v[2].parse().unwrap(), locked: v[3].parse().unwrap(), rows };
        let firsts: Vec<(u64, u8, bool)> = v[25..].iter().map(|x| {
            let f: Vec<&str> = x.split(':').collect();
            (f[0].parse().unwrap(), f[1].parse().unwrap(), f[2] == "1")
        }).collect();
        let seed = v[0].bytes().fold(0u64, |s, b| s.wrapping_mul(257) + b as u64);
        match settle(&net, base, &o, &firsts, seed, n(3)..n(4), n(2)) {
            Some(rows) => rows.iter().enumerate().for_each(|(i, r)| {
                let f = if i + 1 == rows.len() { "word".into() } else { (n(3) + i).to_string() };
                println!("{},{},{}", v[0], f, r.iter().map(|x| format!("{x:.4}")).collect::<Vec<_>>().join(","))
            }),
            None => println!("{},unknown", v[0]),
        }
    }
}
