//! One public decision before a single-hole reveal. See research/sol_reveal.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
        BeamConfig, FastAI, GameContext, SpatialValueModel,
    },
    BasicMatrix, Input, StackerExt,
};
use serde_json::{json, Value};
use std::sync::Arc;

fn keys(v: &[Input]) -> Vec<String> {
    v.iter().map(|i| format!("{:?}", i)).collect()
}
fn matrix(b: FastBoard) -> BasicMatrix {
    let mut m = BasicMatrix::with_cols(10);
    for i in 0..b.rows {
        for j in 0..10 {
            if b.data[i as usize] & (1 << j) != 0 {
                m.set((i as u16, j));
            }
        }
    }
    m
}
fn lock(sh: &FastShapeTable, b: &mut FastBoard, p: FastPlace) -> (u8, u8) {
    let o = &sh.shapes[p.color_idx as usize].orients[p.tf.2 as usize];
    let (lines, d, _) = b.place_and_sift(o, p.norm_i, p.norm_j);
    assert!(d <= 1);
    (lines, d)
}
struct Engine {
    ai: FastAI,
    sh: FastShapeTable,
    gen: FastPlaceGen,
}
impl Engine {
    fn gen(&mut self, b: &FastBoard, c: u8, h: u8) -> Vec<FastPlace> {
        let mut v = Vec::new();
        self.gen
            .generate_for_state(&self.sh, b, Some(c), Some(h), &mut v);
        v
    }
    fn roots(&mut self, b: FastBoard, c: u8, h: u8, inc: FastPlace) -> Vec<FastPlace> {
        let mut roots = vec![inc];
        let mut ids = vec![];
        for p in std::iter::once(inc).chain(self.gen(&b, c, h)) {
            let mut after = b;
            let (_, d) = lock(&self.sh, &mut after, p);
            if d != 1 {
                if ids.is_empty() {
                    return vec![];
                }
                continue;
            }
            let id = (after, if p.did_hold { c } else { h });
            if !ids.contains(&id) {
                if !ids.is_empty() {
                    roots.push(p);
                }
                ids.push(id);
            }
            if roots.len() == 3 {
                break;
            }
        }
        roots
    }
    fn run(&mut self, seed: u64, probe: bool) -> Value {
        let mut st = Stacker::new(
            Ruleset::jstris_180().into(),
            Config::jstris_100l(Some(seed)),
        );
        let mut mask = 127u8;
        let mut prefix = vec![];
        let mut r = 100usize;
        let mut stages = [0; 3];
        for n in 0..110 {
            if n + r > 161 || r < 15 || st.is_top_out() {
                break;
            }
            let snap = st.snapshot().unwrap();
            let g = st.garbage_rows();
            let q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
            assert_eq!(q.len(), 6);
            for &c in &q[if n == 0 { 0 } else { 5 }..] {
                see(&mut mask, c);
            }
            let ctx = GameContext {
                garbage_rows: Some(g as u16),
                remaining_garbage: Some(r as u16),
                next_bag_mask: Some(mask),
            };
            let mut mv = self.ai.search_with_ctx(&snap, ctx).unwrap();
            let b = FastBoard::from_basic_matrix(&snap.matrix, g as u16);
            if g == 3
                && snap.hold.is_some()
                && b.rows <= 7
                && st.deadline().iter().all(|&c| c == ' ')
            {
                stages[0] += 1;
                let h = color_to_idx(snap.hold.unwrap()) as u8;
                let roots = self.roots(b, q[0], h, mv.best_place);
                if !roots.is_empty() {
                    stages[1] += 1;
                }
                if roots.len() >= 2 {
                    stages[2] += 1;
                    let mut rows = vec![vec!['.'; 10]; b.rows as usize];
                    for ((i, j), ch) in st.matrix() {
                        rows[i as usize][j as usize] = ch;
                    }
                    let rows: Vec<String> = rows.iter().map(|v| v.iter().collect()).collect();
                    let table = if probe {
                        Value::Null
                    } else {
                        self.table(b, &q, h, mask, roots)
                    };
                    return json!({"seed":seed,"prefix":prefix,"n":n,"r":r,"stages":stages,"rows":rows,"q":q,"h":h,"mask":mask,"inc":keys(&mv.inputs),"table":table});
                }
            }
            let mut cmd = vec![];
            if snap.hold.is_none() && mv.best_place.did_hold {
                assert_eq!(mv.inputs.remove(0), Input::Hold);
                assert!(st.hold());
                cmd.push(Input::Hold);
                let obs = st.snapshot().unwrap();
                assert_eq!(obs.queue[..5], snap.queue[1..]);
                see(&mut mask, color_to_idx(obs.queue[5]) as u8);
                if let Some(new) = self.ai.search_after_hold(
                    &obs,
                    GameContext {
                        next_bag_mask: Some(mask),
                        ..ctx
                    },
                ) {
                    assert!(!new.best_place.did_hold);
                    mv = new;
                }
            }
            assert_eq!(mv.inputs.pop(), Some(Input::HD));
            st.run(mv.inputs.iter().copied());
            let mut after = b;
            let (l, d) = lock(&self.sh, &mut after, mv.best_place);
            assert_eq!(st.hard_drop(), (l as usize, d as usize));
            r -= d as usize;
            let add = if l == 0 {
                9 - after.garbage_rows as usize
            } else {
                usize::from(d > 0 && after.garbage_rows < 3)
            };
            assert_eq!(st.garbage_rows(), after.garbage_rows as usize + add);
            if !st.is_top_out() {
                let post = FastBoard::from_basic_matrix(
                    &st.snapshot().unwrap().matrix,
                    st.garbage_rows() as u16,
                );
                assert_eq!(post.rows as usize, after.rows as usize + add);
                assert_eq!(
                    &post.data[add..post.rows as usize],
                    &after.data[..after.rows as usize]
                );
            }
            cmd.extend(mv.inputs);
            cmd.push(Input::HD);
            prefix.push(keys(&cmd));
        }
        json!({"seed":seed,"prefix":prefix,"r":r,"stages":stages,"table":null})
    }
}
fn see(mask: &mut u8, c: u8) {
    assert_ne!(*mask & (1 << c), 0);
    *mask ^= 1 << c;
    if *mask == 0 {
        *mask = 127;
    }
}
fn main() {
    let mut model = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
    model.prepare_fast();
    let mut e = Engine {
        ai: FastAI::new(BeamConfig {
            spatial_model: Some(Arc::new(model)),
            rollout_top_k: 0,
            beam_width: 24,
            max_per_root: 8,
            bag_det_extend: true,
            simulate_cheese_spawn: true,
            jstris_official_rules: true,
            root_pimc_worlds: 0,
            exact_mlp_bound: true,
            no_hallucinated_goal: true,
            endgame_solver: false,
            ..BeamConfig::default()
        }),
        sh: FastShapeTable::jstris_180(),
        gen: FastPlaceGen::new(),
    };
    let args: Vec<_> = std::env::args().collect();
    if args[1] == "stress" {
        let start = args[2].parse::<u64>().unwrap();
        let mut hits = 0;
        for seed in start..start + args[3].parse::<u64>().unwrap() {
            let r = e.stress(seed, true);
            if r.get("reject").is_none() {
                hits += 1;
            }
            println!("{}", r);
            if hits == args[4].parse::<usize>().unwrap() {
                break;
            }
        }
        return;
    }
    if args[1] == "case" {
        println!("{}", e.stress(args[2].parse().unwrap(), false));
        return;
    }
    println!("{}", e.run(args[1].parse().unwrap(), args.len() > 2));
}
impl Engine {
    // The whole six-lock construction is chosen before observing the second bag.
    fn streak(&mut self, b: FastBoard, q: &[u8], h: u8, path: &mut Vec<FastPlace>) -> bool {
        if q.is_empty() {
            for c in 0..7 {
                let mut ids = vec![];
                for p in self.gen(&b, c, h) {
                    let mut next = b;
                    if lock(&self.sh, &mut next, p).1 == 1 {
                        let id = (next, if p.did_hold { c } else { h });
                        if !ids.contains(&id) {
                            ids.push(id);
                        }
                        if ids.len() >= 2 {
                            return true;
                        }
                    }
                }
            }
            return false;
        }
        let c = q[0];
        for p in self.gen(&b, c, h) {
            if path.is_empty() && p.did_hold {
                continue;
            }
            let mut next = b;
            if lock(&self.sh, &mut next, p).1 != 1 {
                continue;
            }
            path.push(p);
            if self.streak(next, &q[1..], if p.did_hold { c } else { h }, path) {
                return true;
            }
            path.pop();
        }
        false
    }
    fn stress(&mut self, seed: u64, probe: bool) -> Value {
        let mut st = Stacker::new(
            Ruleset::jstris_180().into(),
            Config::jstris_100l(Some(seed)),
        );
        let mut mask = 127;
        for &c in &st.snapshot().unwrap().queue {
            see(&mut mask, color_to_idx(c) as u8);
        }
        assert!(st.hold());
        let s = st.snapshot().unwrap();
        let q: Vec<u8> = s.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
        see(&mut mask, q[5]);
        assert_eq!(mask, 127);
        let mut path = vec![];
        if !self.streak(
            FastBoard::from_basic_matrix(&s.matrix, 9),
            &q,
            color_to_idx(s.hold.unwrap()) as u8,
            &mut path,
        ) {
            return json!({"seed":seed,"reject":"no_path"});
        }
        assert!(!path[0].did_hold); // O in hold or a needed swap would violate the phase.
        let mut prefix = vec![];
        for p in path {
            let v = self
                .ai
                .inputs_for_place(&st.snapshot().unwrap().matrix, p)
                .unwrap();
            st.run(v[..v.len() - 1].iter().copied());
            assert_eq!(st.hard_drop().1, 1);
            let mut inputs = keys(&v);
            if prefix.is_empty() {
                inputs.insert(0, "Hold".to_string());
            }
            prefix.push(inputs);
            see(
                &mut mask,
                color_to_idx(st.snapshot().unwrap().queue[5]) as u8,
            );
        }
        let snap = st.snapshot().unwrap();
        assert_eq!(st.garbage_rows(), 3);
        assert_eq!(mask.count_ones(), 1);
        let b = FastBoard::from_basic_matrix(&snap.matrix, 3);
        let q: Vec<u8> = snap.queue.iter().map(|&c| color_to_idx(c) as u8).collect();
        let h = color_to_idx(snap.hold.unwrap()) as u8;
        let mv = self
            .ai
            .search_with_ctx(
                &snap,
                GameContext {
                    garbage_rows: Some(3),
                    remaining_garbage: Some(94),
                    next_bag_mask: Some(mask),
                },
            )
            .unwrap();
        let roots = self.roots(b, q[0], h, mv.best_place);
        if roots.len() < 2 {
            return json!({"seed":seed,"reject":if roots.is_empty(){"inc_no_dig"}else{"one_root"}});
        }
        let mut rows = vec![vec!['.'; 10]; b.rows as usize];
        for ((i, j), ch) in st.matrix() {
            rows[i as usize][j as usize] = ch;
        }
        let rows: Vec<String> = rows.iter().map(|v| v.iter().collect()).collect();
        let table = if probe {
            Value::Null
        } else {
            self.table(b, &q, h, mask, roots)
        };
        json!({"seed":seed,"prefix":prefix,"n":6,"r":94,"rows":rows,"q":q,"h":h,"mask":mask,"inc":keys(&mv.inputs),"table":table})
    }
}
// The rows below Y are collision-equivalent until dig four. Never evaluate
// their hole columns. Keep absolute height, refill timing and all cap cells.
#[derive(Clone)]
struct Node {
    b: FastBoard,
    h: u8,
    d: u8,
    path: Vec<FastPlace>,
    rank: (u8, u8, u32, u32),
}
fn step(sh: &FastShapeTable, n: &Node, p: FastPlace, y: Option<u8>) -> Option<Node> {
    let mut b = n.b;
    let (l, d) = lock(sh, &mut b, p);
    let add = if l == 0 {
        9 - b.garbage_rows
    } else {
        u8::from(d > 0 && b.garbage_rows < 3)
    };
    if b.rows + add > 15 {
        return None;
    }
    for _ in 0..add {
        let prev = (!b.data[0]).trailing_zeros() as u8;
        let hole = y.unwrap_or((prev + 1) % 10);
        assert_ne!(hole, prev);
        b.data.copy_within(..b.rows as usize, 1);
        b.data[0] = !(1 << hole);
        b.rows += 1;
        b.garbage_rows += 1;
    }
    let g = b.garbage_rows;
    let mut heights = [0u8; 10];
    let mut blocks = 0u32;
    for i in g..b.rows {
        let line = b.data[i as usize] & 1023;
        blocks += line.count_ones();
        for j in 0..10 {
            if line & (1 << j) != 0 {
                heights[j] = i - g + 1;
            }
        }
    }
    let gaps = heights.iter().map(|&v| v as u32).sum::<u32>() - blocks;
    let rough = heights.windows(2).map(|v| v[0].abs_diff(v[1]) as u32).sum();
    let mut path = n.path.clone();
    path.push(p);
    Some(Node {
        b,
        h: n.h,
        d: n.d + d,
        path,
        rank: (4 - n.d - d, b.rows - g, gaps, rough),
    })
}
impl Engine {
    fn expand(&mut self, n: &Node, c: u8) -> Vec<Node> {
        let mut v = vec![];
        for p in self.gen(&n.b, c, n.h) {
            if let Some(mut next) = step(&self.sh, n, p, None) {
                if p.did_hold {
                    next.h = c;
                }
                v.push(next);
            }
        }
        v
    }
    fn tail(&mut self, n: &Node, q: &[u8], horizon: usize, width: usize) -> Node {
        let mut beam = vec![n.clone()];
        for &c in &q[2..horizon] {
            let mut layer: Vec<_> = beam.iter().flat_map(|v| self.expand(v, c)).collect();
            layer.sort_by_key(|v| v.rank);
            layer.truncate(width);
            assert!(!layer.is_empty());
            if layer[0].d == 4 {
                return layer.remove(0);
            }
            beam = layer;
        }
        beam.remove(0)
    }
    fn table(&mut self, b: FastBoard, q: &[u8], h: u8, mask: u8, roots: Vec<FastPlace>) -> Value {
        let prev = (!b.data[0]).trailing_zeros() as u8;
        let initial = Node {
            b,
            h,
            d: 0,
            path: vec![],
            rank: (4, 0, 0, 0),
        };
        let mut rows = vec![];
        for (a, &fp) in roots.iter().enumerate() {
            let acmd = self.ai.inputs_for_place(&matrix(b), fp).unwrap();
            let mut common = None;
            for y in (0..10).filter(|&y| y != prev) {
                let mut first = step(&self.sh, &initial, fp, Some(y)).unwrap();
                assert_eq!((first.b.garbage_rows, first.d), (3, 1));
                if fp.did_hold {
                    first.h = q[0];
                }
                let mut choices = self.expand(&first, q[1]);
                choices.sort_by_key(|v| v.rank);
                choices.truncate(8);
                let signature: Vec<_> = choices
                    .iter()
                    .map(|v| {
                        let p = v.path[1];
                        (p.tf, p.did_hold)
                    })
                    .collect();
                assert_eq!(&signature, common.get_or_insert(signature.clone()));
                assert!(!choices.is_empty());
                for w in (0..7).filter(|&i| mask & (1 << i) != 0) {
                    let mut seven = q.to_vec();
                    seven.push(w);
                    let mut cells = vec![];
                    for n in &choices {
                        let mut traces = vec![];
                        for (horizon, width) in [(7, 8), (6, 8), (7, 24)] {
                            let leaf = self.tail(n, &seven, horizon, width);
                            let mut state = first.clone();
                            let mut path = vec![];
                            for &p in leaf.path.iter().skip(1) {
                                let cmd = self
                                    .ai
                                    .inputs_for_place(&matrix(state.b), p)
                                    .expect("need replayable policy");
                                state = step(&self.sh, &state, p, None).unwrap();
                                path.push(json!([
                                    cmd,
                                    state.d,
                                    state.b.rows,
                                    state.b.garbage_rows
                                ]));
                            }
                            assert_eq!(state.d, leaf.d);
                            traces.push(path);
                        }
                        cells.push(traces);
                    }
                    rows.push(json!({"a":a,"root":acmd,"y":y,"w":w,"cells":cells}));
                }
            }
        }
        json!(rows)
    }
}
