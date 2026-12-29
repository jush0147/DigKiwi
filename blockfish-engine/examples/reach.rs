//! How much could be gained near the end by the first lock that most often makes the target?
//! reach BASE FROM TO FUTURES MOST GAP ROWS:LEFT..    one line for every first lock tried: opening,rows,left,its place in the player's order (0 is what the player does),rows it loses to the first by the
//! player's word,then for every future the locks to the end, or 99 if the target is missed
//! Openings are games of 40 rows, as for `goal`. At the first board with ROWS rows left the target is set LEFT locks later. Of the player's first locks at most MOST that lose less than GAP rows are tried, each
//! in the same FUTURES (a quarter of them if there is just one), which the player itself then plays, aiming at the target, until it is made or proven out of reach. Offline: the simulator deals and keeps the futures, players see what is public.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Bound, Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::convert::TryInto;

const TOTAL: u16 = 40;
/// The player is told that a game of 100 rows is on: 60 of them are gone in nine whole bags.
const BEFORE: u16 = 63;
fn dice(mut x: u64) -> u64 {
    x = x.wrapping_add(0x9e3779b97f4a7c15);
    x = (x ^ (x >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94d049bb133111eb);
    x ^ (x >> 31)
}
fn observe(st: &Stacker, dug: u16, locked: u16) -> Observation {
    let mut rows = [0u16; 20];
    for ((i, j), _) in st.matrix() {
        rows[i as usize] |= 1 << j
    }
    Observation {
        current: st.current_piece_type().unwrap(),
        next: st.next().try_into().unwrap(),
        hold: st.held(),
        garbage_rows: st.garbage_rows() as u16,
        remaining: TOTAL - dug,
        locked,
        rows,
    }
}
/// Rows dug by these keys, or none if the game is lost.
fn press(st: &mut Stacker, dug: u16, mut keys: Vec<Input>) -> Option<u16> {
    assert_eq!(keys.pop(), Some(Input::HD));
    st.run(keys);
    let got = st.hard_drop().1 as u16;
    (!st.is_top_out() || dug + got == TOTAL).then_some(got)
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let number = |i: usize| a[i].parse::<u64>().unwrap();
    let (base, futures, most, gap) = (number(0), number(3), number(4) as usize, a[5].parse::<f64>().unwrap());
    let stops: Vec<(u16, u16)> = a[6..].iter().map(|x| x.split_once(':').unwrap()).map(|x| (x.0.parse().unwrap(), x.1.parse().unwrap())).collect();
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(4, 1);
    e.learn();
    for opening in number(1)..number(2) {
        let seed = dice(base ^ dice(opening));
        let mut cfg = Config::jstris_100l(Some(seed));
        cfg.garbage.total_lines = Some(TOTAL as usize);
        let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
        let (mut dug, mut n) = (0, BEFORE);
        for &(rows, left) in &stops {
            e.aim(0);
            while TOTAL - dug > rows {
                let Ok(Decision::Play { inputs, .. }) = e.decide(&observe(&st, dug, n), None) else { break };
                let Some(got) = press(&mut st, dug, inputs) else { break };
                (dug, n) = (dug + got, n + 1)
            }
            if TOTAL - dug != rows {
                continue;
            }
            let (here, target) = (observe(&st, dug, n), n + left);
            e.aim(target);
            let Ok(Decision::Play { inputs: own, .. }) = e.decide(&here, None) else { continue };
            let mut list = e.options(&here);
            let top = list.first().map_or(0., |x| x.0);
            let lost = list.iter().find(|x| x.1 == own).map_or(top, |x| x.0);
            list.retain(|x| x.1 != own);
            list.insert(0, (lost, own));
            // Locks that lead to the same board are one.
            let mut seen = vec![];
            let mut tried = vec![];
            for (lost, keys) in list {
                let mut st = st.clone();
                let Some(got) = press(&mut st, dug, keys.clone()) else { continue };
                let o = observe(&st, dug + got, n + 1);
                let after = (o.rows, o.hold, o.current, got);
                if tried.len() < most && lost - top < gap && !seen.contains(&after) {
                    seen.push(after);
                    tried.push((lost - top, keys))
                }
            }
            let mask = here.bag_mask().unwrap();
            let rest: Vec<_> = "IJLOSTZ".chars().filter(|&c| mask >> blockfish::ai::fast::color_to_idx(c.try_into().unwrap()) & 1 != 0).collect();
            // With one lock to choose from there is nothing to gain, and the chance alone needs fewer futures.
            let futures = if tried.len() < 2 { futures / 4 } else { futures };
            for (place, (lost, first)) in tried.iter().enumerate() {
                let ends: Vec<String> = (0..futures).map(|f| {
                    let s = dice(seed ^ (rows as u64) << 32 ^ f);
                    // The future is dealt before the first lock, so that every lock tried meets the same one.
                    let mut st = st.clone();
                    st.resample_unseen(dice(s), dice(!s), rest.clone());
                    let (mut dug, mut m, mut keys) = (dug, n, first.clone());
                    loop {
                        let Some(got) = press(&mut st, dug, keys) else { return "99".into() };
                        (dug, m) = (dug + got, m + 1);
                        if dug == TOTAL {
                            return (m - n).to_string();
                        }
                        match e.decide(&observe(&st, dug, m), Some(Bound { target })) {
                            Ok(Decision::Play { inputs, .. }) => keys = inputs,
                            _ => return "99".into(),
                        }
                    }
                }).collect();
                println!("{opening},{rows},{left},{place},{lost:.3},{}", ends.join(" "))
            }
        }
    }
}
