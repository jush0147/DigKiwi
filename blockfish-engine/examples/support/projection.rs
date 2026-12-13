//! Offline diagnostic only. Neither the archived keys nor the suffix length
//! are provided to the continuing BC-4 engine.
use super::*;
use serde_json::{json, Value};

fn lock(st: &mut Stacker, keys: &[Value], mut bag: Option<&mut SeenBag>) -> (usize, usize) {
    assert_eq!(keys.last().unwrap(), "HD");
    for (i, k) in keys[..keys.len() - 1].iter().enumerate() {
        match k.as_str().unwrap() {
            "Hold" => {
                assert_eq!(i, 0);
                let empty = st.held().is_none();
                assert!(st.hold());
                if empty {
                    if let Some(b) = bag.as_mut() {
                        b.see(&st.snapshot().unwrap(), 1);
                    }
                }
                true
            }
            "Left" => st.move_horizontal(-1),
            "Right" => st.move_horizontal(1),
            "CW" => st.rotate(1),
            "CCW" => st.rotate(-1),
            "Rot180" => st.rotate(2),
            "SD" => st.sonic_drop(),
            _ => panic!("unexpected input"),
        };
        assert!(!st.is_top_out());
    }
    let result = st.hard_drop();
    assert!(!st.is_top_out());
    if let Some(b) = bag {
        b.see(&st.snapshot().unwrap(), 1);
    }
    result
}

pub(super) fn run(model: Arc<SpatialValueModel>) {
    let req: Value = serde_json::from_reader(std::io::stdin()).unwrap();
    let start = cpu_ticks();
    let cfg = Config::jstris_100l(Some(req["seed"].as_u64().unwrap()));
    let mut live = Stacker::new(Ruleset::jstris_180().into(), cfg);
    let mut bag = SeenBag::default();
    if req.get("stage").is_some() {
        paired(req, live, model);
        return;
    }
    bag.see(&live.snapshot().unwrap(), 6);
    for keys in req["roll"].as_array().unwrap() {
        lock(&mut live, keys.as_array().unwrap(), Some(&mut bag));
    }
    assert_eq!(live.garbage_rows(), 9);
    assert_eq!(
        json!(observe(&live, &live.snapshot().unwrap(), &bag)),
        req["entry"]
    );
    let mut finite = live.clone();
    finite.stop_garbage_refill();
    let mut additions = Vec::new();
    for keys in req["keys"].as_array().unwrap() {
        assert!(finite.garbage_rows() > 0);
        let old = live.garbage_spawned();
        let k = keys.as_array().unwrap();
        let result = lock(&mut live, k, Some(&mut bag));
        assert_eq!(result, lock(&mut finite, k, None));
        additions.push(live.garbage_spawned() - old);
        let a = observe(&live, &live.snapshot().unwrap(), &bag);
        let b = observe(&finite, &finite.snapshot().unwrap(), &bag);
        let offset = a.garbage - b.garbage;
        assert_eq!(a.board_bottom_up[offset..], b.board_bottom_up);
        assert_eq!(a.current_and_next_five, b.current_and_next_five);
        assert_eq!(a.hold, b.hold);
        assert_eq!(a.deadline, b.deadline);
        assert!(a.deadline.trim().is_empty());
    }
    assert_eq!(finite.garbage_rows(), 0);
    let exit = observe(&live, &live.snapshot().unwrap(), &bag);
    let mut ai = FastAI::new(search_config(model, "screen"));
    let shapes = FastShapeTable::jstris_180();
    let mut turns = Vec::new();
    let mut dug = 0;
    while dug < req["extra"].as_u64().unwrap() as usize {
        assert!(turns.len() < 50);
        let snap = live.snapshot().unwrap();
        let remaining = 100 - live.garbage_spawned() + live.garbage_rows();
        let t = act(
            &mut live,
            snap,
            &mut bag,
            &mut ai,
            &shapes,
            remaining as u16,
            false,
        )
        .unwrap();
        dug += t.dug;
        turns.push(serde_json::from_str::<Value>(&serde_json::to_string(&t).unwrap()).unwrap());
        bag.see(&live.snapshot().unwrap(), 1);
    }
    println!(
        "{}",
        json!({"additions":additions,"exit":exit,"turns":turns,
        "ticks":cpu_ticks()-start,"rss":peak_rss_kib()})
    );
}

fn policy(model: Arc<SpatialValueModel>, name: &str) -> FastAI {
    let mut cfg = search_config(model, "screen");
    if name == "access" {
        cfg.world_reserve = true;
        cfg.access_reserve = true;
    } else if name != "screen" {
        cfg.root_pimc_worlds = 0;
    }
    if name == "plain160" {
        cfg.beam_width = 160;
        cfg.max_per_root = 32;
    }
    FastAI::new(cfg)
}

fn advance(
    st: &mut Stacker,
    bag: &mut SeenBag,
    ai: &mut FastAI,
    shapes: &FastShapeTable,
    rem: usize,
) -> Turn {
    let s = st.snapshot().unwrap();
    let t = act(st, s, bag, ai, shapes, rem as u16, false).expect("no legal move");
    bag.see(&st.snapshot().unwrap(), 1);
    t
}

#[derive(Serialize)]
struct Paired {
    entry: Observation,
    finite: Vec<Turn>,
    added: Vec<usize>,
    exit: Observation,
    continuation: Vec<Turn>,
    ticks: u64,
    rss: u64,
}

fn paired(req: Value, mut live: Stacker, model: Arc<SpatialValueModel>) {
    let start = cpu_ticks();
    let mut bag = SeenBag::default();
    bag.see(&live.snapshot().unwrap(), 6);
    let shapes = FastShapeTable::jstris_180();
    let mut common = policy(model.clone(), "known80");
    let stage = req["stage"].as_u64().unwrap() as usize;
    if req.get("roll").is_none() {
        let mut turns = vec![];
        while live.garbage_spawned() - live.garbage_rows() < stage || live.garbage_rows() != 9 {
            assert!(turns.len() < 165);
            let rem = 100 - live.garbage_spawned() + live.garbage_rows();
            turns.push(advance(&mut live, &mut bag, &mut common, &shapes, rem));
        }
        println!(
            "{}",
            serde_json::to_string(&(turns, cpu_ticks() - start)).unwrap()
        );
        return;
    }
    for keys in req["roll"].as_array().unwrap() {
        lock(&mut live, keys.as_array().unwrap(), Some(&mut bag));
    }
    assert_eq!(live.garbage_rows(), 9);
    assert!(live.garbage_spawned() - 9 >= stage);
    let entry = observe(&live, &live.snapshot().unwrap(), &bag);
    let remainder: Vec<char> = (0..7)
        .filter(|i| bag.mask & (1 << i) != 0)
        .map(|i| idx_to_color(i).as_char())
        .collect();
    let seed = req["world"].as_u64().unwrap();
    live.resample_unseen_piece_bag(&remainder, seed);
    live.resample_unseen_holes(seed + 1_000_000);
    let mut shadow = live.clone();
    shadow.stop_garbage_refill();
    let mut ai = policy(model.clone(), req["arm"].as_str().unwrap());
    if req["gate"] == true {
        gate(&shadow, &bag, &mut ai);
        return;
    }
    let mut finite = vec![];
    let mut traces = vec![];
    let mut added = vec![];
    while shadow.garbage_rows() > 0 {
        assert!(finite.len() < 45);
        let rem = shadow.garbage_rows();
        if finite.is_empty() && req["forced"].is_array() && added.is_empty() {
            let keys = req["forced"].as_array().unwrap();
            let prev = live.garbage_spawned();
            let result = lock(&mut live, keys, None);
            assert_eq!(result, lock(&mut shadow, keys, Some(&mut bag)));
            added.push(live.garbage_spawned() - prev);
            assert_eq!(live.garbage_rows(), shadow.garbage_rows());
            assert!(
                observe(&live, &live.snapshot().unwrap(), &bag)
                    == observe(&shadow, &shadow.snapshot().unwrap(), &bag)
            );
            continue;
        }
        let t = if req["trace_scores"] == true {
            let (turn, trace) = search_profile::trace_roots(|| {
                advance(&mut shadow, &mut bag, &mut ai, &shapes, rem)
            });
            let scores: Vec<_> = trace
                .world_scores
                .into_iter()
                .map(|(fp, pre, scores)| {
                    (
                        fp.color_idx,
                        fp.did_hold,
                        fp.tf,
                        fp.norm_i,
                        fp.norm_j,
                        pre,
                        scores,
                    )
                })
                .collect();
            traces.push((turn.inputs.clone(), scores));
            turn
        } else {
            advance(&mut shadow, &mut bag, &mut ai, &shapes, rem)
        };
        let prev = live.garbage_spawned();
        assert_eq!(
            lock(&mut live, json!(t.inputs).as_array().unwrap(), None),
            (t.lines, t.dug)
        );
        added.push(live.garbage_spawned() - prev);
        let a = observe(&live, &live.snapshot().unwrap(), &bag);
        let b = observe(&shadow, &shadow.snapshot().unwrap(), &bag);
        assert_eq!(
            a.board_bottom_up[a.garbage - b.garbage..],
            b.board_bottom_up
        );
        assert_eq!(a.current_and_next_five, b.current_and_next_five);
        assert_eq!(a.hold, b.hold);
        assert!(a.deadline.trim().is_empty() && b.deadline.trim().is_empty());
        finite.push(t);
    }
    let exit = observe(&live, &live.snapshot().unwrap(), &bag);
    if req["trace_scores"] == true {
        println!("{}", serde_json::to_string(&traces).unwrap());
        return;
    }
    let mut continuation = vec![];
    let mut dug = 0;
    while dug < 10 && req["finite_only"] != true {
        assert!(continuation.len() < 50);
        let rem = 100 - live.garbage_spawned() + live.garbage_rows();
        let t = advance(&mut live, &mut bag, &mut common, &shapes, rem);
        dug += t.dug;
        continuation.push(t);
    }
    println!(
        "{}",
        serde_json::to_string(&Paired {
            entry,
            finite,
            added,
            exit,
            continuation,
            ticks: cpu_ticks() - start,
            rss: peak_rss_kib()
        })
        .unwrap()
    );
}

fn gate(st: &Stacker, bag: &SeenBag, ai: &mut FastAI) {
    let snap = st.snapshot().unwrap();
    let ctx = GameContext {
        garbage_rows: Some(9),
        remaining_garbage: Some(9),
        next_bag_mask: Some(bag.mask),
    };
    let (result, tr) = search_profile::trace_roots(|| ai.search_with_ctx(&snap, ctx));
    let id =
        |p: &blockfish::ai::fast::FastPlace| (p.color_idx, p.did_hold, p.tf, p.norm_i, p.norm_j);
    let keys = |v: Vec<Input>| v.iter().map(|k| format!("{:?}", k)).collect::<Vec<_>>();
    let rows: Vec<_> = tr
        .main_beam
        .iter()
        .zip(&tr.main_scores)
        .map(|(p, sc)| {
            let world = tr
                .world_scores
                .iter()
                .find(|(q, _, _)| id(q) == id(p))
                .map(|(_, _, v)| v);
            let rank = tr.final_order.iter().position(|q| id(q) == id(p));
            json!({"id":id(p),"main":sc,"scores":world,"rank":rank,
               "inputs":ai.inputs_for_place(&snap.matrix,*p).map(keys)})
        })
        .collect();
    let winner = result.unwrap();
    println!(
        "{}",
        json!({"generated":tr.generated.len(),"rows":rows,"winner":id(&winner.best_place),"keys":keys(winner.inputs)})
    );
}
