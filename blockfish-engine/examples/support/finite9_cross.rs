//! Paired frozen-policy experiment. Choose both proposals before drawing
//! counterfactual suffixes. Never pass a simulator or suffix to a search.
use super::*;
use std::collections::HashMap;

#[derive(Clone)]
struct Race {
    live: Stacker,
    finite: Stacker,
    bag: SeenBag,
}

impl Race {
    fn obs(&self) -> Observation {
        observe(&self.finite, &self.finite.snapshot().unwrap(), &self.bag)
    }

    fn fork(&self, seed: u64) -> Self {
        let mut fork = self.clone();
        let remainder: Vec<_> = (0..7)
            .filter(|i| self.bag.mask & (1 << i) != 0)
            .map(|i| idx_to_color(i).as_char())
            .collect();
        for st in [&mut fork.live, &mut fork.finite] {
            st.resample_unseen_piece_bag(&remainder, seed);
            st.resample_unseen_holes(seed + 1_000_000);
        }
        assert!(fork.obs() == self.obs());
        fork
    }
}

struct Choices {
    engine: FastAI,
    shapes: FastShapeTable,
    cache: HashMap<(bool, Observation), usize>,
    actions: Vec<BeamResult>,
    logs: Vec<Value>,
    reuse: bool,
}

impl Choices {
    fn propose(&mut self, c: bool, obs: Observation, snap: &Snapshot) -> usize {
        let key = (c, obs);
        if self.reuse {
            if let Some(&id) = self.cache.get(&key) {
                return id;
            }
        }
        let rem = key.1.garbage;
        let mask = key.1.bag_mask;
        let ctx = GameContext {
            garbage_rows: Some(rem as u16),
            remaining_garbage: Some(rem as u16),
            next_bag_mask: Some(mask),
        };
        let start = search_profile::cpu_ns();
        let ((action, trace), profile) = search_profile::measure(|| {
            if c {
                let (a, t) = cover::choose(&mut self.engine, snap, rem, mask, &self.shapes, false);
                (a, Some(t))
            } else {
                (
                    self.engine
                        .search_with_ctx(snap, ctx)
                        .expect("no screen action"),
                    None,
                )
            }
        });
        let cpu = search_profile::cpu_ns() - start;
        let id = self.actions.len();
        self.logs.push(
            json!({"cover":c,"before":key.1,"placement":placement(&action,&self.shapes),
            "nodes":action.nodes_evaluated,"cpu_ns":cpu,"search":profile,"trace":trace}),
        );
        self.actions.push(action);
        self.cache.insert(key, id);
        id
    }

    fn play(&mut self, race: &mut Race, id: usize) -> Value {
        let snap = race.finite.snapshot().unwrap();
        let rem = race.finite.garbage_rows();
        let action = finite9_rank::duplicate_action(&self.actions[id]);
        let t = act_with(
            &mut race.finite,
            snap,
            &mut race.bag,
            &mut self.engine,
            &self.shapes,
            rem as u16,
            false,
            |_, _, _| (Some(action), None),
        )
        .expect("physical mismatch");
        assert_eq!(json!(t.before), self.logs[id]["before"]);
        assert_eq!(t.added, 0);
        race.bag.see(&race.finite.snapshot().unwrap(), 1);
        let prev = race.live.garbage_spawned();
        assert_eq!(
            lock(&mut race.live, json!(t.inputs).as_array().unwrap(), None),
            (t.lines, t.dug)
        );
        let a = observe(&race.live, &race.live.snapshot().unwrap(), &race.bag);
        let b = race.obs();
        assert_eq!(
            a.board_bottom_up[a.garbage - b.garbage..],
            b.board_bottom_up
        );
        assert_eq!(a.hold, b.hold);
        assert_eq!(a.current_and_next_five, b.current_and_next_five);
        assert!(a.deadline.trim().is_empty() && b.deadline.trim().is_empty());
        json!({"id":id,"inputs":t.inputs,"after_empty_hold":t.after_empty_hold,"dug":t.dug,
              "lines":t.lines,"cells":t.ordinary_cells_after,"live_added":a.spawned-prev})
    }
}

pub(super) fn run(req: &Value, live: Stacker, bag: SeenBag, model: Arc<SpatialValueModel>) {
    let mut finite = live.clone();
    finite.stop_garbage_refill();
    let mut race = Race { live, finite, bag };
    let mut choices = Choices {
        engine: policy(model, "screen"),
        shapes: FastShapeTable::jstris_180(),
        actions: vec![],
        logs: vec![],
        cache: HashMap::new(),
        reuse: req["no_cache"] != true,
    };
    let entry = race.obs();
    let mut prefix = vec![];
    let mut proposals = vec![];
    let mut worlds = vec![];
    while race.finite.garbage_rows() > 0 {
        assert!(prefix.len() < 45);
        let snap = race.finite.snapshot().unwrap();
        let s = choices.propose(false, race.obs(), &snap);
        let c = choices.propose(true, race.obs(), &snap);
        proposals.push([s, c]);
        if choices.logs[s]["placement"] == choices.logs[c]["placement"] {
            prefix.push(choices.play(&mut race, s));
            continue;
        }
        // Split at the first *physical* disagreement. The action has already
        // been selected, including any empty Hold and its landing.
        for seed in req["cross_worlds"].as_array().unwrap() {
            let fork = race.fork(seed.as_u64().unwrap());
            let mut arms = serde_json::Map::new();
            for (name, id, rest) in [
                ("SS", s, false),
                ("SC", s, true),
                ("CS", c, false),
                ("CC", c, true),
            ] {
                let mut branch = fork.clone();
                let mut turns = vec![choices.play(&mut branch, id)];
                while branch.finite.garbage_rows() > 0 {
                    assert!(prefix.len() + turns.len() < 45);
                    let id =
                        choices.propose(rest, branch.obs(), &branch.finite.snapshot().unwrap());
                    turns.push(choices.play(&mut branch, id));
                }
                arms.insert(name.to_string(),json!({"turns":turns,"exit":branch.obs(),
                    "live_exit":observe(&branch.live,&branch.live.snapshot().unwrap(),&branch.bag)}));
            }
            worlds.push(arms);
        }
        break;
    }
    println!(
        "{}",
        json!({"entry":entry,"prefix":prefix,"proposals":proposals,"worlds":worlds,
        "decisions":choices.logs,"rss":peak_rss_kib()})
    );
}
