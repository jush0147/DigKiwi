//! The last twelve locks before a target. V2 Wide 48 Net has 161 pieces written into it: from twelve locks before that count on, first locks are
//! ranked by the imagined futures that finish in time. Does that help, and what does it cost when the target is another one?
//! goal BASE FROM TO LEFT ROWS:PLAYS..     on this thread, one line a play: opening,rows,play, then the locks to the end for every aim of AIMS
//! Openings FROM..TO are short games of 40 rows. At the first board with at most ROWS rows left the game stops, the target is set LEFT locks later, and
//! each player finishes the same PLAYS futures. Offline: the simulator deals and keeps the future, players see what is public.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::convert::TryInto;

const TOTAL: u16 = 40;
/// The player is told that a game of 100 rows is on: 60 of them are gone in nine whole bags.
const BEFORE: u16 = 63;
/// Aims, as locks after the board: none, the target, four too few and four too many.
const AIMS: [Option<i32>; 4] = [None, Some(0), Some(-4), Some(4)];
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
/// Rows dug by the next lock, or none if there is no move.
fn step(e: &mut Engine, st: &mut Stacker, dug: u16, locked: u16) -> Option<u16> {
    let Ok(Decision::Play { inputs: mut keys, .. }) = e.decide(&observe(st, dug, locked), None) else { return None };
    assert_eq!(keys.pop(), Some(Input::HD));
    st.run(keys);
    let got = st.hard_drop().1 as u16;
    (!st.is_top_out() || dug + got == TOTAL).then_some(got)
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let number = |i: usize| a[i].parse::<u64>().unwrap();
    let (base, left) = (number(0), number(3) as i32);
    let stops: Vec<(u64, u64)> = a[4..].iter().map(|x| x.split_once(':').unwrap()).map(|x| (x.0.parse().unwrap(), x.1.parse().unwrap())).collect();
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(4, 1);
    e.learn();
    for opening in number(1)..number(2) {
        let seed = dice(base ^ dice(opening));
        let mut cfg = Config::jstris_100l(Some(seed));
        cfg.garbage.total_lines = Some(TOTAL as usize);
        let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
        let (mut dug, mut n) = (0, BEFORE);
        for &(rows, plays) in &stops {
            e.aim(0);
            while TOTAL - dug > rows as u16 {
                let Some(got) = step(&mut e, &mut st, dug, n) else { break };
                (dug, n) = (dug + got, n + 1)
            }
            if (TOTAL - dug) as u64 != rows {
                continue; // two rows at once
            }
            let rest = observe(&st, dug, n);
            let mask = rest.bag_mask().unwrap();
            let rest: Vec<_> = "IJLOSTZ".chars().filter(|&c| mask >> blockfish::ai::fast::color_to_idx(c.try_into().unwrap()) & 1 != 0).collect();
            for play in 0..plays {
                let s = dice(seed ^ rows << 32 ^ play);
                let ends: Vec<String> = AIMS.iter().map(|aim| {
                    let mut st = st.clone();
                    st.resample_unseen(dice(s), dice(!s), rest.clone());
                    e.aim(aim.map_or(0, |x| (n as i32 + left + x) as u16));
                    let (mut dug, mut m) = (dug, n);
                    while dug < TOTAL && m < n + 60 {
                        match step(&mut e, &mut st, dug, m) {
                            Some(got) => (dug, m) = (dug + got, m + 1),
                            None => return "99".into(),
                        }
                    }
                    (m - n).to_string()
                }).collect();
                println!("{opening},{rows},{play},{}", ends.join(","))
            }
        }
    }
}
