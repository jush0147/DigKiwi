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
}
impl Spend {
    /// The player of the whole games of #411, without a clock.
    pub const CHEAP: Spend = Spend { most: 48, step: 4, cap: 80, least: 0.000001, ms: 0, threads: 1, until: 18, from: 100, cheap: true };
}
pub struct Steady {
    x: Spend,
    line: Line,
    seats: Vec<Seat>,
    /// Plays, locks other than V2 Wide's own, decisions with more than one lock to try, and all decisions so far.
    pub count: [u64; 4],
}
impl Steady {
    pub(crate) fn new(player: &Pilot, x: Spend) -> Option<Self> {
        let (leaf, net) = player.learned()?;
        let (form, line) = if x.cheap { (CHEAP, SMALL) } else { (USUAL, FOUR) };
        let lite = Arc::new(Net::lite(LITE));
        let seat = || Seat::new(leaf, net, &lite, form);
        Some(Self { x, line, seats: (0..x.threads.max(1)).map(|_| seat()).collect(), count: [0; 4] })
    }
    /// A better first lock than the player's own, whose `ranked` locks these are.
    pub(crate) fn other(&mut self, o: &Observation, ranked: &[(Move, f64)]) -> Option<Move> {
        let start = Instant::now();
        self.count[3] += 1;
        if o.remaining < self.x.until || o.remaining > self.x.from {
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
        self.count[2] += 1;
        let q = race.q.iter().fold(o.remaining as u64, |x, &p| x * 7 + p as u64);
        let salt = race.cap.wrapping_mul(0x9e3779b97f4a7c15) ^ q.wrapping_mul(0xd1342543de82ef95) ^ 0x6a09e667f3bcc909;
        let i = self.choose(&race, &tried, salt, start);
        self.count[1] += (i > 0) as u64;
        (i > 0).then(|| tried[i].0.mv)
    }
    /// The choice among measured first locks (board, Hold, dug, V2 Wide's word), the best by that word first: its place and the plays it took.
    pub fn choice(&mut self, o: &Observation, list: &[(u64, u8, bool, f64)], salt: u64) -> (usize, u64) {
        let race = Race::read(o).unwrap();
        let mut all = vec![];
        self.seats[0].eye.each(&Pos { cap: race.cap, hand: race.q[0], ..Default::default() }, race.q[1], race.holes[0], |x| all.push(x));
        let tried: Vec<(Lock, f64)> = list.iter().map(|t| (*all.iter().find(|x| (x.cap, x.hand, x.dig) == (t.0, t.1, t.2)).unwrap(), t.3)).collect();
        let before = self.count[0];
        let i = self.choose(&race, &tried, salt, Instant::now());
        (i, self.count[0] - before)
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
        self.count[0] += plays as u64;
        (0..k).min_by(|&a, &b| mean[a].total_cmp(&mean[b])).unwrap()
    }
}

/// Reads the luck of the reveals in a real game, for the side that grades. No player uses it.
pub struct Judge {
    eye: Eye,
    dice: u64,
}
impl Judge {
    pub(crate) fn new(player: &Pilot, dice: u64) -> Option<Self> {
        let (leaf, net) = player.learned()?;
        let mut eye = Eye::new(leaf, net);
        eye.narrow = 16;
        Some(Self { eye, dice })
    }
    /// For every piece the last of Next could have been, the cost in rows of the board with it, as `Patient::near` sees it. While Hold is empty the
    /// current piece counts as held, which is the same. For the guided simulation, which chooses reveals and no lock.
    pub fn forecast(&mut self, o: &Observation) -> Option<Vec<(char, f64)>> {
        let mut o = o.clone();
        let empty = o.hold.is_none();
        if empty {
            o.hold = Some(o.current);
            o.locked += 6
        }
        let mut race = Race::read(&o)?;
        if empty {
            race.q.remove(0);
        }
        let real = *race.q.last().unwrap();
        let could = if race.bag == 127 { 0 } else { race.bag } | 1 << real;
        Some(pieces(could).map(|x| {
            let mut r = race.clone();
            *r.q.last_mut().unwrap() = x;
            r.bag = could ^ 1 << x;
            if r.bag == 0 {
                r.bag = 127
            }
            (idx_to_color(x as usize).as_char(), self.eye.plan(&r, 0.525, 32, 32).unwrap_or(LOST) as f64)
        }).collect())
    }
    /// Rows won by the luck of the last reveal, zero on average. `o` is the board after it and `known` the garbage rows seen before it that are left.
    pub fn luck(&mut self, o: &Observation, known: usize) -> Option<f64> {
        let race = Race::read(o)?;
        Some(self.eye.luck(&race, known, &mut self.dice, &Memo::default()))
    }
}

/// The cost of measured first locks (board, Hold, dug) in dealt futures, for `research/cheap_trials`.
pub struct Table {
    seat: Seat,
}
impl Table {
    pub(crate) fn new(player: &Pilot, form: Form, lite: Option<&[u8]>) -> Option<Self> {
        let (leaf, net) = player.learned()?;
        let lite = lite.map_or(net.clone(), |x| Arc::new(Net::lite(x)));
        Some(Self { seat: Seat::new(leaf, net, &lite, form) })
    }
    /// The futures are played on by a whole player instead of the quick follower: V2 Wide 48 Net, or with `trials` the player of #411,
    /// which tries its first locks out before each of them. It draws its own futures and never sees the one it is in.
    pub fn follow(&mut self, player: &Pilot, trials: bool) {
        let (leaf, net) = player.learned().unwrap();
        self.seat.hand = Pilot::whole(leaf, net);
        self.seat.boss = trials.then(|| Box::new(Steady::new(player, Spend::CHEAP).unwrap()))
    }
    /// For every lock and future, what `Seat::play` says with the luck off.
    /// The same locks in the same futures, but played by a small search that sees the whole future: for each of `looks` (locks after the
    /// first one, boards kept), the best cost it finds. Offline only. Its mean over many futures is known well and cheaply, so that what
    /// it says of one future can be taken off a trial in that future without a bias (study `second`, part three).
    pub fn foresight(&mut self, o: &Observation, list: &[(u64, u8, bool)], futures: std::ops::Range<u64>, salt: u64, looks: &[(usize, usize)]) -> Vec<Vec<Vec<f32>>> {
        let race = Race::read(o).unwrap();
        let mut all = vec![];
        self.seat.eye.each(&Pos { cap: race.cap, hand: race.q[0], ..Default::default() }, race.q[1], race.holes[0], |x| all.push(x));
        let most = looks.iter().map(|x| x.0).max().unwrap_or(0);
        list.iter().map(|t| {
            let x = *all.iter().find(|x| (x.cap, x.hand, x.dig) == *t).unwrap();
            futures.clone().map(|f| {
                let s = !(salt ^ f).wrapping_mul(0x9fb21c651e98df25);
                let mut sim = Race { dice: s, hole_dice: !s, ..race.clone() };
                // The whole queue and garbage of this future, then the first lock.
                let mut q = sim.q.clone();
                while q.len() < most + 2 {
                    sim.q.remove(0);
                    sim.draw();
                    q.push(*sim.q.last().unwrap())
                }
                sim.garbage(race.holes.len() + 9);
                let holes = sim.holes[x.dig as usize..].to_vec();
                q[1] = x.hand;
                looks.iter().map(|&(locks, width)| {
                    self.seat.eye.beam(x.cap, &q[1..locks + 2], 127, &holes, PACE, width, Some(1));
                    self.seat.eye.ends.iter().map(|e| e.0.cost).fold(LOST, f32::min) - x.dig as u8 as f32
                }).collect()
            }).collect()
        }).collect()
    }
    /// `costs` with the luck of the reveals taken off, and left in.
    pub fn both(&mut self, o: &Observation, list: &[(u64, u8, bool)], futures: std::ops::Range<u64>, salt: u64) -> Vec<Vec<[f64; 2]>> {
        let race = Race::read(o).unwrap();
        let mut all = vec![];
        self.seat.eye.each(&Pos { cap: race.cap, hand: race.q[0], ..Default::default() }, race.q[1], race.holes[0], |x| all.push(x));
        let memo = Memo::default();
        list.iter().map(|t| {
            let x = *all.iter().find(|x| (x.cap, x.hand, x.dig) == *t).unwrap();
            futures.clone().map(|f| self.seat.play(&race, &x, !(salt ^ f).wrapping_mul(0x9fb21c651e98df25), &memo)).collect()
        }).collect()
    }
    /// What `costs` deals: the eight pieces after the preview and the six holes below the garbage in view.
    pub fn deals(&self, o: &Observation, futures: std::ops::Range<u64>, salt: u64) -> Vec<([u8; 8], Vec<u16>)> {
        let race = Race::read(o).unwrap();
        futures.map(|f| {
            let s = !(salt ^ f).wrapping_mul(0x9fb21c651e98df25);
            let mut sim = Race { dice: s, hole_dice: !s, ..race.clone() };
            let seen = sim.holes.len();
            let pieces = std::array::from_fn(|_| { sim.q.remove(0); sim.draw(); *sim.q.last().unwrap() });
            sim.garbage(seen + 6);
            (pieces, sim.holes[seen..].iter().map(|x| x.trailing_zeros() as u16).collect())
        }).collect()
    }
    pub fn costs(&mut self, o: &Observation, list: &[(u64, u8, bool)], futures: std::ops::Range<u64>, salt: u64) -> Vec<Vec<f64>> {
        let race = Race::read(o).unwrap();
        let mut all = vec![];
        self.seat.eye.each(&Pos { cap: race.cap, hand: race.q[0], ..Default::default() }, race.q[1], race.holes[0], |x| all.push(x));
        let memo = Memo::default();
        list.iter().map(|t| {
            let x = *all.iter().find(|x| (x.cap, x.hand, x.dig) == *t).unwrap();
            futures.clone().map(|f| self.seat.play(&race, &x, !(salt ^ f).wrapping_mul(0x9fb21c651e98df25), &memo)[0]).collect()
        }).collect()
    }
}
