//! headroom_race NET FIX WORLDS SEED BLOCKS PLAYER..     Players of the same strength in endless garbage, one block of a hundred locks each in turn.
//! PLAYER: plain (V2 Wide of 12 x WORLDS futures), line or full (its word corrected by the line of FIX, or by its networks too).
//! Prints: player, seed, rows dug, rows won by luck, locks changed, games lost.
use blockfish::ai::{exit::{limit::{fixed_race, Fix}, Net}, Quick};
use std::sync::Arc;

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let (net, fix) = (Arc::new(Net::open(&a[0])), (a[1] != "none").then(|| Fix::open(&a[1])));
    let (worlds, seed, blocks): (usize, u64, usize) = (a[2].parse().unwrap(), a[3].parse().unwrap(), a[4].parse().unwrap());
    let quick = Quick::new(&a[0]).expect("not the shipped networks");
    // Short stretches, so that a run cut off by the clock holds about as much of every player.
    for i in 0..blocks as u64 {
        for (j, p) in a[5..].iter().enumerate() {
            let with = match p.as_str() { "plain" => None, "line" => Some((fix.as_ref().unwrap(), true)), _ => Some((fix.as_ref().unwrap(), false)) };
            let s = seed.wrapping_mul(1_000_003) + 100 * i + j as u64;
            fixed_race(&net, Some(&quick), with, worlds, s, 5, |x| println!("{p}\t{s}\t{}\t{:.3}\t{}\t{}", x[0], x[1], x[2], x[3]))
        }
    }
}
