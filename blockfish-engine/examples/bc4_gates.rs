//! Lockstep tournament. Only observations through the current decision
//! enter the rank. No communication from the ranker back to the AI.
#[cfg(feature = "flux")]
compile_error!("build the BC-4 challenge without flux");

#[path = "support/formal.rs"]
mod formal;
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{panel::Panel, zero_profile, BagTracker, BeamConfig, FastAI, GameContext, LandingCache, SpatialValueModel},
    Input, StackerExt,
};
use serde_json::json;
use std::{io::{self, Read}, rc::Rc, sync::Arc};

const GATES: &[(usize, usize)] = &[(0, 24), (6, 12), (14, 6), (30, 3), (56, 2), (88, 1)];

struct Game {
    index: usize,
    st: Stacker,
    tracker: BagTracker,
    dug: usize,
    turn: usize,
    rank: i64,
}

impl Game {
    fn step(&mut self, ai: &mut FastAI) {
        let snap = self.st.snapshot().unwrap();
        assert_eq!(snap.queue.len(), 6);
        let mask = self.tracker.observe(snap.hold, &snap.queue);
        let context = GameContext {
            garbage_rows: Some(self.st.garbage_rows() as u16),
            remaining_garbage: Some((100 - self.dug) as u16),
            next_bag_mask: Some(mask),
        };
        let mv = ai.search_with_ctx(&snap, context).unwrap();
        let (panel, _) = ai.last_panel();
        let world = panel.iter().map(|p| p.ranking).min().unwrap_or(mv.rating);
        // World cost already includes remaining garbage. A small progress
        // term limits the influence of optimistic hypothetical continuations.
        self.rank = world - 35 * self.dug as i64;
        let mut keys = mv.inputs;
        assert_eq!(keys.pop(), Some(Input::HD));
        println!("{}", json!([self.index, self.turn, self.dug, world, mv.rating,
                              mv.nodes_evaluated, format!("{:?}", keys)]));
        self.st.run(keys);
        let dug = self.st.hard_drop().1;
        assert!(dug <= 1 && !self.st.is_top_out());
        self.dug += dug;
        self.turn += 1;
    }
}

fn main() {
    let mut text = String::new();
    io::stdin().read_to_string(&mut text).unwrap();
    let seeds: Vec<u64> = serde_json::from_str(&text).unwrap();
    assert_eq!(seeds.len(), 64);
    let rules = Rc::new(Ruleset::jstris_180());
    let mut cfg = BeamConfig::default();
    formal::configure(&mut cfg);
    let mut model = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
    model.prepare_fast();
    cfg.spatial_model = Some(Arc::new(model));
    let mut ai = FastAI::new(cfg);
    ai.set_landing_cache(LandingCache::On);
    ai.set_panel(Some(Panel::Margin));
    let mut games: Vec<_> = seeds.into_iter().enumerate().map(|(index, seed)| {
        let mut cfg = Config::jstris_100l(Some(seed));
        cfg.jstris_first_bag = false;
        Game {
            index,
            st: Stacker::new(rules.clone(), cfg),
            tracker: BagTracker::new(),
            dug: 0,
            turn: 0,
            rank: 0,
        }
    }).collect();
    for &(turn, keep) in GATES {
        let start = zero_profile::cpu_us();
        for g in &mut games {
            while g.turn <= turn {
                g.step(&mut ai);
            }
        }
        games.sort_by_key(|g| (g.rank, g.index));
        let order: Vec<_> = games.iter().map(|g| g.index).collect();
        println!("{}", json!({"gate":turn, "order":order, "keep":keep,
                              "cpu_us":zero_profile::cpu_us()-start}));
        games.truncate(keep);
    }
}
