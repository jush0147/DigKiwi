//! Fixed-work, paired BC-4 inference experiment. Hidden streams stay in Stacker.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace},
        search_profile::{cpu_ns, measure, trace_roots},
        BeamResult, Snapshot,
    },
    ai::{BeamConfig, FastAI, GameContext, SpatialValueModel},
    Input, StackerExt,
};
use serde_json::{json, Value};
use std::{sync::Arc, time::Instant};

fn fp(f: &FastPlace) -> Value {
    json!([
        f.color_idx,
        f.tf.0,
        f.tf.1,
        f.tf.2 as u8,
        f.norm_i,
        f.norm_j,
        f.did_hold
    ])
}
fn see(mask: &mut u8, p: usize) {
    assert_ne!(*mask & (1 << p), 0);
    *mask ^= 1 << p;
    if *mask == 0 {
        *mask = 127;
    }
}
#[derive(Clone)]
struct Game {
    st: Stacker,
    r: usize,
    n: usize,
    mask: u8,
}
impl Game {
    fn new(seed: u64) -> Self {
        let mut cfg = Config::jstris_100l(Some(seed));
        cfg.jstris_first_bag = false;
        let st = Stacker::new(Ruleset::jstris_180().into(), cfg);
        let mut mask = 127;
        for &c in &st.snapshot().unwrap().queue {
            see(&mut mask, color_to_idx(c));
        }
        Self {
            st,
            r: 100,
            n: 0,
            mask,
        }
    }
    fn public(&self) -> Value {
        let s = self.st.snapshot().unwrap();
        let g = self.st.garbage_rows();
        let b = FastBoard::from_basic_matrix(&s.matrix, g as u16);
        let rows: Vec<_> = b.data[..b.rows as usize].iter().map(|v| v & 1023).collect();
        json!({"n":self.n,"r":self.r,"g":g,"rows":rows,
            "h":s.hold.map(color_to_idx),"mask":self.mask,
            "q":s.queue.iter().copied().map(color_to_idx).collect::<Vec<_>>(),
            "deadline":self.st.deadline().iter().any(|&x|x!=' ')})
    }
    fn query(
        &self,
        ai: &mut FastAI,
        s: &Snapshot,
        after: bool,
        report: bool,
        calls: &mut Vec<Value>,
    ) -> Option<BeamResult> {
        let ctx = GameContext {
            garbage_rows: Some(self.st.garbage_rows() as u16),
            remaining_garbage: Some(self.r as u16),
            next_bag_mask: Some(self.mask),
        };
        let mut run = || {
            if after {
                ai.search_after_hold(s, ctx)
            } else {
                ai.search_with_ctx(s, ctx)
            }
        };
        if !report {
            return run();
        }
        let t = cpu_ns();
        let ((result, profile), roots) = trace_roots(|| measure(run));
        let elapsed = cpu_ns() - t;
        let scores: Vec<_> = roots
            .world_scores
            .iter()
            .map(|(p, main, w)| json!([fp(p), main, w]))
            .collect();
        let output = result
            .as_ref()
            .map(|x| json!([fp(&x.best_place), x.rating, x.nodes_evaluated, x.inputs]));
        calls.push(json!({"ns":elapsed,"profile":profile,"after_hold":after,"o":self.public(),
            "out":output,"top":ai.last_top_candidates(),"seed":roots.search_seed,
            "generated":roots.generated.iter().map(fp).collect::<Vec<_>>(),
            "main":roots.main_beam.iter().map(fp).collect::<Vec<_>>(),"main_scores":roots.main_scores,
            "sampled":roots.sampled.iter().map(fp).collect::<Vec<_>>(),"worlds":roots.world_queues,
            "scores":scores,"order":roots.final_order.iter().map(fp).collect::<Vec<_>>() }));
        result
    }
    fn step(&mut self, ai: &mut FastAI, report: bool) -> Value {
        let mut calls = vec![];
        let o = self.public();
        let s = self.st.snapshot().unwrap();
        let mut action = self.query(ai, &s, false, report, &mut calls).unwrap();
        let mut cmd = vec![];
        if s.hold.is_none() && action.best_place.did_hold {
            assert_eq!(action.inputs.remove(0), Input::Hold);
            cmd.push(Input::Hold);
            assert!(self.st.hold());
            let revealed = self.st.snapshot().unwrap();
            assert_eq!(revealed.queue[..5], s.queue[1..]);
            see(&mut self.mask, color_to_idx(revealed.queue[5]));
            if let Some(a) = self.query(ai, &revealed, true, report, &mut calls) {
                assert!(!a.best_place.did_hold);
                action = a;
            }
        }
        let mut inputs = action.inputs;
        assert_eq!(inputs.pop(), Some(Input::HD));
        self.st.run(inputs.iter().copied());
        cmd.extend(inputs);
        cmd.push(Input::HD);
        let (l, d) = self.st.hard_drop();
        assert!(!self.st.is_top_out() && d <= 1);
        self.n += 1;
        self.r -= d;
        see(
            &mut self.mask,
            color_to_idx(self.st.snapshot().unwrap().queue[5]),
        );
        json!({"o":o,"calls":calls,"cmd":cmd,"lines":l,"dug":d})
    }
}

fn config(sm: SpatialValueModel, formal: bool) -> BeamConfig {
    BeamConfig {
        spatial_model: Some(Arc::new(sm)),
        rollout_top_k: 0,
        beam_width: if formal { 80 } else { 24 },
        max_per_root: if formal { 16 } else { 8 },
        bag_det_extend: true,
        endgame_solver: formal,
        simulate_cheese_spawn: true,
        jstris_official_rules: true,
        root_pimc_roots: 32,
        root_pimc_fine_roots: 10,
        root_pimc_worlds: if formal { 16 } else { 0 },
        root_pimc_horizon: 10,
        root_pimc_width: 36,
        root_pimc_margin: 500,
        root_pimc_cvar_pct: 25,
        exact_mlp_bound: true,
        no_hallucinated_goal: true,
        ..BeamConfig::default()
    }
}
fn main() {
    let args: Vec<_> = std::env::args().collect();
    let seed: u64 = args[1].parse().unwrap();
    let n: usize = args[2].parse().unwrap();
    let steps: usize = args[3].parse().unwrap();
    let start = cpu_ns();
    let wall = Instant::now();
    let mut sm = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
    sm.prepare_fast();
    assert!(sm.fast_ready && sm.has_mlp && sm.active_h1 == 64 && sm.active_h2 == 32);
    let mut game = Game::new(seed);
    let mut ai = FastAI::new(config(sm.clone(), false));
    let prefix: Vec<_> = (0..n).map(|_| game.step(&mut ai, false)).collect();
    let setup = cpu_ns() - start;
    let mut runs = vec![];
    for mode in args[4].chars() {
        #[allow(unused_mut)]
        let mut model = sm.clone();
        #[cfg(feature = "ordered-bc4")]
        {
            use blockfish::ai::spatial_val::Ordered::*;
            model.ordered = match mode {
                'A' => Off,
                'L' => Linear,
                'H' => Hidden,
                'B' => Both,
                'l' => CheckLinear,
                'h' => CheckHidden,
                'b' => CheckBoth,
                _ => panic!(),
            };
        }
        #[cfg(not(feature = "ordered-bc4"))]
        assert_eq!(mode, 'A');
        let mut g = game.clone();
        let mut ai = FastAI::new(config(model, true));
        let trace: Vec<_> = (0..steps).map(|_| g.step(&mut ai, true)).collect();
        let ns: u64 = trace
            .iter()
            .flat_map(|t| t["calls"].as_array().unwrap())
            .map(|c| c["ns"].as_u64().unwrap())
            .sum();
        eprintln!("{} {} {:.4}", seed, mode, ns as f64 / 1e9);
        runs.push(json!({"mode":mode,"trace":trace,"exit":g.public(),"ns":ns}));
    }
    println!(
        "{}",
        json!({"seed":seed,"prefix":prefix,"runs":runs,"setup_ns":setup,"cpu_ns":cpu_ns()-start,"wall":wall.elapsed().as_secs_f64()})
    );
}
