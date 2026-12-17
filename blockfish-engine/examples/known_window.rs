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
    rc::Rc,
};

#[path = "support/challenger.rs"]
mod challenger;
#[path = "support/formal.rs"]
mod formal;
#[path = "support/route_features.rs"]
mod route_features;
#[path = "support/train_pair.rs"]
mod train_pair;
#[path = "support/route.rs"]
mod route;
#[path = "support/window_proof.rs"]
mod window_proof;

#[derive(Clone)]
struct Node {
    board: FastBoard,
    pos: usize,
    hold: Option<u8>,
    plan: Vec<FastPlace>,
}

impl Node {
    fn key(&self) -> (u8, usize) {
        (self.board.garbage_rows, self.plan.len())
    }
}

struct Search {
    gen: FastPlaceGen,
    shapes: FastShapeTable,
    nodes: usize,
    width: usize,
    clearance_probe: bool,
    certify: bool,
    audit_limit: Option<usize>,
    retain_setup: bool,
    proof_limit: usize,
}

// None at the cursor denotes an unrevealed current. Only a previously
// known held piece can then be locked, by committing a swap.
fn sources(
    pos: usize,
    hold: Option<u8>,
    q: &[u8],
    used: bool,
) -> Vec<(u8, bool, usize, Option<u8>)> {
    let cur = q.get(pos).copied();
    let mut out = Vec::new();
    if let Some(p) = cur {
        out.push((p, false, pos + 1, hold));
    }
    if !used {
        if let Some(p) = hold {
            out.push((p, true, pos + 1, cur));
        } else if let (Some(p), Some(h)) = (q.get(pos + 1), cur) {
            out.push((*p, true, pos + 2, Some(h)));
        }
    }
    out
}

fn same(a: &FastPlace, b: &FastPlace) -> bool {
    a.did_hold == b.did_hold
        && a.color_idx == b.color_idx
        && a.norm_i == b.norm_i
        && a.norm_j == b.norm_j
        && a.tf.2 == b.tf.2
}

impl Search {
    fn setup_rating(&self, b: &FastBoard) -> i32 {
        let mut score = rating(b);
        if self.clearance_probe && b.garbage_rows > 0 {
            let g = b.garbage_rows as usize;
            let hole = !b.data[g - 1] & 1023;
            // At equal lock depth and garbage count, fewer cap cells
            // means more ordinary lines were cleared on the way.
            score += cap_material(b) * 200;
            // Finishing an ordinary row that covers the hole removes a blocker.
            for &row in &b.data[g..b.rows as usize] {
                if row & hole != 0 {
                    score += 40 * ((!row & 1023).count_ones() as i32);
                }
            }
        }
        score
    }

    fn children(&mut self, n: &Node, q: &[u8], used: bool) -> Vec<Node> {
        let mut out = Vec::new();
        for (piece, swap, pos, hold) in sources(n.pos, n.hold, q, used) {
            let mut places = Vec::new();
            self.gen
                .generate_for_state(&self.shapes, &n.board, Some(piece), None, &mut places);
            self.nodes += places.len();
            for mut fp in places {
                fp.did_hold = swap;
                let mut board = n.board;
                let orient = &self.shapes.shapes[piece as usize].orients[fp.tf.2 as usize];
                // Keep candidate witnesses below spawn/deadline ambiguity.
                if fp.norm_i + orient.mat_rows as i16 > 18 {
                    continue;
                }
                board.place_and_sift(orient, fp.norm_i, fp.norm_j);
                let mut plan = n.plan.clone();
                plan.push(fp);
                out.push(Node {
                    board,
                    pos,
                    hold,
                    plan,
                });
            }
        }
        out
    }

    fn extend(&mut self, start: Node, q: &[u8], used: bool, initial_g: u8) -> Option<Node> {
        let mut best = if start.plan.is_empty() {
            None
        } else {
            Some(start.clone())
        };
        let root = start.clone();
        let mut deepest = None;
        let mut layer = vec![start];
        while !layer.is_empty() {
            let mut next = Vec::new();
            let mut seen = HashSet::new();
            for n in layer {
                if n.board.garbage_rows == 0 {
                    continue;
                }
                let blocked = used && n.plan.is_empty();
                for c in self.children(&n, q, blocked) {
                    if seen.insert((c.board, c.pos, c.hold)) {
                        next.push(c);
                    }
                }
            }
            next.sort_by_cached_key(|c| (c.board.garbage_rows, self.setup_rating(&c.board)));
            if let Some(first) = next.first() {
                deepest = Some(first.clone());
                if best.as_ref().map_or(true, |b| first.key() < b.key()) {
                    best = Some(first.clone());
                }
                if first.board.garbage_rows == 0 {
                    break;
                }
            }
            next.truncate(self.width);
            layer = next;
        }
        // If no route dug garbage, rank setup by its deepest surviving endpoint.
        // The historical control discarded everything after its first placement.
        if (root.plan.is_empty() || self.retain_setup)
            && best
                .as_ref()
                .map_or(false, |b| b.board.garbage_rows == initial_g)
        {
            if self.retain_setup {
                return deepest.or(best);
            }
            let fp = deepest?.plan.first().copied()?;
            return self
                .children(&root, q, used)
                .into_iter()
                .find(|c| same(&c.plan[0], &fp));
        }
        best
    }

    fn choose(
        &mut self,
        snap: &Snapshot,
        g: u16,
        used: bool,
        saved: &mut Vec<FastPlace>,
        rec: &mut Value,
        deadline: &[char],
    ) -> Option<FastPlace> {
        let started = self.certify.then(cpu_us);
        let q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
        let root = Node {
            board: FastBoard::from_basic_matrix(&snap.matrix, g),
            pos: 0,
            hold: snap.hold.map(|c| color_to_idx(c) as u8),
            plan: vec![],
        };
        let mut incumbent = root.clone();
        for fp in saved.iter() {
            let blocked = used && incumbent.plan.is_empty();
            incumbent = self
                .children(&incumbent, &q, blocked)
                .into_iter()
                .find(|c| same(c.plan.last().unwrap(), fp))
                .expect("previously verified suffix must remain executable");
        }
        let old_key = incumbent.key();
        let old = if saved.is_empty() {
            None
        } else {
            self.extend(incumbent, &q, false, root.board.garbage_rows)
        };
        let fresh = self.extend(root.clone(), &q, used, root.board.garbage_rows);
        // Compare executable endpoints. In particular a long, unreachable
        // setup suffix must not displace a verified incumbent.
        let mut shortened = 0;
        let mut checked = |route: Option<Node>| -> Option<Node> {
            let route = route?;
            if !self.retain_setup || route.board.garbage_rows != root.board.garbage_rows {
                return Some(route);
            }
            let count = verify_plan(&root, &route, &q, used, deadline, &self.shapes).len();
            if count == route.plan.len() {
                return Some(route);
            }
            shortened += 1;
            if count == 0 {
                return None;
            }
            let mut n = root.clone();
            for fp in &route.plan[..count] {
                let blocked = used && n.plan.is_empty();
                n = self
                    .children(&n, &q, blocked)
                    .into_iter()
                    .find(|c| same(c.plan.last().unwrap(), fp))
                    .unwrap();
            }
            Some(n)
        };
        let old = checked(old);
        let fresh = checked(fresh);
        let fresh_key = fresh.as_ref().map(Node::key);
        let old_extended = old.as_ref().map(Node::key);
        let mut keep = old
            .as_ref()
            .map_or(false, |o| fresh_key.map_or(true, |k| o.key() <= k));
        if self.retain_setup {
            if let (Some(o), Some(f)) = (&old, &fresh) {
                if o.board.garbage_rows == root.board.garbage_rows
                    && f.board.garbage_rows == root.board.garbage_rows
                {
                    // Neither route reached a dig. Compare the setup at the same
                    // horizon where possible, retaining the incumbent on a tie.
                    let setup_key =
                        |n: &Node| (std::cmp::Reverse(n.plan.len()), self.setup_rating(&n.board));
                    keep = setup_key(o) <= setup_key(f);
                }
            }
        }
        let chosen = if keep { old.unwrap() } else { fresh? };
        let initial_key = chosen.key();
        let (chosen, closed, queries) = if self.certify {
            window_proof::improve(self, &root, &q, used, chosen, self.proof_limit)
        } else {
            (chosen, false, Value::Null)
        };
        let exact_switch = chosen.key() < initial_key;
        let keep = keep && !exact_switch;
        let keys = verify_plan(&root, &chosen, &q, used, deadline, &self.shapes);
        assert_eq!(
            keys.len(),
            chosen.plan.len(),
            "candidate must replay in full"
        );
        let digs = g as u8 - chosen.board.garbage_rows;
        let non_o = q
            .iter()
            .copied()
            .chain(root.hold)
            .filter(|&p| idx_to_color(p as usize).as_char() != 'O')
            .count();
        let upper = (g as usize).min(non_o);
        // Adjacent distinct single-hole rows imply <=1 garbage line per lock.
        let certified = usize::from(digs) == upper && chosen.plan.len() == upper;
        let entry = json!({"old":old_key,"extended":old_extended,"fresh":fresh_key,"kept":keep,
            "digs":digs,"locks":chosen.plan.len(),"upper":upper,"certified":certified,"keys":keys});
        let mut entry = entry;
        if self.clearance_probe {
            entry["endpoint_rows"] = json!(chosen.board.data[..chosen.board.rows as usize]
                .iter()
                .map(|row| row & 1023)
                .collect::<Vec<_>>());
        }
        if self.retain_setup {
            entry["shortened_routes"] = json!(shortened);
        }
        if self.certify {
            entry["cpu_us"] = json!(cpu_us() - started.unwrap());
            entry["queries"] = queries;
            entry["exact_improved"] = json!(exact_switch);
            entry["certified"] = json!(certified || closed);
            if let Some(limit) = self.audit_limit.filter(|_| !certified && !closed) {
                let start = cpu_us();
                let (alt, optimal, tests) =
                    window_proof::improve(self, &root, &q, used, chosen.clone(), limit);
                let keys = verify_plan(&root, &alt, &q, used, deadline, &self.shapes);
                assert_eq!(keys.len(), alt.plan.len());
                entry["audit"] = json!({"limit":limit,"digs":g as u8-alt.board.garbage_rows,
                    "locks":alt.plan.len(),"keys":keys,"certified":optimal,"queries":tests,"cpu_us":cpu_us()-start});
            }
        }
        if !rec["plans"].is_array() {
            rec["plans"] = json!([]);
        }
        rec["plans"].as_array_mut().unwrap().push(entry);
        *saved = chosen.plan;
        saved.first().copied()
    }
}

// Recreate the finite environment only from public cells and sources. Unknown
// padding may spawn, but the source-state check forbids locking those pieces.
fn public_stacker(root: &Node, q: &[u8]) -> Stacker {
    let mut cells = Vec::new();
    for y in 0..root.board.rows {
        for x in 0..10 {
            if root.board.data[y as usize] & (1 << x) != 0 {
                cells.push((
                    (u16::from(y), x),
                    if y < root.board.garbage_rows {
                        'G'
                    } else {
                        'T'
                    },
                ));
            }
        }
    }
    let color = |p: u8| idx_to_color(p as usize).as_char();
    let next: Vec<_> = q[1..].iter().copied().map(color).collect();
    Stacker::from_jstris_state(
        Rc::new(Ruleset::jstris_180()),
        &cells,
        &[],
        color(q[0]),
        root.hold.map(color),
        &next,
    )
}

fn verify_plan(
    root: &Node,
    n: &Node,
    q: &[u8],
    used: bool,
    deadline: &[char],
    shapes: &FastShapeTable,
) -> Vec<String> {
    assert!(deadline.iter().all(|&c| c == ' '));
    let mut st = public_stacker(root, q);
    let color = |p: u8| idx_to_color(p as usize).as_char();
    let table = shape::jstris_180();
    let mut finder = FinesseFinder::new();
    let mut board = root.board;
    let mut keys = Vec::new();
    let (mut pos, mut hold) = (0, root.hold);
    for (i, fp) in n.plan.iter().enumerate() {
        let (_, _, p, h) = sources(pos, hold, q, used && i == 0)
            .into_iter()
            .find(|v| v.0 == fp.color_idx && v.1 == fp.did_hold)
            .unwrap();
        pos = p;
        hold = h;
        let snap = st.snapshot().unwrap();
        let sr = table.shape(idx_to_color(fp.color_idx as usize)).unwrap();
        let mut path = finder
            .find(&snap.matrix, sr, sr.normalize(fp.tf))
            .expect("candidate has input path");
        if fp.did_hold {
            path.insert(0, Input::Hold);
        }
        let orient = &shapes.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        board.place_and_sift(orient, fp.norm_i, fp.norm_j);
        let matches = |s: &Stacker| {
            if s.is_top_out() || s.garbage_rows() != board.garbage_rows as usize {
                return false;
            }
            FastBoard::from_basic_matrix(&s.snapshot().unwrap().matrix, board.garbage_rows.into())
                == board
        };
        let mut trial = st.clone();
        trial.run(path.iter().copied());
        assert_eq!(trial.current_piece_type(), Some(color(fp.color_idx)));
        trial.hard_drop();
        if matches(&trial) {
            st = trial;
        } else {
            // The matrix finesse path can miss the target from the real spawn.
            // Recover an executable input path in the simulator's movement graph.
            path.clear();
            if fp.did_hold {
                assert!(st.hold());
                path.push(Input::Hold);
            }
            let mut queue = std::collections::VecDeque::from([(st.clone(), path)]);
            let mut seen = HashSet::new();
            let recovered = loop {
                let Some((state, moves)) = queue.pop_front() else {
                    break None;
                };
                let (_, y, x, rot, _) = state.current_piece().unwrap();
                if !seen.insert((y, x, rot.rem_euclid(4))) {
                    continue;
                }
                let mut locked = state.clone();
                locked.hard_drop();
                if matches(&locked) {
                    break Some((locked, moves));
                }
                for key in [
                    Input::Left,
                    Input::Right,
                    Input::CW,
                    Input::CCW,
                    Input::Rot180,
                    Input::SD,
                ] {
                    let mut next = state.clone();
                    next.input(key);
                    let mut sequence = moves.clone();
                    sequence.push(key);
                    queue.push_back((next, sequence));
                }
            };
            if let Some((locked, moves)) = recovered {
                st = locked;
                path = moves;
            } else {
                break;
            }
        }
        keys.push(format!("{:?}", path));
    }
    keys
}

fn cap_material(b: &FastBoard) -> i32 {
    b.data[b.garbage_rows as usize..b.rows as usize]
        .iter()
        .map(|row| (row & 1023).count_ones() as i32)
        .sum()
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
    if std::env::args().nth(1).as_deref() == Some("--audit-streams") {
        train_pair::audit_streams(records);
        return;
    }
    if matches!(std::env::args().nth(1).as_deref(), Some("--route-features" | "--nine-features" | "--nine-joins")) {
        route_features::export(records);
        return;
    }
    if std::env::args().nth(1).as_deref() == Some("--train-pairs") {
        train_pair::generate(records);
        return;
    }
    if std::env::args().nth(1).as_deref() == Some("--offline-physical") {
        println!("{}", window_proof::offline_physical(&records[0]));
        return;
    }
    if std::env::args().nth(1).as_deref() == Some("--offline-lower") {
        println!("{}", window_proof::offline_lower(&records[0]));
        return;
    }
    if std::env::args().nth(1).as_deref() == Some("--bounded-finish") {
        println!("{}", window_proof::bounded_finish(&records[0]));
        return;
    }
    if std::env::args().nth(1).as_deref() == Some("--finish-branch") {
        println!("{}", window_proof::finish_branch(&records[0]));
        return;
    }
    if std::env::args().nth(1).as_deref() == Some("--audit-query") {
        let args: Vec<_> = std::env::args()
            .skip(2)
            .map(|v| v.parse::<usize>().unwrap())
            .collect();
        println!(
            "{}",
            window_proof::audit_geometry(records.into_iter().next().unwrap(), args[0], args[1])
        );
        return;
    }
    let args = &records[0]["args"];
    let seed = args[0].as_str().unwrap().parse().unwrap();
    let goal: usize = args[1].as_str().unwrap().parse().unwrap();
    let prefix: usize = std::env::args().nth(1).unwrap().parse().unwrap();
    let mut cfg = Config::jstris_100l(Some(seed));
    cfg.garbage.total_lines = Some(goal);
    let mut game = Stacker::new(Ruleset::jstris_180().into(), cfg);
    let mode = std::env::args().nth(3);
    let probe = mode.as_deref() == Some("clearance-probe");
    let single = mode.as_deref() == Some("single-route");
    let mut judge = single.then(route::Judge::new);
    let hybrid = single || mode.as_deref() == Some("challenge");
    let mut bc = hybrid.then(challenger::baseline);
    let mut tracker = blockfish::ai::BagTracker::new();
    let mut audit_done = false;
    let mut solver = Search {
        clearance_probe: hybrid || probe || mode.as_deref() == Some("clearance-race"),
        retain_setup: std::env::args().nth(4).as_deref() == Some("retain-setup"),
        audit_limit: std::env::args()
            .nth(4)
            .filter(|s| s != "retain-setup")
            .map(|s| s.parse().unwrap()),
        proof_limit: if hybrid {
            2_000_000
        } else if std::env::args().nth(3).as_deref() == Some("clearance-probe") {
            2_000_000
        } else if std::env::args().nth(3).as_deref() == Some("certify-high") {
            240_000
        } else {
            window_proof::STATE_LIMIT
        },
        certify: matches!(
            std::env::args().nth(3).as_deref(),
            Some(
                "certify"
                    | "certify-high"
                    | "clearance-probe"
                    | "clearance-race"
                    | "challenge"
                    | "single-route"
            )
        ),
        gen: FastPlaceGen::new(),
        shapes: FastShapeTable::jstris_180(),
        nodes: 0,
        width: std::env::args()
            .nth(2)
            .map(|s| s.parse().unwrap())
            .unwrap_or(96),
    };
    let mut cleared = 0;
    let mut elapsed = 0;
    let mut saved = Vec::new();
    println!(
        "{}",
        json!({"args":[args[0],goal.to_string(),prefix.to_string(),"finite",if solver.certify {"rolling-exact"} else {"known-window"}]})
    );
    let mut status = "cap";
    let mut pieces = 0;
    for turn in 0..prefix + 48 {
        let snap = game.snapshot().unwrap();
        let mask = tracker.observe(snap.hold, &snap.queue);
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
            let mut anchor = bc
                .as_mut()
                .map(|ai| challenger::propose(ai, &snap, g, mask));
            let mut obs = snap;
            let mut obs_mask = mask;
            loop {
                if single {
                    saved.clear();
                }
                let _proposal = match solver.choose(
                    &obs,
                    g as u16,
                    !path.is_empty(),
                    &mut saved,
                    &mut rec,
                    game.deadline(),
                ) {
                    Some(p) => p,
                    None => {
                        status = "no_move";
                        break;
                    }
                };
                let anchor_moves = anchor.take();
                let candidate = parse(
                    rec["plans"].as_array().unwrap().last().unwrap()["keys"][0]
                        .as_str()
                        .unwrap(),
                );
                let moves = if let Some(j) = judge.as_mut() {
                    let entry = j.select(
                        &mut solver,
                        &obs,
                        obs_mask,
                        g,
                        anchor_moves.unwrap(),
                        rec["plans"].as_array().unwrap().last().unwrap(),
                        !path.is_empty(),
                        turn,
                    );
                    if !rec["routes"].is_array() {
                        rec["routes"] = json!([]);
                    }
                    rec["routes"].as_array_mut().unwrap().push(entry);
                    j.route[0].clone()
                } else if let Some(base) = anchor_moves {
                    let (take, same_first, verdict) = challenger::compare(
                        &solver,
                        &obs,
                        g,
                        &base,
                        &candidate,
                        &rec["plans"].as_array().unwrap().last().unwrap(),
                        !path.is_empty(),
                        &mut audit_done,
                    );
                    if !rec["comparisons"].is_array() {
                        rec["comparisons"] = json!([]);
                    }
                    rec["comparisons"].as_array_mut().unwrap().push(verdict);
                    if !take && !same_first {
                        saved.clear();
                    }
                    if take {
                        candidate
                    } else {
                        base
                    }
                } else {
                    candidate
                };
                if moves.first() == Some(&Input::Hold) && obs.hold.is_none() {
                    assert!(game.hold());
                    path.push(Input::Hold);
                    let revealed = game.snapshot().unwrap();
                    assert_eq!(&revealed.queue[..5], &obs.queue[1..]);
                    rec["after_hold_queue"] = json!(game.next());
                    if let Some(first) = saved.first_mut() {
                        first.did_hold = false;
                    }
                    if hybrid {
                        anchor = Some(moves[1..].to_vec());
                    }
                    if let Some(j) = judge.as_mut() {
                        j.route[0].remove(0);
                        obs_mask = route::consume(
                            obs_mask,
                            color_to_idx(*revealed.queue.last().unwrap()) as u8,
                        );
                    }
                    obs = revealed;
                    continue;
                }
                if let Some(j) = judge.as_mut() {
                    j.route.remove(0);
                }
                if !saved.is_empty() {
                    saved.remove(0);
                }
                if probe {
                    let plan = rec["plans"].as_array().unwrap().last().unwrap();
                    let mut audit = game.clone();
                    let mut labels: Vec<usize> = (0..21).collect();
                    let mut removed = Vec::new();
                    for keys in plan["keys"].as_array().unwrap() {
                        audit.run(parse(keys.as_str().unwrap()));
                        let (piece, y, x, rot) = audit.current_piece_ghost().unwrap();
                        let mut masks = [0u16; 21];
                        for ((r, c), _) in audit.matrix() {
                            masks[r as usize] |= 1 << c;
                        }
                        assert!(audit.deadline().iter().all(|&v| v == ' '));
                        for (dy, dx) in audit.ruleset().coords(piece, rot) {
                            masks[(y + dy as i16) as usize] |= 1 << (x + dx as i16);
                        }
                        let full: Vec<_> = (0..21).filter(|&y| masks[y] == 1023).collect();
                        let ids: Vec<_> = full.iter().map(|&y| labels[y]).collect();
                        assert_eq!(audit.hard_drop().0, full.len());
                        for y in full.into_iter().rev() {
                            labels.remove(y);
                        }
                        labels.resize(21, usize::MAX);
                        removed.push(ids);
                    }
                    rec["cleared_initial_rows_by_lock"] = json!(removed);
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
        if probe && turn == prefix {
            return;
        }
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

#[cfg(test)]
mod tests {
    use super::sources;

    #[test]
    fn exhaust_distinct_known_tokens_without_reusing_one() {
        fn walk(pos: usize, hold: Option<u8>, mask: u8, count: usize) {
            let q = [0, 1, 2, 3, 4, 5];
            let choices = sources(pos, hold, &q, false);
            if choices.is_empty() {
                assert_eq!(mask.count_ones() as usize, count);
            }
            for (p, _, j, h) in choices {
                let bit = 1 << p;
                assert_eq!(mask & bit, 0);
                walk(j, h, mask | bit, count);
            }
        }
        walk(0, Some(6), 0, 7);
        walk(0, None, 0, 6);
    }

    #[test]
    fn last_known_hold_can_be_played_over_an_unknown_current() {
        assert_eq!(
            sources(6, Some(2), &[0; 6], false),
            vec![(2, true, 7, None)]
        );
        assert!(sources(7, None, &[0; 6], false).is_empty());
        assert_eq!(
            sources(0, Some(1), &[2, 3], true),
            vec![(2, false, 1, Some(1))]
        );
    }
}
