use super::{
    cheese_val::LearnedValueModel,
    fast::{
        color_to_idx, idx_to_color, FastBoard, FastPlace, FastShapeTable,
        EMPTY_ROW,
    },
    fast_eval::{eval_fast_with_bag, EvalWeights},
    spatial_val::{extract_spatial_features_ex, SpatialValueModel, DENSE_DIM, SPARSE_DIM},
    Snapshot,
};
use crate::{finesse::FinesseFinder, shape::ShapeTable, BasicMatrix, Color, Input};
use std::collections::{HashMap, HashSet};
use std::hash::{BuildHasherDefault, Hasher};
use std::sync::Arc;

#[derive(Default)]
pub struct FxHasher {
    hash: u64,
}

impl Hasher for FxHasher {
    #[inline]
    fn finish(&self) -> u64 {
        self.hash
    }
    #[inline]
    fn write(&mut self, bytes: &[u8]) {
        let mut h = self.hash;
        let mut chunks = bytes.chunks_exact(8);
        for chunk in &mut chunks {
            let k = u64::from_le_bytes([
                chunk[0], chunk[1], chunk[2], chunk[3], chunk[4], chunk[5], chunk[6], chunk[7],
            ]);
            h = (h.rotate_left(5) ^ k).wrapping_mul(0x517cc1b727220a95);
        }
        for &b in chunks.remainder() {
            h = (h.rotate_left(5) ^ (b as u64)).wrapping_mul(0x517cc1b727220a95);
        }
        self.hash = h;
    }
    #[inline]
    fn write_u8(&mut self, i: u8) {
        self.hash = (self.hash.rotate_left(5) ^ (i as u64)).wrapping_mul(0x517cc1b727220a95);
    }
    #[inline]
    fn write_u16(&mut self, i: u16) {
        self.hash = (self.hash.rotate_left(5) ^ (i as u64)).wrapping_mul(0x517cc1b727220a95);
    }
    #[inline]
    fn write_u64(&mut self, i: u64) {
        self.hash = (self.hash.rotate_left(5) ^ i).wrapping_mul(0x517cc1b727220a95);
    }
}

type FxBuildHasher = BuildHasherDefault<FxHasher>;

/// Legal game state context observable on screen / HUD.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct GameContext {
    /// Number of bottom rows that are garbage lines (gray 'G' rows).
    /// If `None`, inferred as contiguous bottom rows with 9 cells.
    pub garbage_rows: Option<u16>,
    /// Planning target. Normally the Cheese Race HUD counter; finite surrogate runs pass visible rows.
    /// If `None`, defaults to `garbage_rows`.
    pub remaining_garbage: Option<u16>,
    /// Bitmask (bits 0..7) of pieces still remaining in the current 7-bag after visible queue.
    /// If `None`, defaults to all 7 pieces (`0x7F`).
    pub next_bag_mask: Option<u8>,
}

/// Legally tracks the 7-bag state purely from visible `(hold, queue)` observations.
#[derive(Clone, Debug)]
pub struct BagTracker {
    bag_mask: u8,
    initialized: bool,
    prev_had_hold: bool,
    prev_queue_tail: Option<Vec<Color>>,
}

impl Default for BagTracker {
    fn default() -> Self {
        Self::new()
    }
}

impl BagTracker {
    pub fn new() -> Self {
        Self {
            bag_mask: 0x7F,
            initialized: false,
            prev_had_hold: false,
            prev_queue_tail: None,
        }
    }

    fn consume_piece(&mut self, c: Color) {
        let bit = 1u8 << color_to_idx(c);
        if (self.bag_mask & bit) == 0 {
            // Bag rolled over (or desynced); refill to full bag before consuming
            self.bag_mask = 0x7F;
        }
        self.bag_mask &= !bit;
        if self.bag_mask == 0 {
            self.bag_mask = 0x7F;
        }
    }

    /// Observe a legal `Snapshot` and return the bitmask of pieces remaining in the current bag
    /// after the visible queue.
    pub fn observe(&mut self, hold: Option<Color>, queue: &[Color]) -> u8 {
        if !self.initialized || queue.is_empty() {
            self.bag_mask = 0x7F;
            for &c in queue {
                self.consume_piece(c);
            }
            self.initialized = true;
            self.prev_had_hold = hold.is_some();
            self.prev_queue_tail = Some(queue.to_vec());
            return self.bag_mask;
        }

        // Normally 1 new piece appears at the end of `queue` after each hard drop.
        // If hold transitioned from None -> Some, an extra piece was drawn from `queue` during hold.
        let newly_drawn = if !self.prev_had_hold && hold.is_some() && queue.len() >= 2 {
            2
        } else {
            1
        };

        let start = queue.len().saturating_sub(newly_drawn);
        for &c in &queue[start..] {
            self.consume_piece(c);
        }
        self.prev_had_hold = hold.is_some();
        self.prev_queue_tail = Some(queue.to_vec());
        self.bag_mask
    }
}

#[derive(Clone, Copy, Debug)]
pub enum CapGeometry {
    Vacancies,
    SafeColumns,
}

#[derive(Clone, Debug)]
pub struct BeamConfig {
    pub beam_width: usize,
    pub max_per_root: usize,
    pub rollout_top_k: usize,
    pub rollout_horizon: usize,
    pub rollout_samples: usize,
    pub rerank_roots: usize,
    pub rerank_margin: i64,
    pub rollout_spawn_g0: bool,
    pub endgame_wide: bool,
    pub pimc_worlds: usize,
    pub pimc_horizon: usize,
    pub pimc_roots: usize,
    pub pimc_width: usize,
    pub pimc_margin: i64,
    pub pimc_spawn: bool,
    pub pimc_weight_pct: i64,
    pub progressive_mpr: bool,
    pub stratify_rem_g: bool,
    pub pimc_seed_leaves: usize,
    pub simulate_cheese_spawn: bool,
    pub no_g_credit: i64,
    pub root_pimc_worlds: usize,
    pub root_pimc_horizon: usize,
    pub root_pimc_roots: usize,
    pub root_pimc_width: usize,
    pub root_pimc_margin: i64,
    pub root_pimc_weight_pct: i64,
    pub root_pimc_steady_g4: bool,
    pub bag_det_extend: bool,
    pub fog_spawn: bool,
    pub endgame_solver: bool,
    /// The finite task is a surrogate before the physical endgame. Keep regular search gates.
    pub suppress_finite_shortcuts: bool,
    /// Hold was already consumed before this root. Later locks may use Hold normally.
    pub root_hold_used: bool,
    /// Optional visible-garbage geometry residual, in centipieces.
    pub cap_geometry: Option<CapGeometry>,
    /// Expand the last known piece when running the visible-only beam.
    pub spend_known_hand: bool,
    pub rollout_per_root: usize,
    pub weights: EvalWeights,
    pub value_model: Option<Arc<LearnedValueModel>>,
    #[cfg(feature = "zero-profile")]
    pub nine: Option<Arc<super::nine::Nine>>,
    #[cfg(feature = "zero-profile")]
    pub nine_direct_top3: bool,
    pub spatial_model: Option<Arc<SpatialValueModel>>,
    pub spatial_model_2: Option<Arc<SpatialValueModel>>,
    pub value_fast_micro: i64,
    pub spatial_rerank_only: bool,
    pub anneal_mid_pen: i64,
    pub root_top_k_mean: usize,
    pub root_pimc_prescreen_worlds: usize,
    pub root_pimc_fine_roots: usize,
    pub root_pimc_cvar_pct: i64,
    pub spatial_fast_ew_internal: bool,
    pub spatial_no_pe_internal: bool,
    pub root_pimc_ds_target: usize,
    /// Omit successors that cannot enter any bucket under the existing setup cap.
    #[cfg(feature = "zero-profile")]
    pub ds_skip_discarded: bool,
    #[cfg(feature = "numeric-probe")]
    pub ds_extra_setup: bool,
    #[cfg(feature = "numeric-probe")]
    pub reuse: u8,
    #[cfg(feature = "numeric-probe")]
    pub prior: Option<u32>,
    #[cfg(feature = "numeric-probe")]
    pub staged: bool,
    #[cfg(feature = "numeric-probe")]
    pub protect_first: bool,
    #[cfg(feature = "route-probe")]
    pub follow: Option<u32>,
    pub root_pimc_nc_steps: usize,
    pub nds_pen: i64,
    pub stage1_weights: Option<EvalWeights>,
    pub root_pimc_d2_top_k: usize,
    pub root_pimc_opaque_after_d: usize,
    pub exact_mlp_bound: bool,
    pub jstris_official_rules: bool,
    pub no_hallucinated_goal: bool,
    pub root_pimc_obs_d2_top_k: usize,
}

impl Default for BeamConfig {
    fn default() -> Self {
        Self {
            beam_width: 240,
            max_per_root: 48,
            rollout_top_k: 24,
            rollout_horizon: 0,
            rollout_samples: 1,
            rerank_roots: 0,
            rerank_margin: 900,
            rollout_spawn_g0: false,
            endgame_wide: false,
            pimc_worlds: 0,
            pimc_horizon: 0,
            pimc_roots: 4,
            pimc_width: 12,
            pimc_margin: 700,
            pimc_weight_pct: 67,
            pimc_spawn: false,
            progressive_mpr: false,
            stratify_rem_g: false,
            pimc_seed_leaves: 3,
            simulate_cheese_spawn: false,
            no_g_credit: 0,
            root_pimc_worlds: 0,
            root_pimc_horizon: 0,
            root_pimc_roots: 6,
            root_pimc_width: 8,
            root_pimc_margin: 1200,
            root_pimc_weight_pct: 100,
            root_pimc_steady_g4: false,
            bag_det_extend: false,
            fog_spawn: false,
            endgame_solver: false,
            suppress_finite_shortcuts: false,
            root_hold_used: false,
            cap_geometry: None,
            spend_known_hand: false,
            rollout_per_root: 1,
            weights: EvalWeights::default(),
            value_model: None,
            #[cfg(feature = "zero-profile")]
            nine: None,
            #[cfg(feature = "zero-profile")]
            nine_direct_top3: false,
            spatial_model: None,
            spatial_model_2: None,
            value_fast_micro: 0,
            spatial_rerank_only: false,
            anneal_mid_pen: 0,
            root_top_k_mean: 1,
            root_pimc_prescreen_worlds: 0,
            root_pimc_fine_roots: 8,
            root_pimc_cvar_pct: 0,
            spatial_fast_ew_internal: false,
            spatial_no_pe_internal: false,
            root_pimc_ds_target: 0,
            #[cfg(feature = "zero-profile")]
            ds_skip_discarded: false,
            #[cfg(feature = "numeric-probe")]
            ds_extra_setup: false,
            #[cfg(feature = "numeric-probe")]
            reuse: 0,
            #[cfg(feature = "numeric-probe")]
            prior: None,
            #[cfg(feature = "numeric-probe")]
            staged: false,
            #[cfg(feature = "numeric-probe")]
            protect_first: false,
            #[cfg(feature = "route-probe")]
            follow: None,
            root_pimc_nc_steps: 0,
            nds_pen: 0,
            stage1_weights: None,
            root_pimc_d2_top_k: 0,
            root_pimc_opaque_after_d: 0,
            exact_mlp_bound: false,
            jstris_official_rules: false,
            no_hallucinated_goal: false,
            root_pimc_obs_d2_top_k: 0,
        }
    }
}

#[derive(Clone, Copy)]
struct BeamNode {
    #[cfg(feature = "numeric-probe")]
    second: u32,
    // Offline only. Normalized placements at locks 2 through 6.
    #[cfg(feature = "route-probe")]
    prefix: [u16; 5],
    board: FastBoard,
    held: Option<u8>,
    q_cursor: u8,
    rem_garbage: u16,
    nds_used: u16,
    no_g_moves: u8,
    first_idx: u16,
    score: i64,
}

#[derive(Clone, Copy, Eq, PartialEq, Hash)]
struct DedupKey {
    board: FastBoard,
    held: Option<u8>,
    rem_garbage: u16,
}

pub struct BeamResult {
    pub best_place: FastPlace,
    pub inputs: Vec<Input>,
    pub rating: i64,
    pub nodes_evaluated: usize,
}

#[derive(Clone, Copy)]
struct BoundChild {
    node: BeamNode,
    lin_f32: f32,
    lin_lb: i64,
    special_sc: Option<i64>,
    score_bias: i64, // (nds_new * nds_pen) - ng_bonus
    act_off: u32,
    n_act: u16,
    dense_idx: u32,
    orig_idx: u32,
}

pub struct BeamSearcher {
    #[cfg(feature = "flux")]
    flux: Option<Box<super::flux::Search>>,
    pub(super) panel: Option<super::panel::Panel>,
    pub(super) rows: Vec<super::panel::Row>,
    pub(super) selected: Option<u16>,
    #[cfg(feature = "zero-profile")]
    pub(super) direct_override: bool,
    fst: FastShapeTable,
    pgen: super::fast::landing::Generator,
    pub(super) landing_cache: super::LandingCache,
    ffind: FinesseFinder,
    cur_beam: Vec<BeamNode>,
    children: Vec<BeamNode>,
    root_places: Vec<FastPlace>,
    unique_root_idxs: Vec<(u16, i64)>,
    #[cfg(feature = "numeric-probe")]
    memo: super::numeric_probe::Memo,
    tmp_places: Vec<FastPlace>,
    roll_places: Vec<FastPlace>,
    seen: HashSet<DedupKey, FxBuildHasher>,
    root_counts: Vec<usize>,
    per_root_rolled: HashMap<u16, usize, FxBuildHasher>,
    best_per_root: HashMap<u16, i64, FxBuildHasher>,
    best_leaf_idx: HashMap<u16, usize, FxBuildHasher>,
    pimc_beam: Vec<BeamNode>,
    pimc_next: Vec<BeamNode>,
    pimc_seen: HashSet<DedupKey, FxBuildHasher>,
    #[cfg(feature = "bc4-prefix")]
    bound_order: Vec<(i64, u32)>,
    bound_entries: Vec<BoundChild>,
    bound_act_arena: Vec<u16>,
    bound_dense_arena: Vec<[f32; DENSE_DIM]>,
    bound_top_keys: HashMap<DedupKey, i64, FxBuildHasher>,
    bound_cutoff_scratch: Vec<i64>,
    last_top: Vec<(char, i16, i16, u8, bool, i64)>,
    last_top_leaves: Vec<(u16, u16, i64, u8, u8)>,
    last_q: [u8; 16],
    last_q_len: usize,
    last_bag_mask: u8,
    oracle_future_pieces: Option<Vec<u8>>,
    oracle_future_holes: Option<Vec<u16>>,
}

const WORLD_CAP: usize = if cfg!(feature = "zero-profile") { 64 } else { 24 };

pub(crate) fn panel_seed(base: u64, i: u64) -> u64 {
    if i == 0 { return base; }
    let mut z = base.wrapping_add(i.wrapping_mul(0x9e3779b97f4a7c15));
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
    z ^ (z >> 31)
}

impl BeamSearcher {
    pub fn new(shtb: &ShapeTable) -> Self {
        Self {
            #[cfg(feature = "flux")]
            flux: None,
            panel: None,
            rows: Vec::new(),
            selected: None,
            fst: FastShapeTable::from_shape_table(shtb),
            pgen: super::fast::landing::Generator::new(),
            landing_cache: super::LandingCache::Off,
            ffind: FinesseFinder::new(),
            cur_beam: Vec::with_capacity(512),
            children: Vec::with_capacity(16384),
            root_places: Vec::with_capacity(64),
            unique_root_idxs: Vec::with_capacity(64),
            #[cfg(feature = "numeric-probe")]
            memo: Default::default(),
            tmp_places: Vec::with_capacity(64),
            roll_places: Vec::with_capacity(64),
            seen: HashSet::with_capacity_and_hasher(16384, FxBuildHasher::default()),
            root_counts: Vec::with_capacity(64),
            per_root_rolled: HashMap::with_capacity_and_hasher(64, FxBuildHasher::default()),
            best_per_root: HashMap::with_capacity_and_hasher(64, FxBuildHasher::default()),
            best_leaf_idx: HashMap::with_capacity_and_hasher(64, FxBuildHasher::default()),
            pimc_beam: Vec::with_capacity(64),
            pimc_next: Vec::with_capacity(512),
            pimc_seen: HashSet::with_capacity_and_hasher(512, FxBuildHasher::default()),
            #[cfg(feature = "bc4-prefix")]
            bound_order: Vec::with_capacity(2048),
            bound_entries: Vec::with_capacity(2048),
            bound_act_arena: Vec::with_capacity(2048 * 64),
            bound_dense_arena: Vec::with_capacity(2048),
            bound_top_keys: HashMap::with_capacity_and_hasher(256, FxBuildHasher::default()),
            bound_cutoff_scratch: Vec::with_capacity(256),
            #[cfg(feature = "zero-profile")]
            direct_override: false,
            last_top: Vec::with_capacity(16),
            last_top_leaves: Vec::with_capacity(16),
            last_q: [0u8; 16],
            last_q_len: 0,
            last_bag_mask: 0x7F,
            oracle_future_pieces: None,
            oracle_future_holes: None,
        }
    }

    /// Opt-in research diagnostic hook: override Stage-4 PIMC sampled future pieces and/or holes
    /// while keeping the exact same search architecture (for 2x2 information-value decomposition).
    pub fn set_oracle_overrides(
        &mut self,
        pieces: Option<Vec<u8>>,
        holes: Option<Vec<u16>>,
    ) {
        self.oracle_future_pieces = pieces;
        self.oracle_future_holes = holes;
    }

    pub fn last_top_candidates(&self) -> &[(char, i16, i16, u8, bool, i64)] {
        &self.last_top
    }

    pub fn last_top_leaf_info(&self) -> &[(u16, u16, i64, u8, u8)] {
        &self.last_top_leaves
    }

    pub fn diverse_beam_leaves(&self, max_siblings: usize) -> Vec<(FastBoard, Option<u8>, u16, u8)> {
        let mut out = Vec::with_capacity(max_siblings);
        let mut used_roots: Vec<u16> = Vec::with_capacity(max_siblings);
        for node in &self.cur_beam {
            if out.len() >= max_siblings {
                break;
            }
            if node.rem_garbage == 0 || used_roots.contains(&node.first_idx) {
                continue;
            }
            used_roots.push(node.first_idx);
            let hc = Self::hand_piece(node.held, node.q_cursor as usize, &self.last_q[..self.last_q_len]);
            out.push((node.board, hc, node.rem_garbage, self.last_bag_mask));
        }
        if out.len() < max_siblings {
            for node in self.cur_beam.iter().step_by(5) {
                if out.len() >= max_siblings {
                    break;
                }
                if node.rem_garbage == 0 {
                    continue;
                }
                let hc = Self::hand_piece(node.held, node.q_cursor as usize, &self.last_q[..self.last_q_len]);
                if !out.iter().any(|x| x.0 == node.board && x.1 == hc && x.2 == node.rem_garbage) {
                    out.push((node.board, hc, node.rem_garbage, self.last_bag_mask));
                }
            }
        }
        out
    }

    pub fn search(
        &mut self,
        shtb: &ShapeTable,
        snapshot: &Snapshot,
        ctx: GameContext,
        cfg: &BeamConfig,
    ) -> Option<BeamResult> {
        self.rows.clear();
        self.selected = None;
        self.last_top.clear();
        #[cfg(feature = "flux")]
        if self.panel == Some(super::panel::Panel::Margin)
            && self.landing_cache == super::LandingCache::On
            && cfg.jstris_official_rules
            && snapshot.queue.len() == 6
            && matches!(ctx.garbage_rows, Some(1..=9))
            && matches!(ctx.remaining_garbage, Some(1..=100))
            && matches!(ctx.next_bag_mask, Some(1..=127))
        {
            if let Some(result) = self.search_flux(shtb, snapshot, ctx) {
                return Some(result);
            }
        }
        self.pgen.begin(self.landing_cache);
        let result = self.search_inner(shtb, snapshot, ctx, cfg);
        self.pgen.finish();
        result
    }

    #[cfg(feature = "flux")]
    fn search_flux(
        &mut self,
        shtb: &ShapeTable,
        snapshot: &Snapshot,
        ctx: GameContext,
    ) -> Option<BeamResult> {
        let fst = &self.fst;
        let search = self.flux.get_or_insert_with(|| Box::new(super::flux::Search::new(fst)));
        super::zero_profile::stage("flux", 0);
        let choices = search.plan(fst, snapshot, ctx, &mut self.rows);
        let nodes_evaluated = search.nodes;
        for &(fp, cost) in choices.iter().take(10) {
            let color = idx_to_color(fp.color_idx as usize).as_char();
            self.last_top.push((
                color, fp.norm_i, fp.norm_j, fp.tf.2 as u8, fp.did_hold, i64::from(cost),
            ));
        }
        for (rank, (fp, cost)) in choices.into_iter().enumerate() {
            if let Some(inputs) = self.build_inputs(shtb, &snapshot.matrix, fp) {
                self.selected = Some(rank as u16);
                return Some(BeamResult {
                    best_place: fp,
                    inputs,
                    rating: i64::from(cost),
                    nodes_evaluated,
                });
            }
        }
        self.last_top.clear();
        self.rows.clear();
        None
    }

    fn search_inner(
        &mut self,
        shtb: &ShapeTable,
        snapshot: &Snapshot,
        ctx: GameContext,
        cfg: &BeamConfig,
    ) -> Option<BeamResult> {
        #[cfg(feature = "zero-profile")]
        {
            self.direct_override = false;
        }
        let garbage_rows = ctx
            .garbage_rows
            .unwrap_or_else(|| FastBoard::infer_garbage_rows(&snapshot.matrix));
        let root_board = FastBoard::from_basic_matrix(&snapshot.matrix, garbage_rows);
        let rem_g0 = ctx
            .remaining_garbage
            .unwrap_or(garbage_rows)
            .max(garbage_rows);
        let is_endgame_exact = !cfg.suppress_finite_shortcuts && cfg.endgame_solver && rem_g0 > 0 && rem_g0 == garbage_rows && rem_g0 <= 9;
        let is_pure_endgame =
            is_endgame_exact || (!cfg.suppress_finite_shortcuts && cfg.endgame_wide && rem_g0 <= 9 && rem_g0 == garbage_rows);
        let eff_beam_width = if is_endgame_exact {
            cfg.beam_width.max(360)
        } else if is_pure_endgame {
            cfg.beam_width.max(300)
        } else {
            cfg.beam_width
        };
        let eff_max_per_root = if is_endgame_exact {
            cfg.max_per_root.max(80)
        } else if is_pure_endgame {
            cfg.max_per_root.max(60)
        } else {
            cfg.max_per_root
        };
        let mut bag_mask = match ctx.next_bag_mask {
            Some(m) if m != 0 => m,
            _ => 0x7F,
        };

        let hold0 = snapshot.hold.map(|c| color_to_idx(c) as u8);
        let mut q = [0u8; 16];
        let mut q_len = snapshot.queue.len().min(16);
        for (i, &c) in snapshot.queue.iter().take(q_len).enumerate() {
            q[i] = color_to_idx(c) as u8;
        }
        // Legal 7-bag deterministic extension: when only 1 piece remains in the bag after the visible queue,
        // the next piece is 100% uniquely determined!
        if cfg.bag_det_extend && q_len < 16 && bag_mask.count_ones() == 1 {
            q[q_len] = bag_mask.trailing_zeros() as u8;
            q_len += 1;
            bag_mask = 0x7F;
        }
        self.last_q = q;
        self.last_q_len = q_len;
        self.last_bag_mask = bag_mask;
        let total_known = q_len + usize::from(hold0.is_some());
        if total_known == 0 {
            return None;
        }
        // Stop main beam with 1 known piece left in hand so 7-bag rollout can test it with piece #7,
        // Exact endgame and the visible-only hand experiment consume every known piece.
        let target_depth = if is_endgame_exact || cfg.spend_known_hand {
            total_known.max(1)
        } else if total_known > 1 {
            total_known - 1
        } else {
            1
        };

        // Generate root moves
        let cur0 = if q_len > 0 { Some(q[0]) } else { None };
        let alt0 = if cfg.root_hold_used {
            None
        } else if hold0.is_some() {
            hold0
        } else if q_len > 1 {
            Some(q[1])
        } else {
            None
        };
        self.pgen
            .generate_for_state(&self.fst, &root_board, cur0, alt0, &mut self.root_places);
        if self.root_places.is_empty() {
            return None;
        }

        #[cfg(feature = "numeric-probe")]
        if cfg.reuse>0 {
            super::numeric_probe::roots(&self.fst,&self.root_places);
            if cfg.reuse>=4 {
                self.memo.rotate(cfg.reuse==4);
            } else if cfg.reuse>=2 {
                assert!(cfg.simulate_cheese_spawn && cfg.suppress_finite_shortcuts);
                self.memo.begin(cfg.nine.as_ref().unwrap(),cfg.reuse==3);
            }
        }
        // A committed landing must still be generated and have a physical
        // input path on the new board. Otherwise resume normal search here.
        #[cfg(feature = "route-probe")]
        if let Some(key) = cfg.follow {
            assert!(cfg.reuse == 1 && cfg.staged && !is_pure_endgame);
            if let Some(fp) = self.root_places.iter().copied()
                .find(|&fp| super::numeric_probe::action(&self.fst, fp) == key)
            {
                if let Some(inputs) = self.build_inputs(shtb, &snapshot.matrix, fp) {
                    super::zero_profile::stage("follow", 0);
                    return Some(BeamResult {
                        best_place: fp, inputs, rating: 0, nodes_evaluated: 0,
                    });
                }
            }
        }
        let world_key = rem_g0;
        #[cfg(feature = "zero-profile")]
        let world_key = if cfg.nine.is_some() && cfg.suppress_finite_shortcuts {
            // F and R: same public state, same draws, even when F has no reserve.
            super::nine::SUPPLY
        } else { world_key };
        let mut crn_seed: u64 = 0x9E3779B97F4A7C15u64
            ^ (world_key as u64).wrapping_mul(0xBF58476D1CE4E5B9)
            ^ ((bag_mask as u64) << 16);
        for r in 0..(root_board.rows as usize) {
            crn_seed = crn_seed.rotate_left(7) ^ (root_board.data[r] as u64);
        }

        #[cfg(feature = "zero-profile")]
        super::zero_profile::flags(is_endgame_exact, is_pure_endgame, target_depth);
        if is_endgame_exact {
            #[cfg(feature = "zero-profile")]
            super::zero_profile::stage("ds_known", 0);
            if let Some(res) = self.solve_endgame_ds(
                shtb,
                snapshot,
                &root_board,
                rem_g0,
                hold0,
                &q[..q_len],
                bag_mask,
                crn_seed,
                cfg,
            ) {
                return Some(res);
            }
            #[cfg(feature = "zero-profile")]
            if cfg.nine.is_some() && std::env::var_os("NINE_LAYER").is_some() {
                eprintln!("LAYER {{\"fallback\":true}}");
            }
        }

        #[cfg(feature = "zero-profile")]
        super::zero_profile::stage("beam", 0);
        let mut nodes_evaluated = 0usize;
        let mut best_goal: Option<(usize, u16, i64)> = None; // (depth, root_idx, rating)

        self.cur_beam.clear();
        self.unique_root_idxs.clear();
        self.seen.clear();

        let beam_spawn_rng = crn_seed ^ 0x94D049BB133111EB;

        for (idx, &fp) in self.root_places.iter().enumerate() {
            let mut b = root_board;
            let orient = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
            let (lines, ds, _) = b.place_and_sift(orient, fp.norm_i, fp.norm_j);
            let rem_g = rem_g0.saturating_sub(ds as u16);
            if !is_endgame_exact && rem_g > 0 {
                if cfg.fog_spawn {
                    if !b.spawn_fog_rows(rem_g, lines) {
                        continue;
                    }
                } else if cfg.simulate_cheese_spawn {
                    let mut r_local = beam_spawn_rng;
                    let ok = if cfg.jstris_official_rules {
                        b.spawn_cheese_rows_jstris(rem_g, lines, ds, &mut r_local)
                    } else {
                        b.spawn_cheese_rows(rem_g, lines, &mut r_local)
                    };
                    if !ok {
                        continue;
                    }
                }
            }

            let (held, q_cursor) = if hold0.is_some() {
                if fp.did_hold {
                    (cur0, if cur0.is_some() { 1 } else { 0 })
                } else {
                    (hold0, 1)
                }
            } else if fp.did_hold {
                (cur0, 2)
            } else {
                (None, 1)
            };

            if rem_g == 0 && b.rows < 20 {
                let res_cells: i64 = (0..b.rows as usize)
                    .map(|r| (b.data[r] & 0x3FF).count_ones() as i64)
                    .sum();
                let g_rating = -30_000_000 + 200 + res_cells;
                if best_goal.map_or(true, |(_, _, r)| g_rating < r) {
                    best_goal = Some((1, idx as u16, g_rating));
                }
            }

            let nds0 = lines.saturating_sub(ds) as u16;
            let no_g_inc = u8::from(root_board.garbage_rows == 0 && rem_g0 > 0);
            let in_hand = Self::hand_piece(held, q_cursor, &q[..q_len]);
            let avail = Self::avail_mask_from_q(held, q_cursor, &q[..q_len], bag_mask);
            let mut sc = Self::eval_state_s1(&b, rem_g, in_hand, avail, cfg)
                + (nds0 as i64) * cfg.nds_pen
                - cfg.no_g_credit * (no_g_inc as i64);
            if cfg.anneal_mid_pen > 0 && !is_endgame_exact && target_depth > 1 {
                sc += (rem_g0.saturating_sub(rem_g) as i64) * cfg.anneal_mid_pen;
            }
            nodes_evaluated += 1;

            let key = DedupKey {
                board: b,
                held,
                rem_garbage: rem_g,
            };
            if self.seen.insert(key) {
                self.unique_root_idxs.push((idx as u16, sc));
                self.cur_beam.push(BeamNode {
                    #[cfg(feature = "numeric-probe")]
                    second: 0,
                    #[cfg(feature = "route-probe")]
                    prefix: [0; 5],
                    board: b,
                    held,
                    q_cursor: q_cursor as u8,
                    rem_garbage: rem_g,
                    nds_used: nds0,
                    no_g_moves: no_g_inc,
                    first_idx: idx as u16,
                    score: sc,
                });
            }
        }

        // Expand depths 2 ..= target_depth
        if !(is_endgame_exact && best_goal.is_some()) {
        for depth in 2..=target_depth {
            self.children.clear();
            let mid_pen = if cfg.anneal_mid_pen > 0 && !is_endgame_exact && depth < target_depth {
                (cfg.anneal_mid_pen * ((target_depth - depth) as i64)) / (target_depth as i64)
            } else {
                0
            };
            let depth_rng_base =
                beam_spawn_rng.wrapping_add((depth as u64).wrapping_mul(0x517CC1B727220A95));
            for node_idx in 0..self.cur_beam.len() {
                let node = self.cur_beam[node_idx];
                if node.rem_garbage == 0 {
                    continue;
                }
                let qc = node.q_cursor as usize;
                let (c_nh, c_h) = if node.held.is_some() {
                    let c1 = if qc < q_len { Some(q[qc]) } else { None };
                    (c1, node.held)
                } else {
                    let c1 = if qc < q_len { Some(q[qc]) } else { None };
                    let c2 = if qc + 1 < q_len { Some(q[qc + 1]) } else { None };
                    (c1, c2)
                };

                self.pgen
                    .generate_for_state(&self.fst, &node.board, c_nh, c_h, &mut self.tmp_places);

                let no_g_inc = u8::from(node.board.garbage_rows == 0 && node.rem_garbage > 0);
                let ng = node.no_g_moves.saturating_add(no_g_inc);

                for &fp in &self.tmp_places {
                    let mut b = node.board;
                    let orient = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                    let (lines, ds, _) = b.place_and_sift(orient, fp.norm_i, fp.norm_j);
                    let rem_g = node.rem_garbage.saturating_sub(ds as u16);
                    let nds_new = node.nds_used.saturating_add(lines.saturating_sub(ds) as u16);
                    if !is_endgame_exact && rem_g > 0 {
                        if cfg.fog_spawn {
                            if !b.spawn_fog_rows(rem_g, lines) {
                                continue;
                            }
                        } else if cfg.simulate_cheese_spawn {
                            let mut r_local = depth_rng_base;
                            let ok = if cfg.jstris_official_rules {
                                b.spawn_cheese_rows_jstris(rem_g, lines, ds, &mut r_local)
                            } else {
                                b.spawn_cheese_rows(rem_g, lines, &mut r_local)
                            };
                            if !ok {
                                continue;
                            }
                        }
                    }

                    let (held, next_qc) = if node.held.is_some() {
                        if fp.did_hold {
                            (c_nh, if c_nh.is_some() { qc + 1 } else { qc })
                        } else {
                            (node.held, qc + 1)
                        }
                    } else if fp.did_hold {
                        (c_nh, qc + 2)
                    } else {
                        (None, qc + 1)
                    };

                    if rem_g == 0 && b.rows < 20 && (!cfg.no_hallucinated_goal || rem_g0 <= garbage_rows) {
                        let res_cells: i64 = (0..b.rows as usize)
                            .map(|r| (b.data[r] & 0x3FF).count_ones() as i64)
                            .sum();
                        let g_rating = -30_000_000 + (depth as i64) * 200 + res_cells;
                        if best_goal.map_or(true, |(_, _, r)| g_rating < r) {
                            best_goal = Some((depth, node.first_idx, g_rating));
                        }
                    }

                    let in_hand = Self::hand_piece(held, next_qc, &q[..q_len]);
                    let avail = Self::avail_mask_from_q(held, next_qc, &q[..q_len], bag_mask);
                    let mut sc = Self::eval_state_s1(&b, rem_g, in_hand, avail, cfg)
                        + (nds_new as i64) * cfg.nds_pen
                        - cfg.no_g_credit * (ng as i64);
                    if mid_pen > 0 {
                        sc += (rem_g0.saturating_sub(rem_g) as i64) * mid_pen;
                    }
                    nodes_evaluated += 1;

                    self.children.push(BeamNode {
                        #[cfg(feature = "numeric-probe")]
                        second: 0,
                        #[cfg(feature = "route-probe")]
                        prefix: [0; 5],
                        board: b,
                        held,
                        q_cursor: next_qc as u8,
                        rem_garbage: rem_g,
                        nds_used: nds_new,
                        no_g_moves: ng,
                        first_idx: node.first_idx,
                        score: sc,
                    });
                }
            }

            if self.children.is_empty() {
                break;
            }

            // Sort children by ascending score (best first)
            self.children.sort_unstable_by_key(|n| (n.score, n.first_idx));

            // Select next beam with deduplication and per-root diversity cap
            let step_mpr = if cfg.progressive_mpr && !is_pure_endgame {
                ((eff_max_per_root * depth) / target_depth.max(1)).max(4).min(eff_max_per_root)
            } else {
                eff_max_per_root
            };
            self.cur_beam.clear();
            self.seen.clear();
            self.root_counts.clear();
            self.root_counts.resize(self.root_places.len(), 0);

            if cfg.stratify_rem_g && !is_pure_endgame {
                let mut g_counts = [0usize; 16];
                let bucket_cap = (eff_beam_width / 4).max(12);
                let strat_total_cap = (eff_beam_width * 3) / 4;
                for i in 0..self.children.len() {
                    if self.cur_beam.len() >= strat_total_cap {
                        break;
                    }
                    let ch = self.children[i];
                    let b_idx = rem_g0.saturating_sub(ch.rem_garbage).min(15) as usize;
                    if g_counts[b_idx] >= bucket_cap
                        || self.root_counts[ch.first_idx as usize] >= step_mpr
                    {
                        continue;
                    }
                    let key = DedupKey {
                        board: ch.board,
                        held: ch.held,
                        rem_garbage: ch.rem_garbage,
                    };
                    if self.seen.insert(key) {
                        g_counts[b_idx] += 1;
                        self.root_counts[ch.first_idx as usize] += 1;
                        self.cur_beam.push(ch);
                    }
                }
            }

            for i in 0..self.children.len() {
                if self.cur_beam.len() >= eff_beam_width {
                    break;
                }
                let ch = self.children[i];
                if self.root_counts[ch.first_idx as usize] >= step_mpr {
                    continue;
                }
                let key = DedupKey {
                    board: ch.board,
                    held: ch.held,
                    rem_garbage: ch.rem_garbage,
                };
                if self.seen.insert(key) {
                    self.root_counts[ch.first_idx as usize] += 1;
                    self.cur_beam.push(ch);
                }
            }

            // Fill remaining beam slots if diversity cap left space
            if self.cur_beam.len() < eff_beam_width {
                for i in 0..self.children.len() {
                    if self.cur_beam.len() >= eff_beam_width {
                        break;
                    }
                    let ch = self.children[i];
                    let key = DedupKey {
                        board: ch.board,
                        held: ch.held,
                        rem_garbage: ch.rem_garbage,
                    };
                    if self.seen.insert(key) {
                        self.cur_beam.push(ch);
                    }
                }
            }

            if cfg.stratify_rem_g && !is_pure_endgame {
                self.cur_beam.sort_unstable_by_key(|n| (n.score, n.first_idx));
            }

            if is_endgame_exact && best_goal.is_some() {
                break;
            }
        }
        }

        // Also check deterministic final-piece goal if near endgame (e.g. <= 4 garbage lines left)
        if !cfg.suppress_finite_shortcuts
            && rem_g0 <= (total_known as u16) + 1
            && best_goal.is_none()
            && (!cfg.no_hallucinated_goal || rem_g0 <= garbage_rows)
        {
            for i in 0..self.cur_beam.len() {
                let node = self.cur_beam[i];
                if node.rem_garbage == 0 || node.rem_garbage > 1 {
                    continue;
                }
                if let Some(hand_c) = Self::hand_piece(node.held, node.q_cursor as usize, &q[..q_len])
                {
                    self.pgen.generate_for_state(
                        &self.fst,
                        &node.board,
                        Some(hand_c),
                        None,
                        &mut self.tmp_places,
                    );
                    for &fp in &self.tmp_places {
                        let mut b = node.board;
                        let orient =
                            &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                        let (_, ds, _) = b.place_and_sift(orient, fp.norm_i, fp.norm_j);
                        if node.rem_garbage.saturating_sub(ds as u16) == 0 && b.rows < 20 {
                            let res_cells: i64 = (0..b.rows as usize)
                                .map(|r| (b.data[r] & 0x3FF).count_ones() as i64)
                                .sum();
                            let g_rating = -30_000_000
                                + ((target_depth + 1) as i64) * 200
                                + res_cells;
                            if best_goal.map_or(true, |(_, _, r)| g_rating < r) {
                                best_goal = Some((target_depth + 1, node.first_idx, g_rating));
                            }
                        }
                    }
                }
            }
        }

        self.best_per_root.clear();
        self.best_leaf_idx.clear();

        if !self.cur_beam.is_empty() && total_known > 1 && best_goal.is_none() && (is_endgame_exact || cfg.rollout_top_k > 0) {
            // Stage 1: 1-ply 7-bag rollout on top K leaves AND best `rollout_per_root` leaves per root
            // (If rerank_roots > 0, defer deep rollout_horizon to Stage 2 top roots)
            let s1_horizon = if cfg.rerank_roots > 0 { 0 } else { cfg.rollout_horizon };
            let max_per_root = if is_endgame_exact {
                1
            } else {
                cfg.rollout_per_root.max(1)
            };
            let eff_roll_top_k = if is_endgame_exact {
                cfg.rollout_top_k.max(12)
            } else {
                cfg.rollout_top_k
            };
            self.per_root_rolled.clear();

            for i in 0..self.cur_beam.len() {
                let node = self.cur_beam[i];
                let rolled_cnt = self.per_root_rolled.get(&node.first_idx).copied().unwrap_or(0);
                if is_endgame_exact && rolled_cnt == 0 && self.per_root_rolled.len() >= 12 {
                    self.best_per_root.entry(node.first_idx).or_insert(-20_000_000 + 100_000 + node.score.clamp(-20_000, 20_000));
                    self.best_leaf_idx.entry(node.first_idx).or_insert(i);
                    continue;
                }
                let need_for_root = rolled_cnt < max_per_root;
                if i >= eff_roll_top_k && !need_for_root {
                    continue;
                }

                let hand_c = Self::hand_piece(node.held, node.q_cursor as usize, &q[..q_len]);
                let sc = if is_endgame_exact {
                    let end_h = (node.rem_garbage as usize + 5).clamp(10, 14);
                    let (r_sc, evals) = self.endgame_rollout_crn(
                        node.board,
                        hand_c,
                        node.rem_garbage,
                        bag_mask,
                        crn_seed,
                        end_h,
                        cfg,
                    );
                    nodes_evaluated += evals;
                    r_sc
                } else if let Some(hc) = hand_c {
                    let (r_sc, evals) = self.rollout_7bag(
                        node.board,
                        hc,
                        node.rem_garbage,
                        node.no_g_moves,
                        bag_mask,
                        crn_seed,
                        s1_horizon,
                        cfg,
                    );
                    nodes_evaluated += evals;
                    r_sc + (node.nds_used as i64) * cfg.nds_pen
                } else {
                    node.score
                };

                *self.per_root_rolled.entry(node.first_idx).or_insert(0) += 1;

                let entry = self.best_per_root.entry(node.first_idx).or_insert(i64::MAX);
                if sc < *entry {
                    *entry = sc;
                    self.best_leaf_idx.insert(node.first_idx, i);
                }
            }
        } else if cfg.root_top_k_mean > 1 && !self.cur_beam.is_empty() && best_goal.is_none() {
            let k_mean = cfg.root_top_k_mean;
            let mut sums: HashMap<u16, i64, FxBuildHasher> =
                HashMap::with_capacity_and_hasher(self.root_places.len(), FxBuildHasher::default());
            let mut cnts: HashMap<u16, usize, FxBuildHasher> =
                HashMap::with_capacity_and_hasher(self.root_places.len(), FxBuildHasher::default());
            let mut min_sc: HashMap<u16, i64, FxBuildHasher> =
                HashMap::with_capacity_and_hasher(self.root_places.len(), FxBuildHasher::default());
            for (i, &node) in self.cur_beam.iter().enumerate() {
                let ri = node.first_idx;
                let c = cnts.entry(ri).or_insert(0);
                if *c < k_mean {
                    let leaf_sc = if cfg.spatial_rerank_only && cfg.spatial_model.is_some() {
                        let hc = Self::hand_piece(node.held, node.q_cursor as usize, &q[..q_len]);
                        let av = Self::avail_mask_from_q(node.held, node.q_cursor as usize, &q[..q_len], bag_mask);
                        nodes_evaluated += 1;
                        (node.nds_used as i64) * cfg.nds_pen
                            + Self::eval_leaf_state(&node.board, node.rem_garbage, hc, av, cfg)
                            - cfg.no_g_credit * (node.no_g_moves as i64)
                    } else {
                        node.score
                    };
                    let mn = min_sc.entry(ri).or_insert(i64::MAX);
                    if leaf_sc < *mn {
                        *mn = leaf_sc;
                        self.best_leaf_idx.insert(ri, i);
                    }
                    *sums.entry(ri).or_insert(0) += leaf_sc;
                    *c += 1;
                }
            }
            for (ri, sum) in sums {
                let cnt = cnts[&ri];
                let mn = min_sc[&ri];
                let padded = sum + ((k_mean - cnt) as i64) * (mn + 35);
                self.best_per_root.insert(ri, padded / (k_mean as i64));
            }
        } else {
            for (i, &node) in self.cur_beam.iter().enumerate() {
                let sc = if cfg.spatial_rerank_only && cfg.spatial_model.is_some() {
                    let hc = Self::hand_piece(node.held, node.q_cursor as usize, &q[..q_len]);
                    let av = Self::avail_mask_from_q(node.held, node.q_cursor as usize, &q[..q_len], bag_mask);
                    nodes_evaluated += 1;
                    (node.nds_used as i64) * cfg.nds_pen
                        + Self::eval_leaf_state(&node.board, node.rem_garbage, hc, av, cfg)
                        - cfg.no_g_credit * (node.no_g_moves as i64)
                } else {
                    node.score
                };
                let entry = self.best_per_root.entry(node.first_idx).or_insert(i64::MAX);
                if sc < *entry {
                    *entry = sc;
                    self.best_leaf_idx.insert(node.first_idx, i);
                }
            }
        }
        if let Some((_, root_idx, g_rating)) = best_goal {
            let entry = self.best_per_root.entry(root_idx).or_insert(i64::MAX);
            if g_rating < *entry {
                *entry = g_rating;
            }
        }

        // Sort candidate root moves by best rating and verify finesse reachability
        let mut candidates: Vec<(u16, i64)> = self.best_per_root.iter().map(|(&k, &v)| (k, v)).collect();
        candidates.sort_unstable_by_key(|&(idx, r)| (r, idx));

        // Stage 2: Deep CRN multi-ply rollout reranking on close top roots
        if cfg.rerank_roots > 0
            && cfg.rollout_horizon > 0
            && total_known > 1
            && best_goal.is_none()
            && !is_endgame_exact
            && candidates.len() > 1
        {
            let best_s1 = candidates[0].1;
            let k_limit = cfg.rerank_roots.min(candidates.len());
            let mut reranked: Vec<(usize, i64)> = Vec::with_capacity(k_limit);
            for (ci, &(root_idx, s1_sc)) in candidates.iter().take(k_limit).enumerate() {
                if ci > 0 && s1_sc - best_s1 > cfg.rerank_margin {
                    break;
                }
                if let Some(&leaf_i) = self.best_leaf_idx.get(&root_idx) {
                    let node = self.cur_beam[leaf_i];
                    if let Some(hc) = Self::hand_piece(node.held, node.q_cursor as usize, &q[..q_len]) {
                        let (deep_sc, evals) = self.rollout_7bag(
                            node.board,
                            hc,
                            node.rem_garbage,
                            node.no_g_moves,
                            bag_mask,
                            crn_seed,
                            cfg.rollout_horizon,
                            cfg,
                        );
                        nodes_evaluated += evals;
                        reranked.push((ci, deep_sc));
                    }
                }
            }
            if reranked.len() > 1 {
                let top_deep_min = reranked.iter().map(|x| x.1).min().unwrap_or(0);
                // Re-order only the reranked prefix while keeping scores comparable to Stage 1
                let shift = best_s1 - top_deep_min;
                for (ci, deep_sc) in reranked {
                    candidates[ci].1 = (candidates[ci].1 + 2 * (deep_sc + shift)) / 3;
                }
                candidates.sort_unstable_by_key(|&(idx, r)| (r, idx));
            }
        }

        // Stage 3: PIMC Multi-World Beam Continuation on close top roots
        if cfg.pimc_worlds > 0
            && cfg.pimc_horizon > 0
            && total_known > 1
            && best_goal.is_none()
            && !is_endgame_exact
            && candidates.len() > 1
        {
            let best_s1 = candidates[0].1;
            let k_limit = cfg.pimc_roots.max(1).min(candidates.len());
            let mut active_k = 0usize;
            for (ci, &(_, s1_sc)) in candidates.iter().take(k_limit).enumerate() {
                if ci > 0 && s1_sc - best_s1 > cfg.pimc_margin {
                    break;
                }
                active_k += 1;
            }
            if active_k > 1 {
                let h = cfg.pimc_horizon.min(8);
                let w_cnt = cfg.pimc_worlds.min(16);
                let mut world_seqs = [[0u8; 8]; 16];
                let mut world_spawns = [0u64; 16];

                // Stratify first unknown piece across active bits of bag_mask to cut MC variance
                let mut bag_bits = [0u8; 7];
                let mut bag_n = 0usize;
                let mut bm = bag_mask;
                while bm != 0 {
                    bag_bits[bag_n] = bm.trailing_zeros() as u8;
                    bag_n += 1;
                    bm &= bm - 1;
                }
                let mut shuffle_rng = crn_seed ^ 0xA0761D6478BD642F;
                for i in (1..bag_n).rev() {
                    shuffle_rng = shuffle_rng
                        .wrapping_mul(6364136223846793005)
                        .wrapping_add(1442695040888963407);
                    let j = ((shuffle_rng >> 32) as usize) % (i + 1);
                    bag_bits.swap(i, j);
                }

                for w in 0..w_cnt {
                    let mut bag = bag_mask;
                    let mut w_rng = crn_seed
                        ^ ((w as u64) + 1).wrapping_mul(0x9E3779B97F4A7C15)
                        ^ 0xBF58476D1CE4E5B9;
                    if bag_n > 0 {
                        let p0 = bag_bits[w % bag_n];
                        world_seqs[w][0] = p0;
                        bag &= !(1u8 << p0);
                        if bag == 0 {
                            bag = 0x7F;
                        }
                        for step in 1..h {
                            world_seqs[w][step] = Self::draw_from_bag(&mut bag, &mut w_rng);
                        }
                    } else {
                        for step in 0..h {
                            world_seqs[w][step] = Self::draw_from_bag(&mut bag, &mut w_rng);
                        }
                    }
                    world_spawns[w] = w_rng ^ 0xD6E8FEB86659FD93;
                }

                let mut pimc_scores: [i64; 16] = [0; 16];
                let eval_k = active_k.min(16);
                for ci in 0..eval_k {
                    let root_idx = candidates[ci].0;
                    let target_seeds = cfg.pimc_seed_leaves.clamp(1, 12);
                    let mut seeds = [BeamNode {
                        #[cfg(feature = "numeric-probe")]
                        second: 0,
                        #[cfg(feature = "route-probe")]
                        prefix: [0; 5],
                        board: root_board,
                        held: None,
                        q_cursor: 0,
                        rem_garbage: 0,
                        nds_used: 0,
                        no_g_moves: 0,
                        first_idx: root_idx,
                        score: 0,
                    }; 12];
                    let mut seed_cnt = 0usize;
                    if let Some(&leaf_i) = self.best_leaf_idx.get(&root_idx) {
                        seeds[0] = self.cur_beam[leaf_i];
                        seed_cnt = 1;
                    }
                    // First pass: ensure diverse rem_garbage leaves enter PIMC for this root
                    for &node in &self.cur_beam {
                        if seed_cnt >= target_seeds {
                            break;
                        }
                        if node.first_idx == root_idx
                            && !seeds[..seed_cnt].iter().any(|s| s.rem_garbage == node.rem_garbage)
                        {
                            seeds[seed_cnt] = node;
                            seed_cnt += 1;
                        }
                    }
                    // Second pass: fill remaining seed slots by best score
                    for &node in &self.cur_beam {
                        if seed_cnt >= target_seeds {
                            break;
                        }
                        if node.first_idx == root_idx
                            && !seeds[..seed_cnt].iter().any(|s| {
                                s.board == node.board && s.held == node.held && s.rem_garbage == node.rem_garbage
                            })
                        {
                            seeds[seed_cnt] = node;
                            seed_cnt += 1;
                        }
                    }

                    let mut sum_w: i64 = 0;
                    let mut w_scores = [0i64; 32];
                    let w_lim = w_cnt.min(32);
                    for w in 0..w_lim {
                        let (w_sc, evals) = self.pimc_eval_root(
                            &seeds[..seed_cnt],
                            &q[..q_len],
                            &world_seqs[w][..h],
                            world_spawns[w],
                            cfg,
                        );
                        nodes_evaluated += evals;
                        sum_w += w_sc;
                        w_scores[w] = w_sc;
                    }
                    let mean_sc = sum_w / (w_lim as i64);
                    let cvar_pct = cfg.root_pimc_cvar_pct.clamp(-100, 100);
                    pimc_scores[ci] = if cvar_pct > 0 && w_lim >= 4 {
                        let tail_k = (w_lim + 3) / 4;
                        w_scores[..w_lim].sort_unstable_by(|a, b| b.cmp(a));
                        let tail_sum: i64 = w_scores[..tail_k].iter().sum();
                        let tail_sc = tail_sum / (tail_k as i64);
                        ((100 - cvar_pct) * mean_sc + cvar_pct * tail_sc) / 100
                    } else if cvar_pct < 0 && w_lim >= 4 {
                        let p = -cvar_pct;
                        let tail_k = (w_lim + 3) / 4;
                        w_scores[..w_lim].sort_unstable_by(|a, b| a.cmp(b));
                        let tail_sum: i64 = w_scores[..tail_k].iter().sum();
                        let tail_sc = tail_sum / (tail_k as i64);
                        ((100 - p) * mean_sc + p * tail_sc) / 100
                    } else {
                        mean_sc
                    };
                }

                let min_pimc = pimc_scores[..eval_k].iter().copied().min().unwrap_or(0);
                let shift = best_s1 - min_pimc;
                let pw = cfg.pimc_weight_pct.clamp(0, 100);
                for ci in 0..eval_k {
                    candidates[ci].1 = ((100 - pw) * candidates[ci].1 + pw * (pimc_scores[ci] + shift)) / 100;
                }
                candidates[..eval_k].sort_unstable_by_key(|&(idx, r)| (r, idx));
            }
        }

        // Stage 4: Root-Level CRN-PIMC (evaluate top candidate roots directly from depth 1 across
        // W deterministic (hole-stream, bag-tail) worlds with true Cheese spawn at every step).
        let skip_root_pimc = is_endgame_exact || (!cfg.suppress_finite_shortcuts && rem_g0 <= (total_known as u16) && rem_g0 == garbage_rows);
        #[cfg(feature = "zero-profile")]
        super::zero_profile::gate(skip_root_pimc, best_goal.is_some());
        if cfg.root_pimc_worlds > 0
            && cfg.root_pimc_horizon > 0
            && total_known > 1
            && best_goal.is_none()
            && !skip_root_pimc
            && (candidates.len() > 1 || self.unique_root_idxs.len() > 1)
        {
            if cfg.root_pimc_prescreen_worlds > 0 && self.unique_root_idxs.len() > candidates.len() {
                let tail_base = candidates.last().map_or(0, |x| x.1) + 500;
                let min_d1 = self.unique_root_idxs.iter().map(|x| x.1).min().unwrap_or(0);
                let mut extra: Vec<(u16, i64)> = self
                    .unique_root_idxs
                    .iter()
                    .copied()
                    .filter(|&(ur_idx, _)| !candidates.iter().any(|&(idx, _)| idx == ur_idx))
                    .collect();
                extra.sort_unstable_by_key(|x| (x.1, x.0));
                for (ur_idx, d1_sc) in extra {
                    candidates.push((ur_idx, tail_base + (d1_sc - min_d1)));
                }
            }

            let best_s1 = candidates[0].1;
            let hallucinated_s1_win =
                cfg.no_hallucinated_goal && rem_g0 > garbage_rows && best_s1 <= -5_000_000;
            let max_k = if cfg.root_pimc_prescreen_worlds > 0 { 48 } else { 14 };
            let k_limit = cfg.root_pimc_roots.clamp(1, max_k).min(candidates.len());
            let mut active_roots: Vec<(usize, i64)> = Vec::with_capacity(k_limit + 2);
            let mut has_0ds = false;
            let mut has_ds1 = false;

            for (ci, &(root_idx, s1_sc)) in candidates.iter().enumerate() {
                let fp = self.root_places[root_idx as usize];
                let mut b_tmp = root_board;
                let o_tmp = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (_, ds_tmp, _) = b_tmp.place_and_sift(o_tmp, fp.norm_i, fp.norm_j);
                let within_margin = cfg.root_pimc_prescreen_worlds > 0
                    || hallucinated_s1_win
                    || ci == 0
                    || s1_sc - best_s1 <= cfg.root_pimc_margin;
                if active_roots.len() < k_limit && within_margin {
                    active_roots.push((ci, s1_sc));
                    if ds_tmp == 0 {
                        has_0ds = true;
                    } else {
                        has_ds1 = true;
                    }
                } else if cfg.root_pimc_prescreen_worlds == 0 {
                    // Ensure at least one competitive 0ds and ds>0 alternative enters CRN-PIMC
                    if !has_0ds && ds_tmp == 0 && s1_sc - best_s1 <= cfg.root_pimc_margin * 2 {
                        active_roots.push((ci, s1_sc));
                        has_0ds = true;
                    } else if !has_ds1 && ds_tmp > 0 && s1_sc - best_s1 <= cfg.root_pimc_margin * 2 {
                        active_roots.push((ci, s1_sc));
                        has_ds1 = true;
                    }
                    if active_roots.len() >= k_limit + 2 || (has_0ds && has_ds1 && active_roots.len() >= k_limit) {
                        break;
                    }
                } else {
                    break;
                }
            }

            if active_roots.len() > 1 {
                #[cfg(feature = "numeric-probe")]
                let crn_seed = super::numeric_probe::batch_seed(crn_seed);
                #[cfg(feature = "zero-profile")]
                super::zero_profile::stage("pimc", nodes_evaluated);
                let w_cnt = if self.oracle_future_pieces.is_some()
                    && self.oracle_future_holes.is_some()
                {
                    1
                } else {
                    cfg.root_pimc_worlds.clamp(1, 24)
                };
                #[cfg(feature = "zero-profile")]
                let w_cnt = if cfg.root_pimc_worlds == 64 && cfg.nine.is_some() {
                    assert!(cfg.jstris_official_rules && cfg.root_pimc_prescreen_worlds == 0);
                    assert!(self.oracle_future_pieces.is_none() && self.oracle_future_holes.is_none());
                    64
                } else { w_cnt };
                let h = if cfg.root_pimc_horizon == 99 {
                    target_depth.saturating_sub(1).max(1)
                } else {
                    cfg.root_pimc_horizon.clamp(1, 16)
                };
                let ds_q_need = if cfg.root_pimc_ds_target > 0 {
                    cfg.root_pimc_ds_target * 2 + 10
                } else {
                    0
                };
                let need_q_len = (q_len + h.max(ds_q_need) + cfg.root_pimc_nc_steps + 3).min(64);
                let mut world_qs = [[0u8; 64]; WORLD_CAP];
                let mut world_bags = [[0x7Fu8; 64]; WORLD_CAP];
                let mut world_holes = [[0u16; 48]; WORLD_CAP];
                let mut world_end_bags = [0x7Fu8; WORLD_CAP];

                // Stratify first unknown piece across active bits of bag_mask
                let mut bag_bits = [0u8; 7];
                let mut bag_n = 0usize;
                let mut bm = bag_mask;
                while bm != 0 {
                    bag_bits[bag_n] = bm.trailing_zeros() as u8;
                    bag_n += 1;
                    bm &= bm - 1;
                }
                let mut world_keys = [0u64; WORLD_CAP];
                let mut first_piece = [0u8; WORLD_CAP];
                // Preserve the first batch exactly, including its bag stratification.
                // Additional batches are independent re-shuffles of the same public bag.
                let batch_len = if w_cnt == 64 { 16 } else { w_cnt };
                let available = bag_bits;
                for start in (0..w_cnt).step_by(batch_len) {
                    let seed = panel_seed(crn_seed, (start / batch_len) as u64);
                    bag_bits = available;
                    let mut shuffle_rng = seed ^ 0xA0761D6478BD642F;
                    for i in (1..bag_n).rev() {
                        shuffle_rng = shuffle_rng
                            .wrapping_mul(6364136223846793005)
                            .wrapping_add(1442695040888963407);
                        let j = ((shuffle_rng >> 32) as usize) % (i + 1);
                        bag_bits.swap(i, j);
                    }
                    for k in 0..batch_len {
                        world_keys[start + k] = seed ^ ((k as u64) + 1).wrapping_mul(0x9E3779B97F4A7C15);
                        first_piece[start + k] = bag_bits[k % bag_n.max(1)];
                    }
                }

                let init_prev_hole = if root_board.garbage_rows > 0 {
                    let h0 = (!root_board.data[0] & 0x3FF).trailing_zeros() as u16;
                    if h0 < 10 { Some(h0) } else { None }
                } else {
                    None
                };

                // Stratify 1st-hole offsets without replacement over shuffled 1..=9 blocks
                let mut first_offs = [1u16; WORLD_CAP];
                let mut hole_shuf_rng = crn_seed ^ 0x94D049BB133111EB;
                for blk in 0..3usize {
                    let mut perm = [1u16, 2, 3, 4, 5, 6, 7, 8, 9];
                    for i in (1..9usize).rev() {
                        hole_shuf_rng = hole_shuf_rng
                            .wrapping_mul(6364136223846793005)
                            .wrapping_add(1442695040888963407);
                        let j = ((hole_shuf_rng >> 32) as usize) % (i + 1);
                        perm.swap(i, j);
                    }
                    for r in 0..9usize {
                        let idx = blk * 9 + r;
                        if idx < 24 {
                            first_offs[idx] = perm[r];
                        }
                    }
                }

                for w in 0..w_cnt {
                    for i in 0..q_len {
                        world_qs[w][i] = q[i];
                        world_bags[w][i] = bag_mask;
                    }
                    let mut bag = bag_mask;
                    let mut w_rng = world_keys[w]
                        ^ 0xBF58476D1CE4E5B9;
                    if q_len < need_q_len {
                        if let Some(ref op) = self.oracle_future_pieces {
                            for step in q_len..need_q_len {
                                let p = if step < op.len() {
                                    op[step]
                                } else {
                                    Self::draw_from_bag(&mut bag, &mut w_rng)
                                };
                                world_qs[w][step] = p;
                                bag &= !(1u8 << p);
                                if bag == 0 {
                                    bag = 0x7F;
                                }
                                world_bags[w][step] = bag;
                            }
                        } else if bag_n > 0 {
                            let p0 = first_piece[w];
                            world_qs[w][q_len] = p0;
                            bag &= !(1u8 << p0);
                            if bag == 0 {
                                bag = 0x7F;
                            }
                            world_bags[w][q_len] = bag;
                            for step in (q_len + 1)..need_q_len {
                                world_qs[w][step] = Self::draw_from_bag(&mut bag, &mut w_rng);
                                world_bags[w][step] = bag;
                            }
                        } else {
                            for step in q_len..need_q_len {
                                world_qs[w][step] = Self::draw_from_bag(&mut bag, &mut w_rng);
                                world_bags[w][step] = bag;
                            }
                        }
                    }
                    world_end_bags[w] = bag;

                    if rem_g0 == garbage_rows && !cfg.simulate_cheese_spawn {
                        continue;
                    }
                    let mut h_rng = w_rng ^ 0xD6E8FEB86659FD93;
                    if let Some(ref oh) = self.oracle_future_holes {
                        for k in 0..48 {
                            world_holes[w][k] = if k < oh.len() {
                                oh[k]
                            } else {
                                FastBoard::sample_jstris_hole(
                                    if k > 0 { Some(world_holes[w][k - 1]) } else { init_prev_hole },
                                    &mut h_rng,
                                )
                            };
                        }
                    } else if cfg.jstris_official_rules {
                        let mut prev_h = init_prev_hole;
                        for k in 0..48 {
                            let h = FastBoard::sample_jstris_hole(prev_h, &mut h_rng);
                            prev_h = Some(h);
                            world_holes[w][k] = h;
                        }
                    } else {
                        let mut prev_h = match init_prev_hole {
                            Some(ph) => ph,
                            None => {
                                h_rng = h_rng
                                    .wrapping_mul(6364136223846793005)
                                    .wrapping_add(1442695040888963407);
                                ((h_rng >> 32) as u16) % 10
                            }
                        };
                        for k in 0..48 {
                            let off = if k == 0 && init_prev_hole.is_some() {
                                first_offs[w]
                            } else {
                                h_rng = h_rng
                                    .wrapping_mul(6364136223846793005)
                                    .wrapping_add(1442695040888963407);
                                (((h_rng >> 32) as u16) % 9) + 1
                            };
                            prev_h = (prev_h + off) % 10;
                            world_holes[w][k] = prev_h;
                        }
                    }
                }

                let unspawned_0 = (rem_g0 as usize).saturating_sub(root_board.garbage_rows as usize);

                #[cfg(feature = "numeric-probe")]
                super::numeric_probe::worlds(crn_seed, &world_qs[..w_cnt], &world_bags[..w_cnt],
                    &world_end_bags[..w_cnt], &world_holes[..w_cnt]);

                // Phase 4A: Coarse prescreen over all active_roots -> prune to fine_k before deep eval
                let fine_k = cfg.root_pimc_fine_roots.clamp(2, 16);
                let mut fine_roots = active_roots;
                if cfg.root_pimc_prescreen_worlds > 0 && fine_roots.len() > fine_k {
                    let w_pre = cfg.root_pimc_prescreen_worlds.min(w_cnt);
                    let h_pre = h.min(6);
                    let width_pre = (cfg.root_pimc_width / 2).clamp(6, 12);
                    let mut pre_ranked: Vec<(usize, i64, i64)> = Vec::with_capacity(fine_roots.len());
                    for &(ci, s1_sc) in &fine_roots {
                        let root_idx = candidates[ci].0;
                        let fp = self.root_places[root_idx as usize];
                        let mut sum_w: i64 = 0;
                        for w in 0..w_pre {
                            let w_seed = world_keys[w];
                            let (w_sc, evals) = self.root_pimc_eval_world(
                                &root_board,
                                hold0,
                                cur0,
                                q_len,
                                rem_g0,
                                unspawned_0,
                                fp,
                                None,
                                &world_qs[w][..need_q_len],
                                &world_bags[w][..need_q_len],
                                world_end_bags[w],
                                &world_holes[w],
                                h_pre,
                                width_pre,
                                false,
                                w_seed,
                                cfg,
                            );
                            nodes_evaluated += evals;
                            sum_w += w_sc;
                        }
                        pre_ranked.push((ci, s1_sc, sum_w / (w_pre as i64)));
                    }
                    pre_ranked.sort_unstable_by_key(|x| (x.2, x.1, x.0));
                    let mut next_fine: Vec<(usize, i64)> = Vec::with_capacity(fine_k + 2);
                    let mut f_has_0ds = false;
                    let mut f_has_ds1 = false;
                    for &(ci, s1_sc, _) in pre_ranked.iter().take(fine_k) {
                        let fp = self.root_places[candidates[ci].0 as usize];
                        let mut b_tmp = root_board;
                        let o_tmp = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                        let (_, ds_tmp, _) = b_tmp.place_and_sift(o_tmp, fp.norm_i, fp.norm_j);
                        if ds_tmp == 0 { f_has_0ds = true; } else { f_has_ds1 = true; }
                        next_fine.push((ci, s1_sc));
                    }
                    if !f_has_0ds || !f_has_ds1 {
                        for &(ci, s1_sc, _) in pre_ranked.iter().skip(fine_k) {
                            let fp = self.root_places[candidates[ci].0 as usize];
                            let mut b_tmp = root_board;
                            let o_tmp = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                            let (_, ds_tmp, _) = b_tmp.place_and_sift(o_tmp, fp.norm_i, fp.norm_j);
                            if !f_has_0ds && ds_tmp == 0 {
                                next_fine.push((ci, s1_sc));
                                f_has_0ds = true;
                            } else if !f_has_ds1 && ds_tmp > 0 {
                                next_fine.push((ci, s1_sc));
                                f_has_ds1 = true;
                            }
                            if f_has_0ds && f_has_ds1 { break; }
                        }
                    }
                    fine_roots = next_fine;
                }

                // The old suggestion must survive fresh root filtering.
                // Compare it to two new alternatives under the same 16 worlds.
                #[cfg(feature = "numeric-probe")]
                if let Some(prior) = cfg.prior {
                    super::numeric_probe::before_count(fine_roots.len());
                    let key = |ci: usize| super::numeric_probe::action(
                        &self.fst, self.root_places[candidates[ci].0 as usize]);
                    if fine_roots.len()>3 && fine_roots.iter().any(|&(ci,_)| key(ci)==prior) {
                        let mut others = 0;
                        fine_roots.retain(|&(ci,_)| {
                            if key(ci)==prior { return true; }
                            others += 1;
                            others<=2
                        });
                    }
                }

                let width_fine = cfg.root_pimc_width.max(4);
                let cvar_pct = cfg.root_pimc_cvar_pct.clamp(-100, 100);
                let panel = self.panel;
                let panel_places = panel.map(|_| self.root_places.clone()).unwrap_or_default();
                let mut trace = Vec::new();
                let mut evaluate = |ci: usize, start: usize, scores: &mut [i64]| {
                    let root_idx = candidates[ci].0;
                    let fp = self.root_places[root_idx as usize];
                    for (offset, slot) in scores.iter_mut().enumerate() {
                        let w = start + offset;
                        let w_seed = world_keys[w];
                        #[cfg(feature = "numeric-probe")]
                        if cfg.root_pimc_ds_target == 6 {
                            super::numeric_probe::mark_world(root_idx, w);
                        }
                        let (w_sc, evals) = self.root_pimc_eval_world(
                            &root_board,
                            hold0,
                            cur0,
                            q_len,
                            rem_g0,
                            unspawned_0,
                            fp,
                            None,
                            &world_qs[w][..need_q_len],
                            &world_bags[w][..need_q_len],
                            world_end_bags[w],
                            &world_holes[w],
                            h,
                            width_fine,
                            true,
                            w_seed,
                            cfg,
                        );
                        nodes_evaluated += evals;
                        *slot = w_sc;
                    }
                };
                // Keep the original world order and reuse all four pilot scores.
                #[cfg(feature = "numeric-probe")]
                let staged = cfg.staged && fine_roots.len() > 2;
                #[cfg(not(feature = "numeric-probe"))]
                let staged = false;
                let mut pilots = Vec::new();
                if staged {
                    assert_eq!((w_cnt, cvar_pct, cfg.root_pimc_ds_target), (16, 25, 6));
                    let mut ranks = Vec::new();
                    for &(ci, _) in &fine_roots {
                        let mut first = [0i64; 4];
                        evaluate(ci, 0, &mut first);
                        let mean = first.iter().sum::<i64>() / 4;
                        ranks.push((3 * mean + first.iter().max().unwrap()) / 4);
                        pilots.push(first);
                    }
                    let mut sorted = ranks.clone();
                    sorted.sort_unstable();
                    let cutoff = (sorted[0] + 100).max(sorted[1]);
                    #[cfg(feature = "numeric-probe")]
                    let rescue = cfg.protect_first && ranks[0] > cutoff;
                    #[cfg(not(feature = "numeric-probe"))]
                    let rescue = false;
                    #[cfg(feature = "numeric-probe")]
                    if cfg.protect_first {
                        super::zero_profile::rescue(rescue);
                    }
                    let mut kept = Vec::new();
                    for (i, root) in fine_roots.drain(..).enumerate() {
                        if ranks[i] <= cutoff || (i == 0 && rescue) {
                            kept.push(root);
                            pilots[kept.len()-1] = pilots[i];
                        } else {
                            #[cfg(feature = "numeric-probe")]
                            super::numeric_probe::log_scores(candidates[root.0].0, &pilots[i]);
                        }
                    }
                    #[cfg(feature = "numeric-probe")]
                    super::zero_profile::pilot(ranks.len(), kept.len());
                    fine_roots = kept;
                }
                let eval_k = fine_roots.len();
                let mut pimc_scores = vec![0i64; eval_k];
                if let Some(mode) = panel {
                    assert!(!staged && w_cnt == 16 && cvar_pct == 25 && cfg.root_pimc_weight_pct == 100);
                    for &(ci, stage1) in &fine_roots {
                        let root = candidates[ci].0;
                        let fp = panel_places[root as usize];
                        trace.push(super::panel::Row {
                            root, stage1, action: (idx_to_color(fp.color_idx as usize).as_char(),
                                fp.norm_i, fp.norm_j, fp.tf.2 as u8, fp.did_hold),
                            scores: Vec::with_capacity(16), dropped: false, ranking: 0,
                        });
                    }
                    if mode != super::panel::Panel::Root {
                        super::panel::run(mode, &mut trace, |i, w| {
                            let mut one = [0];
                            evaluate(fine_roots[i].0, w, &mut one);
                            one[0]
                        });
                        for (i, row) in trace.iter().enumerate() {
                            pimc_scores[i] = row.ranking;
                        }
                    }
                }
                if matches!(panel, None | Some(super::panel::Panel::Root)) {
                    for (ai, &(ci, _)) in fine_roots.iter().enumerate() {
                        #[cfg(feature = "numeric-probe")]
                        let root_idx = candidates[ci].0;
                        let mut w_scores = [0i64; WORLD_CAP];
                        let start = if staged {
                            w_scores[..4].copy_from_slice(&pilots[ai]);
                            4
                        } else { 0 };
                        evaluate(ci, start, &mut w_scores[start..w_cnt]);
                        if panel.is_some() {
                            trace[ai].scores.extend_from_slice(&w_scores[..w_cnt]);
                        }
                        let sum_w = w_scores[..w_cnt].iter().sum::<i64>();
                        let mean_sc = sum_w / (w_cnt as i64);
                        #[cfg(feature = "numeric-probe")]
                        super::numeric_probe::log_scores(root_idx, &w_scores[..w_cnt]);
                        pimc_scores[ai] = if cvar_pct > 0 && w_cnt >= 4 {
                            let tail_k = (w_cnt + 3) / 4;
                            w_scores[..w_cnt].sort_unstable_by(|a, b| b.cmp(a));
                            let tail_sum: i64 = w_scores[..tail_k].iter().sum();
                            let tail_sc = tail_sum / (tail_k as i64);
                            ((100 - cvar_pct) * mean_sc + cvar_pct * tail_sc) / 100
                        } else if cvar_pct < 0 && w_cnt >= 4 {
                            let p = -cvar_pct;
                            let tail_k = (w_cnt + 3) / 4;
                            w_scores[..w_cnt].sort_unstable_by(|a, b| a.cmp(b));
                            let tail_sum: i64 = w_scores[..tail_k].iter().sum();
                            let tail_sc = tail_sum / (tail_k as i64);
                            ((100 - p) * mean_sc + p * tail_sc) / 100
                        } else {
                            mean_sc
                        };
                    }
                    for (i, row) in trace.iter_mut().enumerate() {
                        row.ranking = pimc_scores[i];
                    }
                }
                self.rows = trace;

                // Phase 4B: Top-K 2-Ply Non-Clairvoyant Expectimax Rerank
                // Eliminates step-2 Strategy Fusion by enforcing a shared a_2 across all W worlds:
                //   Q_nc2(a_1) = min_{a_2} E_w[ V(a_1, a_2, w) ]
                if cfg.root_pimc_d2_top_k > 0 && eval_k >= 2 && h >= 2 && root_board.garbage_rows > 0 {
                    let mut order: Vec<usize> = (0..eval_k).collect();
                    order.sort_unstable_by_key(|&ai| (pimc_scores[ai], ai));
                    let best_p1 = pimc_scores[order[0]];
                    if best_p1 > -10_000_000 && pimc_scores[order[1]] - best_p1 <= 120 {
                        let d2_k = cfg.root_pimc_d2_top_k.min(eval_k);
                        let mut d2_active: Vec<usize> = Vec::with_capacity(d2_k);
                        for &ai in order.iter().take(d2_k) {
                            if ai == order[0] || pimc_scores[ai] - best_p1 <= 150 {
                                d2_active.push(ai);
                            }
                        }
                        let mut all_valid = d2_active.len() >= 2;
                        let mut d2_prepped: Vec<(usize, FastPlace, Vec<FastPlace>)> =
                            Vec::with_capacity(d2_active.len());
                        if all_valid {
                            for &ai in &d2_active {
                                let fp = self.root_places[candidates[fine_roots[ai].0].0 as usize];
                                let mut b0 = root_board;
                                let o0 = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                                let (lines0, ds0, _) = b0.place_and_sift(o0, fp.norm_i, fp.norm_j);
                                let rem0 = rem_g0.saturating_sub(ds0 as u16);
                                if rem0 == 0 || b0.garbage_rows == 0 {
                                    all_valid = false;
                                    break;
                                }
                                let g_before_spawn = b0.garbage_rows as usize;
                                if !Self::spawn_cheese_from_stream_ex(
                                    &mut b0,
                                    rem0,
                                    lines0,
                                    ds0,
                                    cfg.root_pimc_steady_g4,
                                    cfg.jstris_official_rules,
                                    unspawned_0,
                                    &world_holes[0],
                                ) {
                                    all_valid = false;
                                    break;
                                }
                                let num_new = (b0.garbage_rows as usize).saturating_sub(g_before_spawn);
                                let (held0, qc0) = if hold0.is_some() {
                                    if fp.did_hold {
                                        (cur0, if cur0.is_some() { 1 } else { 0 })
                                    } else {
                                        (hold0, 1.min(q_len))
                                    }
                                } else if fp.did_hold {
                                    (cur0, 2.min(q_len))
                                } else {
                                    (None, 1.min(q_len))
                                };
                                let (c_nh2, c_h2) = if held0.is_some() {
                                    (if qc0 < need_q_len { Some(world_qs[0][qc0]) } else { None }, held0)
                                } else {
                                    (
                                        if qc0 < need_q_len { Some(world_qs[0][qc0]) } else { None },
                                        if qc0 + 1 < need_q_len { Some(world_qs[0][qc0 + 1]) } else { None },
                                    )
                                };
                                self.pgen.generate_for_state(&self.fst, &b0, c_nh2, c_h2, &mut self.tmp_places);
                                if self.tmp_places.is_empty() {
                                    all_valid = false;
                                    break;
                                }
                                // Score all legal step-2 moves with 1-ply eval to pick top 6 (preserving 0ds & ds1)
                                // Skip placements touching or resting on newly spawned rows (0..num_new),
                                // whose hole column varies across sampled worlds.
                                let mut d2_scored: Vec<(FastPlace, i64, u8)> = Vec::with_capacity(self.tmp_places.len());
                                for &fp2 in &self.tmp_places {
                                    if num_new > 0 && (fp2.norm_i as usize) <= num_new {
                                        continue;
                                    }
                                    let mut b2 = b0;
                                    let o2 = &self.fst.shapes[fp2.color_idx as usize].orients[fp2.tf.2 as usize];
                                    let (l2, ds2, _) = b2.place_and_sift(o2, fp2.norm_i, fp2.norm_j);
                                    let r2 = rem0.saturating_sub(ds2 as u16);
                                    if r2 == 0 && b2.rows < 20 {
                                        d2_scored.push((fp2, -15_000_000 + 200 + (b2.rows as i64) * 5, ds2));
                                        continue;
                                    }
                                    if !Self::spawn_cheese_from_stream_ex(
                                        &mut b2,
                                        r2,
                                        l2,
                                        ds2,
                                        cfg.root_pimc_steady_g4,
                                        cfg.jstris_official_rules,
                                        unspawned_0,
                                        &world_holes[0],
                                    ) {
                                        continue;
                                    }
                                    let (nh2, nqc2) = if held0.is_some() {
                                        if fp2.did_hold {
                                            (c_nh2, if c_nh2.is_some() { qc0 + 1 } else { qc0 })
                                        } else {
                                            (held0, qc0 + 1)
                                        }
                                    } else if fp2.did_hold {
                                        (c_nh2, qc0 + 2)
                                    } else {
                                        (None, qc0 + 1)
                                    };
                                    let nqc2 = nqc2.min(need_q_len);
                                    let ih2 = Self::hand_piece(nh2, nqc2, &world_qs[0][..need_q_len]);
                                    let av2 = Self::avail_mask_from_q(nh2, nqc2, &world_qs[0][..need_q_len], world_end_bags[0]);
                                    let sc2 = Self::eval_state(&b2, r2, ih2, av2, cfg);
                                    nodes_evaluated += 1;
                                    d2_scored.push((fp2, sc2, ds2));
                                }
                                if d2_scored.is_empty() {
                                    all_valid = false;
                                    break;
                                }
                                d2_scored.sort_unstable_by_key(|x| x.1);
                                let d2_m = 6usize;
                                let mut picked: Vec<FastPlace> = Vec::with_capacity(d2_m + 1);
                                let mut p_has_0 = false;
                                let mut p_has_1 = false;
                                for &(fp2, _, ds2) in d2_scored.iter().take(d2_m) {
                                    if ds2 == 0 { p_has_0 = true; } else { p_has_1 = true; }
                                    picked.push(fp2);
                                }
                                if !p_has_0 || !p_has_1 {
                                    for &(fp2, _, ds2) in d2_scored.iter().skip(d2_m) {
                                        if !p_has_0 && ds2 == 0 {
                                            picked.push(fp2);
                                            p_has_0 = true;
                                        } else if !p_has_1 && ds2 > 0 {
                                            picked.push(fp2);
                                            p_has_1 = true;
                                        }
                                        if p_has_0 && p_has_1 {
                                            break;
                                        }
                                    }
                                }
                                d2_prepped.push((ai, fp, picked));
                            }
                        }

                        if all_valid {
                            let width_d2 = (width_fine * 3 / 4).clamp(12, 24);
                            let mut d2_mask = vec![false; eval_k];
                            let mut d2_max = i64::MIN;
                            for (ai, fp, picked_a2) in d2_prepped {
                                d2_mask[ai] = true;
                                let mut best_a2_sc = i64::MAX;
                                for fp2 in picked_a2 {
                                    let mut sum_w: i64 = 0;
                                    let mut w_scores = [0i64; WORLD_CAP];
                                    for w in 0..w_cnt {
                                        let w_seed = world_keys[w];
                                        let (w_sc, evals) = self.root_pimc_eval_world(
                                            &root_board,
                                            hold0,
                                            cur0,
                                            q_len,
                                            rem_g0,
                                            unspawned_0,
                                            fp,
                                            Some(fp2),
                                            &world_qs[w][..need_q_len],
                                            &world_bags[w][..need_q_len],
                                            world_end_bags[w],
                                            &world_holes[w],
                                            h,
                                            width_d2,
                                            true,
                                            w_seed,
                                            cfg,
                                        );
                                        nodes_evaluated += evals;
                                        sum_w += w_sc;
                                        w_scores[w] = w_sc;
                                    }
                                    let mean_sc = sum_w / (w_cnt as i64);
                                    let agg_sc = if cvar_pct > 0 && w_cnt >= 4 {
                                        let tail_k = (w_cnt + 3) / 4;
                                        w_scores[..w_cnt].sort_unstable_by(|a, b| b.cmp(a));
                                        let tail_sum: i64 = w_scores[..tail_k].iter().sum();
                                        let tail_sc = tail_sum / (tail_k as i64);
                                        ((100 - cvar_pct) * mean_sc + cvar_pct * tail_sc) / 100
                                    } else if cvar_pct < 0 && w_cnt >= 4 {
                                        let p = -cvar_pct;
                                        let tail_k = (w_cnt + 3) / 4;
                                        w_scores[..w_cnt].sort_unstable_by(|a, b| a.cmp(b));
                                        let tail_sum: i64 = w_scores[..tail_k].iter().sum();
                                        let tail_sc = tail_sum / (tail_k as i64);
                                        ((100 - p) * mean_sc + p * tail_sc) / 100
                                    } else {
                                        mean_sc
                                    };
                                    if agg_sc < best_a2_sc {
                                        best_a2_sc = agg_sc;
                                    }
                                }
                                pimc_scores[ai] = best_a2_sc;
                                if best_a2_sc > d2_max {
                                    d2_max = best_a2_sc;
                                }
                            }
                            for ai in 0..eval_k {
                                if !d2_mask[ai] && pimc_scores[ai] <= d2_max {
                                    pimc_scores[ai] = d2_max + 200;
                                }
                            }
                        }
                    }
                }

                // Phase 4C: 1-Step Observation-Consistent Expectimax Rerank (opt-in `root_pimc_obs_d2_top_k`)
                // Computes E_O[ min_{a_2 in A_2(O)} E_m[ V(a_1, O, a_2, w_m) ] ], preserving exact
                // 1-step legal adaptivity to revealed O = (p_new, h_new) while removing ply-2 clairvoyance.
                if cfg.root_pimc_obs_d2_top_k > 0
                    && cfg.root_pimc_d2_top_k == 0
                    && eval_k >= 2
                    && h >= 2
                    && root_board.garbage_rows > 0
                {
                    let mut order: Vec<usize> = (0..eval_k).collect();
                    order.sort_unstable_by_key(|&ai| (pimc_scores[ai], ai));
                    let best_p1 = pimc_scores[order[0]];
                    if best_p1 > -10_000_000 && pimc_scores[order[1]] - best_p1 <= 120 {
                        let d2_k = cfg.root_pimc_obs_d2_top_k.min(eval_k);
                        let mut obs_active: Vec<usize> = Vec::with_capacity(d2_k);
                        for &ai in order.iter().take(d2_k) {
                            if ai == order[0] || pimc_scores[ai] - best_p1 <= 120 {
                                obs_active.push(ai);
                            }
                        }
                        if obs_active.len() >= 2 {
                            let g_obs = 4usize;
                            let m_in = 4usize;
                            let h_d2 = h.min(8);
                            let width_d2 = 16usize;
                            let d2_m = 5usize;
                            let mut obs_mask = vec![false; eval_k];
                            let mut obs_max = i64::MIN;

                            for &ai in &obs_active {
                                let fp = self.root_places[candidates[fine_roots[ai].0].0 as usize];
                                let mut b_base = root_board;
                                let o0 = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                                let (lines0, ds0, _) = b_base.place_and_sift(o0, fp.norm_i, fp.norm_j);
                                let rem0 = rem_g0.saturating_sub(ds0 as u16);
                                if rem0 == 0 || b_base.rows >= 20 {
                                    continue;
                                }
                                let (held0, qc0) = if hold0.is_some() {
                                    if fp.did_hold {
                                        (cur0, if cur0.is_some() { 1 } else { 0 })
                                    } else {
                                        (hold0, 1.min(q_len))
                                    }
                                } else if fp.did_hold {
                                    (cur0, 2.min(q_len))
                                } else {
                                    (None, 1.min(q_len))
                                };

                                let mut sum_g: i64 = 0;
                                let mut valid_g = 0usize;
                                let mut obs_rng = crn_seed ^ 0xA24BAED4963EE407;

                                for g in 0..g_obs {
                                    // 1. Sample revealed piece p_new (stratified across bag_mask)
                                    let mut bag_o = bag_mask;
                                    let p_new = if bag_n > 0 {
                                        let p = bag_bits[g % bag_n];
                                        bag_o &= !(1u8 << p);
                                        if bag_o == 0 { bag_o = 0x7F; }
                                        p
                                    } else {
                                        Self::draw_from_bag(&mut bag_o, &mut obs_rng)
                                    };

                                    // 2. Sample revealed hole(s) for step-1 refill
                                    let mut obs_holes = [0u16; 48];
                                    let mut prev_h = if b_base.garbage_rows > 0 {
                                        let h0 = (!b_base.data[0] & 0x3FF).trailing_zeros() as u16;
                                        if h0 < 10 { Some(h0) } else { None }
                                    } else {
                                        None
                                    };
                                    let mut b_o = b_base;
                                    let g_before = b_o.garbage_rows as usize;
                                    for k in 0..8 {
                                        let nh = if cfg.jstris_official_rules {
                                            FastBoard::sample_jstris_hole(prev_h, &mut obs_rng)
                                        } else {
                                            obs_rng = obs_rng.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
                                            let off = (((obs_rng >> 32) as u16) % 9) + 1;
                                            (prev_h.unwrap_or(0) + off) % 10
                                        };
                                        prev_h = Some(nh);
                                        obs_holes[k] = nh;
                                    }
                                    if !Self::spawn_cheese_from_stream_ex(
                                        &mut b_o,
                                        rem0,
                                        lines0,
                                        ds0,
                                        cfg.root_pimc_steady_g4,
                                        cfg.jstris_official_rules,
                                        unspawned_0,
                                        &obs_holes,
                                    ) {
                                        sum_g += 5_000_000;
                                        valid_g += 1;
                                        continue;
                                    }
                                    let num_new = (b_o.garbage_rows as usize).saturating_sub(g_before);

                                    // 3. Build observed queue with p_new at index q_len
                                    let mut q_o = [0u8; 64];
                                    let mut bags_o = [0x7Fu8; 64];
                                    for i in 0..q_len {
                                        q_o[i] = q[i];
                                        bags_o[i] = bag_mask;
                                    }
                                    if q_len < need_q_len {
                                        q_o[q_len] = p_new;
                                        bags_o[q_len] = bag_o;
                                    }
                                    let (c_nh2, c_h2) = if held0.is_some() {
                                        (if qc0 < need_q_len { Some(q_o[qc0]) } else { None }, held0)
                                    } else {
                                        (
                                            if qc0 < need_q_len { Some(q_o[qc0]) } else { None },
                                            if qc0 + 1 < need_q_len { Some(q_o[qc0 + 1]) } else { None },
                                        )
                                    };
                                    self.pgen.generate_for_state(&self.fst, &b_o, c_nh2, c_h2, &mut self.tmp_places);
                                    if self.tmp_places.is_empty() {
                                        sum_g += 5_000_000;
                                        valid_g += 1;
                                        continue;
                                    }

                                    // 4. Score legal step-2 moves on exact observed b_o (no bottom-row skipping needed!)
                                    let mut d2_scored: Vec<(FastPlace, i64, u8)> = Vec::with_capacity(self.tmp_places.len());
                                    for &fp2 in &self.tmp_places {
                                        let mut b2 = b_o;
                                        let o2 = &self.fst.shapes[fp2.color_idx as usize].orients[fp2.tf.2 as usize];
                                        let (_l2, ds2, _) = b2.place_and_sift(o2, fp2.norm_i, fp2.norm_j);
                                        if b2.rows >= 20 { continue; }
                                        let r2 = rem0.saturating_sub(ds2 as u16);
                                        if r2 == 0 {
                                            d2_scored.push((fp2, -15_000_000 + 200 + (b2.rows as i64) * 5, ds2));
                                            continue;
                                        }
                                        let (nh2, nqc2) = if held0.is_some() {
                                            if fp2.did_hold { (c_nh2, if c_nh2.is_some() { qc0 + 1 } else { qc0 }) }
                                            else { (held0, qc0 + 1) }
                                        } else if fp2.did_hold { (c_nh2, qc0 + 2) } else { (None, qc0 + 1) };
                                        let nqc2 = nqc2.min(q_len + 1).min(need_q_len);
                                        let ih2 = Self::hand_piece(nh2, nqc2, &q_o[..need_q_len]);
                                        let av2 = Self::avail_mask_from_q(nh2, nqc2, &q_o[..need_q_len], bag_o);
                                        let sc2 = Self::eval_state(&b2, r2, ih2, av2, cfg);
                                        nodes_evaluated += 1;
                                        d2_scored.push((fp2, sc2, ds2));
                                    }
                                    if d2_scored.is_empty() {
                                        sum_g += 5_000_000;
                                        valid_g += 1;
                                        continue;
                                    }
                                    d2_scored.sort_unstable_by_key(|x| x.1);
                                    let mut picked: Vec<FastPlace> = Vec::with_capacity(d2_m + 1);
                                    let (mut p0, mut p1) = (false, false);
                                    for &(fp2, _, ds2) in d2_scored.iter().take(d2_m) {
                                        if ds2 == 0 { p0 = true; } else { p1 = true; }
                                        picked.push(fp2);
                                    }
                                    if !p0 || !p1 {
                                        for &(fp2, _, ds2) in d2_scored.iter().skip(d2_m) {
                                            if !p0 && ds2 == 0 { picked.push(fp2); p0 = true; }
                                            else if !p1 && ds2 > 0 { picked.push(fp2); p1 = true; }
                                            if p0 && p1 { break; }
                                        }
                                    }

                                    // 5. Generate M conditional futures sharing exact prefix O_g = (p_new, obs_holes[..num_new])
                                    let mut cond_qs = [[0u8; 64]; 4];
                                    let mut cond_bags = [[0x7Fu8; 64]; 4];
                                    let mut cond_end_bags = [0x7Fu8; 4];
                                    let mut cond_holes = [[0u16; 48]; 4];
                                    for m in 0..m_in {
                                        cond_qs[m] = q_o;
                                        cond_bags[m] = bags_o;
                                        let mut tb = bag_o;
                                        let mut m_rng = crn_seed
                                            ^ (((g * m_in + m) as u64) + 1).wrapping_mul(0x9E3779B97F4A7C15)
                                            ^ 0xD6E8FEB86659FD93;
                                        for step in (q_len + 1)..need_q_len {
                                            cond_qs[m][step] = Self::draw_from_bag(&mut tb, &mut m_rng);
                                            cond_bags[m][step] = tb;
                                        }
                                        cond_end_bags[m] = tb;
                                        for k in 0..num_new.min(48) {
                                            cond_holes[m][k] = obs_holes[k];
                                        }
                                        let mut th = if num_new > 0 {
                                            Some(obs_holes[num_new - 1])
                                        } else if b_base.garbage_rows > 0 {
                                            let h0 = (!b_base.data[0] & 0x3FF).trailing_zeros() as u16;
                                            if h0 < 10 { Some(h0) } else { None }
                                        } else {
                                            None
                                        };
                                        for k in num_new..48 {
                                            let nh = if cfg.jstris_official_rules {
                                                FastBoard::sample_jstris_hole(th, &mut m_rng)
                                            } else {
                                                m_rng = m_rng.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
                                                let off = (((m_rng >> 32) as u16) % 9) + 1;
                                                (th.unwrap_or(0) + off) % 10
                                            };
                                            th = Some(nh);
                                            cond_holes[m][k] = nh;
                                        }
                                    }

                                    // 6. Choose best a_2(O_g) = argmin_{fp2} Mean_m[ V(a_1, O_g, fp2, w_m) ]
                                    let mut best_a2_sc = i64::MAX;
                                    for fp2 in picked {
                                        let mut sum_m: i64 = 0;
                                        for m in 0..m_in {
                                            let w_seed = crn_seed ^ (((g * m_in + m) as u64) + 1).wrapping_mul(0x9E3779B97F4A7C15);
                                            let (w_sc, evals) = self.root_pimc_eval_world(
                                                &root_board,
                                                hold0,
                                                cur0,
                                                q_len,
                                                rem_g0,
                                                unspawned_0,
                                                fp,
                                                Some(fp2),
                                                &cond_qs[m][..need_q_len],
                                                &cond_bags[m][..need_q_len],
                                                cond_end_bags[m],
                                                &cond_holes[m],
                                                h_d2,
                                                width_d2,
                                                true,
                                                w_seed,
                                                cfg,
                                            );
                                            nodes_evaluated += evals;
                                            sum_m += w_sc;
                                        }
                                        let mean_m = sum_m / (m_in as i64);
                                        if mean_m < best_a2_sc {
                                            best_a2_sc = mean_m;
                                        }
                                    }
                                    sum_g += best_a2_sc;
                                    valid_g += 1;
                                }

                                if valid_g > 0 {
                                    let q_obs_sc = sum_g / (valid_g as i64);
                                    obs_mask[ai] = true;
                                    pimc_scores[ai] = q_obs_sc;
                                    if q_obs_sc > obs_max {
                                        obs_max = q_obs_sc;
                                    }
                                }
                            }

                            if obs_max > i64::MIN {
                                for ai in 0..eval_k {
                                    if !obs_mask[ai] && pimc_scores[ai] <= obs_max {
                                        pimc_scores[ai] = obs_max + 200;
                                    }
                                }
                            }
                        }
                    }
                }

                let min_pimc = pimc_scores.iter().copied().min().unwrap_or(0);
                let shift = best_s1 - min_pimc;
                let pw = cfg.root_pimc_weight_pct.clamp(0, 100);
                // Put reranked roots into a fresh sorted order and place unselected roots after them
                let mut selected_mask = vec![false; candidates.len()];
                let mut reranked_list: Vec<(u16, i64)> = Vec::with_capacity(eval_k);
                for (ai, &(ci, s1_sc)) in fine_roots.iter().enumerate() {
                    selected_mask[ci] = true;
                    let comb = ((100 - pw) * s1_sc + pw * (pimc_scores[ai] + shift)) / 100;
                    reranked_list.push((candidates[ci].0, comb));
                }
                reranked_list.sort_unstable_by_key(|&(idx, r)| (r, idx));
                let mut rest_list: Vec<(u16, i64)> = Vec::with_capacity(candidates.len() - eval_k);
                for (ci, &pair) in candidates.iter().enumerate() {
                    if !selected_mask[ci] {
                        rest_list.push(pair);
                    }
                }
                candidates.clear();
                candidates.extend_from_slice(&reranked_list);
                candidates.extend_from_slice(&rest_list);
            }
        }

        self.last_top.clear();
        self.last_top_leaves.clear();
        for &(root_idx, rating) in candidates.iter().take(10) {
            let fp = self.root_places[root_idx as usize];
            let c = idx_to_color(fp.color_idx as usize).as_char();
            self.last_top
                .push((c, fp.norm_i, fp.norm_j, fp.tf.2 as u8, fp.did_hold, rating));
            if let Some(leaf) = self.cur_beam.iter().find(|n| n.first_idx == root_idx) {
                self.last_top_leaves.push((
                    root_idx,
                    leaf.rem_garbage,
                    leaf.score,
                    leaf.board.rows,
                    leaf.board.garbage_rows,
                ));
            }
        }

        for (root_idx, rating) in candidates {
            let fp = self.root_places[root_idx as usize];
            if let Some(inputs) = self.build_inputs(shtb, &snapshot.matrix, fp) {
                #[cfg(feature = "numeric-probe")]
                super::numeric_probe::chosen(root_idx);
                self.selected = Some(root_idx);
                #[cfg(feature = "numeric-probe")]
                if cfg.reuse>=2 { super::numeric_probe::memo_stats(self.memo.counts); }
                return Some(BeamResult {
                    best_place: fp,
                    inputs,
                    rating,
                    nodes_evaluated,
                });
            }
        }

        None
    }

    #[inline]
    fn eval_core_ex(
        board: &FastBoard,
        rem_g: u16,
        in_hand: Option<u8>,
        avail_mask: u8,
        cfg: &BeamConfig,
        allow_spatial: bool,
    ) -> i64 {
        #[cfg(feature = "zero-profile")]
        if let Some(net) = &cfg.nine {
            if cfg.simulate_cheese_spawn && cfg.suppress_finite_shortcuts {
                return net.continuing(board, rem_g, in_hand, avail_mask);
            }
            return net.evaluate(board, rem_g, in_hand, avail_mask);
        }
        if allow_spatial {
            if let Some(ref sm) = cfg.spatial_model {
                return sm.evaluate_board_with_bag(board, rem_g, in_hand, avail_mask);
            }
        }
        if let Some(ref model) = cfg.value_model {
            let m_sc = model.evaluate_board_with_bag(board, rem_g, in_hand, avail_mask);
            if cfg.value_fast_micro != 0 && m_sc > -9_000_000 && m_sc < 4_000_000 {
                let f_sc = eval_fast_with_bag(board, rem_g, in_hand, avail_mask, &cfg.weights);
                (f_sc * cfg.value_fast_micro) / 10_000 + m_sc
            } else {
                m_sc
            }
        } else if let Some(ref sm) = cfg.spatial_model {
            if let Some(ref sm2) = cfg.spatial_model_2 {
                if allow_spatial {
                    sm.evaluate_board_with_bag_ensemble2(sm2, board, rem_g, in_hand, avail_mask, true)
                } else if cfg.spatial_fast_ew_internal {
                    eval_fast_with_bag(board, rem_g, in_hand, avail_mask, &cfg.weights)
                } else {
                    sm.evaluate_board_with_bag_ensemble2(sm2, board, rem_g, in_hand, avail_mask, false)
                }
            } else if allow_spatial {
                sm.evaluate_board_with_bag(board, rem_g, in_hand, avail_mask)
            } else if cfg.spatial_fast_ew_internal {
                eval_fast_with_bag(board, rem_g, in_hand, avail_mask, &cfg.weights)
            } else if cfg.spatial_no_pe_internal {
                sm.evaluate_linear_board_with_bag_no_pe(board, rem_g, in_hand, avail_mask)
            } else {
                sm.evaluate_linear_board_with_bag(board, rem_g, in_hand, avail_mask)
            }
        } else {
            eval_fast_with_bag(board, rem_g, in_hand, avail_mask, &cfg.weights)
        }
    }

    #[inline]
    fn eval_state_ex(
        board: &FastBoard,
        rem_g: u16,
        in_hand: Option<u8>,
        avail_mask: u8,
        cfg: &BeamConfig,
        allow_spatial: bool,
    ) -> i64 {
        if (cfg.fog_spawn || cfg.root_pimc_opaque_after_d > 0) && board.has_opaque_top_garbage() {
            let g = board.garbage_rows as usize;
            let mut sum: i64 = 0;
            let mut b_tmp = *board;
            for c in 0..10u16 {
                b_tmp.data[g - 1] = EMPTY_ROW | (0x3FF & !(1u16 << c));
                sum += Self::eval_core_ex(&b_tmp, rem_g, in_hand, avail_mask, cfg, allow_spatial);
            }
            return sum / 10;
        }
        Self::eval_core_ex(board, rem_g, in_hand, avail_mask, cfg, allow_spatial)
    }

    #[inline]
    fn eval_state(
        board: &FastBoard,
        rem_g: u16,
        in_hand: Option<u8>,
        avail_mask: u8,
        cfg: &BeamConfig,
    ) -> i64 {
        Self::eval_state_ex(board, rem_g, in_hand, avail_mask, cfg, !cfg.spatial_rerank_only)
    }

    #[inline]
    fn eval_leaf_state(
        board: &FastBoard,
        rem_g: u16,
        in_hand: Option<u8>,
        avail_mask: u8,
        cfg: &BeamConfig,
    ) -> i64 {
        Self::eval_state_ex(board, rem_g, in_hand, avail_mask, cfg, true)
    }

    #[inline]
    fn eval_state_s1(
        board: &FastBoard,
        rem_g: u16,
        in_hand: Option<u8>,
        avail_mask: u8,
        cfg: &BeamConfig,
    ) -> i64 {
        if let Some(ref s1w) = cfg.stage1_weights {
            if cfg.spatial_rerank_only || cfg.spatial_model.is_none() {
                if (cfg.fog_spawn || cfg.root_pimc_opaque_after_d > 0)
                    && board.has_opaque_top_garbage()
                {
                    let g = board.garbage_rows as usize;
                    let mut sum: i64 = 0;
                    let mut b_tmp = *board;
                    for c in 0..10u16 {
                        b_tmp.data[g - 1] = EMPTY_ROW | (0x3FF & !(1u16 << c));
                        sum += eval_fast_with_bag(&b_tmp, rem_g, in_hand, avail_mask, s1w);
                    }
                    return sum / 10;
                }
                return eval_fast_with_bag(board, rem_g, in_hand, avail_mask, s1w);
            }
        }
        let score = Self::eval_state(board, rem_g, in_hand, avail_mask, cfg);
        score + Self::cap_residual(board, cfg.cap_geometry)
    }

    fn cap_residual(board: &FastBoard, geometry: Option<CapGeometry>) -> i64 {
        match geometry {
            None => 0,
            Some(CapGeometry::Vacancies) => Self::cap_vacancies(board),
            Some(CapGeometry::SafeColumns) => {
                let g = board.garbage_rows as usize;
                if g == 0 {
                    return 0;
                }
                // Columns solid in every visible garbage row can accept cap
                // material without directly covering any currently known hole.
                let safe = board.data[..g].iter().fold(0x3ff, |mask, row| mask & row);
                let cap = &board.data[g..board.rows as usize];
                let safe_cells: u32 = cap.iter().take(4).map(|row| (row & safe).count_ones()).sum();
                -25 * i64::from(safe_cells)
            }
        }
    }

    /// For each player row, find the nearest garbage hole it obstructs.
    /// Charge its unfilled cells once, discounted by hole depth. A tuck can
    /// bypass a blocker, so this is a heuristic, not a feasibility bound.
    fn cap_vacancies(board: &FastBoard) -> i64 {
        let g = board.garbage_rows as usize;
        let mut cost = 0;
        for &row in &board.data[g..board.rows as usize] {
            for (depth, &garbage) in board.data[..g].iter().rev().enumerate() {
                if row & !garbage & 0x3ff != 0 {
                    let empty = (!row & 0x3ff).count_ones() as i64;
                    cost += 25 * empty / (1 + depth as i64);
                    break;
                }
            }
        }
        cost
    }

    fn endgame_eval_weights() -> EvalWeights {
        let mut w = EvalWeights::default();
        w.garbage_row = 240;
        w.piece_estimate = 20;
        w.pe_net_mode = true;
        w.stack_cell = 10;
        w.upper_cell = 6;
        w.stack_h_sq = 0;
        w.stack_over2_sq = 4;
        w.max_stack_h_excess = 14;
        w.covered_hole = 90;
        w.hole_row = 24;
        w.blocks_over_hole = 24;
        w.h1_block = 42;
        w.h1_contig_cover = 120;
        w.h1_empty_blocking = 10;
        w.h1_height = 12;
        w.h2_block = 26;
        w.h2_contig_cover = 70;
        w.h2_extra_empty = 6;
        w.h3_block = 14;
        w.h3_extra_empty = 3;
        w.h4_block = 6;
        w.h1_narrow_1 = 16;
        w.h1_narrow_2plus = 24;
        w.h1_fit_scarcity = 6;
        w.h1_unfit_hand = 20;
        w.zero_o_spot_pen = 6;
        w.bag_no_i_chute_pen = 14;
        w.open_h1_bonus = 24;
        w.combo2_bonus = 22;
        w.bumpiness = 4;
        w.sharp_diff = 5;
        w.i_dep = 35;
        w.two_well = 10;
        w.i_dep_multi = 50;
        w.i_dep_chute = 12;
        w.near_full_9_bonus = 18;
        w.near_full_8_bonus = 5;
        w.endgame_cell_taper = 18;
        w.endgame_cell_taper_rem = 5;
        w
    }

    #[inline]
    fn eval_endgame_state(
        board: &FastBoard,
        rem_g: u16,
        in_hand: Option<u8>,
        avail_mask: u8,
        _held: bool,
        _queue: &[u8],
        end_w: &EvalWeights,
        cfg: &BeamConfig,
    ) -> i64 {
        #[cfg(feature = "zero-profile")]
        if let Some(net) = &cfg.nine {
            return net.evaluate_queue(board, rem_g, in_hand, avail_mask, _held, _queue);
        }
        let score = if let Some(ref sm) = cfg.spatial_model {
            if let Some(ref sm2) = cfg.spatial_model_2 {
                let use_mlp = !cfg.spatial_rerank_only && (sm.has_mlp || sm2.has_mlp);
                sm.evaluate_board_with_bag_ensemble2(sm2, board, rem_g, in_hand, avail_mask, use_mlp)
            } else if !cfg.spatial_rerank_only && sm.has_mlp {
                sm.evaluate_board_with_bag(board, rem_g, in_hand, avail_mask)
            } else if cfg.spatial_no_pe_internal || !sm.needs_pe {
                sm.evaluate_linear_board_with_bag_no_pe(board, rem_g, in_hand, avail_mask)
            } else {
                sm.evaluate_linear_board_with_bag(board, rem_g, in_hand, avail_mask)
            }
        } else {
            eval_fast_with_bag(board, rem_g, in_hand, avail_mask, end_w)
        };
        score + Self::cap_residual(board, cfg.cap_geometry)
    }

    fn endgame_world_ds(
        &mut self,
        root_board: &FastBoard,
        hold0: Option<u8>,
        cur0: Option<u8>,
        q_len: usize,
        rem_g0: u16,
        root_fp: FastPlace,
        world_q: &[u8],
        end_bag: u8,
        end_w: &EvalWeights,
        cfg: &BeamConfig,
    ) -> (i64, usize, bool) {
        let target_ds = (rem_g0 as usize).min(9);
        let mut b0 = *root_board;
        let orient0 = &self.fst.shapes[root_fp.color_idx as usize].orients[root_fp.tf.2 as usize];
        let (_, ds0, _) = b0.place_and_sift(orient0, root_fp.norm_i, root_fp.norm_j);
        let rem0 = rem_g0.saturating_sub(ds0 as u16);
        if rem0 == 0 && b0.rows < 20 {
            let res_cells: i64 = (0..b0.rows as usize)
                .map(|r| (b0.data[r] & 0x3FF).count_ones() as i64)
                .sum();
            return (1000 + res_cells * 2, 1, true);
        }
        if b0.rows >= 20 {
            return (1_000_000, 1, false);
        }

        let (held0, qc0) = if hold0.is_some() {
            if root_fp.did_hold {
                (cur0, if cur0.is_some() { 1.min(q_len) } else { 0 })
            } else {
                (hold0, 1.min(q_len))
            }
        } else if root_fp.did_hold {
            (cur0, 2.min(q_len))
        } else {
            (None, 1.min(q_len))
        };

        let in_hand0 = Self::hand_piece(held0, qc0, world_q);
        let avail0 = Self::avail_mask_from_q(held0, qc0, world_q, end_bag);
        let sc0 = 100 + Self::eval_endgame_state(&b0, rem0, in_hand0, avail0, held0.is_some(), &world_q[qc0..], end_w, cfg);

        let ds0_u = (ds0 as usize).min(target_ds);
        let mut buckets: [Vec<BeamNode>; 10] = Default::default();
        buckets[ds0_u].push(BeamNode {
            #[cfg(feature = "numeric-probe")]
            second: 0,
            #[cfg(feature = "route-probe")]
            prefix: [0; 5],
            board: b0,
            held: held0,
            q_cursor: qc0 as u8,
            rem_garbage: rem0,
            nds_used: 0,
            no_g_moves: 1, // stores pieces_used
            first_idx: 0,
            score: sc0,
        });

        let mut evals = 1usize;
        let mut best_win: Option<(u16, i64)> = None; // (pieces_used, res_cells)
        let mut best_rem_g = rem0;
        let mut best_fb_score = sc0;
        let wq_len = world_q.len();
        let scale = 1usize;
        #[cfg(feature = "zero-profile")]
        let scale = scale + usize::from(cfg.nine.as_ref().map_or(false, |n| n.extra_worlds == 2));
        let beam_w = 36usize * scale;
        let sub_w = 20usize * scale;
        let z_limit = 3usize;

        for ds_cur in ds0_u..target_ds {
            let mut bucket = std::mem::take(&mut buckets[ds_cur]);
            if bucket.is_empty() {
                continue;
            }
            bucket.sort_unstable_by_key(|n| (n.score, n.no_g_moves));
            if bucket[0].rem_garbage < best_rem_g
                || (bucket[0].rem_garbage == best_rem_g && bucket[0].score < best_fb_score)
            {
                best_rem_g = bucket[0].rem_garbage;
                best_fb_score = bucket[0].score;
            }

            self.pimc_beam.clear();
            self.pimc_seen.clear();
            for ch in bucket {
                if self.pimc_beam.len() >= beam_w {
                    break;
                }
                if let Some((wp, _)) = best_win {
                    if ch.no_g_moves as u16 >= wp {
                        continue;
                    }
                }
                let key = DedupKey {
                    board: ch.board,
                    held: ch.held,
                    rem_garbage: ch.q_cursor as u16,
                };
                if self.pimc_seen.insert(key) {
                    self.pimc_beam.push(ch);
                }
            }

            let mut best_next_ds_sc = i64::MAX;
            for z_sub in 0..=z_limit {
                if self.pimc_beam.is_empty() {
                    break;
                }
                if z_sub > 0
                    && best_next_ds_sc != i64::MAX
                    && self.pimc_beam[0].score > best_next_ds_sc + 600
                {
                    break;
                }
                self.pimc_next.clear();

                for i in 0..self.pimc_beam.len() {
                    let node = self.pimc_beam[i];
                    if node.rem_garbage == 0 {
                        continue;
                    }
                    let np = (node.no_g_moves as u16) + 1;
                    if let Some((wp, _)) = best_win {
                        if np > wp {
                            continue;
                        }
                    }
                    let qc = node.q_cursor as usize;
                    let (c_nh, c_h) = if node.held.is_some() {
                        let c1 = if qc < wq_len { Some(world_q[qc]) } else { None };
                        (c1, node.held)
                    } else {
                        let c1 = if qc < wq_len { Some(world_q[qc]) } else { None };
                        let c2 = if qc + 1 < wq_len {
                            Some(world_q[qc + 1])
                        } else {
                            None
                        };
                        (c1, c2)
                    };
                    if c_nh.is_none() && c_h.is_none() {
                        continue;
                    }

                    self.pgen
                        .generate_for_state(&self.fst, &node.board, c_nh, c_h, &mut self.roll_places);

                    for &fp in &self.roll_places {
                        let mut b2 = node.board;
                        let orient =
                            &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                        let (_, ds, _) = b2.place_and_sift(orient, fp.norm_i, fp.norm_j);
                        let rem2 = node.rem_garbage.saturating_sub(ds as u16);

                        if rem2 == 0 && b2.rows < 20 {
                            let res_cells: i64 = (0..b2.rows as usize)
                                .map(|r| (b2.data[r] & 0x3FF).count_ones() as i64)
                                .sum();
                            let better = match best_win {
                                None => true,
                                Some((wp, wc)) => (np, res_cells) < (wp, wc),
                            };
                            if better {
                                best_win = Some((np, res_cells));
                            }
                            continue;
                        }
                        if b2.rows >= 20 {
                            continue;
                        }
                        if let Some((wp, _)) = best_win {
                            if np >= wp {
                                continue;
                            }
                        }

                        let (new_held, next_qc) = if node.held.is_some() {
                            if fp.did_hold {
                                (c_nh, if c_nh.is_some() { (qc + 1).min(wq_len) } else { qc })
                            } else {
                                (node.held, (qc + 1).min(wq_len))
                            }
                        } else if fp.did_hold {
                            (c_nh, (qc + 2).min(wq_len))
                        } else {
                            (None, (qc + 1).min(wq_len))
                        };

                        let in_hand2 = Self::hand_piece(new_held, next_qc, world_q);
                        let avail2 = Self::avail_mask_from_q(new_held, next_qc, world_q, end_bag);
                        let sc = (np as i64) * 100
                            + Self::eval_endgame_state(&b2, rem2, in_hand2, avail2, new_held.is_some(), &world_q[next_qc..], end_w, cfg);
                        evals += 1;

                        let out_node = BeamNode {
                            #[cfg(feature = "numeric-probe")]
                            second: 0,
                            #[cfg(feature = "route-probe")]
                            prefix: [0; 5],
                            board: b2,
                            held: new_held,
                            q_cursor: next_qc as u8,
                            rem_garbage: rem2,
                            nds_used: 0,
                            no_g_moves: np as u8,
                            first_idx: 0,
                            score: sc,
                        };
                        if ds > 0 {
                            let nds = (ds_cur + ds as usize).min(target_ds);
                            if sc < best_next_ds_sc {
                                best_next_ds_sc = sc;
                            }
                            buckets[nds].push(out_node);
                        } else if z_sub < z_limit && (np as usize) < wq_len + 1 {
                            self.pimc_next.push(out_node);
                        }
                    }
                }

                if self.pimc_next.is_empty() {
                    self.pimc_beam.clear();
                    break;
                }
                self.pimc_next
                    .sort_unstable_by_key(|n| (n.score, n.no_g_moves));
                self.pimc_beam.clear();
                self.pimc_seen.clear();
                for i in 0..self.pimc_next.len() {
                    if self.pimc_beam.len() >= sub_w {
                        break;
                    }
                    let ch = self.pimc_next[i];
                    let key = DedupKey {
                        board: ch.board,
                        held: ch.held,
                        rem_garbage: ch.q_cursor as u16,
                    };
                    if self.pimc_seen.insert(key) {
                        self.pimc_beam.push(ch);
                    }
                }
            }
        }

        if let Some((wp, res_cells)) = best_win {
            ((wp as i64) * 1000 + res_cells * 2, evals, true)
        } else {
            (
                (wq_len as i64 + 2) * 1000
                    + (best_rem_g as i64) * 250
                    + best_fb_score.clamp(-5000, 100_000),
                evals, false,
            )
        }
    }

    fn solve_endgame_ds(
        &mut self,
        shtb: &ShapeTable,
        snapshot: &Snapshot,
        root_board: &FastBoard,
        rem_g0: u16,
        hold0: Option<u8>,
        q: &[u8],
        bag_mask: u8,
        crn_seed: u64,
        cfg: &BeamConfig,
    ) -> Option<BeamResult> {
        let q_len = q.len();
        let target_ds = (rem_g0 as usize).min(9);
        if target_ds == 0 || self.root_places.is_empty() {
            return None;
        }
        let end_w = Self::endgame_eval_weights();
        let n_roots = self.root_places.len();
        let cur0 = if q_len > 0 { Some(q[0]) } else { None };
        let total_known = q_len + usize::from(hold0.is_some());

        let mut buckets: [Vec<BeamNode>; 10] = Default::default();
        let mut root_best_prog = vec![i64::MAX; n_roots];
        #[cfg(feature = "zero-profile")]
        let layer = std::env::var("NINE_LAYER").ok().filter(|_| cfg.nine.is_some());
        #[cfg(feature = "zero-profile")]
        let mut direct = ((cfg.nine_direct_top3 || layer.is_some()) && cfg.nine.is_some())
            .then(|| vec![i64::MAX; n_roots]);
        let mut root_ds0 = vec![0u8; n_roots];
        let mut best_win: Option<(u16, i64, u16, u16)> = None; // (pieces_used, res_cells, nds, root_idx)
        let mut nodes_evaluated = 0usize;

        for (idx, &fp) in self.root_places.iter().enumerate() {
            let mut b = *root_board;
            let orient = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
            let (lines, ds, _) = b.place_and_sift(orient, fp.norm_i, fp.norm_j);
            root_ds0[idx] = ds;
            let rem_g = rem_g0.saturating_sub(ds as u16);
            if rem_g == 0 && b.rows < 20 {
                let res_cells: i64 = (0..b.rows as usize)
                    .map(|r| (b.data[r] & 0x3FF).count_ones() as i64)
                    .sum();
                let nds0 = lines.saturating_sub(ds) as u16;
                let better = match best_win {
                    None => true,
                    Some((wp, wc, wn, _)) => (1u16, res_cells, nds0) < (wp, wc, wn),
                };
                if better {
                    best_win = Some((1, res_cells, nds0, idx as u16));
                }
                continue;
            }
            if b.rows >= 20 {
                continue;
            }
            let (held, qc) = if hold0.is_some() {
                if fp.did_hold {
                    (cur0, if cur0.is_some() { 1 } else { 0 })
                } else {
                    (hold0, 1.min(q_len))
                }
            } else if fp.did_hold {
                (cur0, 2.min(q_len))
            } else {
                (None, 1.min(q_len))
            };
            let in_hand = Self::hand_piece(held, qc, q);
            let avail = Self::avail_mask_from_q(held, qc, q, bag_mask);
            let sc = 100 + Self::eval_endgame_state(&b, rem_g, in_hand, avail, held.is_some(), &q[qc..], &end_w, cfg);
            nodes_evaluated += 1;
            #[cfg(feature = "zero-profile")]
            if let Some(scores) = &mut direct {
                scores[idx] = sc;
            }
            if sc < root_best_prog[idx] {
                root_best_prog[idx] = sc;
            }
            let ds_u = (ds as usize).min(target_ds);
            buckets[ds_u].push(BeamNode {
                #[cfg(feature = "numeric-probe")]
                second: 0,
                #[cfg(feature = "route-probe")]
                prefix: [0; 5],
                board: b,
                held,
                q_cursor: qc as u8,
                rem_garbage: rem_g,
                nds_used: lines.saturating_sub(ds) as u16,
                no_g_moves: 1,
                first_idx: idx as u16,
                score: sc,
            });
        }

        // Step 1: Exact DS-bucketed BFS over known pieces (hold + previews)
        if best_win.map_or(true, |(wp, _, _, _)| wp > 1) {
            let end_bw = 320usize;
            let end_sub_w = 240usize;
            let per_root_cap = 24usize;
            let z_limit = 4usize;

            for ds_cur in 0..target_ds {
                let mut bucket = std::mem::take(&mut buckets[ds_cur]);
                if bucket.is_empty() {
                    continue;
                }
                bucket.sort_unstable_by_key(|n| (n.score, n.no_g_moves, n.first_idx));

                self.cur_beam.clear();
                self.seen.clear();
                self.root_counts.clear();
                self.root_counts.resize(n_roots, 0);

                for &ch in &bucket {
                    if self.cur_beam.len() >= end_bw {
                        break;
                    }
                    if let Some((wp, _, _, _)) = best_win {
                        if ch.no_g_moves as u16 >= wp {
                            continue;
                        }
                    }
                    if self.root_counts[ch.first_idx as usize] >= per_root_cap {
                        continue;
                    }
                    let key = DedupKey {
                        board: ch.board,
                        held: ch.held,
                        rem_garbage: ch.q_cursor as u16,
                    };
                    if self.seen.insert(key) {
                        self.root_counts[ch.first_idx as usize] += 1;
                        self.cur_beam.push(ch);
                    }
                }
                if self.cur_beam.len() < end_bw {
                    for &ch in &bucket {
                        if self.cur_beam.len() >= end_bw {
                            break;
                        }
                        if let Some((wp, _, _, _)) = best_win {
                            if ch.no_g_moves as u16 >= wp {
                                continue;
                            }
                        }
                        let key = DedupKey {
                            board: ch.board,
                            held: ch.held,
                            rem_garbage: ch.q_cursor as u16,
                        };
                        if self.seen.insert(key) {
                            self.cur_beam.push(ch);
                        }
                    }
                }

                let mut best_next_ds_sc = i64::MAX;
                for z_sub in 0..=z_limit {
                    if self.cur_beam.is_empty() {
                        break;
                    }
                    if z_sub > 0
                        && best_next_ds_sc != i64::MAX
                        && self.cur_beam[0].score > best_next_ds_sc + 700
                    {
                        break;
                    }
                    self.children.clear();

                    for ni in 0..self.cur_beam.len() {
                        let node = self.cur_beam[ni];
                        if node.rem_garbage == 0 {
                            continue;
                        }
                        let np = (node.no_g_moves as u16) + 1;
                        if let Some((wp, _, _, _)) = best_win {
                            if np > wp {
                                continue;
                            }
                        }
                        let qc = node.q_cursor as usize;
                        let (c_nh, c_h) = if node.held.is_some() {
                            let c1 = if qc < q_len { Some(q[qc]) } else { None };
                            (c1, node.held)
                        } else {
                            let c1 = if qc < q_len { Some(q[qc]) } else { None };
                            let c2 = if qc + 1 < q_len { Some(q[qc + 1]) } else { None };
                            (c1, c2)
                        };
                        if c_nh.is_none() && c_h.is_none() {
                            continue;
                        }

                        self.pgen.generate_for_state(
                            &self.fst,
                            &node.board,
                            c_nh,
                            c_h,
                            &mut self.tmp_places,
                        );

                        for &fp in &self.tmp_places {
                            let mut b = node.board;
                            let orient =
                                &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                            let (lines, ds, _) = b.place_and_sift(orient, fp.norm_i, fp.norm_j);
                            let rem_g = node.rem_garbage.saturating_sub(ds as u16);
                            let nds_new = node.nds_used.saturating_add(lines.saturating_sub(ds) as u16);

                            if rem_g == 0 && b.rows < 20 {
                                let res_cells: i64 = (0..b.rows as usize)
                                    .map(|r| (b.data[r] & 0x3FF).count_ones() as i64)
                                    .sum();
                                let better = match best_win {
                                    None => true,
                                    Some((wp, wc, wn, _)) => {
                                        (np, res_cells, nds_new) < (wp, wc, wn)
                                    }
                                };
                                if better {
                                    best_win = Some((np, res_cells, nds_new, node.first_idx));
                                }
                                continue;
                            }
                            if b.rows >= 20 {
                                continue;
                            }
                            if let Some((wp, _, _, _)) = best_win {
                                if np >= wp {
                                    continue;
                                }
                            }

                            let (held, next_qc) = if node.held.is_some() {
                                if fp.did_hold {
                                    (c_nh, if c_nh.is_some() { (qc + 1).min(q_len) } else { qc })
                                } else {
                                    (node.held, (qc + 1).min(q_len))
                                }
                            } else if fp.did_hold {
                                (c_nh, (qc + 2).min(q_len))
                            } else {
                                (None, (qc + 1).min(q_len))
                            };

                            let in_hand = Self::hand_piece(held, next_qc, q);
                            let avail = Self::avail_mask_from_q(held, next_qc, q, bag_mask);
                            let sc = (np as i64) * 100
                                + Self::eval_endgame_state(&b, rem_g, in_hand, avail, held.is_some(), &q[next_qc..], &end_w, cfg);
                            nodes_evaluated += 1;

                            let ri = node.first_idx as usize;
                            if sc < root_best_prog[ri] {
                                root_best_prog[ri] = sc;
                            }

                            let out_node = BeamNode {
                                #[cfg(feature = "numeric-probe")]
                                second: 0,
                                #[cfg(feature = "route-probe")]
                                prefix: [0; 5],
                                board: b,
                                held,
                                q_cursor: next_qc as u8,
                                rem_garbage: rem_g,
                                nds_used: nds_new,
                                no_g_moves: np as u8,
                                first_idx: node.first_idx,
                                score: sc,
                            };
                            if ds > 0 {
                                let nds = (ds_cur + ds as usize).min(target_ds);
                                if sc < best_next_ds_sc {
                                    best_next_ds_sc = sc;
                                }
                                buckets[nds].push(out_node);
                            } else if z_sub < z_limit {
                                self.children.push(out_node);
                            }
                        }
                    }

                    if self.children.is_empty() {
                        self.cur_beam.clear();
                        break;
                    }
                    self.children
                        .sort_unstable_by_key(|n| (n.score, n.no_g_moves, n.first_idx));
                    self.cur_beam.clear();
                    self.seen.clear();
                    for i in 0..self.children.len() {
                        if self.cur_beam.len() >= end_sub_w {
                            break;
                        }
                        let ch = self.children[i];
                        let key = DedupKey {
                            board: ch.board,
                            held: ch.held,
                            rem_garbage: ch.q_cursor as u16,
                        };
                        if self.seen.insert(key) {
                            self.cur_beam.push(ch);
                        }
                    }
                }
            }
        }

        if let Some((wp, res_cells, _, win_ri)) = best_win {
            let fp = self.root_places[win_ri as usize];
            if let Some(inputs) = self.build_inputs(shtb, &snapshot.matrix, fp) {
                #[cfg(feature = "zero-profile")]
                if layer.is_some() {
                    eprintln!("LAYER {}", serde_json::json!({"known":wp,"pick":win_ri}));
                }
                let rating = -30_000_000 + (wp as i64) * 200 + res_cells;
                self.last_top.clear();
                self.last_top_leaves.clear();
                let c = idx_to_color(fp.color_idx as usize).as_char();
                self.last_top
                    .push((c, fp.norm_i, fp.norm_j, fp.tf.2 as u8, fp.did_hold, rating));
                return Some(BeamResult {
                    best_place: fp,
                    inputs,
                    rating,
                    nodes_evaluated,
                });
            }
        }

        #[cfg(feature = "zero-profile")]
        super::zero_profile::stage("ds_worlds", nodes_evaluated);
        // Step 2: Not finishable within known queue -> CRN bag-stratified DS endgame solver
        let mut root_order: Vec<(u16, i64)> = (0..n_roots)
            .filter(|&ri| root_best_prog[ri] != i64::MAX)
            .map(|ri| (ri as u16, root_best_prog[ri]))
            .collect();
        if root_order.is_empty() {
            return None;
        }
        root_order.sort_unstable_by_key(|&(ri, sc)| (sc, ri));

        let mut cand_roots: Vec<u16> = Vec::with_capacity(12);
        let mut has_0ds = false;
        let mut has_ds1 = false;
        for &(ri, _) in root_order.iter().take(10) {
            cand_roots.push(ri);
            if root_ds0[ri as usize] == 0 {
                has_0ds = true;
            } else {
                has_ds1 = true;
            }
        }
        if !has_0ds || !has_ds1 {
            for &(ri, _) in root_order.iter().skip(10) {
                let ds0 = root_ds0[ri as usize];
                if !has_0ds && ds0 == 0 {
                    cand_roots.push(ri);
                    has_0ds = true;
                } else if !has_ds1 && ds0 > 0 {
                    cand_roots.push(ri);
                    has_ds1 = true;
                }
                if has_0ds && has_ds1 {
                    break;
                }
            }
        }

        // Freeze the identical shortlist before changing how a move is selected.
        #[cfg(feature = "zero-profile")]
        let mut log = Vec::new();
        #[cfg(feature = "zero-profile")]
        if let Some(mode) = &layer {
            assert!(matches!(mode.as_str(),"D"|"K"|"M"|"E") && !cfg.nine_direct_top3);
            let raw = direct.as_ref().unwrap();
            for &ri in &cand_roots {
                log.push(serde_json::json!({"id":ri,"direct":raw[ri as usize],
                    "progress":root_best_prog[ri as usize]}));
            }
            if mode == "D" || mode == "K" {
                let mut order = cand_roots.clone();
                let scores = if mode=="D" {raw} else {&root_best_prog};
                order.sort_unstable_by_key(|&ri| (scores[ri as usize],ri));
                for ri in order {
                    let fp = self.root_places[ri as usize];
                    if let Some(inputs) = self.build_inputs(shtb, &snapshot.matrix, fp) {
                        eprintln!("LAYER {}", serde_json::json!({"roots":log,"pick":ri}));
                        return Some(BeamResult {best_place:fp,inputs,
                            rating:scores[ri as usize],nodes_evaluated});
                    }
                }
                panic!("no reachable shortlisted move");
            }
        }
        let eff_mask = if bag_mask == 0 { 0x7F } else { bag_mask };
        let mut bag_bits = [0u8; 7];
        let mut bag_n = 0usize;
        let mut bm = eff_mask;
        while bm != 0 {
            bag_bits[bag_n] = bm.trailing_zeros() as u8;
            bag_n += 1;
            bm &= bm - 1;
        }
        #[cfg(feature = "zero-profile")]
        let crn_seed = crn_seed ^ cfg.nine.as_ref().map_or(0, |n| n.salt);
        let mut shuffle_rng = crn_seed ^ 0xA0761D6478BD642F;
        for i in (1..bag_n).rev() {
            shuffle_rng = shuffle_rng
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            let j = ((shuffle_rng >> 32) as usize) % (i + 1);
            bag_bits.swap(i, j);
        }

        let w_cnt = if bag_n <= 2 { 6 } else { 10 };
        #[cfg(feature = "zero-profile")]
        let w_cnt = w_cnt * (1 + cfg.nine.as_ref().map_or(0, |n| n.extra_worlds));
        assert!(w_cnt <= 30);
        let need_q_len = (rem_g0 as usize + 8).clamp(total_known + 3, 15).min(16);
        #[cfg(feature = "zero-profile")]
        let need_q_len = need_q_len + if layer.as_deref()==Some("E") {5} else {0};
        let mut world_qs = [[0u8; 20]; 30];
        let mut world_end_bags = [0x7Fu8; 30];
        for w in 0..w_cnt {
            for i in 0..q_len {
                world_qs[w][i] = q[i];
            }
            let mut bag = eff_mask;
            let mut w_rng = crn_seed
                ^ ((w as u64) + 1).wrapping_mul(0x9E3779B97F4A7C15)
                ^ 0xBF58476D1CE4E5B9;
            if q_len < need_q_len {
                if bag_n == 2 {
                    let first_i = w % 2;
                    world_qs[w][q_len] = bag_bits[first_i];
                    if q_len + 1 < need_q_len {
                        world_qs[w][q_len + 1] = bag_bits[1 - first_i];
                    }
                    bag = 0x7F;
                    for step in (q_len + 2)..need_q_len {
                        world_qs[w][step] = Self::draw_from_bag(&mut bag, &mut w_rng);
                    }
                } else {
                    let p0 = bag_bits[w % bag_n.max(1)];
                    world_qs[w][q_len] = p0;
                    bag &= !(1u8 << p0);
                    if bag == 0 {
                        bag = 0x7F;
                    }
                    for step in (q_len + 1)..need_q_len {
                        world_qs[w][step] = Self::draw_from_bag(&mut bag, &mut w_rng);
                    }
                }
            }
            world_end_bags[w] = bag;
        }

        let mut scored_roots: Vec<(u16, i64)> = Vec::with_capacity(cand_roots.len());
        #[cfg(feature = "zero-profile")]
        let mean_only = cfg.nine.is_some() && std::env::var_os("NINE_DS_MEAN_ONLY").is_some();
        #[cfg(feature = "zero-profile")]
        let mut trace_scores = (cfg.nine.is_some() && std::env::var_os("NINE_TRACE_ROOTS").is_some())
            .then(|| vec![Vec::new(); n_roots]);
        let mut w_scores = [0i64; 30];
        for &ri in &cand_roots {
            let fp = self.root_places[ri as usize];
            let mut sum_w: i64 = 0;
            let mut finished = 0u32;
            for w in 0..w_cnt {
                let (w_sc, evals, found) = self.endgame_world_ds(
                    root_board,
                    hold0,
                    cur0,
                    q_len,
                    rem_g0,
                    fp,
                    &world_qs[w][..need_q_len],
                    world_end_bags[w],
                    &end_w,
                    cfg,
                );
                nodes_evaluated += evals;
                if found { finished |= 1 << w; }
                w_scores[w] = w_sc;
                sum_w += w_sc;
            }
            #[cfg(feature = "zero-profile")]
            if let Some(scores) = &mut trace_scores {
                scores[ri as usize].extend_from_slice(&w_scores[..w_cnt]);
            }
            #[cfg(feature = "zero-profile")]
            if layer.is_some() {
                let row = &mut log[scored_roots.len()];
                row["scores"] = serde_json::json!(&w_scores[..w_cnt]);
                row["finished"] = serde_json::json!(finished);
            }
            let mean_sc = sum_w / (w_cnt as i64);
            let slice = &mut w_scores[..w_cnt];
            slice.sort_unstable();
            let tail_k = ((w_cnt + 2) / 3).max(1);
            let tail_sum: i64 = slice[(w_cnt - tail_k)..].iter().sum();
            let cvar_sc = tail_sum / (tail_k as i64);
            let comb_sc = (mean_sc * 70 + cvar_sc * 30) / 100;
            #[cfg(feature = "zero-profile")]
            let comb_sc = if mean_only { mean_sc } else { comb_sc };
            scored_roots.push((ri, comb_sc));
        }
        scored_roots.sort_unstable_by_key(|&(ri, sc)| (sc, ri));
        #[cfg(feature = "zero-profile")]
        if let Some(scores) = trace_scores {
            let mut trace = Vec::new();
            for (i, fp) in self.root_places.iter().enumerate() {
                let mut b = *root_board;
                let orient = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                b.place_and_sift(orient, fp.norm_i, fp.norm_j);
                let rows: Vec<_> = (0..20).map(|y| b.row(y) & 1023).collect();
                let score = scored_roots.iter().find(|&&(ri, _)| ri as usize == i);
                trace.push(serde_json::json!({
                    "swap": fp.did_hold, "rows": rows, "progress": root_best_prog[i],
                    "final": score.map(|&(_, sc)| sc), "id": i, "worlds": scores[i]
                }));
            }
            eprintln!("NINE_ROOTS {}", serde_json::json!(trace));
        }

        self.last_top.clear();
        self.last_top_leaves.clear();
        for &(ri, sc) in scored_roots.iter().take(10) {
            let fp = self.root_places[ri as usize];
            let c = idx_to_color(fp.color_idx as usize).as_char();
            self.last_top
                .push((c, fp.norm_i, fp.norm_j, fp.tf.2 as u8, fp.did_hold, -20_000_000 + sc));
        }

        // Preserve the original ranking for diagnostics. Only override a strict
        // direct winner already ranked second or third by the full search.
        #[cfg(feature = "zero-profile")]
        if let Some(scores) = direct.filter(|_| cfg.nine_direct_top3) {
            for j in 1..scored_roots.len().min(3) {
                let id = scored_roots[j].0 as usize;
                if scores.iter().enumerate().all(|(i, &v)| i == id || v > scores[id]) {
                    let fp = self.root_places[id];
                    if let Some(inputs) = self.build_inputs(shtb, &snapshot.matrix, fp) {
                        self.direct_override = true;
                        eprintln!("NINE_DIRECT {} {} {} {}", j + 1, id,
                                  scores[id], scores[scored_roots[0].0 as usize]);
                        return Some(BeamResult {
                            best_place: fp,
                            inputs,
                            rating: -20_000_000 + scored_roots[j].1,
                            nodes_evaluated,
                        });
                    }
                }
            }
        }

        for &(ri, sc) in &scored_roots {
            let fp = self.root_places[ri as usize];
            if let Some(inputs) = self.build_inputs(shtb, &snapshot.matrix, fp) {
                #[cfg(feature = "zero-profile")]
                if layer.is_some() {
                    let queues: Vec<_> = world_qs[..w_cnt].iter().map(|q| &q[..need_q_len]).collect();
                    eprintln!("LAYER {}", serde_json::json!({"roots":log,"pick":ri,
                        "visible":q_len,"queues":queues,"rank":scored_roots}));
                }
                return Some(BeamResult {
                    best_place: fp,
                    inputs,
                    rating: -20_000_000 + sc,
                    nodes_evaluated,
                });
            }
        }

        None
    }

    fn endgame_rollout_crn(
        &mut self,
        board: FastBoard,
        in_hand_opt: Option<u8>,
        rem_g: u16,
        start_bag_mask: u8,
        crn_rng_seed: u64,
        horizon: usize,
        cfg: &BeamConfig,
    ) -> (i64, usize) {
        if rem_g == 0 {
            let res_cells: i64 = (0..board.rows as usize)
                .map(|r| (board.data[r] & 0x3FF).count_ones() as i64)
                .sum();
            return (
                if board.rows < 20 {
                    -20_000_000 + res_cells
                } else {
                    5_000_000
                },
                0,
            );
        }
        let eff_mask = if start_bag_mask == 0 { 0x7F } else { start_bag_mask };
        let mut bag_bits = [0u8; 7];
        let mut bag_n = 0usize;
        let mut bm = eff_mask;
        while bm != 0 {
            bag_bits[bag_n] = bm.trailing_zeros() as u8;
            bag_n += 1;
            bm &= bm - 1;
        }
        let h = horizon.clamp(1, 16);
        let mult = if bag_n <= 2 { 2 } else { 1 };
        let w_cnt = (bag_n.max(1) * mult).min(8);
        let end_beam_w = if rem_g <= 5 { 56usize } else { 40usize };
        let mut evals = 0usize;
        let mut sum_w: i64 = 0;

        for w in 0..w_cnt {
            let mut bag = eff_mask;
            let mut rng = crn_rng_seed
                ^ ((w as u64) + 1).wrapping_mul(0x9E3779B97F4A7C15)
                ^ 0xA24BAED4963EE407;
            let p0 = bag_bits[w % bag_n];
            bag &= !(1u8 << p0);
            if bag == 0 {
                bag = 0x7F;
            }
            let init_hand = match in_hand_opt {
                Some(ih) => ih,
                None => p0,
            };
            let mut wq = [0u8; 16];
            let mut w_bags = [0x7Fu8; 16];
            if in_hand_opt.is_some() {
                wq[0] = p0;
                w_bags[0] = bag;
                for s in 1..h {
                    wq[s] = Self::draw_from_bag(&mut bag, &mut rng);
                    w_bags[s] = bag;
                }
            } else {
                for s in 0..h {
                    wq[s] = Self::draw_from_bag(&mut bag, &mut rng);
                    w_bags[s] = bag;
                }
            }

            self.pimc_beam.clear();
            self.pimc_beam.push(BeamNode {
                #[cfg(feature = "numeric-probe")]
                second: 0,
                #[cfg(feature = "route-probe")]
                prefix: [0; 5],
                board,
                held: Some(init_hand),
                q_cursor: 0,
                rem_garbage: rem_g,
                nds_used: 0,
                no_g_moves: 0,
                first_idx: 0,
                score: 0,
            });
            let mut best_done = i64::MAX;

            for step in 0..h {
                if self.pimc_beam.is_empty() {
                    break;
                }
                let next_p = wq[step];
                let step_bag = w_bags[step];
                self.pimc_next.clear();

                for ni in 0..self.pimc_beam.len() {
                    let node = self.pimc_beam[ni];
                    if node.rem_garbage == 0 {
                        continue;
                    }
                    let cur_h = node.held.unwrap_or(init_hand);
                    self.pgen.generate_for_state(
                        &self.fst,
                        &node.board,
                        Some(cur_h),
                        Some(next_p),
                        &mut self.roll_places,
                    );
                    for &fp in &self.roll_places {
                        let mut b2 = node.board;
                        let orient =
                            &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                        let (lines, ds, _) = b2.place_and_sift(orient, fp.norm_i, fp.norm_j);
                        let rem2 = node.rem_garbage.saturating_sub(ds as u16);
                        let nds_new = node.nds_used.saturating_add(lines.saturating_sub(ds) as u16);
                        if rem2 == 0 && b2.rows < 20 {
                            let res_cells: i64 = (0..b2.rows as usize)
                                .map(|r| (b2.data[r] & 0x3FF).count_ones() as i64)
                                .sum();
                            let done_sc = ((step as i64) + 1) * 200 + res_cells;
                            if done_sc < best_done {
                                best_done = done_sc;
                            }
                            continue;
                        }
                        let new_hand = if fp.color_idx == next_p { cur_h } else { next_p };
                        let sc = Self::eval_state_ex(&b2, rem2, Some(new_hand), step_bag, cfg, false)
                            + (nds_new as i64) * cfg.nds_pen;
                        evals += 1;
                        self.pimc_next.push(BeamNode {
                            #[cfg(feature = "numeric-probe")]
                            second: 0,
                            #[cfg(feature = "route-probe")]
                            prefix: [0; 5],
                            board: b2,
                            held: Some(new_hand),
                            q_cursor: 0,
                            rem_garbage: rem2,
                            nds_used: nds_new,
                            no_g_moves: 0,
                            first_idx: 0,
                            score: sc,
                        });
                    }
                }

                if best_done != i64::MAX {
                    break;
                }
                if self.pimc_next.is_empty() {
                    self.pimc_beam.clear();
                    break;
                }
                self.pimc_next.sort_unstable_by_key(|n| n.score);
                self.pimc_beam.clear();
                self.pimc_seen.clear();
                for ni in 0..self.pimc_next.len() {
                    if self.pimc_beam.len() >= end_beam_w {
                        break;
                    }
                    let ch = self.pimc_next[ni];
                    let key = DedupKey {
                        board: ch.board,
                        held: ch.held,
                        rem_garbage: ch.rem_garbage,
                    };
                    if self.pimc_seen.insert(key) {
                        self.pimc_beam.push(ch);
                    }
                }
            }

            let w_cost = if best_done != i64::MAX {
                best_done
            } else if let Some(top) = self.pimc_beam.first() {
                50_000 + (top.rem_garbage as i64) * 300 + top.score.clamp(-30_000, 30_000)
            } else {
                1_000_000
            };
            sum_w += w_cost;
        }

        (-20_000_000 + (sum_w / (w_cnt as i64)), evals)
    }

    #[inline]
    fn avail_mask_from_q(held: Option<u8>, q_cursor: usize, q: &[u8], bag_mask: u8) -> u8 {
        let start = if held.is_some() { q_cursor } else { q_cursor + 1 };
        if start >= q.len() {
            return bag_mask;
        }
        let end = q.len().min(start + 3);
        let mut m = 0u8;
        for &p in &q[start..end] {
            m |= 1u8 << p;
        }
        if q.len() - start < 2 {
            m |= bag_mask;
        }
        m
    }

    #[inline]
    fn hand_piece(held: Option<u8>, q_cursor: usize, q: &[u8]) -> Option<u8> {
        if held.is_some() {
            held
        } else {
            q.get(q_cursor).copied()
        }
    }

    #[inline]
    fn draw_from_bag(mask: &mut u8, rng: &mut u64) -> u8 {
        if *mask == 0 {
            *mask = 0x7F;
        }
        let cnt = mask.count_ones();
        *rng = rng.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let mut pick = ((*rng >> 32) as u32) % cnt;
        let mut m = *mask;
        while m != 0 {
            let p = m.trailing_zeros() as u8;
            if pick == 0 {
                *mask &= !(1u8 << p);
                if *mask == 0 {
                    *mask = 0x7F;
                }
                return p;
            }
            pick -= 1;
            m &= m - 1;
        }
        0
    }

    fn rollout_greedy_crn(
        &mut self,
        mut board: FastBoard,
        mut in_hand: u8,
        mut rem_g: u16,
        mut ng: u8,
        start_bag_mask: u8,
        crn_rng_seed: u64,
        horizon: usize,
        cfg: &BeamConfig,
    ) -> (i64, usize) {
        let mut bag = if start_bag_mask == 0 { 0x7F } else { start_bag_mask };
        let mut rng = crn_rng_seed;
        if cfg.fog_spawn {
            board.materialize_fog_holes(&mut rng);
        }
        let mut evals = 0usize;

        for step in 0..horizon {
            if rem_g == 0 {
                return (-15_000_000 + (step as i64) * 100 + (board.rows as i64) * 5, evals);
            }
            if cfg.simulate_cheese_spawn || cfg.fog_spawn {
                // handled after step
            } else if cfg.rollout_spawn_g0 && board.garbage_rows == 0 {
                if !board.spawn_cheese_to(rem_g, 4, &mut rng) {
                    return (5_000_000, evals);
                }
            }
            ng = ng.saturating_add(u8::from(board.garbage_rows == 0 && rem_g > 0));
            let ng_bonus = cfg.no_g_credit * (ng as i64);

            let next_p = Self::draw_from_bag(&mut bag, &mut rng);
            self.pgen.generate_for_state(
                &self.fst,
                &board,
                Some(in_hand),
                Some(next_p),
                &mut self.roll_places,
            );
            let mut best_sc = i64::MAX;
            let mut best_state: Option<(FastBoard, u8, u16, u8, u8)> = None;
            for &fp in &self.roll_places {
                let mut b2 = board;
                let orient = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (lines, ds, _) = b2.place_and_sift(orient, fp.norm_i, fp.norm_j);
                let rem2 = rem_g.saturating_sub(ds as u16);
                let new_hand = if fp.color_idx == next_p { in_hand } else { next_p };
                let sc = Self::eval_state(&b2, rem2, Some(new_hand), bag, cfg) - ng_bonus;
                evals += 1;
                if sc < best_sc {
                    best_sc = sc;
                    best_state = Some((b2, new_hand, rem2, lines, ds));
                }
            }
            match best_state {
                Some((mut b2, nh, r2, lines, ds)) => {
                    if r2 > 0 {
                        if cfg.simulate_cheese_spawn || cfg.fog_spawn {
                            let ok = if cfg.jstris_official_rules {
                                b2.spawn_cheese_rows_jstris(r2, lines, ds, &mut rng)
                            } else {
                                b2.spawn_cheese_rows(r2, lines, &mut rng)
                            };
                            if !ok {
                                return (5_000_000, evals);
                            }
                        }
                    } else if b2.rows < 20 {
                        return (
                            -15_000_000 + ((step as i64) + 1) * 100 + (b2.rows as i64) * 5,
                            evals,
                        );
                    }
                    board = b2;
                    in_hand = nh;
                    rem_g = r2;
                }
                None => return (5_000_000, evals),
            }
        }
        (
            Self::eval_leaf_state(&board, rem_g, Some(in_hand), bag, cfg)
                - cfg.no_g_credit * (ng as i64),
            evals,
        )
    }

    fn rollout_7bag(
        &mut self,
        board: FastBoard,
        in_hand: u8,
        rem_g: u16,
        no_g_moves: u8,
        bag_mask: u8,
        crn_seed: u64,
        horizon: usize,
        cfg: &BeamConfig,
    ) -> (i64, usize) {
        if rem_g == 0 {
            return (-15_000_000 + (board.rows as i64) * 5, 0);
        }
        let mut total_best: i64 = 0;
        let mut bag_count: i64 = 0;
        let mut evals: usize = 0;
        let mut mask = bag_mask;
        let samples = cfg.rollout_samples.max(1);
        let ng_next = no_g_moves.saturating_add(u8::from(board.garbage_rows == 0 && rem_g > 0));
        let ng_bonus = cfg.no_g_credit * (ng_next as i64);

        while mask != 0 {
            let next_p = mask.trailing_zeros() as u8;
            mask &= mask - 1;
            let rem_after_p = {
                let r = bag_mask & !(1u8 << next_p);
                if r == 0 { 0x7F } else { r }
            };

            self.pgen.generate_for_state(
                &self.fst,
                &board,
                Some(in_hand),
                Some(next_p),
                &mut self.tmp_places,
            );

            let mut best_for_p = i64::MAX;
            let mut second_for_p = i64::MAX;
            let mut best1: Option<(FastBoard, u8, u16, u8, u8)> = None;
            let mut best2: Option<(FastBoard, u8, u16, u8, u8)> = None;
            for &fp in &self.tmp_places {
                let mut b2 = board;
                let orient = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let (lines, ds, _) = b2.place_and_sift(orient, fp.norm_i, fp.norm_j);
                let rem2 = rem_g.saturating_sub(ds as u16);
                let new_hand = if fp.color_idx == next_p {
                    in_hand
                } else {
                    next_p
                };
                let sc = if horizon == 0 {
                    if rem2 == 0 && b2.rows < 20 {
                        -15_000_000 + (b2.rows as i64) * 5
                    } else {
                        let ok_spawn = if rem2 > 0 && (cfg.simulate_cheese_spawn || cfg.fog_spawn) {
                            let mut spawn_rng = crn_seed
                                ^ (next_p as u64 + 1).wrapping_mul(0x9E3779B97F4A7C15)
                                ^ 0x123456789ABCDEF;
                            if cfg.fog_spawn {
                                b2.materialize_fog_holes(&mut spawn_rng);
                            }
                            if cfg.jstris_official_rules {
                                b2.spawn_cheese_rows_jstris(rem2, lines, ds, &mut spawn_rng)
                            } else {
                                b2.spawn_cheese_rows(rem2, lines, &mut spawn_rng)
                            }
                        } else {
                            true
                        };
                        if !ok_spawn {
                            5_000_000
                        } else {
                            Self::eval_leaf_state(&b2, rem2, Some(new_hand), rem_after_p, cfg)
                                - ng_bonus
                        }
                    }
                } else {
                    Self::eval_state(&b2, rem2, Some(new_hand), rem_after_p, cfg) - ng_bonus
                };
                evals += 1;
                if sc < best_for_p {
                    second_for_p = best_for_p;
                    best2 = best1;
                    best_for_p = sc;
                    if horizon > 0 {
                        best1 = Some((b2, new_hand, rem2, lines, ds));
                    }
                } else if horizon > 0 && sc < second_for_p {
                    second_for_p = sc;
                    best2 = Some((b2, new_hand, rem2, lines, ds));
                }
            }
            if best_for_p == i64::MAX {
                best_for_p = 500_000;
            } else if horizon > 0 {
                let rem_mask = bag_mask & !(1u8 << next_p);
                let mut best_deep = i64::MAX;
                for (b7, h7, r7, lines7, ds7) in best1.into_iter().chain(best2) {
                    let deep_val = if r7 == 0 && b7.rows < 20 {
                        -15_000_000 + (b7.rows as i64) * 5
                    } else {
                        let mut sum_s: i64 = 0;
                        let mut valid_s: i64 = 0;
                        for s in 0..samples {
                            let s_seed = crn_seed
                                ^ (next_p as u64 + 1).wrapping_mul(0x9E3779B97F4A7C15)
                                ^ (s as u64 + 1).wrapping_mul(0xBF58476D1CE4E5B9);
                            let mut b_start = b7;
                            let mut spawn_rng = s_seed ^ 0x123456789ABCDEF;
                            if cfg.fog_spawn {
                                b_start.materialize_fog_holes(&mut spawn_rng);
                            }
                            if cfg.simulate_cheese_spawn || cfg.fog_spawn {
                                let ok = if cfg.jstris_official_rules {
                                    b_start.spawn_cheese_rows_jstris(r7, lines7, ds7, &mut spawn_rng)
                                } else {
                                    b_start.spawn_cheese_rows(r7, lines7, &mut spawn_rng)
                                };
                                if !ok {
                                    sum_s += 5_000_000;
                                    valid_s += 1;
                                    continue;
                                }
                            } else if cfg.rollout_spawn_g0 && b_start.garbage_rows == 0 && r7 > 0 {
                                if !b_start.spawn_cheese_to(r7, 4, &mut spawn_rng) {
                                    sum_s += 5_000_000;
                                    valid_s += 1;
                                    continue;
                                }
                            }
                            let (r_sc, r_ev) = self.rollout_greedy_crn(
                                b_start,
                                h7,
                                r7,
                                ng_next,
                                rem_mask,
                                s_seed,
                                horizon,
                                cfg,
                            );
                            evals += r_ev;
                            sum_s += r_sc;
                            valid_s += 1;
                        }
                        if valid_s > 0 { sum_s / valid_s } else { best_for_p }
                    };
                    if deep_val < best_deep {
                        best_deep = deep_val;
                    }
                }
                if best_deep != i64::MAX {
                    best_for_p = best_deep;
                }
            }
            total_best += best_for_p;
            bag_count += 1;
        }

        if bag_count == 0 {
            (
                Self::eval_leaf_state(&board, rem_g, Some(in_hand), bag_mask, cfg)
                    - cfg.no_g_credit * (no_g_moves as i64),
                evals,
            )
        } else {
            (total_best / bag_count, evals)
        }
    }

    fn pimc_eval_root(
        &mut self,
        seeds: &[BeamNode],
        q: &[u8],
        world_seq: &[u8],
        spawn_seed: u64,
        cfg: &BeamConfig,
    ) -> (i64, usize) {
        self.pimc_beam.clear();
        self.pimc_seen.clear();
        let mut best_done = i64::MAX;
        let mut evals = 0usize;

        for &s in seeds {
            if s.rem_garbage == 0 && s.board.rows < 20 {
                best_done = best_done.min(-15_000_000 + (s.board.rows as i64) * 5);
                continue;
            }
            let hc = Self::hand_piece(s.held, s.q_cursor as usize, q);
            let mut n = s;
            n.held = hc;
            let mut mat_rng = spawn_seed ^ 0x9E3779B97F4A7C15;
            n.board.materialize_fog_holes(&mut mat_rng);
            let key = DedupKey {
                board: n.board,
                held: n.held,
                rem_garbage: n.rem_garbage,
            };
            if self.pimc_seen.insert(key) {
                self.pimc_beam.push(n);
            }
        }
        if best_done != i64::MAX && self.pimc_beam.is_empty() {
            return (best_done, evals);
        }

        let width = cfg.pimc_width.max(4);
        for (step, &cur_p) in world_seq.iter().enumerate() {
            if self.pimc_beam.is_empty() {
                break;
            }
            let mut step_avail = 0u8;
            for &np in &world_seq[(step + 1)..] {
                step_avail |= 1u8 << np;
            }
            if step + 1 >= world_seq.len() {
                step_avail = 0x7F;
            }
            self.pimc_next.clear();
            let step_rng_base =
                spawn_seed ^ ((step as u64) + 1).wrapping_mul(0x517CC1B727220A95);

            for i in 0..self.pimc_beam.len() {
                let mut node = self.pimc_beam[i];
                if node.rem_garbage == 0 {
                    continue;
                }
                if cfg.pimc_spawn
                    && (node.board.garbage_rows == 0
                        || (step == 0 && (node.board.garbage_rows as usize) < 4))
                {
                    let mut r_pre = step_rng_base ^ 0xA5A5A5A5A5A5A5A5;
                    if !node.board.spawn_cheese_to(node.rem_garbage, 4, &mut r_pre) {
                        continue;
                    }
                }
                let ng = node
                    .no_g_moves
                    .saturating_add(u8::from(node.board.garbage_rows == 0 && node.rem_garbage > 0));
                let ng_bonus = cfg.no_g_credit * (ng as i64);

                self.pgen.generate_for_state(
                    &self.fst,
                    &node.board,
                    Some(cur_p),
                    node.held,
                    &mut self.tmp_places,
                );
                for &fp in &self.tmp_places {
                    let mut b2 = node.board;
                    let orient = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                    let (lines, ds, _) = b2.place_and_sift(orient, fp.norm_i, fp.norm_j);
                    let rem2 = node.rem_garbage.saturating_sub(ds as u16);
                    let nds_new = node.nds_used.saturating_add(lines.saturating_sub(ds) as u16);
                    let new_held = if fp.color_idx == cur_p {
                        node.held
                    } else {
                        Some(cur_p)
                    };
                    if cfg.pimc_spawn && rem2 > 0 {
                        let mut r_post = step_rng_base;
                        let ok = if cfg.jstris_official_rules {
                            b2.spawn_cheese_rows_jstris(rem2, lines, ds, &mut r_post)
                        } else {
                            b2.spawn_cheese_rows(rem2, lines, &mut r_post)
                        };
                        if !ok {
                            continue;
                        }
                    }
                    if rem2 == 0 && b2.rows < 20 {
                        let g_sc = -15_000_000 + ((step as i64) + 1) * 100 + (b2.rows as i64) * 5;
                        if g_sc < best_done {
                            best_done = g_sc;
                        }
                    }
                    let sc = Self::eval_state(&b2, rem2, new_held, step_avail, cfg)
                        + (nds_new as i64) * cfg.nds_pen
                        - ng_bonus;
                    evals += 1;
                    self.pimc_next.push(BeamNode {
                        #[cfg(feature = "numeric-probe")]
                        second: 0,
                        #[cfg(feature = "route-probe")]
                        prefix: [0; 5],
                        board: b2,
                        held: new_held,
                        q_cursor: node.q_cursor,
                        rem_garbage: rem2,
                        nds_used: nds_new,
                        no_g_moves: ng,
                        first_idx: node.first_idx,
                        score: sc,
                    });
                }
            }

            if self.pimc_next.is_empty() {
                self.pimc_beam.clear();
                break;
            }
            self.pimc_next.sort_unstable_by_key(|n| n.score);
            self.pimc_beam.clear();
            self.pimc_seen.clear();
            for i in 0..self.pimc_next.len() {
                if self.pimc_beam.len() >= width {
                    break;
                }
                let ch = self.pimc_next[i];
                let key = DedupKey {
                    board: ch.board,
                    held: ch.held,
                    rem_garbage: ch.rem_garbage,
                };
                if self.pimc_seen.insert(key) {
                    self.pimc_beam.push(ch);
                }
            }
        }

        let beam_best = self.pimc_beam.first().map_or(5_000_000, |n| n.score);
        (best_done.min(beam_best), evals)
    }

    #[inline]
    fn spawn_cheese_from_stream_ex(
        b: &mut FastBoard,
        rem_g: u16,
        lines_cleared: u8,
        ds_cleared: u8,
        steady_g4: bool,
        jstris_official: bool,
        unspawned_0: usize,
        holes: &[u16],
    ) -> bool {
        let g = b.garbage_rows as usize;
        let unspawned = (rem_g as usize).saturating_sub(g);
        let num = if jstris_official {
            if lines_cleared == 0 {
                9usize.saturating_sub(g).min(unspawned)
            } else if ds_cleared == 0 {
                0
            } else if g < 3 && unspawned > 0 {
                1
            } else {
                0
            }
        } else {
            let target_g: usize = if steady_g4 || lines_cleared > 0 { 4 } else { 9 };
            target_g.saturating_sub(g).min(unspawned)
        };
        if num == 0 {
            return true;
        }
        let old_rows = b.rows as usize;
        if old_rows + num >= 32 {
            return false;
        }
        let spawned_offset = unspawned_0.saturating_sub(unspawned);
        if spawned_offset + num > holes.len() {
            return false;
        }
        for r in (0..old_rows).rev() {
            b.data[r + num] = b.data[r];
        }
        for k in 0..num {
            let hole = holes[spawned_offset + k];
            let dst_r = num - 1 - k;
            b.data[dst_r] = 0xFC00 | (0x3FF & !(1u16 << hole));
        }
        b.rows = (old_rows + num) as u8;
        #[cfg(feature = "zero-profile")]
        super::zero_profile::increment(4, num as u64);
        b.garbage_rows = (g + num) as u8;
        true
    }

    fn root_pimc_eval_world_ds(
        &mut self,
        root_board: &FastBoard,
        hold0: Option<u8>,
        cur0: Option<u8>,
        q_len: usize,
        rem_g0: u16,
        unspawned_0: usize,
        root_fp: FastPlace,
        world_q: &[u8],
        world_bags: &[u8],
        end_bag: u8,
        world_holes: &[u16],
        horizon: usize,
        width: usize,
        allow_rollout: bool,
        w_seed: u64,
        cfg: &BeamConfig,
    ) -> (i64, usize) {
        let target_ds = (if allow_rollout {
            cfg.root_pimc_ds_target
        } else {
            cfg.root_pimc_ds_target.min(2)
        })
        .clamp(1, 24)
        .min(rem_g0 as usize);

        let mut b0 = *root_board;
        let orient0 = &self.fst.shapes[root_fp.color_idx as usize].orients[root_fp.tf.2 as usize];
        let (lines0, ds0, _) = b0.place_and_sift(orient0, root_fp.norm_i, root_fp.norm_j);
        let rem0 = rem_g0.saturating_sub(ds0 as u16);
        if rem0 == 0 && b0.rows < 20 {
            return (-15_000_000 + 100 + (b0.rows as i64) * 5, 1);
        }
        if rem0 > 0
            && !Self::spawn_cheese_from_stream_ex(
                &mut b0,
                rem0,
                lines0,
                ds0,
                cfg.root_pimc_steady_g4,
                cfg.jstris_official_rules,
                unspawned_0,
                world_holes,
            )
        {
            return (5_000_000, 1);
        }

        let (held0, qc0) = if hold0.is_some() {
            if root_fp.did_hold {
                (cur0, if cur0.is_some() { 1 } else { 0 })
            } else {
                (hold0, 1.min(q_len))
            }
        } else if root_fp.did_hold {
            (cur0, 2.min(q_len))
        } else {
            (None, 1.min(q_len))
        };

        let nds0 = lines0.saturating_sub(ds0) as u16;
        let ng0 = u8::from(root_board.garbage_rows == 0 && rem_g0 > 0);
        let in_hand0 = Self::hand_piece(held0, qc0, world_q);
        let avail0 = Self::avail_mask_from_q(held0, qc0, world_q, end_bag);
        let sc0 = 100
            + (nds0 as i64) * cfg.nds_pen
            + Self::eval_state(&b0, rem0, in_hand0, avail0, cfg)
            - cfg.no_g_credit * (ng0 as i64);

        let ds0_u = (ds0 as usize).min(target_ds);
        let mut buckets: Vec<Vec<BeamNode>> = vec![Vec::new(); target_ds + 1];
        buckets[ds0_u].push(BeamNode {
            #[cfg(feature = "numeric-probe")]
            second: 0,
            #[cfg(feature = "route-probe")]
            prefix: [0; 5],
            board: b0,
            held: held0,
            q_cursor: qc0 as u8,
            rem_garbage: rem0,
            nds_used: nds0,
            no_g_moves: ng0,
            first_idx: 1, // stores pieces_used
            score: sc0,
        });

        let mut evals = 1usize;
        let mut best_done = i64::MAX;
        let mut best_fallback = i64::MAX;
        let mut best_fallback_node: Option<(BeamNode, usize)> = None;
        let width = width.max(4);
        let sub_width = (width * 2 / 3).max(5);
        let wq_len = world_q.len();
        let z_limit = if allow_rollout {
            (horizon / 3).clamp(3, 5)
        } else {
            2
        };
        #[cfg(feature = "numeric-probe")]
        let z_limit = if cfg.ds_extra_setup { 5 } else { z_limit };
        #[cfg(feature = "numeric-probe")]
        let mut partial = [None; 6];
        let max_pieces = wq_len.saturating_sub(1).min(target_ds * 2 + 10).max(3);

        for ds_cur in ds0_u..target_ds {
            let mut bucket = std::mem::take(&mut buckets[ds_cur]);
            if bucket.is_empty() {
                continue;
            }
            bucket.sort_unstable_by_key(|n| (n.score, n.first_idx));
            #[cfg(feature = "numeric-probe")]
            if target_ds == 6 {
                partial[ds_cur] = Some(bucket[0].score);
            }
            let fb = bucket[0].score + ((target_ds - ds_cur) as i64) * 350;
            if fb < best_fallback {
                best_fallback = fb;
                best_fallback_node = Some((bucket[0], ds_cur));
            }
            self.pimc_beam.clear();
            self.pimc_seen.clear();
            if width >= 16 && bucket.len() > width {
                let min_np = bucket.iter().map(|n| n.first_idx).min().unwrap_or(0);
                let mut np_cnt = [0usize; 12];
                let per_np_cap = (width / 3).max(4);
                let strat_cap = (width * 3) / 4;
                for &ch in &bucket {
                    if self.pimc_beam.len() >= strat_cap {
                        break;
                    }
                    let tier = (ch.first_idx.saturating_sub(min_np) as usize).min(11);
                    if np_cnt[tier] >= per_np_cap {
                        continue;
                    }
                    let key = DedupKey {
                        board: ch.board,
                        held: ch.held,
                        rem_garbage: ch.q_cursor as u16,
                    };
                    if self.pimc_seen.insert(key) {
                        np_cnt[tier] += 1;
                        self.pimc_beam.push(ch);
                    }
                }
                for ch in bucket {
                    if self.pimc_beam.len() >= width {
                        break;
                    }
                    let key = DedupKey {
                        board: ch.board,
                        held: ch.held,
                        rem_garbage: ch.q_cursor as u16,
                    };
                    if self.pimc_seen.insert(key) {
                        self.pimc_beam.push(ch);
                    }
                }
            } else {
                for ch in bucket {
                    if self.pimc_beam.len() >= width {
                        break;
                    }
                    let key = DedupKey {
                        board: ch.board,
                        held: ch.held,
                        rem_garbage: ch.q_cursor as u16,
                    };
                    if self.pimc_seen.insert(key) {
                        self.pimc_beam.push(ch);
                    }
                }
            }

            let mut best_next_ds_sc = i64::MAX;
            let eff_z_limit = z_limit;
            for z_sub in 0..=eff_z_limit {
                if self.pimc_beam.is_empty() {
                    break;
                }
                if z_sub > 0
                    && best_next_ds_sc != i64::MAX
                    && self.pimc_beam[0].score > best_next_ds_sc + 550
                {
                    break;
                }
                self.pimc_next.clear();

                for i in 0..self.pimc_beam.len() {
                    let node = self.pimc_beam[i];
                    if node.rem_garbage == 0 {
                        continue;
                    }
                    let qc = node.q_cursor as usize;
                    let (c_nh, c_h) = if node.held.is_some() {
                        let c1 = if qc < wq_len { Some(world_q[qc]) } else { None };
                        (c1, node.held)
                    } else {
                        let c1 = if qc < wq_len { Some(world_q[qc]) } else { None };
                        let c2 = if qc + 1 < wq_len {
                            Some(world_q[qc + 1])
                        } else {
                            None
                        };
                        (c1, c2)
                    };
                    if c_nh.is_none() && c_h.is_none() {
                        continue;
                    }

                    self.pgen
                        .generate_for_state(&self.fst, &node.board, c_nh, c_h, &mut self.tmp_places);

                    let ng = node
                        .no_g_moves
                        .saturating_add(u8::from(node.board.garbage_rows == 0 && node.rem_garbage > 0));
                    let ng_bonus = cfg.no_g_credit * (ng as i64);
                    let np = node.first_idx + 1;

                    for &fp in &self.tmp_places {
                        // A landing entirely above the garbage cannot dig. Even if it
                        // skims ordinary lines, its successor is discarded at this cap.
                        #[cfg(feature = "zero-profile")]
                        if cfg.ds_skip_discarded
                            && (z_sub == eff_z_limit || np as usize >= max_pieces)
                            && fp.norm_i >= i16::from(node.board.garbage_rows)
                        {
                            continue;
                        }
                        let mut b2 = node.board;
                        let orient = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                        let (lines, ds, _) = b2.place_and_sift(orient, fp.norm_i, fp.norm_j);
                        let rem2 = node.rem_garbage.saturating_sub(ds as u16);
                        let nds_new = node.nds_used.saturating_add(lines.saturating_sub(ds) as u16);

                        if rem2 == 0 && b2.rows < 20 {
                            let g_sc = -15_000_000 + (np as i64) * 100 + (b2.rows as i64) * 5;
                            if g_sc < best_done {
                                best_done = g_sc;
                            }
                            continue;
                        }

                        if rem2 > 0
                            && !Self::spawn_cheese_from_stream_ex(
                                &mut b2,
                                rem2,
                                lines,
                                ds,
                                cfg.root_pimc_steady_g4,
                                cfg.jstris_official_rules,
                                unspawned_0,
                                world_holes,
                            )
                        {
                            continue;
                        }

                        let (new_held, next_qc) = if node.held.is_some() {
                            if fp.did_hold {
                                (c_nh, if c_nh.is_some() { (qc + 1).min(wq_len) } else { qc })
                            } else {
                                (node.held, (qc + 1).min(wq_len))
                            }
                        } else if fp.did_hold {
                            (c_nh, (qc + 2).min(wq_len))
                        } else {
                            (None, (qc + 1).min(wq_len))
                        };

                        let in_hand2 = Self::hand_piece(new_held, next_qc, world_q);
                        let avail2 = Self::avail_mask_from_q(new_held, next_qc, world_q, end_bag);
                        #[cfg(feature = "numeric-probe")]
                        if cfg.reuse>=4 && np<=4 {
                            self.memo.observe(b2,in_hand2,avail2);
                        }
                        #[cfg(feature = "numeric-probe")]
                        let value = if matches!(cfg.reuse,2|3) && np<=4 {
                            self.memo.score(b2,rem2,in_hand2,avail2)
                        } else {
                            Self::eval_state(&b2, rem2, in_hand2, avail2, cfg)
                        };
                        #[cfg(not(feature = "numeric-probe"))]
                        let value = Self::eval_state(&b2, rem2, in_hand2, avail2, cfg);
                        let sc = (np as i64) * 100
                            + (nds_new as i64) * cfg.nds_pen
                            + value
                            - ng_bonus;
                        evals += 1;

                        let out_node = BeamNode {
                            #[cfg(feature = "numeric-probe")]
                            second: if cfg.reuse>0 && np==2 {
                                super::numeric_probe::action(&self.fst,fp)
                            } else { node.second },
                            #[cfg(feature = "route-probe")]
                            prefix: {
                                use std::convert::TryFrom;
                                let mut path = node.prefix;
                                if cfg.reuse > 0 && (2..=6).contains(&np) {
                                    let key = super::numeric_probe::action(&self.fst, fp);
                                    path[np as usize - 2] = u16::try_from(key).unwrap();
                                }
                                path
                            },
                            board: b2,
                            held: new_held,
                            q_cursor: next_qc as u8,
                            rem_garbage: rem2,
                            nds_used: nds_new,
                            no_g_moves: ng,
                            first_idx: np,
                            score: sc,
                        };
                        if ds > 0 {
                            let nds = (ds_cur + ds as usize).min(target_ds);
                            if sc < best_next_ds_sc {
                                best_next_ds_sc = sc;
                            }
                            buckets[nds].push(out_node);
                        } else if z_sub < eff_z_limit && (np as usize) < max_pieces {
                            self.pimc_next.push(out_node);
                        }
                    }
                }

                if self.pimc_next.is_empty() {
                    self.pimc_beam.clear();
                    break;
                }
                self.pimc_next.sort_unstable_by_key(|n| (n.score, n.first_idx));
                self.pimc_beam.clear();
                self.pimc_seen.clear();
                for i in 0..self.pimc_next.len() {
                    if self.pimc_beam.len() >= sub_width {
                        break;
                    }
                    let ch = self.pimc_next[i];
                    let key = DedupKey {
                        board: ch.board,
                        held: ch.held,
                        rem_garbage: ch.q_cursor as u16,
                    };
                    if self.pimc_seen.insert(key) {
                        self.pimc_beam.push(ch);
                    }
                }
            }
        }

        if best_done != i64::MAX {
            return (best_done, evals);
        }

        if !buckets[target_ds].is_empty() {
            buckets[target_ds].sort_unstable_by_key(|n| (n.score, n.first_idx));
            #[cfg(feature = "zero-profile")]
            if target_ds == 6 && allow_rollout {
                let best = &buckets[target_ds][0];
                assert_eq!(rem_g0 - best.rem_garbage, 6);
                super::zero_profile::six_exit(best.first_idx as usize);
                #[cfg(feature = "numeric-probe")]
                if cfg.reuse>0 { super::numeric_probe::continuation(best.second); }
                #[cfg(feature = "route-probe")]
                if cfg.reuse > 0 {
                    super::numeric_probe::prefix(best.prefix, best.first_idx);
                }
            }
            if allow_rollout && cfg.rollout_top_k > 0 {
                let check_k = buckets[target_ds].len().min(2);
                let mut best_roll = i64::MAX;
                for li in 0..check_k {
                    let leaf = buckets[target_ds][li];
                    let hc = Self::hand_piece(leaf.held, leaf.q_cursor as usize, world_q);
                    let l_sc = if let Some(in_h) = hc {
                        let bag_idx = if leaf.held.is_some() {
                            (leaf.q_cursor as usize).saturating_sub(1)
                        } else {
                            leaf.q_cursor as usize
                        };
                        let l_bag = if bag_idx < world_bags.len() {
                            world_bags[bag_idx]
                        } else {
                            end_bag
                        };
                        let (r_sc, r_ev) = self.rollout_7bag(
                            leaf.board,
                            in_h,
                            leaf.rem_garbage,
                            leaf.no_g_moves,
                            l_bag,
                            w_seed,
                            0,
                            cfg,
                        );
                        evals += r_ev;
                        (leaf.first_idx as i64) * 100 + (leaf.nds_used as i64) * cfg.nds_pen + r_sc
                    } else {
                        leaf.score
                    };
                    if l_sc < best_roll {
                        best_roll = l_sc;
                    }
                }
                return (best_roll, evals);
            } else if allow_rollout && cfg.spatial_rerank_only && cfg.spatial_model.is_some() {
                self.pimc_seen.clear();
                let mut best_leaf = i64::MAX;
                let mut checked = 0usize;
                for &leaf in buckets[target_ds].iter().take(32) {
                    let key = DedupKey {
                        board: leaf.board,
                        held: leaf.held,
                        rem_garbage: leaf.q_cursor as u16,
                    };
                    if !self.pimc_seen.insert(key) {
                        continue;
                    }
                    let hc = Self::hand_piece(leaf.held, leaf.q_cursor as usize, world_q);
                    let av = Self::avail_mask_from_q(leaf.held, leaf.q_cursor as usize, world_q, end_bag);
                    evals += 1;
                    let leaf_v = Self::eval_leaf_state(&leaf.board, leaf.rem_garbage, hc, av, cfg);
                    let sc = (leaf.first_idx as i64) * 100
                        + (leaf.nds_used as i64) * cfg.nds_pen
                        + leaf_v
                        - cfg.no_g_credit * (leaf.no_g_moves as i64);
                    if sc < best_leaf {
                        best_leaf = sc;
                    }
                    checked += 1;
                    if checked >= 8 {
                        break;
                    }
                }
                // Also evaluate up to 4 fewest-piece unique leaves so low-piece clean lines aren't missed
                let mut np_checked = 0usize;
                let min_np = buckets[target_ds].iter().map(|n| n.first_idx).min().unwrap_or(0);
                for &leaf in &buckets[target_ds] {
                    if leaf.first_idx > min_np + 1 {
                        continue;
                    }
                    let key = DedupKey {
                        board: leaf.board,
                        held: leaf.held,
                        rem_garbage: leaf.q_cursor as u16,
                    };
                    if !self.pimc_seen.insert(key) {
                        continue;
                    }
                    let hc = Self::hand_piece(leaf.held, leaf.q_cursor as usize, world_q);
                    let av = Self::avail_mask_from_q(leaf.held, leaf.q_cursor as usize, world_q, end_bag);
                    evals += 1;
                    let leaf_v = Self::eval_leaf_state(&leaf.board, leaf.rem_garbage, hc, av, cfg);
                    let sc = (leaf.first_idx as i64) * 100
                        + (leaf.nds_used as i64) * cfg.nds_pen
                        + leaf_v
                        - cfg.no_g_credit * (leaf.no_g_moves as i64);
                    if sc < best_leaf {
                        best_leaf = sc;
                    }
                    np_checked += 1;
                    if np_checked >= 4 {
                        break;
                    }
                }
                return (best_leaf, evals);
            }
            return (buckets[target_ds][0].score, evals);
        }

        if let Some((fb_node, fb_ds)) = best_fallback_node {
            if allow_rollout && cfg.spatial_rerank_only && cfg.spatial_model.is_some() {
                let hc = Self::hand_piece(fb_node.held, fb_node.q_cursor as usize, world_q);
                let av = Self::avail_mask_from_q(
                    fb_node.held,
                    fb_node.q_cursor as usize,
                    world_q,
                    end_bag,
                );
                evals += 1;
                let leaf_v =
                    Self::eval_leaf_state(&fb_node.board, fb_node.rem_garbage, hc, av, cfg);
                let sc = (fb_node.first_idx as i64) * 100
                    + (fb_node.nds_used as i64) * cfg.nds_pen
                    + leaf_v
                    - cfg.no_g_credit * (fb_node.no_g_moves as i64)
                    + ((target_ds - fb_ds) as i64) * 450;
                return (sc, evals);
            }
            #[cfg(feature = "numeric-probe")]
            if target_ds == 6 {
                super::numeric_probe::fallback(partial);
            }
            (best_fallback, evals)
        } else {
            (5_000_000, evals)
        }
    }

    fn root_pimc_eval_world(
        &mut self,
        root_board: &FastBoard,
        hold0: Option<u8>,
        cur0: Option<u8>,
        q_len: usize,
        rem_g0: u16,
        unspawned_0: usize,
        root_fp: FastPlace,
        second_fp: Option<FastPlace>,
        world_q: &[u8],
        world_bags: &[u8],
        end_bag: u8,
        world_holes: &[u16],
        horizon: usize,
        width: usize,
        allow_rollout: bool,
        w_seed: u64,
        cfg: &BeamConfig,
    ) -> (i64, usize) {
        if cfg.root_pimc_ds_target > 0 && second_fp.is_none() {
            #[cfg(feature = "zero-profile")]
            if cfg.root_pimc_ds_target == 6 && allow_rollout {
                super::zero_profile::six_call();
            }
            return self.root_pimc_eval_world_ds(
                root_board,
                hold0,
                cur0,
                q_len,
                rem_g0,
                unspawned_0,
                root_fp,
                world_q,
                world_bags,
                end_bag,
                world_holes,
                horizon,
                width,
                allow_rollout,
                w_seed,
                cfg,
            );
        }
        let mut b0 = *root_board;
        let orient0 = &self.fst.shapes[root_fp.color_idx as usize].orients[root_fp.tf.2 as usize];
        let (lines0, ds0, _) = b0.place_and_sift(orient0, root_fp.norm_i, root_fp.norm_j);
        let rem0 = rem_g0.saturating_sub(ds0 as u16);
        if rem0 == 0 && b0.rows < 20 {
            return (-15_000_000 + 100 + (b0.rows as i64) * 5, 1);
        }
        if rem0 > 0
            && !Self::spawn_cheese_from_stream_ex(
                &mut b0,
                rem0,
                lines0,
                ds0,
                cfg.root_pimc_steady_g4,
                cfg.jstris_official_rules,
                unspawned_0,
                world_holes,
            )
        {
            return (5_000_000, 1);
        }

        let (mut held0, mut qc0) = if hold0.is_some() {
            if root_fp.did_hold {
                (cur0, if cur0.is_some() { 1 } else { 0 })
            } else {
                (hold0, 1.min(q_len))
            }
        } else if root_fp.did_hold {
            (cur0, 2.min(q_len))
        } else {
            (None, 1.min(q_len))
        };

        let mut rem_cur = rem0;
        let mut nds_cur = lines0.saturating_sub(ds0) as u16;
        let mut ng_cur = u8::from(root_board.garbage_rows == 0 && rem_g0 > 0);
        let mut start_step = 1usize;

        if let Some(fp2) = second_fp {
            let shape2 = &self.fst.shapes[fp2.color_idx as usize];
            let r2 = fp2.tf.2 as usize;
            if shape2.intersects(&b0, fp2.tf.0, fp2.tf.1, r2)
                || !shape2.intersects(&b0, fp2.tf.0 - 1, fp2.tf.1, r2)
            {
                return (5_000_000, 1);
            }
            let orient2 = &shape2.orients[r2];
            let ng_add = u8::from(b0.garbage_rows == 0 && rem_cur > 0);
            let (lines2, ds2, _) = b0.place_and_sift(orient2, fp2.norm_i, fp2.norm_j);
            rem_cur = rem_cur.saturating_sub(ds2 as u16);
            nds_cur = nds_cur.saturating_add(lines2.saturating_sub(ds2) as u16);
            ng_cur = ng_cur.saturating_add(ng_add);
            if rem_cur == 0 && b0.rows < 20 {
                return (-15_000_000 + 200 + (b0.rows as i64) * 5, 1);
            }
            if rem_cur > 0
                && !Self::spawn_cheese_from_stream_ex(
                    &mut b0,
                    rem_cur,
                    lines2,
                    ds2,
                    cfg.root_pimc_steady_g4,
                    cfg.jstris_official_rules,
                    unspawned_0,
                    world_holes,
                )
            {
                return (5_000_000, 1);
            }
            let wq_len_cur = world_q.len();
            let c_nh2 = if qc0 < wq_len_cur { Some(world_q[qc0]) } else { None };
            let (nh2, nqc2) = if held0.is_some() {
                if fp2.did_hold {
                    (c_nh2, if c_nh2.is_some() { qc0 + 1 } else { qc0 })
                } else {
                    (held0, qc0 + 1)
                }
            } else if fp2.did_hold {
                (c_nh2, qc0 + 2)
            } else {
                (None, qc0 + 1)
            };
            held0 = nh2;
            qc0 = nqc2.min(wq_len_cur);
            start_step = 2;
        }

        let in_hand0 = Self::hand_piece(held0, qc0, world_q);
        let avail0 = Self::avail_mask_from_q(held0, qc0, world_q, end_bag);
        let sc0 = (nds_cur as i64) * cfg.nds_pen
            + Self::eval_state(&b0, rem_cur, in_hand0, avail0, cfg)
            - cfg.no_g_credit * (ng_cur as i64);

        self.pimc_beam.clear();
        self.pimc_beam.push(BeamNode {
            #[cfg(feature = "numeric-probe")]
            second: 0,
            #[cfg(feature = "route-probe")]
            prefix: [0; 5],
            board: b0,
            held: held0,
            q_cursor: qc0 as u8,
            rem_garbage: rem_cur,
            nds_used: nds_cur,
            no_g_moves: ng_cur,
            first_idx: 0,
            score: sc0,
        });

        let mut best_done = i64::MAX;
        let mut evals = 1usize;
        let width = width.max(4);
        let wq_len = world_q.len();

        let exact_bound_sm = if cfg.exact_mlp_bound
            && !cfg.spatial_rerank_only
            && !cfg.fog_spawn
            && cfg.root_pimc_opaque_after_d == 0
        {
            cfg.spatial_model
                .as_ref()
                .and_then(|sm| sm.mlp_residual_exact_bound_cp().map(|r_min_cp| (sm, r_min_cp)))
        } else {
            None
        };

        for step in start_step..=horizon {
            if self.pimc_beam.is_empty() {
                break;
            }
            self.pimc_next.clear();

            if let Some((sm, r_min_cp)) = exact_bound_sm {
                let compute_pe = !sm.fast_ready || sm.needs_pe;
                #[cfg(feature = "bc4-prefix")]
                let skip_v6 = sm.fast_ready && !sm.fast_sparse_active[374..].iter().any(|&v| v)
                    && sm.lin_sparse[374..].iter().all(|&w| w == 0.0);
                let keep_w = if step == horizon && !(allow_rollout && cfg.root_pimc_nc_steps > 0) {
                    1
                } else {
                    width
                };
                self.bound_entries.clear();
                self.bound_act_arena.clear();
                self.bound_dense_arena.clear();
                let mut active_bits = [0u16; SPARSE_DIM];
                let mut dense = [0.0f32; DENSE_DIM];

                for i in 0..self.pimc_beam.len() {
                    let node = self.pimc_beam[i];
                    if node.rem_garbage == 0 {
                        continue;
                    }
                    let qc = node.q_cursor as usize;
                    let (c_nh, c_h) = if node.held.is_some() {
                        let c1 = if qc < wq_len { Some(world_q[qc]) } else { None };
                        (c1, node.held)
                    } else {
                        let c1 = if qc < wq_len { Some(world_q[qc]) } else { None };
                        let c2 = if qc + 1 < wq_len {
                            Some(world_q[qc + 1])
                        } else {
                            None
                        };
                        (c1, c2)
                    };

                    self.pgen
                        .generate_for_state(&self.fst, &node.board, c_nh, c_h, &mut self.tmp_places);

                    let ng = node
                        .no_g_moves
                        .saturating_add(u8::from(node.board.garbage_rows == 0 && node.rem_garbage > 0));
                    let ng_bonus = cfg.no_g_credit * (ng as i64);

                    for &fp in &self.tmp_places {
                        let mut b2 = node.board;
                        let orient = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                        let (lines, ds, _) = b2.place_and_sift(orient, fp.norm_i, fp.norm_j);
                        let rem2 = node.rem_garbage.saturating_sub(ds as u16);
                        let nds_new = node.nds_used.saturating_add(lines.saturating_sub(ds) as u16);

                        if rem2 == 0 && b2.rows < 20 {
                            let g_sc = -15_000_000 + ((step as i64) + 1) * 100 + (b2.rows as i64) * 5;
                            if g_sc < best_done {
                                best_done = g_sc;
                            }
                        }

                        if rem2 > 0 {
                            let spawn_ok = Self::spawn_cheese_from_stream_ex(
                                &mut b2,
                                rem2,
                                lines,
                                ds,
                                cfg.root_pimc_steady_g4,
                                cfg.jstris_official_rules,
                                unspawned_0,
                                world_holes,
                            );
                            if !spawn_ok {
                                continue;
                            }
                        }

                        let (new_held, next_qc) = if node.held.is_some() {
                            if fp.did_hold {
                                (c_nh, if c_nh.is_some() { qc + 1 } else { qc })
                            } else {
                                (node.held, qc + 1)
                            }
                        } else if fp.did_hold {
                            (c_nh, qc + 2)
                        } else {
                            (None, qc + 1)
                        };

                        let in_hand2 = Self::hand_piece(new_held, next_qc, world_q);
                        let avail2 = Self::avail_mask_from_q(new_held, next_qc, world_q, end_bag);
                        let score_bias = (nds_new as i64) * cfg.nds_pen - ng_bonus;
                        let orig_idx = self.bound_entries.len() as u32;

                        // Exact special terminal / topout branches matching SpatialValueModel::evaluate_board_with_bag
                        let col_h = b2.col_heights();
                        let max_h = *col_h.iter().max().unwrap() as i64;
                        let center_max_h = col_h[3..=6].iter().copied().max().unwrap() as i64;
                        let child_node = BeamNode {
                            #[cfg(feature = "numeric-probe")]
                            second: 0,
                            #[cfg(feature = "route-probe")]
                            prefix: [0; 5],
                            board: b2,
                            held: new_held,
                            q_cursor: next_qc as u8,
                            rem_garbage: rem2,
                            nds_used: nds_new,
                            no_g_moves: ng,
                            first_idx: 0,
                            score: 0,
                        };
                        if max_h >= 20 || center_max_h >= 19 {
                            let s = 5_000_000 + max_h * 10_000 + center_max_h * 10_000 + score_bias;
                            self.bound_entries.push(BoundChild {
                                node: child_node,
                                lin_f32: 0.0,
                                lin_lb: s,
                                special_sc: Some(s),
                                score_bias,
                                act_off: 0,
                                n_act: 0,
                                dense_idx: 0,
                                orig_idx,
                            });
                        } else if rem2 == 0 {
                            let s = -10_000_000 + (b2.rows as i64) * 5 + score_bias;
                            self.bound_entries.push(BoundChild {
                                node: child_node,
                                lin_f32: 0.0,
                                lin_lb: s,
                                special_sc: Some(s),
                                score_bias,
                                act_off: 0,
                                n_act: 0,
                                dense_idx: 0,
                                orig_idx,
                            });
                        } else {
                            #[cfg(feature = "bc4-prefix")]
                            let extract = if skip_v6 {
                                super::spatial_val::extract_version::<false>
                            } else {
                                extract_spatial_features_ex
                            };
                            #[cfg(not(feature = "bc4-prefix"))]
                            let extract = extract_spatial_features_ex;
                            let n_act = extract(
                                &b2,
                                rem2,
                                in_hand2,
                                avail2,
                                compute_pe,
                                &mut active_bits,
                                &mut dense,
                            );
                            #[cfg(feature = "numeric-probe")]
                            super::numeric_probe::leaf(sm, &active_bits[..n_act], &dense);
                            let lin = sm.predict_linear_extracted(&active_bits[..n_act], &dense);
                            let lb = if lin.is_finite() {
                                (lin * 100.0).floor() as i64 + r_min_cp + score_bias
                            } else {
                                i64::MIN
                            };
                            let act_off = self.bound_act_arena.len() as u32;
                            self.bound_act_arena.extend_from_slice(&active_bits[..n_act]);
                            let dense_idx = self.bound_dense_arena.len() as u32;
                            self.bound_dense_arena.push(dense);
                            self.bound_entries.push(BoundChild {
                                node: child_node,
                                lin_f32: lin,
                                lin_lb: lb,
                                special_sc: None,
                                score_bias,
                                act_off,
                                n_act: n_act as u16,
                                dense_idx,
                                orig_idx,
                            });
                        }
                    }
                }

                if self.bound_entries.is_empty() {
                    self.pimc_beam.clear();
                    break;
                }

                // Unique secondary index fixes the order. Avoid moving entire
                // boards in the lower-bound sort. Keep the final score sort
                // unchanged: equal scores there affect the chosen move.
                #[cfg(feature = "bc4-prefix")]
                {
                    self.bound_order.clear();
                    self.bound_order.extend(self.bound_entries.iter().map(|e| (e.lin_lb, e.orig_idx)));
                    self.bound_order.sort_unstable();
                }
                #[cfg(not(feature = "bc4-prefix"))]
                self.bound_entries.sort_unstable_by_key(|e| (e.lin_lb, e.orig_idx));
                self.bound_top_keys.clear();
                let mut cutoff = i64::MAX;

                for ei in 0..self.bound_entries.len() {
                    #[cfg(feature = "bc4-prefix")]
                    let ei = self.bound_order[ei].1 as usize;
                    let e = self.bound_entries[ei];
                    if self.bound_top_keys.len() >= keep_w && e.lin_lb > cutoff {
                        // Mathematically guaranteed: all remaining entries have true_score > cutoff,
                        // and we already have `keep_w` distinct DedupKeys with score <= cutoff.
                        break;
                    }
                    let sc = match e.special_sc {
                        Some(s) => s,
                        None => {
                            let a_off = e.act_off as usize;
                            let a_slice = &self.bound_act_arena[a_off..(a_off + e.n_act as usize)];
                            let pred = sm.predict_mlp_with_lin_extracted(
                                a_slice,
                                &self.bound_dense_arena[e.dense_idx as usize],
                                e.lin_f32,
                            );
                            (pred * 100.0).round() as i64 + e.score_bias
                        }
                    };
                    evals += 1;
                    let mut bn = e.node;
                    bn.score = sc;
                    self.pimc_next.push(bn);

                    let key = DedupKey {
                        board: bn.board,
                        held: bn.held,
                        rem_garbage: bn.rem_garbage,
                    };
                    let prev_len = self.bound_top_keys.len();
                    let entry = self.bound_top_keys.entry(key).or_insert(i64::MAX);
                    if sc < *entry {
                        *entry = sc;
                        let cur_len = self.bound_top_keys.len();
                        if cur_len >= keep_w && (prev_len < keep_w || sc < cutoff) {
                            self.bound_cutoff_scratch.clear();
                            self.bound_cutoff_scratch
                                .extend(self.bound_top_keys.values().copied());
                            self.bound_cutoff_scratch.select_nth_unstable(keep_w - 1);
                            cutoff = self.bound_cutoff_scratch[keep_w - 1];
                        }
                    }
                }

                self.pimc_next.sort_unstable_by_key(|n| n.score);
                self.pimc_beam.clear();
                self.pimc_seen.clear();
                for i in 0..self.pimc_next.len() {
                    if self.pimc_beam.len() >= keep_w {
                        break;
                    }
                    let ch = self.pimc_next[i];
                    let key = DedupKey {
                        board: ch.board,
                        held: ch.held,
                        rem_garbage: ch.rem_garbage,
                    };
                    if self.pimc_seen.insert(key) {
                        self.pimc_beam.push(ch);
                    }
                }
                continue;
            }

            for i in 0..self.pimc_beam.len() {
                let node = self.pimc_beam[i];
                if node.rem_garbage == 0 {
                    continue;
                }
                let qc = node.q_cursor as usize;
                let (c_nh, c_h) = if node.held.is_some() {
                    let c1 = if qc < wq_len { Some(world_q[qc]) } else { None };
                    (c1, node.held)
                } else {
                    let c1 = if qc < wq_len { Some(world_q[qc]) } else { None };
                    let c2 = if qc + 1 < wq_len {
                        Some(world_q[qc + 1])
                    } else {
                        None
                    };
                    (c1, c2)
                };

                self.pgen
                    .generate_for_state(&self.fst, &node.board, c_nh, c_h, &mut self.tmp_places);

                let ng = node
                    .no_g_moves
                    .saturating_add(u8::from(node.board.garbage_rows == 0 && node.rem_garbage > 0));
                let ng_bonus = cfg.no_g_credit * (ng as i64);

                for &fp in &self.tmp_places {
                    let mut b2 = node.board;
                    let orient = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                    let (lines, ds, _) = b2.place_and_sift(orient, fp.norm_i, fp.norm_j);
                    let rem2 = node.rem_garbage.saturating_sub(ds as u16);
                    let nds_new = node.nds_used.saturating_add(lines.saturating_sub(ds) as u16);

                    if rem2 == 0 && b2.rows < 20 {
                        let g_sc = -15_000_000 + ((step as i64) + 1) * 100 + (b2.rows as i64) * 5;
                        if g_sc < best_done {
                            best_done = g_sc;
                        }
                    }

                    if rem2 > 0 {
                        let spawn_ok = if cfg.root_pimc_opaque_after_d > 0
                            && step >= cfg.root_pimc_opaque_after_d
                        {
                            b2.spawn_fog_rows(rem2, lines)
                        } else {
                            Self::spawn_cheese_from_stream_ex(
                                &mut b2,
                                rem2,
                                lines,
                                ds,
                                cfg.root_pimc_steady_g4,
                                cfg.jstris_official_rules,
                                unspawned_0,
                                world_holes,
                            )
                        };
                        if !spawn_ok {
                            continue;
                        }
                    }

                    let (new_held, next_qc) = if node.held.is_some() {
                        if fp.did_hold {
                            (c_nh, if c_nh.is_some() { qc + 1 } else { qc })
                        } else {
                            (node.held, qc + 1)
                        }
                    } else if fp.did_hold {
                        (c_nh, qc + 2)
                    } else {
                        (None, qc + 1)
                    };

                    let in_hand2 = Self::hand_piece(new_held, next_qc, world_q);
                    let avail2 = Self::avail_mask_from_q(new_held, next_qc, world_q, end_bag);
                    let sc = (nds_new as i64) * cfg.nds_pen
                        + Self::eval_state(&b2, rem2, in_hand2, avail2, cfg)
                        - ng_bonus;
                    evals += 1;

                    self.pimc_next.push(BeamNode {
                        #[cfg(feature = "numeric-probe")]
                        second: 0,
                        #[cfg(feature = "route-probe")]
                        prefix: [0; 5],
                        board: b2,
                        held: new_held,
                        q_cursor: next_qc as u8,
                        rem_garbage: rem2,
                        nds_used: nds_new,
                        no_g_moves: ng,
                        first_idx: 0,
                        score: sc,
                    });
                }
            }

            if self.pimc_next.is_empty() {
                self.pimc_beam.clear();
                break;
            }
            self.pimc_next.sort_unstable_by_key(|n| n.score);
            self.pimc_beam.clear();
            self.pimc_seen.clear();
            for i in 0..self.pimc_next.len() {
                if self.pimc_beam.len() >= width {
                    break;
                }
                let ch = self.pimc_next[i];
                let key = DedupKey {
                    board: ch.board,
                    held: ch.held,
                    rem_garbage: ch.rem_garbage,
                };
                if self.pimc_seen.insert(key) {
                    self.pimc_beam.push(ch);
                }
            }
        }

        if best_done != i64::MAX {
            return (best_done, evals);
        }
        if self.pimc_beam.is_empty() {
            return (5_000_000, evals);
        }

        if allow_rollout && cfg.root_pimc_nc_steps > 0 {
            let check_k = self.pimc_beam.len().min(2);
            let nc_steps = cfg.root_pimc_nc_steps.min(24);
            let wq_len = world_q.len();
            let mut best_nc = i64::MAX;
            for li in 0..check_k {
                let leaf = self.pimc_beam[li];
                let mut b = leaf.board;
                let mut held = leaf.held;
                let mut qc = leaf.q_cursor as usize;
                let mut rem = leaf.rem_garbage;
                let mut nds = leaf.nds_used;
                let mut ng = leaf.no_g_moves;
                let mut steps_done = 0usize;
                let mut won_sc: Option<i64> = None;
                let mut topped = false;

                for _ in 0..nc_steps {
                    if rem == 0 {
                        won_sc = Some(-15_000_000 + ((horizon + 1 + steps_done) as i64) * 100 + (b.rows as i64) * 5);
                        break;
                    }
                    let (c_nh, c_h) = if held.is_some() {
                        (if qc < wq_len { Some(world_q[qc]) } else { None }, held)
                    } else {
                        (
                            if qc < wq_len { Some(world_q[qc]) } else { None },
                            if qc + 1 < wq_len { Some(world_q[qc + 1]) } else { None },
                        )
                    };
                    if c_nh.is_none() && c_h.is_none() {
                        break;
                    }
                    self.pgen
                        .generate_for_state(&self.fst, &b, c_nh, c_h, &mut self.tmp_places);
                    if self.tmp_places.is_empty() {
                        topped = true;
                        break;
                    }

                    let mut best_step_sc = i64::MAX;
                    let mut best_next: Option<(FastBoard, Option<u8>, usize, u16, u16, u8)> = None;
                    let ng_next = ng.saturating_add(u8::from(b.garbage_rows == 0 && rem > 0));
                    let ng_bonus = cfg.no_g_credit * (ng_next as i64);

                    for &fp in &self.tmp_places {
                        let mut b2 = b;
                        let o = &self.fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                        let (lines, ds, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                        let rem2 = rem.saturating_sub(ds as u16);
                        let nds2 = nds.saturating_add(lines.saturating_sub(ds) as u16);
                        if rem2 == 0 && b2.rows < 20 {
                            let wsc = -15_000_000 + ((horizon + 2 + steps_done) as i64) * 100 + (b2.rows as i64) * 5;
                            if wsc < best_step_sc {
                                best_step_sc = wsc;
                                best_next = Some((b2, held, qc, 0, nds2, ng_next));
                            }
                            continue;
                        }
                        if !Self::spawn_cheese_from_stream_ex(
                            &mut b2,
                            rem2,
                            lines,
                            ds,
                            cfg.root_pimc_steady_g4,
                            cfg.jstris_official_rules,
                            unspawned_0,
                            world_holes,
                        ) {
                            continue;
                        }
                        let (new_held, next_qc) = if held.is_some() {
                            if fp.did_hold {
                                (c_nh, if c_nh.is_some() { (qc + 1).min(wq_len) } else { qc })
                            } else {
                                (held, (qc + 1).min(wq_len))
                            }
                        } else if fp.did_hold {
                            (c_nh, (qc + 2).min(wq_len))
                        } else {
                            (None, (qc + 1).min(wq_len))
                        };
                        let in_h2 = Self::hand_piece(new_held, next_qc, world_q);
                        // Non-clairvoyant: only observe current hand + next 5 pieces window (not full world_q)
                        let win_end = (next_qc + 5).min(wq_len);
                        let av2 = Self::avail_mask_from_q(new_held, next_qc, &world_q[..win_end], end_bag);
                        let sc = (nds2 as i64) * cfg.nds_pen
                            + Self::eval_state(&b2, rem2, in_h2, av2, cfg)
                            - ng_bonus;
                        evals += 1;
                        if sc < best_step_sc {
                            best_step_sc = sc;
                            best_next = Some((b2, new_held, next_qc, rem2, nds2, ng_next));
                        }
                    }

                    if let Some((nb, nh, nqc, nrem, nnds, nng)) = best_next {
                        b = nb;
                        held = nh;
                        qc = nqc;
                        rem = nrem;
                        nds = nnds;
                        ng = nng;
                        steps_done += 1;
                        if rem == 0 {
                            won_sc = Some(-15_000_000 + ((horizon + 1 + steps_done) as i64) * 100 + (b.rows as i64) * 5);
                            break;
                        }
                    } else {
                        topped = true;
                        break;
                    }
                }

                let l_sc = if let Some(wsc) = won_sc {
                    wsc
                } else if topped {
                    5_000_000 - (steps_done as i64) * 1000
                } else {
                    let hc = Self::hand_piece(held, qc, world_q);
                    let win_end = (qc + 5).min(wq_len);
                    let av = Self::avail_mask_from_q(held, qc, &world_q[..win_end], end_bag);
                    evals += 1;
                    (steps_done as i64) * 100
                        + (nds as i64) * cfg.nds_pen
                        + Self::eval_leaf_state(&b, rem, hc, av, cfg)
                        - cfg.no_g_credit * (ng as i64)
                };
                if l_sc < best_nc {
                    best_nc = l_sc;
                }
            }
            return (best_nc, evals);
        }

        if allow_rollout && cfg.rollout_top_k > 0 {
            let check_k = self.pimc_beam.len().min(2);
            let mut best_roll = i64::MAX;
            for li in 0..check_k {
                let leaf = self.pimc_beam[li];
                let hc = Self::hand_piece(leaf.held, leaf.q_cursor as usize, world_q);
                let l_sc = if let Some(in_h) = hc {
                    let bag_idx = if leaf.held.is_some() {
                        (leaf.q_cursor as usize).saturating_sub(1)
                    } else {
                        leaf.q_cursor as usize
                    };
                    let l_bag = if bag_idx < world_bags.len() {
                        world_bags[bag_idx]
                    } else {
                        end_bag
                    };
                    let (r_sc, r_ev) = self.rollout_7bag(
                        leaf.board,
                        in_h,
                        leaf.rem_garbage,
                        leaf.no_g_moves,
                        l_bag,
                        w_seed,
                        0,
                        cfg,
                    );
                    evals += r_ev;
                    (leaf.nds_used as i64) * cfg.nds_pen + r_sc
                } else {
                    leaf.score
                };
                if l_sc < best_roll {
                    best_roll = l_sc;
                }
            }
            (best_roll, evals)
        } else if allow_rollout && cfg.spatial_rerank_only && cfg.spatial_model.is_some() {
            let check_k = self.pimc_beam.len().min(10);
            let mut best_leaf = i64::MAX;
            for li in 0..check_k {
                let leaf = self.pimc_beam[li];
                let hc = Self::hand_piece(leaf.held, leaf.q_cursor as usize, world_q);
                let av = Self::avail_mask_from_q(leaf.held, leaf.q_cursor as usize, world_q, end_bag);
                evals += 1;
                let sc = (leaf.nds_used as i64) * cfg.nds_pen
                    + Self::eval_leaf_state(&leaf.board, leaf.rem_garbage, hc, av, cfg)
                    - cfg.no_g_credit * (leaf.no_g_moves as i64);
                if sc < best_leaf {
                    best_leaf = sc;
                }
            }
            (best_leaf, evals)
        } else {
            (self.pimc_beam[0].score, evals)
        }
    }

    pub fn inputs_for_place(
        &mut self,
        shtb: &ShapeTable,
        matrix: &BasicMatrix,
        fp: FastPlace,
    ) -> Option<Vec<Input>> {
        self.build_inputs(shtb, matrix, fp)
    }

    fn build_inputs(
        &mut self,
        shtb: &ShapeTable,
        matrix: &BasicMatrix,
        fp: FastPlace,
    ) -> Option<Vec<Input>> {
        let color = idx_to_color(fp.color_idx as usize);
        let sr = shtb.shape(color)?;
        let norm = sr.normalize(fp.tf);
        let path = self.ffind.find(matrix, sr, norm).ok()?;
        let mut inputs = Vec::with_capacity(path.len() + 2);
        if fp.did_hold {
            inputs.push(Input::Hold);
        }
        inputs.extend(path);
        inputs.push(Input::HD);
        Some(inputs)
    }
}

#[cfg(all(test, feature = "block-stacker"))]
mod test {
    use super::*;
    use crate::{shape::srs, StackerExt};
    use block_stacker::{Config as BSConfig, Ruleset, Stacker};

    #[test]
    fn official_refill_preserves_hole_order_and_reserve() {
        // After one dig, two rows remain. One row is added, then a
        // non-dig clear adds none, and a blank lock restores nine.
        let mut b = FastBoard::empty();
        b.rows = 2;
        b.garbage_rows = 2;
        b.data[0] = !(1u16 << 2);
        b.data[1] = !(1u16 << 7);
        let holes = [4, 5, 8, 0, 9, 5, 1];
        for (lines, dig, expected) in [(1, 1, 3), (1, 0, 3), (0, 0, 9)] {
            assert!(BeamSearcher::spawn_cheese_from_stream_ex(
                &mut b, 31, lines, dig, false, true, 29, &holes
            ));
            assert_eq!(b.garbage_rows, expected);
        }
        for (i, &hole) in holes.iter().enumerate() {
            assert_eq!(b.data[6 - i], !(1u16 << hole));
        }
        assert_eq!(b.data[7], !(1u16 << 2));
        assert_eq!(b.data[8], !(1u16 << 7));
    }

    #[test]
    fn official_draw_and_stream_agree() {
        for g in 2..=9u8 {
            for seed in 1..=48u64 {
                let mut b = FastBoard::empty();
                b.rows = g;
                b.garbage_rows = g;
                for i in 0..usize::from(g) {
                    b.data[i] = !(1u16 << (i % 10));
                }
                let mut other = b;
                let mut rng = seed;
                let mut prev = 0;
                let mut holes = Vec::new();
                for _ in g..9 {
                    let h = FastBoard::sample_jstris_hole(Some(prev), &mut rng);
                    assert!(h < 10 && h != prev);
                    holes.push(h);
                    prev = h;
                }
                let mut direct = seed;
                assert!(b.spawn_cheese_rows_jstris(32, 0, 0, &mut direct));
                assert!(BeamSearcher::spawn_cheese_from_stream_ex(
                    &mut other, 32, 0, 0, false, true, 32 - usize::from(g), &holes
                ));
                assert!(b == other);
                assert_eq!(b.garbage_rows, 9);
            }
        }
    }

    #[test]
    fn cap_geometry_reads_the_bottom_garbage_hole() {
        let mut board = FastBoard::empty();
        board.rows = 10;
        board.garbage_rows = 9;
        for r in 0..9 {
            board.data[r] |= 0x3ff ^ (1 << (r % 2));
        }
        board.data[9] |= 4;
        assert_eq!(BeamSearcher::cap_vacancies(&board), 0);
        assert_eq!(BeamSearcher::cap_residual(&board, Some(CapGeometry::SafeColumns)), -25);
        board.data[0] = EMPTY_ROW | (0x3ff ^ 4);
        assert_eq!(BeamSearcher::cap_vacancies(&board), 25);
        assert_eq!(BeamSearcher::cap_residual(&board, Some(CapGeometry::SafeColumns)), 0);
    }

    #[test]
    fn test_bag_tracker_matches_7bag_invariants() {
        let mut cfg = BSConfig::default();
        cfg.prng_seed = Some(42);
        cfg.garbage.total_lines = Some(100);
        let mut stacker = Stacker::new(Ruleset::guideline().into(), cfg);
        let mut tracker = BagTracker::new();

        for step in 0..70 {
            let snap = match stacker.snapshot() {
                Some(s) => s,
                None => break,
            };
            let mask = tracker.observe(snap.hold, &snap.queue);
            if step == 0 {
                assert_eq!(mask.count_ones(), 1);
            }
            assert!(mask != 0 && mask <= 0x7F);
            if step % 3 == 0 && stacker.held().is_none() {
                stacker.hold();
            }
            let dir = (step % 7) as i16 - 3;
            for _ in 0..dir.abs() {
                stacker.move_horizontal(if dir > 0 { 1 } else { -1 });
            }
            stacker.hard_drop();
        }
    }

    #[test]
    fn test_beam_search_outputs_valid_inputs() {
        let shtb = srs();
        let mut searcher = BeamSearcher::new(&shtb);
        let mut cfg = BSConfig::default();
        cfg.prng_seed = Some(1);
        cfg.garbage.total_lines = Some(100);
        let mut stacker = Stacker::new(Ruleset::guideline().into(), cfg);
        let mut tracker = BagTracker::new();
        let bcfg = BeamConfig::default();

        for _ in 0..15 {
            let snap = stacker.snapshot().unwrap();
            let garbage_rows = {
                let mut max_g = 0u16;
                let mut any_g = false;
                for ((r, _), cc) in stacker.matrix() {
                    if cc == 'G' {
                        any_g = true;
                        max_g = max_g.max(r + 1);
                    }
                }
                if any_g { max_g } else { 0 }
            };
            let mask = tracker.observe(snap.hold, &snap.queue);
            let ctx = GameContext {
                garbage_rows: Some(garbage_rows),
                remaining_garbage: Some(100),
                next_bag_mask: Some(mask),
            };
            let res = searcher.search(&shtb, &snap, ctx, &bcfg).expect("beam move");
            let mut inputs = res.inputs;
            assert_eq!(inputs.pop(), Some(Input::HD));
            stacker.run(inputs);
            stacker.hard_drop();
        }
    }

    #[test]
    fn test_fog_spawn_bag_det_and_endgame_solver() {
        use crate::ai::fast::OPAQUE_GARBAGE_ROW;
        // Verify FastBoard fog spawn & materialization invariants
        let mut fb = FastBoard::empty();
        assert!(!fb.has_opaque_top_garbage());
        assert!(fb.spawn_fog_rows(20, 0));
        assert_eq!(fb.garbage_rows, 9);
        assert_eq!(fb.rows, 9);
        assert!(fb.has_opaque_top_garbage());
        for r in 0..9 {
            assert_eq!(fb.data[r], OPAQUE_GARBAGE_ROW);
        }
        let mut rng = 12345u64;
        fb.materialize_fog_holes(&mut rng);
        assert!(!fb.has_opaque_top_garbage());
        for r in 0..9 {
            let h = (!fb.data[r] & 0x3FF).trailing_zeros();
            assert!(h < 10);
            assert_eq!((fb.data[r] & 0x3FF).count_ones(), 9);
            if r > 0 {
                let h_below = (!fb.data[r - 1] & 0x3FF).trailing_zeros();
                assert_ne!(h, h_below);
            }
        }

        // Verify BeamSearcher with bag_det_extend + fog_spawn + endgame_solver
        let shtb = srs();
        let mut searcher = BeamSearcher::new(&shtb);
        let mut cfg = BSConfig::default();
        cfg.prng_seed = Some(7);
        cfg.garbage.total_lines = Some(10);
        let mut stacker = Stacker::new(Ruleset::guideline().into(), cfg);
        let mut tracker = BagTracker::new();
        let mut bcfg = BeamConfig::default();
        bcfg.beam_width = 120;
        bcfg.max_per_root = 24;
        bcfg.bag_det_extend = true;
        bcfg.fog_spawn = true;
        bcfg.endgame_solver = true;
        bcfg.rollout_per_root = 2;

        let mut ds_total = 0usize;
        for _ in 0..40 {
            if ds_total >= 10 {
                break;
            }
            let snap = stacker.snapshot().unwrap();
            let g_rows = {
                let mut max_g = 0u16;
                let mut any_g = false;
                for ((r, _), cc) in stacker.matrix() {
                    if cc == 'G' {
                        any_g = true;
                        max_g = max_g.max(r + 1);
                    }
                }
                if any_g { max_g } else { 0 }
            };
            let rem_g = 10usize.saturating_sub(ds_total) as u16;
            let mask = tracker.observe(snap.hold, &snap.queue);
            let ctx = GameContext {
                garbage_rows: Some(g_rows),
                remaining_garbage: Some(rem_g),
                next_bag_mask: Some(mask),
            };
            let res = searcher.search(&shtb, &snap, ctx, &bcfg).expect("beam move");
            let mut inputs = res.inputs;
            assert_eq!(inputs.pop(), Some(Input::HD));
            stacker.run(inputs);
            let (_, ds) = stacker.hard_drop();
            ds_total += ds;
        }
        assert_eq!(ds_total, 10);
    }
}
