//! Independent physical replay and comparison of counterfactual proposals.
//! Called only after policy evaluation has finished.
use super::{path, Config, Ruleset, Stacker, StackerExt};
use serde_json::{json, Value};
use std::{collections::BTreeMap, io};

fn rows(st: &Stacker) -> [u16; 20] {
    let mut bits = [0; 20];
    for ((r, c), _) in st.matrix() {
        bits[r as usize] |= 1 << c;
    }
    bits
}

fn apply(st: &mut Stacker, p: &str) -> Value {
    let before = st.garbage_spawned();
    st.run(path(p));
    let (lines, dig) = st.hard_drop();
    let board = rows(st);
    let g = st.garbage_rows();
    let cap: u32 = board[g..].iter().map(|r| r.count_ones()).sum();
    json!({"rows":board,"g":g,"cap":cap,"hold":st.held(),"cur":st.current_piece_type(),"q":st.next(),
           "lines":lines,"dig":dig,"refill":st.garbage_spawned()-before,
           "deadline":st.deadline(),"topout":st.is_top_out()})
}

fn check_hold(t: &Value, st: &Stacker, mask: u8, reactive: bool) {
    let proposed = t["proposal"].as_str().unwrap();
    let did_empty_hold = st.held().is_none() && proposed.starts_with("[Hold");
    assert_eq!(t.get("after_hold").is_some(), reactive && did_empty_hold);
    if let Some(observation) = t.get("after_hold") {
        let mut post = st.clone();
        assert!(post.hold());
        assert_eq!(observation["q"], json!(post.next()));
        assert_eq!(observation["hold"], json!(post.held()));
        assert_eq!(observation["cur"], json!(post.current_piece_type()));
        assert!(observation["prior_path"]
            .as_str()
            .unwrap()
            .starts_with("[Hold"));
        let bit = 1u8 << "IOTSZJL".find(*post.next().last().unwrap()).unwrap();
        assert_ne!(mask & bit, 0);
        let rest = mask & !bit;
        assert_eq!(observation["mask"], if rest == 0 { 127 } else { rest });
        assert_eq!(proposed.matches("Hold").count(), 1);
    }
}

pub fn run() {
    let input: Value = serde_json::from_reader(io::stdin()).unwrap();
    let run = input["game"].as_array().unwrap();
    let seed = run[0]["args"][0].as_str().unwrap().parse().unwrap();
    let mut st = Stacker::new(
        Ruleset::jstris_180().into(),
        Config::jstris_100l(Some(seed)),
    );
    let mut cleared = 0usize;
    let mut probes = BTreeMap::new();
    for arm in ["B", "C"] {
        if let Some(events) = input[arm].as_array() {
            for t in events.iter().filter(|t| t.get("turn").is_some()) {
                probes
                    .entry(t["turn"].as_u64().unwrap())
                    .or_insert_with(BTreeMap::new)
                    .insert(arm, t);
            }
        }
    }
    let shapes = blockfish::ai::fast::FastShapeTable::jstris_180();
    let mut bag = 127u8;
    let mut reveal = 6;
    let mut draws = 0;
    for (turn, t) in run[1..run.len() - 1].iter().enumerate() {
        assert_eq!(t["turn"], turn);
        let snap = st.snapshot().unwrap();
        for c in &snap.queue[6 - reveal..] {
            let b = 1u8 << "IOTSZJL".find(c.as_char()).unwrap();
            assert_ne!(bag & b, 0);
            bag &= !b;
            if bag == 0 {
                bag = 127;
            }
        }
        draws += reveal;
        assert_eq!(t["draws"], draws);
        assert_eq!(t["mask"], bag);
        assert_eq!(t["cur"], json!(st.current_piece_type()));
        assert_eq!(t["hold"], json!(st.held()));
        assert_eq!(t["q"], json!(st.next()));
        assert_eq!(t["g"], st.garbage_rows());
        assert_eq!(t["remaining"], 100 - cleared);
        assert_eq!(t["spawned"], st.garbage_spawned());
        assert_eq!(t["rows"], json!(rows(&st)));
        assert_eq!(t["deadline"], json!(st.deadline()));
        check_hold(t, &st, bag, run[0]["reactive"].as_bool().unwrap_or(false));
        let start = st.clone();
        let p = t["path"].as_str().unwrap();
        reveal = 1 + usize::from(st.held().is_none() && p.starts_with("[Hold"));
        if let Some(route) = t.get("route") {
            // Check the actual four occupied cells, independently of the planner's move generator.
            let key = if route["used"] == true { &route["prior"] } else { &route["chosen"] };
            let id = key.as_u64().unwrap() as usize - 1;
            let piece = id / 2880;
            assert_eq!((id / 1440) % 2 == 1, p.starts_with("[Hold"));
            let mut replay = start.clone();
            replay.run(path(p));
            let (color, y, x, rot) = replay.current_piece_ghost().unwrap();
            assert_eq!("IOTSZJL".find(color), Some(piece));
            let mut cells: Vec<_> = replay.ruleset().coords(color, rot)
                .map(|(dy,dx)| (y + dy as i16, x + dx as i16)).collect();
            let o = shapes.shapes[piece].orients.iter()
                .find(|o| o.local_mat_idx as usize == (id / 360) % 4).unwrap();
            let mut expected = Vec::new();
            for dy in 0..o.mat_rows as usize {
                for dx in 0..o.mat_cols as usize {
                    if o.row_masks[dy] & (1 << dx) != 0 {
                        expected.push((((id / 10) % 36 + dy) as i16, (id % 10 + dx) as i16));
                    }
                }
            }
            cells.sort_unstable();
            assert_eq!(cells, expected, "route mismatch at lock {}", turn + 1);
        }
        let actual = apply(&mut st, p);
        cleared += actual["dig"].as_u64().unwrap() as usize;
        let mut summary = json!({"turn":turn,"dig":actual["dig"],"refill":actual["refill"],
            "lines":actual["lines"],"cap":actual["cap"]});
        if let Some(cut) = t["cut"].as_u64() {
            let cut = cut as u16;
            let cells: Vec<_> = start.matrix()
                .filter(|&((r, _), _)| r >= cut)
                .map(|((r, c), v)| ((r - cut, c), v)).collect();
            let mut small = Stacker::from_jstris_state(Ruleset::jstris_180().into(),
                &cells, &[], start.current_piece_type().unwrap(), start.held(), start.next());
            let mut real = start.clone();
            let mut trace = vec![json!(["spawn", small.current_piece(), real.current_piece()])];
            for key in path(p) {
                let name = format!("{:?}", key);
                small.input(key.clone());
                real.input(key);
                trace.push(json!([name, small.current_piece(), real.current_piece()]));
            }
            let expected = small.current_piece_ghost().map(|(p,y,x,r)| (p,y+cut as i16,x,r));
            let matched = expected.is_some() && real.current_piece_ghost() == expected;
            assert_eq!(t["landing_ok"], matched);
            if !matched {
                summary["motion"] = json!(trace);
            }
        }
        if let Some(pair) = probes.remove(&(turn as u64)) {
            assert_eq!(pair.len(), 2);
            let mut outcomes = vec![actual.clone()];
            for arm in ["B", "C"] {
                let other = pair[arm];
                check_hold(
                    other,
                    &start,
                    bag,
                    input[arm][0]["reactive"].as_bool().unwrap_or(false),
                );
                for k in [
                    "turn",
                    "mask",
                    "cur",
                    "q",
                    "hold",
                    "draws",
                    "remaining",
                    "rows",
                    "g",
                    "deadline",
                    "path",
                    "spawned",
                ] {
                    assert_eq!(other[k], t[k]);
                }
                outcomes.push(apply(
                    &mut start.clone(),
                    other["proposal"].as_str().unwrap(),
                ));
            }
            summary["agree"] = json!([
                outcomes[0] == outcomes[1],
                outcomes[0] == outcomes[2],
                outcomes[1] == outcomes[2]
            ]);
            summary["probe_dig"] = json!(outcomes.iter().map(|o| &o["dig"]).collect::<Vec<_>>());
            summary["probe_cap"] = json!(outcomes.iter().map(|o| &o["cap"]).collect::<Vec<_>>());
        }
        println!("{}", summary);
    }
    let end = run.last().unwrap();
    assert_eq!(end["pieces"], run.len() - 2);
    assert_eq!(end["cleared"], cleared);
    match end["status"].as_str().unwrap() {
        "finish" => assert!(cleared == 100 && !st.is_top_out()),
        "topout" => assert!(st.is_top_out()),
        "over161" => {
            assert!(cleared < 100 && !st.is_top_out());
            assert_eq!(run.len() - 2 + (100 - cleared), 162);
            assert_eq!(run[run.len()-2]["remaining"], 100 - cleared);
        }
        "cap" => assert_eq!(end["pieces"], 260),
        "no_move" => assert!(cleared < 100),
        s => panic!("unknown status {}", s),
    }
    assert!(probes.is_empty());
}
