//! Replay an archived opening and solve the entire remaining finite task independently.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::ai::{
    fast::{color_to_idx, idx_to_color, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
    zero_profile::cpu_us,
    Snapshot,
};
use blockfish::{finesse::FinesseFinder, shape, Input, StackerExt};
use serde_json::{json, Value};
use std::{
    collections::HashSet,
    io::{self, BufRead},
};

#[derive(Clone)]
struct Node {
    board: FastBoard,
    hold: Option<u8>,
    pos: usize,
    first: Option<FastPlace>,
}

struct Search {
    gen: FastPlaceGen,
    shapes: FastShapeTable,
    nodes: usize,
    width: usize,
}

impl Search {
    fn children(&mut self, n: &Node, q: &[u8], forbid_hold: bool) -> Vec<Node> {
        let mut moves = Vec::new();
        let alt = if forbid_hold {
            None
        } else {
            n.hold.or_else(|| q.get(n.pos + 1).copied())
        };
        self.gen
            .generate_for_state(&self.shapes, &n.board, Some(q[n.pos]), alt, &mut moves);
        self.nodes += moves.len();
        moves
            .into_iter()
            .filter_map(|fp| {
                let mut board = n.board;
                let orient = &self.shapes.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                if fp.norm_i + orient.mat_rows as i16 >= 20 {
                    return None;
                }
                board.place_and_sift(orient, fp.norm_i, fp.norm_j);
                Some(Node {
                    board,
                    first: n.first.or(Some(fp)),
                    pos: n.pos + 1 + usize::from(fp.did_hold && n.hold.is_none()),
                    hold: if fp.did_hold { Some(q[n.pos]) } else { n.hold },
                })
            })
            .collect()
    }

    // Bounded budget search. Failure to find a plan never certifies UNSAT.
    fn finish(
        &mut self,
        n: &Node,
        q: &[u8],
        locks: usize,
        stop: usize,
        forbid_hold: bool,
    ) -> Option<FastPlace> {
        if n.board.garbage_rows == 0 {
            return n.first;
        }
        if locks < usize::from(n.board.garbage_rows) || self.nodes >= stop {
            return None;
        }
        let mut children = self.children(n, q, forbid_hold);
        children.retain(|c| usize::from(c.board.garbage_rows) < locks);
        children.sort_by_cached_key(|c| rating(&c.board));
        for c in children {
            if let Some(fp) = self.finish(&c, q, locks - 1, stop, false) {
                return Some(fp);
            }
            if self.nodes >= stop {
                break;
            }
        }
        None
    }

    fn choose(&mut self, snap: &Snapshot, g: u16, used: bool) -> Option<FastPlace> {
        let q: Vec<_> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
        let root = Node {
            board: FastBoard::from_basic_matrix(&snap.matrix, g),
            hold: snap.hold.map(|c| color_to_idx(c) as u8),
            pos: 0,
            first: None,
        };
        let horizon = q.len() - usize::from(root.hold.is_none());
        for locks in usize::from(g)..=horizon.min(usize::from(g) + 1) {
            let stop = self.nodes + 20_000 * (self.width / 96);
            if let Some(fp) = self.finish(&root, &q, locks, stop, used) {
                return Some(fp);
            }
        }
        let mut layer = vec![root];
        for depth in 0..horizon {
            let mut next = Vec::new();
            let mut seen = HashSet::new();
            for n in &layer {
                for c in self.children(n, &q, depth == 0 && used) {
                    if c.board.garbage_rows == 0 {
                        return c.first;
                    }
                    if seen.insert((c.board, c.hold, c.pos)) {
                        next.push(c);
                    }
                }
            }
            if next.is_empty() {
                break;
            }
            next.sort_by_cached_key(|c| rating(&c.board));
            next.truncate(self.width);
            layer = next;
        }
        layer.first()?.first
    }
}

// Rank by remaining digs, cap geometry and buried cells over each visible hole.
fn rating(b: &FastBoard) -> i32 {
    let g = b.garbage_rows as usize;
    let h = b.rows as usize;
    let cap = &b.data[g..h];
    let mut blocks = 0u16;
    let mut voids = 0;
    for &row in cap.iter().rev() {
        voids += (blocks & !row & 1023).count_ones() as i32;
        blocks |= row;
    }
    let mut cover = 0;
    for (distance, &row) in b.data[..g].iter().rev().enumerate() {
        let hole = !row & 1023;
        let above = cap.iter().filter(|&&r| r & hole != 0).count() as i32;
        cover += above * [28, 14, 8, 5, 4, 3, 2, 2, 1][distance];
    }
    120 * g as i32 + cover + 15 * voids + 4 * (h - g) as i32
}

fn parse(s: &str) -> Vec<Input> {
    s.trim_start_matches('[')
        .trim_end_matches(']')
        .split(", ")
        .filter(|s| !s.is_empty())
        .map(|s| match s {
            "CW" => Input::CW,
            "CCW" => Input::CCW,
            "Rot180" => Input::Rot180,
            "Left" => Input::Left,
            "Right" => Input::Right,
            "SD" => Input::SD,
            "Hold" => Input::Hold,
            _ => panic!("bad input"),
        })
        .collect()
}

fn main() {
    let records: Vec<Value> = io::stdin()
        .lock()
        .lines()
        .map(|l| serde_json::from_str(&l.unwrap()).unwrap())
        .collect();
    let args = &records[0]["args"];
    let seed = args[0].as_str().unwrap().parse().unwrap();
    let goal: usize = args[1].as_str().unwrap().parse().unwrap();
    let prefix: usize = std::env::args().nth(1).unwrap().parse().unwrap();
    let mut cfg = Config::jstris_100l(Some(seed));
    cfg.garbage.total_lines = Some(goal);
    let mut game = Stacker::new(Ruleset::jstris_180().into(), cfg);
    let mut solver = Search {
        gen: FastPlaceGen::new(),
        shapes: FastShapeTable::jstris_180(),
        nodes: 0,
        width: std::env::args()
            .nth(2)
            .map(|s| s.parse().unwrap())
            .unwrap_or(96),
    };
    let table = shape::jstris_180();
    let mut finder = FinesseFinder::new();
    let mut cleared = 0;
    let mut elapsed = 0;
    println!(
        "{}",
        json!({"args":[args[0],goal.to_string(),prefix.to_string(),"finite","duel"]})
    );
    let mut status = "cap";
    let mut pieces = 0;
    for turn in 0..prefix + 48 {
        let snap = game.snapshot().unwrap();
        let g = game.garbage_rows();
        let mut rows = [0u16; 20];
        for ((r, c), _) in game.matrix() {
            rows[r as usize] |= 1 << c;
        }
        let mut rec = json!({"turn":turn,"rows":rows,"deadline":game.deadline(),"cur":game.current_piece_type(),
            "hold":game.held(),"q":game.next(),"spawned":game.garbage_spawned(),"remaining":goal-cleared,"g":g});
        if turn <= prefix {
            for key in [
                "rows",
                "deadline",
                "cur",
                "hold",
                "q",
                "spawned",
                "remaining",
                "g",
            ] {
                assert_eq!(rec[key], records[turn + 1][key]);
            }
        }
        let mut path = Vec::new();
        if turn < prefix {
            path = parse(records[turn + 1]["path"].as_str().unwrap());
            game.run(path.clone());
        } else {
            assert_eq!(g, goal - cleared);
            let start = cpu_us();
            solver.nodes = 0;
            let mut obs = snap;
            loop {
                let fp = match solver.choose(&obs, g as u16, !path.is_empty()) {
                    Some(p) => p,
                    None => {
                        status = "no_move";
                        break;
                    }
                };
                if fp.did_hold && obs.hold.is_none() {
                    assert!(game.hold());
                    path.push(Input::Hold);
                    let revealed = game.snapshot().unwrap();
                    assert_eq!(&revealed.queue[..5], &obs.queue[1..]);
                    rec["after_hold_queue"] = json!(game.next());
                    obs = revealed;
                    continue;
                }
                let sr = table.shape(idx_to_color(fp.color_idx as usize)).unwrap();
                let moves = match finder.find(&obs.matrix, sr, sr.normalize(fp.tf)) {
                    Ok(p) => p,
                    Err(_) => {
                        status = "unreachable";
                        break;
                    }
                };
                if fp.did_hold {
                    game.input(Input::Hold);
                    path.push(Input::Hold);
                }
                game.run(moves.iter().copied());
                path.extend(moves);
                break;
            }
            elapsed += cpu_us() - start;
            rec["nodes"] = json!(solver.nodes);
            if status != "cap" {
                break;
            }
            pieces += 1;
        }
        rec["path"] = json!(format!("{:?}", path));
        println!("{}", rec);
        cleared += game.hard_drop().1;
        if game.is_top_out() {
            status = "topout";
            break;
        }
        if cleared == goal {
            status = "finish";
            break;
        }
    }
    println!(
        "{}",
        json!({"status":status,"pieces":pieces,"cleared":cleared,"policy_cpu_us":elapsed})
    );
}
