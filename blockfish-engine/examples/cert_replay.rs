//! Independent of FastBoard, FastPlaceGen, Beam and their action planners.
//! Line JSON protocol: verify a seeded game or realize a visible geometric path.
use block_stacker::{Config, Ruleset, Stacker};
use serde_json::{json, Value};
use std::{
    collections::{HashSet, VecDeque},
    io::{self, BufRead},
};

fn board(st: &Stacker) -> Vec<String> {
    let mut rows = Vec::new();
    for ((r, c), color) in st.matrix() {
        while rows.len() <= r as usize {
            rows.push(['.'; 10]);
        }
        rows[r as usize][c as usize] = color;
    }
    rows.iter().map(|r| r.iter().collect()).collect()
}

fn observe(st: &Stacker) -> Value {
    let mut q = st.current_piece_type().unwrap().to_string();
    q.extend(st.next());
    json!({"board_bottom_up":board(st),"current_and_next_five":q,
           "hold":st.held(),"garbage":st.garbage_rows(),"spawned":st.garbage_spawned(),
           "deadline":st.deadline().iter().collect::<String>()})
}

fn check(st: &Stacker, o: &Value) {
    for (k, v) in observe(st).as_object().unwrap() {
        assert_eq!(v, &o[k], "{}", k);
    }
}

fn step(st: &mut Stacker, k: &str) -> bool {
    match k {
        "Left" => st.move_horizontal(-1),
        "Right" => st.move_horizontal(1),
        "CW" => st.rotate(1),
        "CCW" => st.rotate(-1),
        "Rot180" => st.rotate(2),
        "SD" => st.sonic_drop(),
        _ => panic!("invalid key {}", k),
    }
}

fn play(st: &mut Stacker, keys: &[Value], record: Option<&Value>) {
    assert_eq!(keys.last().unwrap(), "HD");
    let empty = keys[0] == "Hold" && st.held().is_none();
    let spawned = st.garbage_spawned();
    if let Some(t) = record {
        check(st, &t["before"]);
        assert_eq!(empty, !t["after_empty_hold"].is_null());
    }
    for (i, key) in keys[..keys.len() - 1].iter().enumerate() {
        let k = key.as_str().unwrap();
        if k == "Hold" {
            assert_eq!(i, 0);
            assert!(st.hold());
            if empty {
                if let Some(t) = record {
                    check(st, &t["after_empty_hold"]);
                }
            }
        } else {
            step(st, k); // legal ineffective keys are permitted
        }
        assert!(!st.is_top_out());
    }
    let (lines, dug) = st.hard_drop();
    assert!(!st.is_top_out() && st.current_piece_type().is_some());
    if let Some(t) = record {
        assert_eq!(t["lines"], lines);
        assert_eq!(t["dug"], dug);
        assert_eq!(t["added"], st.garbage_spawned() - spawned);
        assert_eq!(
            t["ordinary_cells_after"],
            st.matrix().filter(|(_, c)| *c != 'G').count()
        );
    }
}

fn replay(req: &Value) -> Value {
    let game = &req["game"];
    let mut cfg = Config::jstris_100l(Some(game["seed"].as_u64().unwrap()));
    if game["task"] == "fresh9" {
        cfg.garbage.total_lines = Some(9);
    }
    let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
    for t in game["roll_in"].as_array().unwrap() {
        play(&mut st, t["inputs"].as_array().unwrap(), Some(t));
    }
    st.stop_garbage_refill();
    assert_eq!(st.garbage_rows(), 9);
    let ts = game["turns"].as_array().unwrap();
    let n = req["prefix"].as_u64().map_or(ts.len(), |n| n as usize);
    for t in &ts[..n] {
        assert!(st.garbage_rows() > 0);
        play(&mut st, t["inputs"].as_array().unwrap(), Some(t));
    }
    if let Some(tree) = req["tree"].as_object() {
        check(&st, &ts[n]["before"]);
        assert!(st.held().is_some());
        let mut prefix = String::new();
        for _ in 0..2 {
            let mut paths = tree.iter().filter(|(k, _)| k.starts_with(&prefix));
            let step = prefix.len();
            let common = &paths.next().unwrap().1[step];
            assert!(paths.all(|(_, r)| &r[step] == common));
            play(&mut st, common.as_array().unwrap(), None);
            prefix.push(*st.next().last().unwrap());
        }
        for keys in &tree[&prefix].as_array().unwrap()[2..] {
            assert!(st.garbage_rows() > 0);
            play(&mut st, keys.as_array().unwrap(), None);
        }
    } else if let Some(branches) = req["branches"].as_object() {
        check(&st, &ts[n]["before"]);
        let common = &branches.values().next().unwrap()[0];
        let empty = common[0] == "Hold" && st.held().is_none();
        for route in branches.values() {
            if empty {
                assert_eq!(route[0][0], "Hold");
            } else {
                assert_eq!(&route[0], common);
            }
        }
        if empty {
            assert!(st.hold());
        } else {
            play(&mut st, common.as_array().unwrap(), None);
        }
        // Only the observation after the common input selects a continuation.
        let revealed = st.next().last().unwrap().to_string();
        let route = branches[&revealed].as_array().unwrap();
        if empty {
            let rest = &route[0].as_array().unwrap()[1..];
            assert!(!rest.contains(&json!("Hold")));
            play(&mut st, rest, None);
        }
        for keys in &route[1..] {
            assert!(st.garbage_rows() > 0);
            play(&mut st, keys.as_array().unwrap(), None);
        }
    } else if let Some(route) = req["route"].as_array() {
        check(&st, &ts[n]["before"]);
        for keys in route {
            assert!(st.garbage_rows() > 0);
            play(&mut st, keys.as_array().unwrap(), None);
        }
    }
    assert_eq!(st.garbage_rows(), 0);
    json!({"finished":true,"exit":board(&st)})
}

// A failed BFS never contributes to the lower bound. Only matching HD
// outcomes on an actual Stacker can be used for a witness.
fn reach(st: &Stacker, target: &[u16]) -> Option<(Stacker, Vec<&'static str>)> {
    let mut todo = VecDeque::from([(st.clone(), vec![])]);
    let mut seen = HashSet::new();
    while let Some((cur, mut path)) = todo.pop_front() {
        let (_, r, c, rot, _) = cur.current_piece()?;
        if !seen.insert((r, c, rot.rem_euclid(4))) {
            continue;
        }
        if seen.len() > 2048 {
            return None;
        }
        let mut after = cur.clone();
        after.hard_drop();
        if !after.is_top_out() && after.deadline().iter().all(|&c| c == ' ') {
            let mut masks = Vec::new();
            for ((i, j), _) in after.matrix() {
                while masks.len() <= i as usize {
                    masks.push(0u16);
                }
                masks[i as usize] |= 1 << j;
            }
            if masks == target {
                path.push("HD");
                return Some((after, path));
            }
        }
        for k in ["Left", "Right", "CW", "CCW", "Rot180", "SD"] {
            let mut child = cur.clone();
            if step(&mut child, k) {
                let mut keys = path.clone();
                keys.push(k);
                todo.push_back((child, keys));
            }
        }
    }
    None
}

fn realize(req: &Value) -> Value {
    let o = &req["visible"];
    assert!(o["deadline"].as_str().unwrap().trim().is_empty());
    let mut cells = Vec::new();
    for (i, row) in o["board_bottom_up"].as_array().unwrap().iter().enumerate() {
        for (j, c) in row.as_str().unwrap().chars().enumerate() {
            if c != '.' {
                cells.push(((i as u16, j as u16), c));
            }
        }
    }
    let mut q: Vec<char> = o["current_and_next_five"]
        .as_str()
        .unwrap()
        .chars()
        .collect();
    assert_eq!(q.len(), 6);
    // Scenario input for witness verification only.
    if let Some(tail) = req.get("scenario") {
        let suffix = tail.as_str().unwrap();
        assert!((1..=2).contains(&suffix.len()));
        q.extend(suffix.chars());
    }
    let hold: Option<char> = serde_json::from_value(o["hold"].clone()).unwrap();
    let targets = req["targets"].as_array().unwrap();
    assert!(targets.len() <= q.len() - usize::from(hold.is_none()));
    let mut st = Stacker::from_jstris_state(
        Ruleset::jstris_180().into(),
        &cells,
        &[],
        q[0],
        hold,
        &q[1..],
    );
    let mut route = vec![];
    for (i, t) in targets.iter().enumerate() {
        let swap = t["swap"].as_bool().unwrap();
        if swap {
            assert!(st.hold());
        }
        assert_eq!(st.current_piece_type().unwrap().to_string(), t["piece"]);
        let masks: Vec<u16> = serde_json::from_value(t["masks"].clone()).unwrap();
        if let Some((next, mut keys)) = reach(&st, &masks) {
            if swap {
                keys.insert(0, "Hold");
            }
            st = next;
            assert_eq!(t["g"], st.garbage_rows());
            route.push(keys);
        } else {
            return json!({"blocked":i});
        }
    }
    assert_eq!(st.garbage_rows(), 0);
    json!({"route":route})
}

fn main() {
    for line in io::stdin().lock().lines() {
        let req: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let result = if req.get("visible").is_some() {
            realize(&req)
        } else {
            replay(&req)
        };
        println!("{}", result);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    #[should_panic]
    fn cannot_hold_twice() {
        let mut st = Stacker::new(Ruleset::jstris_180().into(), Config::jstris_100l(Some(11)));
        play(&mut st, &[json!("Hold"), json!("Hold"), json!("HD")], None);
    }

    #[test]
    fn witness_succeeds_with_every_next_spawn() {
        // The witness uses all six known pieces. Supply an arbitrary seventh
        // at the simulator input only, never to a search or action selector.
        let result: Value = serde_json::from_str(include_str!(
            "../../research/finite9_cert/data/counterexample.json"
        ))
        .unwrap();
        let mut cells = vec![];
        for (i, row) in [
            "GGG.GGGGGG",
            "GGGG.GGGGG",
            "GGG.GGGGGG",
            "GGGGGGG.GG",
            "TT...JJ..I",
            "T.........",
        ]
        .iter()
        .enumerate()
        {
            for (j, c) in row.chars().enumerate() {
                if c != '.' {
                    cells.push(((i as u16, j as u16), c));
                }
            }
        }
        for p in "IJLOSTZ".chars() {
            let mut st = Stacker::from_jstris_state(
                Ruleset::jstris_180().into(),
                &cells,
                &[],
                'I',
                Some('S'),
                &['T', 'L', 'O', 'Z', 'J', p],
            );
            for keys in result["shorter_route"].as_array().unwrap() {
                assert!(st.garbage_rows() > 0);
                play(&mut st, keys.as_array().unwrap(), None);
            }
            assert_eq!(st.garbage_rows(), 0);
            assert_eq!(st.current_piece_type(), Some(p));
        }
    }
}
