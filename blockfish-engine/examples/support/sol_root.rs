//! Counterfactual root test, invoked only by sol_budget_cut roots <seed>.
use super::*;
use blockfish::{
    ai::{
        fast::{idx_to_color, FastPlace},
        BeamResult, Snapshot,
    },
    Orientation,
};

#[derive(Serialize)]
struct Candidate {
    rank: usize,
    cmd: Vec<Input>,
    post: Vec<u16>,
    root_z: usize,
    lb: usize,
    tests: Vec<(Verdict, usize)>,
}
impl Candidate {
    fn last(&self) -> Verdict {
        self.tests.last().unwrap().0
    }
}
fn policy(m: Arc<SpatialValueModel>) -> FastAI {
    FastAI::new(BeamConfig {
        spatial_model: Some(m),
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
    })
}
fn rows(b: &FastBoard) -> Vec<u16> {
    b.data[..b.rows as usize].iter().map(|v| v & FULL).collect()
}
fn observe(st: &Stacker, snap: &Snapshot, n: usize, r: usize, mask: u8) -> Obs {
    let g = st.garbage_rows();
    let mut q = [0u8; 6];
    assert_eq!(snap.queue.len(), 6);
    for (j, &v) in snap.queue.iter().enumerate() {
        q[j] = color_to_idx(v) as u8;
    }
    Obs {
        n,
        r,
        g,
        rows: rows(&FastBoard::from_basic_matrix(&snap.matrix, g as u16)),
        deadline: st.deadline().iter().any(|&c| c != ' '),
        q,
        h: snap.hold.map(|v| color_to_idx(v) as u8),
        mask,
    }
}
fn context(o: &Obs) -> GameContext {
    GameContext {
        garbage_rows: Some(o.g as u16),
        remaining_garbage: Some(o.r as u16),
        next_bag_mask: Some(o.mask),
    }
}
fn apply(sh: &FastShapeTable, b: &mut FastBoard, f: FastPlace) -> (u8, u8) {
    let t = &sh.shapes[f.color_idx as usize].orients[f.tf.2 as usize];
    let (l, d, _) = b.place_and_sift(t, f.norm_i, f.norm_j);
    (l, d)
}

// Candidate generation sees only the public snapshot and the search output.
// Do not call slack() on a shifted queue: W is still hidden at decision time.
fn candidates(
    o: &Obs,
    snap: &Snapshot,
    sh: &FastShapeTable,
    ai: &mut FastAI,
    mv: &BeamResult,
    p: &Patterns,
) -> Vec<Candidate> {
    let board = FastBoard::from_basic_matrix(&snap.matrix, o.g as u16);
    let root = mv.best_place;
    let (l, d) = apply(sh, &mut board.clone(), root);
    let z = usize::from(root.color_idx != O && d == 0);
    let held = if root.did_hold { o.q[0] } else { o.h.unwrap() };
    let mut fps = vec![(0, root)];
    for (j, &(c, i, x, rot, swap, _)) in ai.last_top_candidates().iter().enumerate() {
        if swap != root.did_hold || c != idx_to_color(root.color_idx as usize).as_char() {
            continue;
        }
        let t = &sh.shapes[root.color_idx as usize].orients[rot as usize];
        fps.push((
            j + 1,
            FastPlace {
                color_idx: root.color_idx,
                tf: (
                    i - t.offset.0,
                    x - t.offset.1,
                    Orientation::from_u8(rot).unwrap(),
                ),
                norm_i: i,
                norm_j: x,
                did_hold: swap,
            },
        ));
    }
    let mut out: Vec<Candidate> = vec![];
    for (rank, f) in fps {
        let mut after = board;
        if apply(sh, &mut after, f) != (l, d) {
            continue;
        }
        let post = rows(&after);
        if out.iter().any(|r| r.post == post) {
            continue;
        }
        let cmd = if rank == 0 {
            mv.inputs.clone()
        } else if let Some(v) = ai.inputs_for_place(&snap.matrix, f) {
            v
        } else {
            continue;
        };
        let g = after.garbage_rows as usize;
        assert!(g >= 5 && g <= o.g);
        let mut b = Band { cap: [0; 4], k: 4 };
        for (dst, &v) in b.cap.iter_mut().zip(&post[g..]) {
            *dst = v;
        }
        // Remaining original garbage is unchanged; o.rows[0..g] is still valid.
        assert_eq!(post[..g], o.rows[..g]);
        let mut tests = vec![];
        let mut lb = z;
        for s in 0..=2 {
            let mut search = Search {
                p,
                o,
                nodes: 0,
                limit: MAX,
            };
            let v = search.visit(b, g, held, 1, 5, s);
            tests.push((v, search.nodes));
            if v != Verdict::Excluded {
                break;
            }
            lb += 1;
        }
        out.push(Candidate {
            rank,
            cmd,
            post,
            root_z: z,
            lb,
            tests,
        });
        if out.len() == 5 {
            break;
        }
    }
    out
}
fn choose(v: &[Candidate]) -> Option<(usize, Option<usize>)> {
    if v[0].last() == Verdict::Unknown {
        return None;
    }
    let alt = (1..v.len())
        .filter(|&i| v[i].last() == Verdict::Open && v[i].lb < v[0].lb)
        .min_by_key(|&i| v[i].lb)?;
    let control = (1..v.len()).find(|&i| v[i].last() != Verdict::Unknown && v[i].lb >= v[0].lb);
    Some((alt, control))
}

fn play(st: &mut Stacker, cmd: &[Input], mask: &mut u8) -> (usize, usize, u8) {
    assert_eq!(cmd.last(), Some(&Input::HD));
    st.run(cmd[..cmd.len() - 1].iter().copied());
    let c = st.current_piece_type().unwrap();
    let (l, d) = st.hard_drop();
    assert!(d <= 1);
    if !st.is_top_out() {
        see(mask, color_to_idx(st.snapshot().unwrap().queue[5]) as u8);
    }
    (l, d, u8::from(c != 'O' && d == 0))
}
fn rollout(
    model: Arc<SpatialValueModel>,
    mut st: Stacker,
    o: &Obs,
    fixed: &[Vec<Input>],
    lb: usize,
) -> Vec<Value> {
    let mut ai = policy(model);
    let (mut r, mut mask) = (o.r, o.mask);
    let mut trace = vec![];
    let mut z = 0;
    for j in 0..18 {
        let snap = st.snapshot().unwrap();
        let v = observe(&st, &snap, o.n + j, r, mask);
        let cmd = if j < fixed.len() {
            fixed[j].clone()
        } else {
            ai.search_with_ctx(&snap, context(&v)).unwrap().inputs
        };
        let (l, d, cost) = play(&mut st, &cmd, &mut mask);
        z += cost as usize;
        r -= d;
        let added = st.garbage_rows() + d - v.g;
        assert_eq!(
            added,
            if l == 0 {
                9 - v.g + d
            } else {
                usize::from(d > 0 && v.g - d < 3)
            }
        );
        trace.push(json!([v, cmd, l, d, z, added]));
        if st.is_top_out() {
            break;
        }
        if j == 5 {
            assert!(z >= lb);
        }
    }
    trace
}
fn evaluate(
    st: &Stacker,
    o: &Obs,
    v: &[Candidate],
    choice: (usize, Option<usize>),
    seed: u64,
    model: Arc<SpatialValueModel>,
) -> Vec<Value> {
    let mut result = vec![];
    let bag: Vec<char> = (0..7)
        .filter(|i| o.mask & (1 << i) != 0)
        .map(|i| idx_to_color(i).as_char())
        .collect();
    for j in 0..4 {
        let world = seed + 10_000_000 + 10 * (seed % 1000) + j;
        let mut live = st.clone();
        live.resample_unseen_piece_bag(&bag, world);
        live.resample_unseen_holes(world + 1_000_000);
        let mut arms = vec![];
        for a in [Some(0), Some(choice.0), choice.1].iter().flatten() {
            arms.push(rollout(
                model.clone(),
                live.clone(),
                o,
                std::slice::from_ref(&v[*a].cmd),
                v[*a].lb,
            ));
        }
        result.push(json!({"world":world,"arms":arms}));
    }
    result
}

pub(super) fn run(p: &Patterns, seed: u64) -> Value {
    let start = Instant::now();
    let cpu = cpu_ns();
    let mut model = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
    model.prepare_fast();
    let model = Arc::new(model);
    let sh = FastShapeTable::jstris_180();
    let mut ai = policy(model.clone());
    let mut st = Stacker::new(
        Ruleset::jstris_180().into(),
        Config::jstris_100l(Some(seed)),
    );
    let (mut r, mut mask) = (100usize, 127u8);
    for &c in &st.snapshot().unwrap().queue {
        see(&mut mask, color_to_idx(c) as u8);
    }
    let mut log = vec![];
    let mut results = vec![];
    let (mut bound_ns, mut policy_ns, mut eval_ns) = (0, 0, 0);
    for n in 0..=55 {
        let snap = st.snapshot().unwrap();
        let o = observe(&st, &snap, n, r, mask);
        let t = cpu_ns();
        let mut mv = ai.search_with_ctx(&snap, context(&o)).unwrap();
        policy_ns += cpu_ns() - t;
        let mut v = vec![];
        let mut choice = None;
        if n >= 12 && o.active() && o.g >= 6 && o.rows.len() <= o.g + 5 && o.slack() >= 10 {
            let t = cpu_ns();
            v = candidates(&o, &snap, &sh, &mut ai, &mv, p);
            choice = choose(&v);
            bound_ns += cpu_ns() - t;
        }
        if let Some(pair) = choice {
            let t = cpu_ns();
            results = evaluate(&st, &o, &v, pair, seed, model.clone());
            eval_ns = cpu_ns() - t;
        }
        let mut cmd = vec![];
        if o.h.is_none() && mv.best_place.did_hold {
            assert_eq!(mv.inputs.remove(0), Input::Hold);
            assert!(st.hold());
            cmd.push(Input::Hold);
            let obs = st.snapshot().unwrap();
            assert_eq!(obs.queue[..5], snap.queue[1..]);
            see(&mut mask, color_to_idx(obs.queue[5]) as u8);
            let mut ctx = context(&o);
            ctx.next_bag_mask = Some(mask);
            let t = cpu_ns();
            if let Some(new) = ai.search_after_hold(&obs, ctx) {
                assert!(!new.best_place.did_hold);
                mv = new;
            }
            policy_ns += cpu_ns() - t;
        }
        cmd.extend(mv.inputs.iter().copied());
        log.push(json!({"o":o,"inc":cmd,"set":v,"choice":choice}));
        if choice.is_some() {
            break;
        }
        let (_, d, _) = play(&mut st, &mv.inputs, &mut mask);
        r -= d;
    }
    json!({"seed":seed,"prefix":log,"results":results,"bound_ns":bound_ns,"policy_ns":policy_ns,"eval_ns":eval_ns,"cpu_ns":cpu_ns()-cpu,"wall":start.elapsed().as_secs_f64()})
}

// Offline evaluation, with no access to outcomes when constructing fixed paths.
#[derive(Deserialize)]
struct Witness {
    seed: u64,
    prefix: Vec<Vec<Input>>,
    o: Obs,
    path: Vec<Vec<Input>>,
    lb: usize,
}
pub(super) fn follow() {
    let mut model = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
    model.prepare_fast();
    let model = Arc::new(model);
    for line in std::io::stdin().lock().lines() {
        let c: Witness = serde_json::from_str(&line.unwrap()).unwrap();
        let start = cpu_ns();
        assert_eq!(c.path.len(), 6);
        assert_eq!(c.prefix.len(), c.o.n);
        let mut st = Stacker::new(
            Ruleset::jstris_180().into(),
            Config::jstris_100l(Some(c.seed)),
        );
        let mut r = 100;
        for cmd in &c.prefix {
            assert_eq!(cmd.last(), Some(&Input::HD));
            st.run(cmd[..cmd.len() - 1].iter().copied());
            r -= st.hard_drop().1;
        }
        let live = observe(&st, &st.snapshot().unwrap(), c.o.n, r, c.o.mask);
        assert_eq!(json!(live), json!(c.o));
        let bag: Vec<_> = (0..7)
            .filter(|i| c.o.mask & (1 << i) != 0)
            .map(|i| idx_to_color(i).as_char())
            .collect();
        let mut traces = vec![];
        for j in 0..4 {
            let w = c.seed + 10_000_000 + 10 * (c.seed % 1000) + j;
            let mut env = st.clone();
            env.resample_unseen_piece_bag(&bag, w);
            env.resample_unseen_holes(w + 1_000_000);
            let trace = rollout(model.clone(), env, &c.o, &c.path, c.lb);
            assert_eq!(trace.len(), 18);
            traces.push(json!([w, trace]));
        }
        println!(
            "{}",
            json!({"seed":c.seed,"traces":traces,"cpu_ns":cpu_ns()-start})
        );
    }
}

#[path = "sol_veto.rs"]
pub(crate) mod veto;
