//! One spawn, one decision. No simulator, clocks, random seed or oracle inputs.
//! Scratch buffers are reusable. Every observation is self-contained.
use crate::{
    ai::{
        fast::{color_to_idx, idx_to_color},
        kite::Pilot,
        panel::Panel,
        BeamConfig, FastAI, GameContext, LandingCache, Snapshot, SpatialValueModel,
    },
    BasicMatrix, Color, Input,
};
use serde::{Deserialize, Serialize};
use std::{convert::TryFrom, str::FromStr, sync::Arc};

mod combo;
#[cfg(feature = "convert-study")]
pub use crate::ai::patient::Guide;

#[derive(Debug, Copy, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Strategy {
    #[default]
    Bc4,
    Flux,
    Kite,
    Tilt,
    #[cfg(feature = "pivotal-study")]
    Haste,
    #[cfg(feature = "pivotal-study")]
    Pivot,
    #[cfg(feature = "pivotal-study")]
    Blend,
    #[cfg(feature = "tail-study")]
    Surge,
    #[cfg(feature = "tail-study")]
    Span,
    #[cfg(feature = "tail-study")]
    Crest,
    #[cfg(feature = "tail-study")]
    Lift,
    #[cfg(feature = "tail-study")]
    Mean,
    #[cfg(feature = "slack-study")]
    Shield,
    #[cfg(feature = "slack-study")]
    Dart,
    #[cfg(feature = "slack-study")]
    Sail,
    #[cfg(feature = "slack-study")]
    Swift,
    #[cfg(feature = "slack-study")]
    Stride,
    #[cfg(feature = "slack-study")]
    Tempo,
    #[cfg(feature = "slack-study")]
    Deep,
    #[cfg(feature = "slack-study")]
    Wide,
    #[cfg(feature = "convert-study")]
    #[serde(rename = "wide_v2")]
    WideV2,
    #[cfg(feature = "convert-study")]
    Convert,
}

#[cfg(feature = "convert-study")]
impl Strategy {
    pub(crate) fn v2_landings(self) -> bool {
        matches!(self, Self::WideV2 | Self::Convert)
    }
}

impl FromStr for Strategy {
    type Err = &'static str;
    fn from_str(name: &str) -> Result<Self, Self::Err> {
        match name {
            "bc4" => Ok(Self::Bc4),
            "flux" => Ok(Self::Flux),
            "kite" => Ok(Self::Kite),
            "tilt" => Ok(Self::Tilt),
            #[cfg(feature = "pivotal-study")]
            "haste" => Ok(Self::Haste),
            #[cfg(feature = "pivotal-study")]
            "pivot" => Ok(Self::Pivot),
            #[cfg(feature = "pivotal-study")]
            "blend" => Ok(Self::Blend),
            #[cfg(feature = "slack-study")]
            "wide" => Ok(Self::Wide),
            #[cfg(feature = "convert-study")]
            "wide_v2" => Ok(Self::WideV2),
            #[cfg(feature = "convert-study")]
            "convert" => Ok(Self::Convert),
            #[cfg(feature = "slack-study")]
            "deep" => Ok(Self::Deep),
            #[cfg(feature = "slack-study")]
            "tempo" => Ok(Self::Tempo),
            #[cfg(feature = "slack-study")]
            "stride" => Ok(Self::Stride),
            #[cfg(feature = "slack-study")]
            "swift" => Ok(Self::Swift),
            #[cfg(feature = "slack-study")]
            "sail" => Ok(Self::Sail),
            #[cfg(feature = "slack-study")]
            "dart" => Ok(Self::Dart),
            #[cfg(feature = "slack-study")]
            "shield" => Ok(Self::Shield),
            #[cfg(feature = "tail-study")]
            "mean" => Ok(Self::Mean),
            #[cfg(feature = "tail-study")]
            "lift" => Ok(Self::Lift),
            #[cfg(feature = "tail-study")]
            "crest" => Ok(Self::Crest),
            #[cfg(feature = "tail-study")]
            "span" => Ok(Self::Span),
            #[cfg(feature = "tail-study")]
            "surge" => Ok(Self::Surge),
            _ => Err("expected bc4, flux, kite or tilt"),
        }
    }
}

#[cfg(feature = "convert-study")]
pub use crate::ai::patient::steady::{
    wish_mean_price, SoftRule, Spend as SteadySpend, COEF_135,
};
/// Fresh spawn before any inputs, with Hold available. Bottom row first,
/// least significant bit on the left. Exclude the active piece and ghost.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Observation {
    pub rows: [u16; 20],
    pub current: char,
    #[serde(deserialize_with = "Option::<char>::deserialize")]
    pub hold: Option<char>,
    pub next: [char; 5],
    pub garbage_rows: u16,
    /// Total garbage still to clear (including visible garbage).
    pub remaining: u16,
    pub locked: u16,
}

type Invalid = &'static str;

fn color(c: char) -> Result<Color, Invalid> {
    if !"IOTSZJL".contains(c) {
        return Err("invalid tetromino");
    }
    Color::try_from(c).map_err(|_| "invalid tetromino")
}

impl Observation {
    // At spawn, current + next five are the last six consecutive draws.
    // The only extra draw since the start was filling an empty Hold.
    // Six symbols suffice to reconstruct the entire partial seven-bag.
    pub fn bag_mask(&self) -> Result<u8, Invalid> {
        if let Some(held) = self.hold {
            color(held)?;
            if self.locked == 0 {
                return Err("Hold must be empty at the first spawn");
            }
        }
        let offset = (usize::from(self.locked) + usize::from(self.hold.is_some())) % 7;
        let mut mask = 127;
        for (i, c) in self.queue().enumerate() {
            let bit = 1 << color_to_idx(color(c)?);
            if mask & bit == 0 {
                return Err("duplicate piece within a bag");
            }
            mask &= !bit;
            if (offset + i + 1) % 7 == 0 {
                mask = 127;
            }
        }
        Ok(mask)
    }

    fn queue(&self) -> impl Iterator<Item = char> + '_ {
        std::iter::once(self.current).chain(self.next.iter().copied())
    }

    fn validate(&self) -> Result<u8, Invalid> {
        if !(1..=100).contains(&self.remaining)
            || self.locked < 100 - self.remaining
            || !(1..=9).contains(&self.garbage_rows)
            || self.garbage_rows > self.remaining
        {
            return Err("inconsistent 100L counters");
        }
        if self.rows.iter().any(|&r| r >= 1023) {
            return Err("expected ten-bit rows after line clears");
        }
        let g = &self.rows[..self.garbage_rows as usize];
        if g.iter().any(|r| r.count_ones() != 9) || g.windows(2).any(|p| p[0] == p[1]) {
            return Err("garbage requires one hole per row and distinct adjacent holes");
        }
        self.bag_mask()
    }

    pub(crate) fn snapshot(&self) -> Result<Snapshot, Invalid> {
        let mut matrix = BasicMatrix::with_cols(10);
        for (i, &row) in self.rows.iter().enumerate() {
            for j in 0..10 {
                if row & (1 << j) != 0 {
                    matrix.set((i as u16, j));
                }
            }
        }
        Ok(Snapshot {
            matrix,
            hold: self.hold.map(color).transpose()?,
            queue: self.queue().map(color).collect::<Result<_, _>>()?,
        })
    }
}

/// Independent stop rule. The target counts locks from game start.
#[derive(Debug, Clone, Copy)]
pub struct Bound {
    pub target: u16,
}

impl Bound {
    /// Original non-O upper bound, retained for compatible offline diagnostics.
    pub fn supply_upper(self, obs: &Observation) -> Result<u16, Invalid> {
        let mask = obs.validate()?;
        let left = usize::from(self.target.saturating_sub(obs.locked));
        Ok(supply(left, obs.hold.into_iter().chain(obs.queue()), mask) as u16)
    }

    fn certificate(self, obs: &Observation, mask: u8) -> (u16, Option<ComboProof>) {
        let left = usize::from(self.target.saturating_sub(obs.locked));
        let count = non_o_supply(left, obs.hold.into_iter().chain(obs.queue()), mask);
        let supply_upper = left.min(count) as u16;
        if supply_upper >= obs.remaining && combo::excludes(obs, mask, left, count) {
            // Excluding all R digs proves at most R-1. This need not be tight.
            let proof = ComboProof {
                target: self.target,
                supply_upper,
            };
            (obs.remaining - 1, Some(proof))
        } else {
            (supply_upper, None)
        }
    }

    /// Certified upper bound on additional garbage digs within the budget.
    pub fn upper(self, obs: &Observation) -> Result<u16, Invalid> {
        Ok(self.certificate(obs, obs.validate()?).0)
    }

    pub fn should_stop(self, obs: &Observation) -> Result<bool, Invalid> {
        Ok(self.upper(obs)? < obs.remaining)
    }
}

// At most B+1 source pieces can contribute to B locks. Allow non-O pieces
// first in each unseen bag and at most one garbage clear per non-O lock.
pub(crate) fn supply(left: usize, source: impl Iterator<Item = char>, mask: u8) -> usize {
    left.min(non_o_supply(left, source, mask))
}

fn non_o_supply(left: usize, source: impl Iterator<Item = char>, mask: u8) -> usize {
    let mut unknown = left + 1;
    let mut usable = 0;
    for c in source.take(left + 1) {
        usable += usize::from(c != 'O');
        unknown -= 1;
    }
    let residual = mask.count_ones() as usize;
    let later = unknown.saturating_sub(residual);
    usable + unknown.min(residual - usize::from(mask & 2 != 0)) + later / 7 * 6 + (later % 7).min(6)
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct ComboProof {
    pub target: u16,
    pub supply_upper: u16,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "action", rename_all = "snake_case")]
pub enum Decision {
    /// Lower-left corner of the normalized piece bounding box. Inputs are
    /// authoritative, with optional initial Hold and a single final HD.
    Play {
        piece: char,
        row: i16,
        column: i16,
        rotation: u8,
        inputs: Vec<Input>,
    },
    Stop {
        upper: u16,
        #[serde(skip_serializing_if = "Option::is_none")]
        combo: Option<ComboProof>,
    },
    /// Not proven, unlike `Stop`: the game is expected to end with more pieces than is worth waiting for. Hundredths of a piece.
    Leave {
        expected: u16,
        most: u16,
    },
    NoMove,
}

pub struct Engine {
    ai: FastAI,
    pilot: Option<Pilot>,
    #[cfg(feature = "convert-study")]
    patient: Option<crate::ai::patient::Patient>,
    #[cfg(feature = "convert-study")]
    steady: Option<crate::ai::patient::steady::Steady>,
    #[cfg(feature = "convert-study")]
    soft: Option<crate::ai::patient::steady::SoftGate>,
    #[cfg(feature = "convert-study")]
    leave: Option<crate::ai::patient::Leave>,
}

impl Engine {
    /// Builds a reusable CPU player from the two original embedded models.
    pub fn new(strategy: Strategy) -> std::io::Result<Self> {
        let bc4 = strategy == Strategy::Bc4;
        let mut model =
            SpatialValueModel::read(&include_bytes!("../../models/spatial_bc4.txt")[..])?;
        model.prepare_fast();
        // H8/B28 preserves BC-4. The Flux fallback uses the frozen H10/B36
        // configuration. Both use Neon physics and exact MLP pruning.
        let mut ai = FastAI::new(BeamConfig {
            spatial_model: Some(Arc::new(model)),
            rollout_top_k: 0,
            beam_width: 80,
            max_per_root: 16,
            bag_det_extend: true,
            simulate_cheese_spawn: true,
            jstris_official_rules: true,
            root_pimc_prescreen_worlds: 0,
            root_pimc_roots: 32,
            root_pimc_fine_roots: 10,
            root_pimc_worlds: 16,
            root_pimc_horizon: if bc4 { 8 } else { 10 },
            root_pimc_width: if bc4 { 28 } else { 36 },
            root_pimc_margin: 500,
            root_pimc_weight_pct: 100,
            root_pimc_cvar_pct: 25,
            exact_mlp_bound: true,
            no_hallucinated_goal: !bc4,
            endgame_solver: true,
            ..BeamConfig::default()
        });
        ai.enable_flux(!bc4);
        // Convert's alternate Flux action must use the same geometry as its Wide action.
        #[cfg(feature = "convert-study")]
        if strategy.v2_landings() {
            ai.enable_v2_landings();
        }
        ai.set_landing_cache(LandingCache::On);
        if !bc4 {
            ai.set_panel(Some(Panel::Margin));
        }
        let pilot = match strategy {
            Strategy::Kite | Strategy::Tilt => Some(Pilot::new(strategy == Strategy::Tilt)),
            Strategy::Bc4 | Strategy::Flux => None,
            #[cfg(feature = "slack-study")]
            _ => Some(Pilot::study(strategy)),
        };
        Ok(Self {
            ai,
            pilot,
            #[cfg(feature = "convert-study")]
            patient: None,
            #[cfg(feature = "convert-study")]
            steady: None,
            #[cfg(feature = "convert-study")]
            soft: None,
            #[cfg(feature = "convert-study")]
            leave: None,
        })
    }

    /// Samples `times` as many futures per lock on `threads` threads. Only for
    /// strategies that vote over sampled futures. Threads change the time a
    /// decision takes, never the decision.
    pub fn sample(&mut self, times: usize, threads: usize) {
        if let Some(p) = &mut self.pilot {
            p.sample(times, threads)
        }
    }

    /// Spreads the sampled futures evenly over what may come (study #400): the same number of futures, less noise. Only for
    /// strategies that vote over sampled futures.
    pub fn even(&mut self) {
        if let Some(p) = &mut self.pilot {
            p.even()
        }
    }

    /// Beams `times` as wide once at most twelve rows remain (study #416). Slower there, the same everywhere else.
    pub fn widen(&mut self, times: usize) {
        if let Some(p) = &mut self.pilot {
            p.widen(times)
        }
    }

    /// Fills the garbage up before it digs when the two are nearly as good, to see new holes one lock earlier (study #410). Only for strategies
    /// that vote over sampled futures.
    pub fn fill(&mut self) {
        if let Some(p) = &mut self.pilot {
            p.fill()
        }
    }

    /// Scores boards with the learned correction of study #113 on top. Only for
    /// strategies that vote over sampled futures.
    pub fn learn(&mut self) {
        if let Some(p) = &mut self.pilot {
            p.learn()
        }
    }

    /// Thinks longer about a lock while the game is expected to end within `line` locks, for at most about `limit` more, and then
    /// prefers what may still reach `target` over what is best on average (study #285). Call it after `learn`, without which it
    /// does nothing. Threads change the time only, unless the limit is reached.
    #[cfg(feature = "convert-study")]
    pub fn patience(&mut self, line: u16, target: u16, threads: usize, limit: std::time::Duration) {
        self.patient = self.pilot.as_ref().and_then(|p| crate::ai::patient::Patient::new(p, line, target, threads, limit))
    }

    #[cfg(feature = "convert-study")]
    pub fn patience_cheap(&mut self, line: u16, target: u16, step: usize, cap: usize, threads: usize, limit: std::time::Duration) {
        self.patient = self.pilot.as_ref().and_then(|p| crate::ai::patient::Patient::new_cheap(p, line, target, step, cap, threads, limit))
    }

    #[cfg(feature = "convert-study")]
    pub fn patience_cheap_refit(&mut self, line: u16, target: u16, step: usize, cap: usize, threads: usize, limit: std::time::Duration) {
        self.patient = self.pilot.as_ref().and_then(|p| crate::ai::patient::Patient::new_cheap_refit(p, line, target, step, cap, threads, limit))
    }

    #[cfg(feature = "convert-study")]
    pub fn patient_plays(&self) -> u64 {
        self.patient.as_ref().map_or(0, |p| p.plays)
    }

    #[cfg(feature = "convert-study")]
    pub fn patient_stats(&self) -> (u64, u64, u64) {
        self.patient.as_ref().map_or((0, 0, 0), |p| (p.calls, p.switches, p.plays))
    }

    /// Leaves games that are unlikely to be done in `target` locks once a new one is the better use of time, with `pps` locks a
    /// second and `every` seconds at least from one start to the next. Call it after `learn`, without which it does nothing.
    #[cfg(feature = "convert-study")]
    pub fn leave(&mut self, target: u16, pps: f64, every: f64) {
        self.leave = self.pilot.as_ref().and_then(|p| crate::ai::patient::Leave::new(p, target, pps, every))
    }

    /// The count to finish within, 161 unless told (research/goal on research/opus/goal). Close to it the player prefers what is likely to make it to what
    /// is best on average.
    pub fn aim(&mut self, goal: u16) {
        if let Some(p) = &mut self.pilot {
            p.aim(goal)
        }
    }
    /// Tries first locks out in dealt futures and plays the best on average (study #212, `research/cheap_trials`). After `learn`.
    #[cfg(feature = "convert-study")]
    pub fn steady(&mut self, x: SteadySpend) {
        self.steady = self.pilot.as_ref().and_then(|p| crate::ai::patient::steady::Steady::new(p, x))
    }

    /// Enables full-net SOFT tail-spread (#285/5ebffe45) after `rule.line`, standalone or fused with `steady`. Call after `learn`.
    #[cfg(feature = "convert-study")]
    pub fn soft(&mut self, rule: SoftRule) {
        self.soft = self.pilot.as_ref().and_then(|p| crate::ai::patient::steady::SoftGate::new(p, rule))
    }

    #[cfg(feature = "convert-study")]
    pub fn steady_stats(&self) -> (u64, u64, u64) {
        self.steady.as_ref().map_or((0, 0, 0), |s| (s.calls, s.switches, s.plays))
    }

    #[cfg(feature = "convert-study")]
    pub fn soft_stats(&self) -> (u64, u64) {
        self.soft.as_ref().map_or((0, 0), |s| (s.calls, s.switches))
    }

    /// Offline calibration helper: evaluates the last ranked candidates on CHEAP and independent USUAL futures.
    #[cfg(feature = "convert-study")]
    pub fn probe_cheap_and_usual(
        &self,
        obs: &Observation,
        n_cheap: usize,
        n_usual: usize,
        threads: usize,
    ) -> Option<Vec<(f64, Vec<[f64; 2]>, Vec<[f64; 2]>)>> {
        let pilot = self.pilot.as_ref()?;
        crate::ai::patient::Patient::probe_both(pilot, obs, pilot.ranked(), n_cheap, n_usual, threads)
    }

    /// Offline dev-calibration helper: runs Pilot with `(times, funnel)` and returns deduplicated `(cap, hand, dig, gap, wishes)`.
    #[cfg(feature = "convert-study")]
    pub fn probe_wishes(
        &mut self,
        obs: &Observation,
        times: usize,
        funnel: bool,
    ) -> Option<Vec<(u64, u8, bool, f64, Vec<i32>)>> {
        let mask = obs.validate().ok()?;
        let s = obs.snapshot().ok()?;
        let ctx = GameContext {
            garbage_rows: Some(obs.garbage_rows),
            remaining_garbage: Some(obs.remaining),
            next_bag_mask: Some(mask),
        };
        let pilot = self.pilot.as_mut()?;
        pilot.set_soft_override(Some((times, funnel)));
        let _ = pilot.decide(&mut self.ai, &s, ctx, obs.locked as usize);
        pilot.set_soft_override(None);
        crate::ai::patient::steady::SoftGate::probe_candidates(obs, pilot.ranked(), pilot.ranked_wishes())
    }

    pub fn set_funnel(&mut self, on: bool) {
        if let Some(p) = &mut self.pilot {
            p.set_funnel(on)
        }
    }

    pub fn set_selective_v2(&mut self, on: bool) {
        if let Some(p) = &mut self.pilot {
            p.set_selective_v2(on)
        }
    }

    pub fn selective_stats(&self) -> (usize, usize) {
        self.pilot.as_ref().map_or((0, 0), |p| p.selective_stats())
    }

    pub fn last_top2(&self) -> Option<crate::ai::kite::selective::Top2Context> {
        self.pilot.as_ref().and_then(|p| p.last_top2())
    }

    pub fn eval_rollout_pair(
        &mut self,
        ctx: &crate::ai::kite::selective::Top2Context,
        spec: &crate::ai::kite::selective::RolloutSpec,
    ) -> Option<crate::ai::kite::selective::RolloutPairResult> {
        self.pilot
            .as_mut()
            .map(|p| p.eval_rollout_pair(ctx, spec))
    }

    /// Read-only diagnostics for offline action comparisons. Never used as a policy input.
    #[cfg(feature = "pivotal-study")]
    pub fn allocation(&self) -> [i32; 8] {
        self.pilot.as_ref().map_or([0; 8], |p| p.allocation)
    }

    #[cfg(feature = "pivotal-audit")]
    pub fn alternative(&self) -> Option<&[Input]> {
        self.pilot.as_ref()?.alternative.as_deref()
    }

    pub fn decide(&mut self, obs: &Observation, bound: Option<Bound>) -> Result<Decision, Invalid> {
        #[cfg(feature = "pivotal-study")]
        if let Some(p) = &mut self.pilot {
            p.allocation = [0; 8];
            #[cfg(feature = "pivotal-audit")]
            {
                p.alternative = None;
            }
        }
        let mask = obs.validate()?;
        if let Some(bound) = bound {
            let (upper, combo) = bound.certificate(obs, mask);
            if upper < obs.remaining {
                return Ok(Decision::Stop { upper, combo });
            }
        }
        #[cfg(feature = "convert-study")]
        if let Some((expected, most)) = self.leave.as_mut().and_then(|x| x.over(obs)) {
            let (expected, most) = ((expected * 100.).ceil() as u16, (most * 100.).round() as u16);
            return Ok(Decision::Leave { expected, most });
        }
        let s = obs.snapshot()?;
        let ctx = GameContext {
            garbage_rows: Some(obs.garbage_rows),
            remaining_garbage: Some(obs.remaining),
            next_bag_mask: Some(mask),
        };
        #[cfg(feature = "convert-study")]
        let soft_near = self.soft.as_mut().map_or(false, |sg| sg.near(obs));
        #[cfg(feature = "convert-study")]
        if let Some(pilot) = &mut self.pilot {
            if let (Some(sg), true) = (&self.soft, soft_near) {
                pilot.set_soft_override(Some((sg.rule.times, sg.rule.funnel)));
            } else {
                pilot.set_soft_override(None);
            }
        }
        let result = match &mut self.pilot {
            Some(pilot) => pilot
                .decide(&mut self.ai, &s, ctx, obs.locked as usize)
                .map(|(m, inputs, _, _)| (m, inputs)),
            None => self
                .ai
                .search_with_ctx(&s, ctx)
                .map(|r| (r.best_place, r.inputs)),
        };
        #[cfg(feature = "convert-study")]
        if let Some(pilot) = &mut self.pilot {
            pilot.set_soft_override(None);
        }
        let Some((mut m, mut inputs)) = result else {
            return Ok(Decision::NoMove);
        };
        #[cfg(feature = "convert-study")]
        if let (Some(patient), Some(pilot)) = (&mut self.patient, &self.pilot) {
            if let Some(other) = patient.other(obs, pilot.ranked()) {
                let place = pilot.placement(other, obs.garbage_rows as usize);
                if let Some(keys) = self.ai.inputs_for_place(&s.matrix, place) {
                    (m, inputs) = (place, keys)
                }
            }
        }
        // A game that may be a record is the lucky player's alone.
        #[cfg(feature = "convert-study")]
        let near = self.steady.is_some() && self.patient.as_mut().map_or(false, |p| p.near(obs));
        #[cfg(feature = "convert-study")]
        if let (Some(sg), Some(pilot), true) = (&mut self.soft, &self.pilot, soft_near && !near) {
            if sg.rule.skip_steady || self.steady.is_none() {
                if let Some(other) = sg.pick(obs, pilot.ranked(), pilot.ranked_wishes()) {
                    let place = pilot.placement(other, obs.garbage_rows as usize);
                    if let Some(keys) = self.ai.inputs_for_place(&s.matrix, place) {
                        (m, inputs) = (place, keys)
                    }
                }
            } else if let Some(steady) = &mut self.steady {
                sg.calls += 1;
                if let Some(other) = steady.other_with_soft(obs, pilot.ranked(), pilot.ranked_wishes(), Some(&sg.rule)) {
                    sg.switches += 1;
                    let place = pilot.placement(other, obs.garbage_rows as usize);
                    if let Some(keys) = self.ai.inputs_for_place(&s.matrix, place) {
                        (m, inputs) = (place, keys)
                    }
                }
            }
        } else if let (Some(steady), Some(pilot), false) = (&mut self.steady, &self.pilot, near) {
            if let Some(other) = steady.other(obs, pilot.ranked()) {
                let place = pilot.placement(other, obs.garbage_rows as usize);
                if let Some(keys) = self.ai.inputs_for_place(&s.matrix, place) {
                    (m, inputs) = (place, keys)
                }
            }
        }
        if inputs.last() != Some(&Input::HD)
            || inputs.iter().filter(|&&k| k == Input::HD).count() != 1
            || inputs.iter().filter(|&&k| k == Input::Hold).count() != m.did_hold as usize
            || (inputs.first() == Some(&Input::Hold)) != m.did_hold
        {
            return Err("invalid engine input path");
        }
        Ok(Decision::Play {
            piece: idx_to_color(m.color_idx as usize).as_char(),
            row: m.norm_i,
            column: m.norm_j,
            rotation: m.tf.2 as u8,
            inputs,
        })
    }
}

#[cfg(test)]
mod tests;
