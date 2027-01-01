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
/// The same for the cheap way, fitted on the exam of #212 by `research/cheap_trials/spend.py`.
pub const SMALL: Line = [
    [0.3011, 0.0016, 0.0070, 0.1503, -0.0041, 0.0069, 0.0140, 0.1937],
    [0.7064, -0.0201, 0.0181, 0.7262, -0.0385, 0.0171, 0.0294, 0.3458],
    [0.7421, -0.0455, 0.0206, 0.8419, -0.0872, 0.0216, 0.0406, 0.4211],
];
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
    /// Skip steady trials while locked < min_locked (default 0).
    pub min_locked: u16,
}
impl Spend {
    /// The player of the whole games of #411, without a clock.
    pub const CHEAP: Spend = Spend { most: 48, step: 4, cap: 80, least: 0.000001, ms: 0, threads: 1, until: 18, from: 100, cheap: true, min_locked: 0 };
}
pub struct Steady {
    x: Spend,
    line: Line,
    seats: Vec<Seat>,
    pub plays: u64,
    pub switches: u64,
}
impl Steady {
    pub(crate) fn new(player: &Pilot, x: Spend) -> Option<Self> {
        let (leaf, net) = player.learned()?;
        let (form, line) = if x.cheap { (CHEAP, SMALL) } else { (USUAL, FOUR) };
        let lite = Arc::new(Net::lite(LITE));
        let seat = || Seat::new(leaf, net, &lite, form);
        Some(Self { x, line, seats: (0..x.threads.max(1)).map(|_| seat()).collect(), plays: 0, switches: 0 })
    }
    /// A better first lock than the player's own, whose `ranked` locks these are.
    pub(crate) fn other(&mut self, o: &Observation, ranked: &[(Move, f64)]) -> Option<Move> {
        let start = Instant::now();
        if o.remaining < self.x.until || o.remaining > self.x.from || o.locked < self.x.min_locked {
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
        if i > 0 {
            self.switches += 1;
            Some(tried[i].0.mv)
        } else {
            None
        }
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
            for (&(j, _), v) in jobs.iter().zip(play(&mut self.seats, race, tried, &jobs, salt, &memo)) {
                cost[j].push(v[0])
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
