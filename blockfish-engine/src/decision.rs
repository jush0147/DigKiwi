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

    pub fn snapshot(&self) -> Result<Snapshot, Invalid> {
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
        Ok(Self { ai, pilot })
    }

    #[cfg(feature = "v2-eval-study")]
    pub fn new_v2_eval(
        delta: Box<[i16; crate::ai::v2_eval::V2_TOTAL_SIZE]>,
        scale_pct: i32,
        final_only: bool,
    ) -> std::io::Result<Self> {
        let mut eng = Self::new(Strategy::WideV2)?;
        if let Some(p) = &mut eng.pilot {
            p.set_v2_delta(delta, scale_pct, final_only);
        }
        Ok(eng)
    }

    #[cfg(feature = "exit-study")]
    pub fn set_exit(&mut self, net: Arc<crate::ai::exit::Net>, solo: Option<(usize, usize)>) {
        if let Some(p) = &mut self.pilot {
            p.set_exit(net, solo)
        }
    }

    /// Call after `set_knobs`: the same search as the shipped player, several times as fast.
    #[cfg(feature = "exit-study")]
    pub fn hurry(&mut self, quick: &crate::ai::Quick) {
        if let Some(p) = &mut self.pilot {
            p.hurry(quick.0.clone())
        }
    }
    #[cfg(feature = "exit-study")]
    pub fn set_soft(&mut self, soft: (f64, [[f64; 4]; 3])) {
        if let Some(p) = &mut self.pilot {
            p.knobs.soft = Some(soft)
        }
    }
    /// The same, or without it.
    #[cfg(feature = "exit-study")]
    pub fn set_soft_or(&mut self, soft: Option<(f64, [[f64; 4]; 3])>) {
        self.pilot.as_mut().unwrap().knobs.soft = soft
    }
    #[cfg(feature = "exit-study")]
    pub fn set_knobs(&mut self, knobs: crate::ai::kite::Knobs) {
        if let Some(p) = &mut self.pilot {
            p.knobs = knobs
        }
    }

    #[cfg(feature = "exit-study")]
    pub(crate) fn ranked(&self) -> &[crate::ai::Move] {
        self.pilot.as_ref().map_or(&[], |p| &p.ranked)
    }

    /// How much each of them loses against the best plan of the imagined futures, in rows and up to a constant.
    #[cfg(feature = "exit-study")]
    pub(crate) fn said(&self) -> &[f64] {
        self.pilot.as_ref().map_or(&[], |p| &p.said)
    }

    #[cfg(feature = "exit-study")]
    pub(crate) fn pilot(&mut self) -> Option<&mut crate::ai::kite::Pilot> {
        self.pilot.as_mut()
    }

    /// Inputs for a first lock other than the preferred one. None when it cannot be reached.
    #[cfg(feature = "exit-study")]
    pub(crate) fn realize(&mut self, obs: &Observation, m: crate::ai::Move) -> Option<Decision> {
        let place = self.pilot.as_ref()?.placement(m, obs.garbage_rows as usize);
        let inputs = self.ai.inputs_for_place(&obs.snapshot().ok()?.matrix, place)?;
        Some(Decision::Play {
            piece: idx_to_color(place.color_idx as usize).as_char(),
            row: place.norm_i,
            column: place.norm_j,
            rotation: place.tf.2 as u8,
            inputs,
        })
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
        let result = match &mut self.pilot {
            Some(pilot) => pilot
                .decide(&mut self.ai, &s, ctx, obs.locked as usize)
                .map(|(m, inputs, _, _)| (m, inputs)),
            None => self
                .ai
                .search_with_ctx(&s, ctx)
                .map(|r| (r.best_place, r.inputs)),
        };
        let Some((m, inputs)) = result else {
            return Ok(Decision::NoMove);
        };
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
