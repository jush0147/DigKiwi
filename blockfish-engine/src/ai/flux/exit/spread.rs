//! Do two locks of nearly equal mean lead to games of different spread?
use super::*;

/// Sums over a block of paired futures, for one mark (10 and 20 locks): a, b, a*a, b*b, a*b and how often a = b.
pub struct Block {
    pub board: u64,
    pub block: usize,
    pub sums: [[f64; 6]; 2],
}
/// The board, for later questions: ordinary rows, hand and queue, bag, holes, both locks' results.
pub struct Site {
    pub board: u64,
    pub screen: f64,
    pub cap: u64,
    pub q: Vec<u8>,
    pub bag: u8,
    pub holes: Vec<u8>,
    pub after: [(u64, u8, bool); 2],
}
pub const BLOCK: usize = 64;
/// Walks an endless race with V2 Wide. Every six to ten locks its two favourite locks are screened on
/// their own futures; when the means are within `near` rows, both are played out on `blocks` more blocks.
pub fn spread(net: &Net, seed: u64, boards: u64, near: f64, blocks: usize, width: [usize; 2], mut emit: impl FnMut(Site, Vec<Block>)) -> [u64; 2] {
    let mut engine = crate::decision::Engine::new(crate::decision::Strategy::WideV2).unwrap();
    let (mut p, mut judge) = (Planner::new(width[0], width[1]), Planner::new(32, 32));
    let mut race = Race::new(seed);
    let (mut wait, mut tried, mut kept) = (60, 0u64, 0u64);
    while kept < boards {
        let roots: Vec<Root> = match engine.decide(&race.observe(), None) {
            Ok(_) => engine.ranked().iter().take(2).map(|&m| race.result(&p.geom, m)).collect(),
            Err(_) => vec![],
        };
        if wait == 0 && roots.len() == 2 {
            tried += 1;
            let dice = |k: u64, f: usize| seed.wrapping_mul(0xd1342543de82ef95) ^ (k << 56 | tried << 20 | f as u64).wrapping_mul(0x9fb21c651e98df25);
            let screen = (0..64).map(|f| { let v = race.future(&roots, &mut p, net, 10, dice(1, f)); v[0] - v[1] }).sum::<f64>() / 64.;
            // The same route in another order is no choice.
            let twins = (0..16).all(|f| { let v = race.future(&roots, &mut p, net, 10, dice(3, f)); v[0] == v[1] });
            if screen.abs() < near && !twins {
                let all = (0..blocks).map(|block| {
                    let mut sums = [[0.; 6]; 2];
                    for f in 0..BLOCK {
                        let s = dice(2, block * BLOCK + f);
                        let mut next = |x: &Race| x.plan(&mut p, net, 0.525).map(|x| x.1);
                        let [a, b] = [0, 1].map(|i| race.played(&roots[i], s, &mut judge, net, 20, &mut next));
                        for k in 0..2 {
                            for (x, y) in sums[k].iter_mut().zip([a[k], b[k], a[k] * a[k], b[k] * b[k], a[k] * b[k], (a[k] == b[k]) as u8 as f64]) {
                                *x += y
                            }
                        }
                    }
                    Block { board: tried, block, sums }
                }).collect();
                emit(Site { board: tried, screen, cap: race.cap, q: race.q.clone(), bag: race.bag, holes: race.holes.iter().map(|h| h.trailing_zeros() as u8).collect(), after: [0, 1].map(|i| (roots[i].cap, roots[i].hand, roots[i].dig)) }, all);
                kept += 1;
            }
            wait = 5 + race.roll(5) as u64;
        }
        wait = u64::saturating_sub(wait, 1);
        match roots.first() {
            Some(r) => race.lock(r),
            None => { race.reset(); wait = 60 }
        }
    }
    [tried, kept]
}
/// Plays on from both locks of a stored board with the given engine itself. The cap says which locks they were.
pub fn replay(engine: &mut crate::decision::Engine, net: &Net, cap: u64, q: Vec<u8>, bag: u8, holes: &[u8], after: [(u64, u8, bool); 2], dice: impl Fn(usize) -> u64, futures: std::ops::Range<usize>) -> [[f64; 6]; 2] {
    let (p, mut judge) = (Planner::new(16, 8), Planner::new(32, 32));
    // Seven pieces were dealt before the first lock, so the bag tells the count of locks modulo seven.
    let race = Race { rng: 0, hole_rng: None, locks: (7 - bag.count_ones() as u64) % 7, cap, q, bag, holes: holes.iter().map(|h| 1 << h).collect() };
    engine.decide(&race.observe(), None).expect("a stored board that cannot be played");
    let all: Vec<Root> = engine.ranked().iter().map(|&m| race.result(&p.geom, m)).collect();
    let roots = after.map(|x| all.iter().find(|r| (r.cap, r.hand, r.dig) == x).expect("a stored lock that cannot be played"));
    let mut next = |x: &Race| match engine.decide(&x.observe(), None) {
        Ok(_) => engine.ranked().first().map(|&m| x.result(&p.geom, m)),
        Err(_) => None,
    };
    let mut sums = [[0.; 6]; 2];
    for f in futures {
        let [a, b] = roots.map(|r| race.played(r, dice(f), &mut judge, net, 20, &mut next));
        for k in 0..2 {
            for (x, y) in sums[k].iter_mut().zip([a[k], b[k], a[k] * a[k], b[k] * b[k], a[k] * b[k], (a[k] == b[k]) as u8 as f64]) {
                *x += y
            }
        }
    }
    sums
}
