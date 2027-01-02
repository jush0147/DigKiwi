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
pub(super) static LITE: &[u8] = include_bytes!("../lite.bin");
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
/// #285/5ebffe45 SOFT T=1.35 coefficients `[word, const, mean, price]` per gap class (<0.1, <0.4, >=0.4), fitted on 6,456 boards.
pub const COEF_135: [[f64; 4]; 3] = [
    [0.2266, 0.0073, -0.5676, 0.6649],
    [0.6624, -0.0230, -0.7721, 0.8546],
    [0.6901, -0.0343, -0.8985, 0.9898],
];

/// Exact log-sum-exp `(mean, price)` in rows from per-world milli-row costs (#285/5ebffe45).
pub fn wish_mean_price(costs_milli: &[i32], tilt: f64) -> (f64, f64) {
    let n = costs_milli.len() as f64;
    let mean = costs_milli.iter().map(|&c| c as f64).sum::<f64>() / n / 1000.0;
    let max_z = costs_milli
        .iter()
        .map(|&c| -tilt * (c as f64 / 1000.0 - mean))
        .fold(f64::NEG_INFINITY, f64::max);
    let grown = costs_milli
        .iter()
        .map(|&c| (-tilt * (c as f64 / 1000.0 - mean) - max_z).exp())
        .sum::<f64>()
        / n;
    (mean, mean - (max_z + grown.ln()) / tilt)
}

/// Configuration for zero-extra-cost full-net SOFT tail-spread (#285/5ebffe45) after `line`.
#[derive(Clone, Copy, Debug)]
pub struct SoftRule {
    /// Expected-locks threshold (same MORE / full-net Eye::plan gate as Patient::near; >=900 = always on).
    pub line: f64,
    /// Exponential tilt T (e.g. 1.35 for target 165).
    pub tilt: f64,
    /// Worlds multiplier (`times * 12`) when active: 4 -> 48w, 8 -> 96w, 16 -> 192w.
    pub times: usize,
    /// Use Funnel [192,128,96,64,48] + FINAL=24 when active.
    pub funnel: bool,
    /// `[word, const, mean, price]` regression weights per gap class.
    pub coef: [[f64; 4]; 3],
    /// Multiplier on the tail shift (1.0 = exact coef).
    pub scale: f64,
    /// True: add pure tail-spread `scale * coef[c][3] * (dp - dm)` on top of Steady.
    /// False: replace Steady prior with `coef[c] · [gap, 1, dm, dp]` (scaled by `scale`) and keep Steady linear update.
    pub pure_spread: bool,
    /// True: skip Steady trials completely when active (standalone SOFT only).
    pub skip_steady: bool,
}
impl SoftRule {
    /// 96 Funnel worlds SOFT (T=1.35, exact 5ebffe45 coef135) fused with Steady linear trials after `line`.
    pub fn soft_steady_96(line: u16) -> Self {
        Self {
            line: line as f64,
            tilt: 1.35,
            times: 8,
            funnel: true,
            coef: COEF_135,
            scale: 1.0,
            pure_spread: false,
            skip_steady: false,
        }
    }
    /// 96 Funnel worlds standalone SOFT (T=1.35, skips Steady after `line`).
    pub fn soft_only_96(line: u16) -> Self {
        Self { skip_steady: true, ..Self::soft_steady_96(line) }
    }
}

/// Full-net expected-locks gate and standalone SOFT picker.
pub(crate) struct SoftGate {
    eye: Eye,
    pub rule: SoftRule,
    pub calls: u64,
    pub switches: u64,
}
impl SoftGate {
    pub(crate) fn new(player: &Pilot, rule: SoftRule) -> Option<Self> {
        let (leaf, net) = player.learned()?;
        Some(Self { eye: Eye::new(leaf, net), rule, calls: 0, switches: 0 })
    }
    pub(crate) fn near(&mut self, o: &Observation) -> bool {
        if o.remaining < UNTIL || o.hold.is_none() {
            return false;
        }
        if self.rule.line >= 900.0 {
            return true;
        }
        Race::read(o).map_or(false, |race| {
            let cost = self.eye.plan(&race, 0.525, 32, 32).unwrap_or(LOST) as f64;
            o.locked as f64 + MORE[0] + MORE[1] * o.remaining as f64 + MORE[2] * cost <= self.rule.line
        })
    }
    pub(crate) fn pick(&mut self, o: &Observation, ranked: &[(Move, f64)], wishes: &[Vec<i32>]) -> Option<Move> {
        if wishes.len() != ranked.len() || ranked.len() < 2 {
            return None;
        }
        self.calls += 1;
        let race = Race::read(o)?;
        let best = ranked.first()?.1;
        let geom = &self.eye.geom;
        let mut tried: Vec<(Lock, f64, usize)> = vec![];
        for (orig, &(m, v)) in ranked.iter().enumerate() {
            if v > best + 1.0 {
                break;
            }
            let x = race.result(geom, m);
            if tried.len() < FAN && x.cap >> 60 == 0 && !tried.iter().any(|y| y.0.same(&x)) {
                tried.push((x, v - best, orig))
            }
        }
        if tried.len() < 2 || !race.result(geom, ranked[0].0).same(&tried[0].0) {
            return None;
        }
        let own = wish_mean_price(&wishes[tried[0].2], self.rule.tilt);
        let mut best_pick = (0.0, 0usize);
        for i in 1..tried.len() {
            let gap = tried[i].1;
            let c = (gap >= 0.1) as usize + (gap >= 0.4) as usize;
            let r = &self.rule.coef[c];
            let x = wish_mean_price(&wishes[tried[i].2], self.rule.tilt);
            let score = if self.rule.pure_spread {
                let s0 = SMALL[c][0] * gap + SMALL[c][1];
                s0 + self.rule.scale * r[3] * ((x.1 - own.1) - (x.0 - own.0))
            } else {
                r[0] * gap + r[1] + r[2] * (x.0 - own.0) + r[3] * (x.1 - own.1)
            };
            if score < best_pick.0 {
                best_pick = (score, i);
            }
        }
        if best_pick.1 > 0 {
            self.switches += 1;
            Some(tried[best_pick.1].0.mv)
        } else {
            None
        }
    }
    /// Offline dev-calibration helper: returns `(cap, hand, dig, gap_from_best, wishes)` for every distinct candidate in `ranked`.
    pub(crate) fn probe_candidates(
        o: &Observation,
        ranked: &[(Move, f64)],
        wishes: &[Vec<i32>],
    ) -> Option<Vec<(u64, u8, bool, f64, Vec<i32>)>> {
        let race = Race::read(o)?;
        let best = ranked.first()?.1;
        let mut geom = Search::new(&FastShapeTable::jstris_180());
        geom.enable_v2_landings();
        let mut out: Vec<(u64, u8, bool, f64, Vec<i32>)> = vec![];
        for (orig, &(m, v)) in ranked.iter().enumerate() {
            let x = race.result(&geom, m);
            if x.cap >> 60 == 0 && !out.iter().any(|y| (y.0, y.1, y.2) == (x.cap, x.hand, x.dig)) {
                let w = wishes.get(orig).cloned().unwrap_or_default();
                out.push((x.cap, x.hand, x.dig, v - best, w));
            }
        }
        Some(out)
    }
}

pub struct Steady {
    x: Spend,
    line: Line,
    seats: Vec<Seat>,
    pub calls: u64,
    pub switches: u64,
    pub plays: u64,
}
impl Steady {
    pub(crate) fn new(player: &Pilot, x: Spend) -> Option<Self> {
        let (leaf, net) = player.learned()?;
        let (form, line) = if x.cheap { (CHEAP, SMALL) } else { (USUAL, FOUR) };
        let lite = Arc::new(Net::lite(LITE));
        let seat = || Seat::new(leaf, net, &lite, form);
        Some(Self { x, line, seats: (0..x.threads.max(1)).map(|_| seat()).collect(), calls: 0, switches: 0, plays: 0 })
    }
    /// A better first lock than the player's own, whose `ranked` locks these are.
    pub(crate) fn other(&mut self, o: &Observation, ranked: &[(Move, f64)]) -> Option<Move> {
        self.other_with_soft(o, ranked, &[], None)
    }
    /// Same as `other`, optionally fusing full-net `wishes` tail-spread into Steady's linear prior & posterior.
    pub(crate) fn other_with_soft(
        &mut self,
        o: &Observation,
        ranked: &[(Move, f64)],
        wishes: &[Vec<i32>],
        soft: Option<&SoftRule>,
    ) -> Option<Move> {
        let start = Instant::now();
        if o.remaining < self.x.until || o.remaining > self.x.from {
            return None;
        }
        let race = Race::read(o)?;
        let best = ranked.first()?.1;
        let geom = &self.seats[0].eye.geom;
        let mut tried: Vec<(Lock, f64)> = vec![];
        let mut origs: Vec<usize> = vec![];
        for (orig, &(m, v)) in ranked.iter().enumerate() {
            if v > best + 1. {
                break;
            }
            let x = race.result(geom, m);
            if tried.len() < FAN && x.cap >> 60 == 0 && !tried.iter().any(|y| y.0.same(&x)) {
                tried.push((x, v - best));
                origs.push(orig);
            }
        }
        if tried.len() < 2 || !race.result(geom, ranked[0].0).same(&tried[0].0) {
            return None;
        }
        let mut tail_bonus = vec![0.0; tried.len()];
        if let Some(rule) = soft {
            if wishes.len() == ranked.len() && !wishes[origs[0]].is_empty() {
                let own = wish_mean_price(&wishes[origs[0]], rule.tilt);
                for i in 1..tried.len() {
                    let gap = tried[i].1;
                    let c = (gap >= 0.1) as usize + (gap >= 0.4) as usize;
                    let r = &rule.coef[c];
                    let x = wish_mean_price(&wishes[origs[i]], rule.tilt);
                    let dm = x.0 - own.0;
                    let dp = x.1 - own.1;
                    tail_bonus[i] = if rule.pure_spread {
                        rule.scale * r[3] * (dp - dm)
                    } else {
                        let soft_prior = r[0] * gap + r[1] + r[2] * dm + r[3] * dp;
                        let steady_prior = self.line[c][0] * gap + self.line[c][1];
                        rule.scale * (soft_prior - steady_prior)
                    };
                }
            }
        }
        self.calls += 1;
        let q = race.q.iter().fold(o.remaining as u64, |x, &p| x * 7 + p as u64);
        let salt = race.cap.wrapping_mul(0x9e3779b97f4a7c15) ^ q.wrapping_mul(0xd1342543de82ef95) ^ 0x6a09e667f3bcc909;
        let i = self.choose(&race, &tried, &tail_bonus, salt, start);
        if i > 0 {
            self.switches += 1;
            Some(tried[i].0.mv)
        } else {
            None
        }
    }
    fn choose(&mut self, race: &Race, tried: &[(Lock, f64)], tail_bonus: &[f64], salt: u64, start: Instant) -> usize {
        let (k, x, line) = (tried.len(), self.x, self.line);
        let prior = |i: usize| &line[(tried[i].1 >= 0.1) as usize + (tried[i].1 >= 0.4) as usize];
        let memo = Memo::default();
        let mut cost = vec![vec![]; k];
        let mut mean: Vec<f64> = (0..k).map(|i| if i == 0 { 0. } else { prior(i)[0] * tried[i].1 + prior(i)[1] + tail_bonus[i] }).collect();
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
            mean[i] = a * tried[i].1 + o + tail_bonus[i] + c / (v + noise[i] / n) * (m - a4 * tried[i].1 - o4)
        }
        self.plays += plays as u64;
        (0..k).min_by(|&a, &b| mean[a].total_cmp(&mean[b])).unwrap()
    }
}
