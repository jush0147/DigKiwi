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
    NoMove,
}

pub struct Engine {
    ai: FastAI,
    pilot: Option<Pilot>,
    #[cfg(feature = "convert-study")]
    patient: Option<crate::ai::patient::Patient>,
    #[cfg(feature = "convert-study")]
    mean_patience: Option<(usize, f64)>,
    #[cfg(feature = "convert-study")]
    mp_triggers: usize,
    #[cfg(feature = "convert-study")]
    mp_switches: usize,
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
            mean_patience: None,
            #[cfg(feature = "convert-study")]
            mp_triggers: 0,
            #[cfg(feature = "convert-study")]
            mp_switches: 0,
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

    /// Enables gravity-bounded Mean-Pace rollout (`#332` MeanPatient) with selective Top-2 gap gate.
    /// Automatically enforces legal Jstris natural-fall gravity budget per lock. Call after `learn()`.
    #[cfg(feature = "convert-study")]
    pub fn set_mean_patience(&mut self, max_plays: usize, max_gap_rows: f64, threads: usize) {
        self.patient = self
            .pilot
            .as_ref()
            .and_then(|p| crate::ai::patient::Patient::new(p, u16::MAX, 156, threads, std::time::Duration::MAX));
        self.mean_patience = Some((max_plays, max_gap_rows));
        self.mp_triggers = 0;
        self.mp_switches = 0;
    }

    #[cfg(feature = "convert-study")]
    pub fn mean_patience_stats(&self) -> (usize, usize) {
        (self.mp_triggers, self.mp_switches)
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

    pub fn set_narrow(&mut self, narrow: Option<(usize, usize)>) {
        if let Some(p) = &mut self.pilot {
            p.set_narrow(narrow)
        }
    }

    pub fn eval_full_cost(&mut self, obs: &Observation) -> Option<f64> {
        let mask = obs.validate().ok()?;
        let s = obs.snapshot().ok()?;
        let ctx = GameContext {
            garbage_rows: Some(obs.garbage_rows),
            remaining_garbage: Some(obs.remaining),
            next_bag_mask: Some(mask),
        };
        self.pilot.as_mut()?.eval_full_cost(&s, ctx)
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
        let s = obs.snapshot()?;
        let ctx = GameContext {
            garbage_rows: Some(obs.garbage_rows),
            remaining_garbage: Some(obs.remaining),
            next_bag_mask: Some(mask),
        };
        let decide_t0 = std::time::Instant::now();
        let result = match &mut self.pilot {
            Some(pilot) => pilot
                .decide(&mut self.ai, &s, ctx, obs.locked as usize)
                .map(|(m, inputs, _, _)| (m, inputs)),
            None => self
                .ai
                .search_with_ctx(&s, ctx)
                .map(|r| (r.best_place, r.inputs)),
        };
        let Some((mut m, mut inputs)) = result else {
            return Ok(Decision::NoMove);
        };
        #[cfg(feature = "convert-study")]
        if let (Some((max_plays, max_gap)), Some(patient), Some(pilot)) =
            (self.mean_patience, &mut self.patient, &self.pilot)
        {
            let top_y = obs.rows.iter().rposition(|&r| r != 0).map_or(0, |i| i + 1);
            // Conservative legal Jstris natural-fall gravity budget (same formula as #332):
            // 0.625 * 800ms/row * (19 - top_y) - 400ms, clamped to [200ms, 3500ms].
            let legal_ms = (500.0 * (19isize - top_y as isize).max(0) as f64 - 400.0).clamp(200.0, 3500.0);
            let elapsed_ms = decide_t0.elapsed().as_secs_f64() * 1000.0;
            // Reserve 150ms safety margin for final step + input path.
            let rem_ms = (legal_ms - elapsed_ms - 150.0).max(0.0);
            let limit = std::time::Duration::from_secs_f64(rem_ms / 1000.0);
            let (trig, other) =
                patient.other_mean_selective(obs, pilot.ranked(), max_plays, 48, max_gap, limit);
            if trig {
                self.mp_triggers += 1;
            }
            if let Some(other) = other {
                let place = pilot.placement(other, obs.garbage_rows as usize);
                if let Some(keys) = self.ai.inputs_for_place(&s.matrix, place) {
                    self.mp_switches += 1;
                    (m, inputs) = (place, keys);
                }
            }
        } else if let (Some(patient), Some(pilot)) = (&mut self.patient, &self.pilot) {
            if let Some(other) = patient.other(obs, pilot.ranked()) {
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

    #[cfg(feature = "convert-study")]
    pub fn decide_mean_curve(
        &mut self,
        obs: &Observation,
        checkpoints: &[usize],
        max_plays: usize,
        most_worlds: usize,
        limit: std::time::Duration,
    ) -> Result<Vec<(Decision, f64)>, Invalid> {
        let mut pat = self.patient.take();
        let base_t = std::time::Instant::now();
        let base_dec = self.decide(obs, None)?;
        let base_ms = base_t.elapsed().as_secs_f64() * 1000.0;
        let Decision::Play { .. } = base_dec else {
            self.patient = pat;
            return Ok(vec![(base_dec, base_ms); checkpoints.len()]);
        };
        let mut out = Vec::with_capacity(checkpoints.len());
        if let (Some(patient), Some(pilot)) = (&mut pat, &self.pilot) {
            let s = obs.snapshot()?;
            let curve = patient.other_mean_curve(
                obs,
                pilot.ranked(),
                checkpoints,
                max_plays,
                most_worlds,
                limit,
            );
            for (opt_mv, extra_ms) in curve {
                let dec = if let Some(mv) = opt_mv {
                    let fp = pilot.placement(mv, obs.garbage_rows as usize);
                    if let Some(inputs) = self.ai.inputs_for_place(&s.matrix, fp) {
                        Decision::Play {
                            piece: idx_to_color(fp.color_idx as usize).as_char(),
                            row: fp.norm_i,
                            column: fp.norm_j,
                            rotation: fp.tf.2 as u8,
                            inputs,
                        }
                    } else {
                        base_dec.clone()
                    }
                } else {
                    base_dec.clone()
                };
                out.push((dec, base_ms + extra_ms));
            }
        } else {
            out = vec![(base_dec, base_ms); checkpoints.len()];
        }
        self.patient = pat;
        Ok(out)
    }
}

#[cfg(test)]
mod tests;
