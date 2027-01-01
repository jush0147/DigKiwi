//! The slow player of study #212 for the average game (`Slowly` on `research/opus/headroom`), built on the parts of `Patient`:
//! up to six first locks of V2 Wide 48 Net are played on for four locks in dealt futures and the one with the best mean cost is played.
//! Reads what a player may see and nothing else. Study `research/cheap_trials`.
use super::*;

/// By how far V2 Wide's word puts a lock behind its best (under 0.1, under 0.4, up to 1 row): the usual true gap (slope, offset) and its
/// spread, the usual gap after the locks played on, how the two go together, the spread of the latter, and the noise of one future.
pub type Line = [[f64; 8]; 3];
/// For four locks played on by the follower 128 / 44, from `research/headroom/slow4.py`.
pub const FOUR: Line = [
    [0.3011, 0.0016, 0.0070, 0.4002, -0.0017, 0.0069, 0.0101, 0.1637],
    [0.7064, -0.0201, 0.0181, 0.7552, -0.0352, 0.0161, 0.0209, 0.3003],
    [0.7421, -0.0455, 0.0206, 0.8279, -0.0751, 0.0225, 0.0298, 0.3792],
];
/// The small network of `research/cheap_trials/teach.py`.
static LITE: &[u8] = include_bytes!("../lite.bin");
/// The cheap way to play a future out: about a fifteenth of the time of the usual one.
pub const CHEAP: Form = Form { locks: 4, beams: (64, 24), worlds: 4, ahead: 9, last: 16, luck: 8, top: 2, end: (32, 8), lite: 7 };
/// The same for the cheap way, fitted on the exam of #212 by `research/cheap_trials/spend.py`; the noise with half of the luck taken off.
pub const SMALL: Line = [
    [0.3011, 0.0016, 0.0070, 0.1503, -0.0041, 0.0069, 0.0140, 0.1937],
    [0.7064, -0.0201, 0.0181, 0.7262, -0.0385, 0.0171, 0.0294, 0.3458],
    [0.7421, -0.0455, 0.0206, 0.8419, -0.0872, 0.0216, 0.0406, 0.4211],
];
/// The noise of one cheap future, the last column of `SMALL`, when only half of the luck comes off.
const HALF: [f64; 3] = [0.1324, 0.2429, 0.3014];
/// How the thinking is spent: each round tries `step` more futures of the lock most likely to change the choice, up to `most` futures a
/// lock and `cap` plays, and stops when no play is worth `least` rows or after `ms` milliseconds (0: no clock).
#[derive(Clone, Copy, Debug)]
pub struct Spend {
    pub most: usize,
    pub step: usize,
    pub cap: usize,
    pub least: f64,
    pub ms: u64,
    pub threads: usize,
    /// Rows that remain at least, and at most.
    pub until: u16,
    pub from: u16,
    /// Futures are played out the cheap way.
    pub cheap: bool,
    /// The follower spreads its own four futures evenly (Neon, #433).
    pub even: bool,
    /// Locks made before the first trials (Neon's `min_locked`, #434).
    pub after: u16,
    /// How the futures of the trials are spread.
    pub spread: Spread,
    /// Take half of the luck of the reveals off a cheap trial instead of all of it: 1.4 times less variance (part three of research/second/PLAN.md, #417).
    pub half: bool,
}
impl Spend {
    /// The player of the whole games of #411, without a clock.
    pub const CHEAP: Spend = Spend { most: 48, step: 4, cap: 80, least: 0.000001, ms: 0, threads: 1, until: 18, from: 100, cheap: true, even: false, after: 0, spread: Spread::No, half: false };
}
pub struct Steady {
    x: Spend,
    line: Line,
    seats: Vec<Seat>,
    pub plays: u64,
}
impl Steady {
    pub(crate) fn new(player: &Pilot, x: Spend) -> Option<Self> {
        let (leaf, net) = player.learned()?;
        let (form, mut line) = if x.cheap { (CHEAP, SMALL) } else { (USUAL, FOUR) };
        if x.cheap && x.half {
            line.iter_mut().zip(HALF).for_each(|(l, one)| l[7] = one)
        }
        let lite = Arc::new(Net::lite(LITE));
        let seat = || Seat::new_with_even(leaf, net, &lite, form, x.even);
        Some(Self { x, line, seats: (0..x.threads.max(1)).map(|_| seat()).collect(), plays: 0 })
    }
    /// A better first lock than the player's own, whose `ranked` locks these are.
    pub(crate) fn other(&mut self, o: &Observation, ranked: &[(Move, f64)]) -> Option<Move> {
        let start = Instant::now();
        if o.remaining < self.x.until || o.remaining > self.x.from || o.locked < self.x.after {
            return None;
        }
        let race = Race::read(o)?;
        let best = ranked.first()?.1;
        let geom = &self.seats[0].eye.geom;
        let mut tried: Vec<(Lock, f64)> = vec![];
        for &(m, v) in ranked.iter().take_while(|x| x.1 <= best + 1.) {
            let x = race.result(geom, m);
            if tried.len() < FAN && x.cap >> 60 == 0 && !tried.iter().any(|y| y.0.same(&x)) {
                tried.push((x, v - best))
            }
        }
        if tried.len() < 2 || !race.result(geom, ranked[0].0).same(&tried[0].0) {
            return None;
        }
        let q = race.q.iter().fold(o.remaining as u64, |x, &p| x * 7 + p as u64);
        let salt = race.cap.wrapping_mul(0x9e3779b97f4a7c15) ^ q.wrapping_mul(0xd1342543de82ef95) ^ 0x6a09e667f3bcc909;
        let i = self.choose(&race, &tried, salt, start);
        (i > 0).then(|| tried[i].0.mv)
    }
    fn choose(&mut self, race: &Race, tried: &[(Lock, f64)], salt: u64, start: Instant) -> usize {
        let (k, x, line) = (tried.len(), self.x, self.line);
        let prior = |i: usize| &line[(tried[i].1 >= 0.1) as usize + (tried[i].1 >= 0.4) as usize];
        let memo = Memo::default();
        let mut cost = vec![vec![]; k];
        let mut mean: Vec<f64> = (0..k).map(|i| if i == 0 { 0. } else { prior(i)[0] * tried[i].1 + prior(i)[1] }).collect();
        // The noise of one future counts as six futures already seen.
        let mut noise: Vec<f64> = (0..k).map(|i| 1.2 * prior(i)[7]).collect();
        let mut plays = 0;
        loop {
            let mut pick = (x.least, 0, 0);
            for i in 1..k {
                let n = cost[i].len();
                let fresh = x.step + (n + x.step).saturating_sub(cost[0].len());
                if n + x.step > x.most || plays + fresh > x.cap {
                    continue;
                }
                let [.., c, v, _] = *prior(i);
                let told = |n: usize| if n == 0 { 0. } else { c * c / (v + noise[i] / n as f64) };
                let d = (told(n + x.step) - told(n)).max(1e-12).sqrt();
                let other = (0..k).filter(|&j| j != i).map(|j| mean[j]).fold(f64::MAX, f64::min);
                let worth = d * above((mean[i] - other).abs() / d) / fresh as f64;
                if worth > pick.0 {
                    pick = (worth, i, fresh)
                }
            }
            let (_, i, fresh) = pick;
            if i == 0 || x.ms > 0 && start.elapsed().as_millis() as u64 >= x.ms {
                break;
            }
            let n = cost[i].len();
            let jobs: Vec<(usize, usize)> = (cost[0].len()..(n + x.step).max(cost[0].len())).map(|f| (0, f)).chain((n..n + x.step).map(|f| (i, f))).collect();
            for (&(j, _), v) in jobs.iter().zip(play_mode(&mut self.seats, race, tried, &jobs, salt, &memo, x.spread)) {
                cost[j].push(if x.cheap && x.half { (v[0] + v[1]) / 2. } else { v[0] })
            }
            plays += fresh;
            let [a, o, _, a4, o4, c, v, one] = *prior(i);
            let gap: Vec<f64> = cost[i].iter().zip(&cost[0]).map(|(x, y): (&f64, &f64)| x - y).collect();
            let n = gap.len() as f64;
            let m = gap.iter().sum::<f64>() / n;
            noise[i] = (6. * one + gap.iter().map(|x| (x - m).powi(2)).sum::<f64>()) / (5. + n);
            mean[i] = a * tried[i].1 + o + c / (v + noise[i] / n) * (m - a4 * tried[i].1 - o4)
        }
        self.plays += plays as u64;
        (0..k).min_by(|&a, &b| mean[a].total_cmp(&mean[b])).unwrap()
    }
}

/// Trials of measured first locks (board, Hold, dug) in dealt futures, for `research/trial_even`. No player uses it.
pub struct Bench {
    seat: Seat,
    outer: Spread,
}
impl Bench {
    /// `inner`: the follower spreads its own futures evenly. `outer`: how the futures of the trials are spread. `inner` with `First` is Neon's `even_steady` (#433).
    pub(crate) fn new(player: &Pilot, inner: bool, outer: Spread) -> Option<Self> {
        let (leaf, net) = player.learned()?;
        Some(Self { seat: Seat::new_with_even(leaf, net, &Arc::new(Net::lite(LITE)), CHEAP, inner), outer })
    }
    /// The same trials played out another way, for `research/luck_recipe`.
    pub(crate) fn with(player: &Pilot, form: Form, outer: Spread) -> Option<Self> {
        let (leaf, net) = player.learned()?;
        Some(Self { seat: Seat::new_with_even(leaf, net, &Arc::new(Net::lite(LITE)), form, false), outer })
    }
    /// For every lock and future, what a trial pays with the luck of the reveals taken off, and left in.
    pub fn both(&mut self, o: &Observation, list: &[(u64, u8, bool)], futures: std::ops::Range<u64>, salt: u64) -> Vec<Vec<[f64; 2]>> {
        self.steps(o, list, futures, salt).into_iter().map(|x| x.into_iter().map(|x| x.0).collect()).collect()
    }
    /// The same with every step of the trial: whether the lock dug, the luck of the piece and of the holes and the look of the board; last the price of the end.
    #[allow(clippy::type_complexity)]
    pub fn steps(&mut self, o: &Observation, list: &[(u64, u8, bool)], futures: std::ops::Range<u64>, salt: u64) -> Vec<Vec<([f64; 2], Vec<[f64; 4]>)>> {
        let race = Race::read(o).unwrap();
        let mut all = vec![];
        self.seat.eye.each(&Pos { cap: race.cap, hand: race.q[0], ..Default::default() }, race.q[1], race.holes[0], |x| all.push(x));
        let memo = Memo::default();
        let own = salt ^ race.cap.wrapping_mul(0x9e3779b97f4a7c15);
        let mut one = |t: &(u64, u8, bool), f: u64| {
            let x = all.iter().find(|x| (x.cap, x.hand, x.dig) == *t).unwrap();
            self.seat.trace = Some(vec![]);
            let paid = self.seat.play_stratified(&race, x, !(salt ^ f).wrapping_mul(0x9fb21c651e98df25), spread(self.outer, &race, own, f as usize), &memo);
            (paid, self.seat.trace.take().unwrap())
        };
        list.iter().map(|t| futures.clone().map(|f| one(t, f)).collect()).collect()
    }
}
