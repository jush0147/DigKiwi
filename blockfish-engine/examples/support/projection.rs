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
