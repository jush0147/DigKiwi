//! Offline diagnostic only. Neither the archived keys nor the suffix length
//! are provided to the continuing BC-4 engine.
use super::*;
#[path = "finite9_cover.rs"]
mod cover;
#[path = "finite9_cross.rs"]
mod cross;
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
    if let Some(pairs) = req.get("feature_pairs") {
        cover::agree::export(pairs);
        return;
    }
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

// Only the simulated search board is replaced. All locks and observations in
// act_with, including empty Hold reveals, stay on the unmodified simulator.
fn late_view(snap: &Snapshot, rem: usize) -> Snapshot {
    assert!((5..=9).contains(&rem));
    let cut = rem - 4;
    let mut matrix = blockfish::BasicMatrix::with_cols(10);
    for r in cut as u16..snap.matrix.rows() {
        for c in 0..10 {
            if snap.matrix.get((r, c)) {
                matrix.set((r, c));
            }
        }
    }
    let mut last = (0..10).find(|&c| !matrix.get((cut as u16, c))).unwrap();
    let mut rng = (rem as u64 * 10 + last as u64) ^ 0x911a_2065_d49f_eb31;
    for r in (0..cut as u16).rev() {
        loop {
            rng ^= rng << 13;
            rng ^= rng >> 7;
            rng ^= rng << 17;
            let c = (1 + (rng % 18) as u16) / 2;
            if c != last {
                last = c;
                break;
            }
        }
        for c in 0..10 {
            if c != last {
                matrix.set((r, c));
            }
        }
    }
    Snapshot {
        matrix,
        hold: snap.hold,
        queue: snap.queue.clone(),
    }
}

fn delayed(
    st: &mut Stacker,
    bag: &mut SeenBag,
    ai: &mut FastAI,
    shapes: &FastShapeTable,
    rem: usize,
    hide: bool,
) -> Turn {
    let snap = st.snapshot().unwrap();
    let view = late_view(&snap, rem);
    let board = FastBoard::from_basic_matrix(&view.matrix, rem as u16);
    // Match the ordinary hash of the synthetic board. Check against the
    // engine's own implementation on every delayed-disclosure search.
    // The main beam consumes the guaranteed last bag piece before hashing.
    assert!(ai.beam_config.bag_det_extend);
    let mask = if bag.mask.count_ones() == 1 {
        0x7f
    } else {
        bag.mask
    };
    let mut seed = 0x9E3779B97F4A7C15u64
        ^ (rem as u64).wrapping_mul(0xBF58476D1CE4E5B9)
        ^ ((mask as u64) << 16);
    for &row in &board.data[..board.rows as usize] {
        seed = seed.rotate_left(7) ^ row as u64;
    }
    let t = act_with(
        st,
        snap,
        bag,
        ai,
        shapes,
        rem as u16,
        false,
        |ai, real, ctx| {
            assert!(ai.beam_config.search_seed_override.is_none());
            if !hide {
                ai.beam_config.search_seed_override = Some(seed);
            }
            let (result, trace) = search_profile::trace_roots(|| {
                ai.search_with_ctx(if hide { &view } else { real }, ctx)
            });
            ai.beam_config.search_seed_override = None;
            assert_eq!(trace.search_seed, seed);
            (result, None)
        },
    )
    .expect("no legal move");
    bag.see(&st.snapshot().unwrap(), 1);
    t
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
    #[serde(skip_serializing_if = "Vec::is_empty")]
    cover: Vec<cover::Trace>,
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
    if req["cross_worlds"].is_array() || req.get("agreement").is_some() {
        cross::run(&req, live, bag, model);
        return;
    }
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
    let mut decisions = vec![];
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
        let t = if req["cover"] == "direct"
            || req["cover"] == "all"
            || (req["cover"] == "first" && finite.is_empty())
        {
            assert_eq!(req["arm"], "screen");
            let snap = shadow.snapshot().unwrap();
            let t = act_with(
                &mut shadow,
                snap,
                &mut bag,
                &mut ai,
                &shapes,
                rem as u16,
                false,
                |ai, snap, ctx| {
                    let (action, trace) = cover::choose(
                        ai,
                        snap,
                        rem,
                        ctx.next_bag_mask.unwrap(),
                        &shapes,
                        req["cover"] == "direct",
                    );
                    decisions.push(trace);
                    (Some(action), None)
                },
            )
            .unwrap();
            bag.see(&shadow.snapshot().unwrap(), 1);
            t
        } else if rem > 4 && req["late_view"].is_boolean() {
            assert_eq!(req["arm"], "screen");
            delayed(
                &mut shadow,
                &mut bag,
                &mut ai,
                &shapes,
                rem,
                req["late_view"].as_bool().unwrap(),
            )
        } else if req["trace_scores"] == true {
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
            cover: decisions,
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

#[test]
fn late_view_preserves_cap_queue_and_four_holes_only() {
    for rem in 5..=9u16 {
        let make = |shift: u16| {
            let mut matrix = blockfish::BasicMatrix::with_cols(10);
            for r in 0..rem {
                let hole = if r < rem - 4 { (r + shift) % 10 } else { r };
                for c in 0..10 {
                    if c != hole {
                        matrix.set((r, c));
                    }
                }
            }
            matrix.set((rem, 7));
            Snapshot {
                matrix,
                hold: Some(idx_to_color(4)),
                queue: (0..6).map(idx_to_color).collect(),
            }
        };
        let original = make(0);
        let a = late_view(&original, rem as usize);
        let b = late_view(&make(3), rem as usize);
        assert!(a.matrix == b.matrix);
        assert_eq!(a.hold, original.hold);
        assert_eq!(a.queue, original.queue);
        for r in rem - 4..=rem {
            for c in 0..10 {
                assert_eq!(a.matrix.get((r, c)), original.matrix.get((r, c)));
            }
        }
        let mut last = None;
        for r in 0..rem {
            let empty: Vec<_> = (0..10).filter(|&c| !a.matrix.get((r, c))).collect();
            assert_eq!(empty.len(), 1);
            assert_ne!(last, Some(empty[0]));
            last = Some(empty[0]);
        }
    }
}
