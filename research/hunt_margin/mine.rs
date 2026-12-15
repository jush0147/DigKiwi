//! Offline feature collection for fit.py. This program is separate from the Runner.
//! The optional demonstration is used to advance the simulator *after* scoring.
#[path = "../../blockfish-engine/examples/support/formal.rs"]
mod formal;

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, idx_to_color, FastBoard, FastPlaceGen, FastShapeTable},
        panel::Panel,
        spatial_val::{extract_spatial_features_ex, DENSE_DIM, SPARSE_DIM},
        BagTracker, BeamConfig, FastAI, GameContext, LandingCache, SpatialValueModel,
    },
    Input, StackerExt,
};
use serde_json::{json, Value};
use std::{
    env,
    io::{self, BufRead},
    sync::Arc,
};

fn main() {
    let args: Vec<_> = env::args().collect();
    assert!(args.len() == 3, "mine WEIGHTS self|demo|alt");
    let mode = args[2].as_str();
    assert!(matches!(mode, "self" | "demo" | "alt"));
    let mut game = Config::jstris_100l(Some(1234567));
    game.jstris_first_bag = false;
    let mut st = Stacker::new(Ruleset::jstris_180().into(), game);
    let mut bag = BagTracker::new();
    let mut cfg = BeamConfig::default();
    formal::configure(&mut cfg);
    // Collect first-stage beam siblings cheaply. Only the original hunt executable
    // with the full search configuration measures the final score.
    cfg.root_pimc_worlds = 0;
    let mut model = SpatialValueModel::load_from_file(&args[1]).unwrap();
    model.prepare_fast();
    cfg.spatial_model = Some(Arc::new(model));
    let mut ai = FastAI::new(cfg);
    ai.set_landing_cache(LandingCache::On);
    ai.set_panel(Some(Panel::Margin));
    let shapes = FastShapeTable::jstris_180();
    let mut generator = FastPlaceGen::new();
    let mut places = Vec::new();
    let mut remaining = 100;
    let mut training = io::stdin().lock().lines();

    for turn in 0..161 {
        let g = st.garbage_rows();
        if g == remaining {
            return;
        }
        let snap = st.snapshot().unwrap();
        let mask = bag.observe(snap.hold, &snap.queue);
        let mv = ai
            .search_with_ctx(
                &snap,
                GameContext {
                    garbage_rows: Some(g as u16),
                    remaining_garbage: Some(remaining as u16),
                    next_bag_mask: Some(mask),
                },
            )
            .unwrap();

        let top = ai.last_top_candidates();
        let mut features = vec![];
        for (board, hold, rem, bag_mask) in ai.diverse_beam_leaves(top.len()) {
            let mut active = [0; SPARSE_DIM];
            let mut dense = [0.; DENSE_DIM];
            let n = extract_spatial_features_ex(
                &board,
                rem,
                hold,
                bag_mask,
                false,
                &mut active,
                &mut dense,
            );
            features.push(json!([&active[..n], &dense[..]]));
        }
        assert_eq!(features.len(), top.len());
        println!("{}", json!([turn, features, top, g]));

        let mut keys = if mode == "self" {
            mv.inputs
        } else {
            let row: Value = serde_json::from_str(&training.next().unwrap().unwrap()).unwrap();
            assert_eq!(row["t"], turn + 1);
            let action = if mode == "alt" {
                row.get("alternative").unwrap_or(&row["action"])
            } else {
                &row["action"]
            };
            let board = FastBoard::from_basic_matrix(&snap.matrix, g as u16);
            generator.generate_for_state(
                &shapes,
                &board,
                Some(color_to_idx(snap.queue[0]) as u8),
                Some(color_to_idx(snap.hold.unwrap_or(snap.queue[1])) as u8),
                &mut places,
            );
            let place = places
                .iter()
                .find(|p| {
                    json!([
                        idx_to_color(p.color_idx as usize).as_char(),
                        p.norm_i,
                        p.norm_j,
                        p.tf.2 as u8,
                        p.did_hold
                    ]) == *action
                })
                .expect("unreachable training action");
            ai.inputs_for_place(&snap.matrix, *place).unwrap()
        };
        assert_eq!(keys.pop(), Some(Input::HD));
        st.run(keys);
        remaining -= st.hard_drop().1;
    }
    panic!("training rollout did not reach the endgame");
}
