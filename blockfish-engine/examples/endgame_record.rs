//! endgame_record SEED COUNT ARM..      ARM = name:width:futures
//! The last twelve rows of a game that can still be a record, played by V2 Wide 48 Net with different effort (#233).
//! The start is a legal board with twelve rows left after a short lead-in. The lock count told to the player is moved by whole
//! bags until 15 to 21 locks are left of the 161 that its finishing mode aims at. Every arm meets the same pieces and holes.
//! Prints: seed, locks left, arm, locks used, milliseconds a lock.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{decision::{Decision, Engine, Observation, Strategy}, Input, StackerExt};
use std::{convert::TryInto, time::Instant};

fn see(st: &Stacker, remaining: u16, locked: u16) -> Observation {
    let mut rows = [0u16; 20];
    for ((i, j), _) in st.matrix() {
        rows[i as usize] |= 1 << j;
    }
    Observation { current: st.current_piece_type().unwrap(), next: st.next().try_into().unwrap(), hold: st.held(), garbage_rows: st.garbage_rows() as u16, remaining, locked, rows }
}
/// Plays until `end` rows are left. None if the game is lost.
fn play(e: &mut Engine, st: &mut Stacker, remaining: &mut u16, locked: &mut u16, end: u16) -> Option<()> {
    while *remaining > end {
        if st.is_top_out() {
            return None;
        }
        match e.decide(&see(st, *remaining, *locked), None).unwrap() {
            Decision::Play { mut inputs, .. } => {
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                *remaining -= st.hard_drop().1 as u16;
                *locked += 1
            }
            _ => return None,
        }
    }
    Some(())
}
fn player(futures: usize) -> Engine {
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(futures, 1);
    e.learn();
    e
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let (seed, count): (u64, u64) = (a[0].parse().unwrap(), a[1].parse().unwrap());
    for seed in seed..seed + count {
        let mut config = Config::jstris_100l(Some(seed));
        config.garbage.total_lines = Some(30);
        let mut st = Stacker::new(Ruleset::jstris_180().into(), config);
        // Seventy rows are taken as dug already, with fifteen whole bags.
        let (mut remaining, mut locked) = (30, 105);
        if play(&mut player(1), &mut st, &mut remaining, &mut locked, 12).is_none() {
            continue;
        }
        while 161 - locked > 21 {
            locked += 7
        }
        while 161 - locked < 15 {
            locked -= 7
        }
        for arm in &a[2..] {
            let v: Vec<&str> = arm.split(':').collect();
            std::env::set_var("KITE_EG_W", v[1]);
            std::env::set_var("KITE_EG_WORLDS", v[2]);
            let (mut st, mut left, mut at, t) = (st.clone(), remaining, locked, Instant::now());
            let done = play(&mut player(4), &mut st, &mut left, &mut at, 0).is_some();
            let used = at - locked;
            println!("{seed}\t{remaining}\t{}\t{}\t{}\t{:.0}", 161 - locked, v[0], if done { used as i32 } else { -1 }, t.elapsed().as_millis() as f64 / used.max(1) as f64);
        }
    }
}
