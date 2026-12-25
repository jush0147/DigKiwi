//! What does it cost V2 Wide that good plans fall off its beam?
use super::*;
use crate::ai::kite::trace::Trace;

pub struct Fall {
    pub board: u64,
    pub trace: Trace,
    pub cap: u64,
    pub q: Vec<u8>,
    pub bag: u8,
    pub holes: Vec<u8>,
    /// For the stock lock, the lock of the wider beam and the stock runner-up: place in the stock order.
    pub place: usize,
    /// When the two beams choose different locks: rows won by the wider one, over futures of 20 locks.
    /// Sum and sum of squares, for both halves.
    pub won: Option<[[f64; 2]; 2]>,
}
/// Walks an endless race with the stock player and looks at a board every six to ten locks.
pub fn falls(engine: &mut crate::decision::Engine, net: &Net, seed: u64, boards: u64, times: usize, futures: usize, mut emit: impl FnMut(Fall)) {
    let (mut p, mut judge) = (Planner::new(16, 8), Planner::new(32, 32));
    let mut race = Race::new(seed);
    let (mut wait, mut board) = (60, 0u64);
    while board < boards {
        let o = race.observe();
        let mut first = match engine.decide(&o, None) {
            Ok(_) => engine.ranked().first().map(|&m| race.result(&p.geom, m)),
            Err(_) => None,
        };
        if wait == 0 && first.is_some() {
            if let Some(trace) = engine.trace(&o, times) {
                let roots = [0, 1].map(|i| race.result(&p.geom, trace.picks[i][0]));
                first = Some(race.result(&p.geom, trace.picks[0][0]));
                let same = |x: &Root, y: &Root| (x.cap, x.hand, x.dig) == (y.cap, y.hand, y.dig);
                let place = trace.picks[0].iter().position(|&m| same(&race.result(&p.geom, m), &roots[1])).map_or(0, |i| i + 1);
                let won = (!same(&roots[0], &roots[1]) && futures > 0).then(|| {
                    let mut out = [[0.; 2]; 2];
                    for f in 0..futures {
                        let s = seed.wrapping_mul(0xd1342543de82ef95) ^ (5 << 56 | board << 20 | f as u64).wrapping_mul(0x9fb21c651e98df25);
                        let mut next = |x: &Race| x.plan(&mut p, net, 0.525).map(|x| x.1);
                        let [a, b] = [0, 1].map(|i| race.played(&roots[i], s, &mut judge, net, 20, &mut next)[1]);
                        out[f % 2][0] += b - a;
                        out[f % 2][1] += (b - a) * (b - a)
                    }
                    out
                });
                emit(Fall { board, trace, cap: race.cap, q: race.q.clone(), bag: race.bag, holes: race.holes.iter().map(|h| h.trailing_zeros() as u8).collect(), place, won });
                board += 1;
                wait = 5 + race.roll(5) as u64
            }
        }
        wait = u64::saturating_sub(wait, 1);
        match first {
            Some(r) => race.lock(&r),
            None => { race.reset(); wait = 60 }
        }
    }
}
/// Walks the same race again and, only at the boards of `picked`, plays on from both locks with new futures:
/// `futures[0]` of them, counted on from `from`, with a wider narrow player, `futures[1]` with the stock player itself. Rows won by the wider beam's lock.
pub fn again(engine: &mut crate::decision::Engine, net: &Net, seed: u64, picked: &[u64], times: usize, futures: [usize; 2], from: usize, mut emit: impl FnMut(u64, u64, usize, f64)) {
    let (p, mut strong, mut judge) = (Planner::new(16, 8), Planner::new(64, 32), Planner::new(32, 32));
    let mut race = Race::new(seed);
    let (mut wait, mut board) = (60, 0u64);
    while board <= *picked.iter().max().unwrap() {
        let mut first = match engine.decide(&race.observe(), None) {
            Ok(_) => engine.ranked().first().map(|&m| race.result(&p.geom, m)),
            Err(_) => None,
        };
        if wait == 0 && first.is_some() {
            let here = picked.contains(&board);
            if let Some(trace) = engine.trace(&race.observe(), if here { times } else { 1 }) {
                let roots = [0, 1].map(|i| race.result(&p.geom, trace.picks[i][0]));
                first = Some(race.result(&p.geom, trace.picks[0][0]));
                if here {
                    for (who, &n) in futures.iter().enumerate() {
                        let mut sum = 0.;
                        for f in from..from + n {
                            let s = seed.wrapping_mul(0xd1342543de82ef95) ^ ((6 + who as u64) << 56 | board << 20 | f as u64).wrapping_mul(0x9fb21c651e98df25);
                            let [a, b] = [0, 1].map(|i| {
                                let mut next = |x: &Race| if who == 0 { x.plan(&mut strong, net, 0.525).map(|x| x.1) } else {
                                    match engine.decide(&x.observe(), None) {
                                        Ok(_) => engine.ranked().first().map(|&m| x.result(&p.geom, m)),
                                        Err(_) => None,
                                    }
                                };
                                race.played(&roots[i], s, &mut judge, net, 20, &mut next)[1]
                            });
                            sum += b - a
                        }
                        emit(board, race.cap, who, sum / n.max(1) as f64)
                    }
                }
                board += 1;
                wait = 5 + race.roll(5) as u64
            }
        }
        wait = u64::saturating_sub(wait, 1);
        match first {
            Some(r) => race.lock(&r),
            None => { race.reset(); wait = 60 }
        }
    }
}
