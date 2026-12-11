//! Compare executable plans on shared synthetic bags, then retain one suffix.
use super::*;
use blockfish::ai::{BeamConfig, FastAI, GameContext, SpatialValueModel};
use std::convert::TryInto;
use std::sync::Arc;

pub(super) struct Judge {
    continuation: FastAI,
    pub route: Vec<Vec<Input>>,
}

impl Judge {
    pub fn new() -> Self {
        let mut model = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
        model.prepare_fast();
        let mut cfg = BeamConfig::default();
        cfg.spatial_model = Some(Arc::new(model));
        formal::configure(&mut cfg);
        cfg.beam_width = 8;
        cfg.max_per_root = 2;
        cfg.root_pimc_worlds = 0;
        cfg.root_pimc_roots = 0;
        cfg.endgame_solver = false;
        Self {
            continuation: FastAI::new(cfg),
            route: vec![],
        }
    }

    pub(super) fn rollout(&mut self, mut st: Stacker, mut mask: u8, route: &[Vec<Input>]) -> usize {
        for i in 0..48 {
            let mut obs = st.snapshot().unwrap();
            obs.queue.truncate(6);
            let g = st.garbage_rows() as u16;
            let moves = if let Some(moves) = route.get(i) {
                moves.clone()
            } else {
                let ctx = GameContext {
                    garbage_rows: Some(g),
                    remaining_garbage: Some(g),
                    next_bag_mask: Some(mask),
                };
                let Some(m) = self.continuation.search_with_ctx(&obs, ctx) else {
                    return 49;
                };
                let mut path = m.inputs;
                assert_eq!(path.pop(), Some(Input::HD));
                path
            };
            let n = 1 + usize::from(obs.hold.is_none() && moves.first() == Some(&Input::Hold));
            st.run(moves);
            st.hard_drop();
            if st.is_top_out() {
                return 49;
            }
            if st.garbage_rows() == 0 {
                return i + 1;
            }
            for &p in &st.next()[5 - n..5] {
                mask = consume(mask, color_to_idx(p.try_into().unwrap()) as u8);
            }
        }
        49
    }

    pub fn select(
        &mut self,
        s: &mut Search,
        obs: &Snapshot,
        mask: u8,
        g: usize,
        base: Vec<Input>,
        proposal: &Value,
        used: bool,
        turn: usize,
    ) -> Value {
        let q: Vec<_> = obs.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
        let root = Node {
            board: FastBoard::from_basic_matrix(&obs.matrix, g as u16),
            hold: obs.hold.map(|c| color_to_idx(c) as u8),
            pos: 0,
            plan: vec![],
        };
        // BC-4 returns one lock. Attach a verified known-piece continuation.
        let mut projection = public_stacker(&root, &q);
        projection.run(base.iter().copied());
        projection.hard_drop();
        let mut baseline = vec![base.clone()];
        if !projection.is_top_out() {
            let b = FastBoard::from_basic_matrix(
                &projection.snapshot().unwrap().matrix,
                projection.garbage_rows() as u16,
            );
            if let Some(n) = s.children(&root, &q, used).into_iter().find(|n| {
                n.board == b && n.plan[0].did_hold == (base.first() == Some(&Input::Hold))
            }) {
                if let Some(n) = s.extend(n, &q, false, g as u8) {
                    let verified = verify_plan(&root, &n, &q, used, &[], &s.shapes);
                    baseline.extend(verified.iter().skip(1).map(|k| parse(k)));
                }
            }
        }
        let new: Vec<_> = proposal["keys"]
            .as_array()
            .unwrap()
            .iter()
            .map(|k| parse(k.as_str().unwrap()))
            .collect();
        let mut options = vec![];
        if !self.route.is_empty() {
            options.push(("old", self.route.clone()));
        }
        options.push(("bc4", baseline));
        options.push(("search", new));
        let mut worlds = vec![];
        let mut random = 0x735a9234u64 + turn as u64 * 11 + u64::from(used);
        for _ in 0..4 {
            let mut stream = q.clone();
            let mut bag = mask;
            while stream.len() < 60 {
                random = random.wrapping_add(0x9E3779B97F4A7C15);
                let mut v = random;
                v = (v ^ (v >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
                v = (v ^ (v >> 27)).wrapping_mul(0x94D049BB133111EB);
                let ix =
                    ((u128::from(v ^ (v >> 31)) * u128::from(bag.count_ones())) >> 64) as usize;
                let p = (0..7).filter(|p| bag & (1 << p) != 0).nth(ix).unwrap();
                stream.push(p);
                bag = consume(bag, p);
            }
            worlds.push(public_stacker(&root, &stream));
        }
        let mut logs = vec![];
        let mut best = usize::MAX;
        let mut winner = "";
        for (name, plan) in options {
            let costs: Vec<_> = worlds
                .iter()
                .map(|w| self.rollout(w.clone(), mask, &plan))
                .collect();
            let total = costs.iter().sum();
            logs.push(json!({"source":name,"route":plan.iter().map(|p|format!("{:?}",p)).collect::<Vec<_>>(),"costs":costs}));
            if total < best {
                best = total;
                winner = name;
                self.route = plan;
            }
        }
        json!({"winner":winner,"choices":logs,"used_hold":used})
    }
}

pub(super) fn consume(mask: u8, p: u8) -> u8 {
    assert_ne!(mask & (1 << p), 0);
    let mask = mask & !(1 << p);
    if mask == 0 {
        127
    } else {
        mask
    }
}
