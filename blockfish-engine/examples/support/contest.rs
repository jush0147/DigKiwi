//! The same engine and legal observations are used by both evaluators.
use blockfish::{
    ai::{
        fast::FastPlace, kite::Pilot, panel::Panel, BeamConfig, FastAI, GameContext, LandingCache,
        Snapshot, SpatialValueModel,
    },
    Input,
};
#[path = "formal.rs"]
mod formal;
pub struct Player {
    ai: FastAI,
    kite: Pilot,
    control: bool,
}
impl Player {
    pub fn new(arm: &str) -> Self {
        assert!(matches!(arm, "flux" | "kite" | "tilt"));
        let mut cfg = BeamConfig::default();
        formal::configure(&mut cfg);
        let model = if cfg!(test) {
            "../models/spatial_bc4.txt"
        } else {
            "models/spatial_bc4.txt"
        };
        assert_eq!(
            std::fs::read(model).unwrap(),
            include_bytes!("../../../models/spatial_bc4.txt").as_slice()
        );
        let mut net = SpatialValueModel::load_from_file(model).unwrap();
        net.prepare_fast();
        cfg.spatial_model = Some(std::sync::Arc::new(net));
        let mut ai = FastAI::new(cfg);
        ai.set_landing_cache(LandingCache::On);
        ai.set_panel(Some(Panel::Margin));
        Self {
            ai,
            kite: Pilot::new(arm == "tilt"),
            control: arm == "flux",
        }
    }
    pub fn decide(
        &mut self,
        s: &Snapshot,
        ctx: GameContext,
        p: usize,
    ) -> Option<(FastPlace, Vec<Input>, i32, usize)> {
        if self.control {
            let mv = self.ai.search_with_ctx(s, ctx)?;
            Some((
                mv.best_place,
                mv.inputs,
                mv.rating as i32,
                mv.nodes_evaluated,
            ))
        } else {
            self.kite.decide(&mut self.ai, s, ctx, p)
        }
    }
    #[cfg(feature = "split-study")]
    pub fn progress(&mut self, s: &Snapshot, ctx: GameContext) -> f64 {
        self.kite.progress(s, ctx)
    }
}
