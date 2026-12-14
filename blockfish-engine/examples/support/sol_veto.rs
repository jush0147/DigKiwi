//! Pre-lock filter. No environment, random seed, future piece or hole is an input.
use super::*;

#[derive(Deserialize)]
struct Query {
    o: Obs,
    keys: Vec<Vec<Input>>,
}

fn action(p: &Patterns, o: &Obs, keys: &[Input], public: &Stacker) -> Value {
    let t = cpu_ns();
    let swap = keys.first() == Some(&Input::Hold);
    if keys.last() != Some(&Input::HD)
        || keys[..keys.len() - 1].contains(&Input::HD)
        || keys.iter().filter(|&&k| k == Input::Hold).count() != usize::from(swap)
    {
        return json!({"status":"Skip"});
    }
    let mut st = public.clone();
    st.run(keys[..keys.len() - 1].iter().copied());
    let piece = if swap { o.h.unwrap() } else { o.q[0] };
    let held = if swap { o.q[0] } else { o.h.unwrap() };
    if st.current_piece_type() != Some(idx_to_color(piece as usize).as_char()) {
        return json!({"status":"Skip"});
    }
    // Public replica has no garbage reserve. No future hole can enter the filter.
    let (lines, d) = st.hard_drop();
    let g = st.garbage_rows();
    if st.is_top_out() || st.deadline().iter().any(|&v| v != ' ') || d > 1 || g + d != o.g {
        return json!({"status":"Skip"});
    }
    let snap = st.snapshot().unwrap();
    let post = rows(&FastBoard::from_basic_matrix(&snap.matrix, g as u16));
    if post.len() > 18 || post[..g] != o.rows[..g] {
        return json!({"status":"Skip"});
    }
    let z = i32::from(piece != O && d == 0);
    let allowance = o.slack() - z;
    let mut b = Band { cap: [0; 4], k: 4 };
    for (dst, &v) in b.cap.iter_mut().zip(&post[g..]) {
        *dst = v;
    }
    let mut search = Search {
        p,
        o,
        nodes: 0,
        limit: MAX,
    };
    let status = if allowance < 0 {
        Verdict::Excluded
    } else {
        search.visit(b, g, held, 1, 5.min(160 - o.n), allowance as usize)
    };
    json!({"status":status,"nodes":search.nodes,"z":z,"d":d,"lines":lines,"held":held,
           "post":post,"ns":cpu_ns()-t})
}

pub(crate) fn check(p: &Patterns) {
    let rules = std::rc::Rc::new(Ruleset::jstris_180());
    for line in std::io::stdin().lock().lines() {
        let Query { o, keys } = serde_json::from_str(&line.unwrap()).unwrap();
        let t = cpu_ns();
        let (status, nodes) = p.test(&o, 6, MAX);
        let mut results = vec![];
        if status == Verdict::Open && o.n < 161 {
            let mut board = vec![];
            for (i, &r) in o.rows.iter().enumerate() {
                for j in 0..10 {
                    if r & (1 << j) != 0 {
                        board.push(((i as u16, j as u16), if i < o.g { 'G' } else { 'T' }));
                    }
                }
            }
            let q: Vec<_> =
                o.q.iter()
                    .map(|&v| idx_to_color(v as usize).as_char())
                    .collect();
            let public = Stacker::from_jstris_state(
                rules.clone(),
                &board,
                &[],
                q[0],
                Some(idx_to_color(o.h.unwrap() as usize).as_char()),
                &q[1..],
            );
            for cmd in keys {
                results.push(action(p, &o, &cmd, &public));
            }
        }
        println!(
            "{}",
            json!({"s":o.slack(),"state":status,"nodes":nodes,"actions":results,"ns":cpu_ns()-t})
        );
    }
}

#[derive(Deserialize)]
struct Pair {
    seed: u64,
    prefix: Vec<Vec<Input>>,
    o: Obs,
    inc: Vec<Input>,
    alt: Vec<Input>,
}

// Only the evaluator sees the cloned environment. Before every search construct
// a fresh public snapshot. Both arms start with nonempty Hold.
fn continue_game(
    mut st: Stacker,
    p: &Patterns,
    o: &Obs,
    first: &[Input],
    model: Arc<SpatialValueModel>,
) -> Value {
    let t = cpu_ns();
    let mut ai = policy(model);
    let (mut n, mut r, mut mask) = (o.n, o.r, o.mask);
    let mut log = vec![];
    let reason = loop {
        if st.is_top_out() {
            break "top";
        }
        if r == 0 {
            break "win";
        }
        if n >= 161 {
            break "limit";
        }
        let snap = st.snapshot().unwrap();
        let x = observe(&st, &snap, n, r, mask);
        let (status, nodes) = p.test(&x, 6, MAX);
        if status == Verdict::Excluded {
            log.push(json!([x, status, nodes, null]));
            break if x.slack() < 0 { "source" } else { "geometry" };
        }
        let cmd = if n == o.n {
            first.to_vec()
        } else {
            ai.search_with_ctx(&snap, context(&x)).unwrap().inputs
        };
        let (_, d, _) = play(&mut st, &cmd, &mut mask);
        log.push(json!([x, status, nodes, cmd]));
        r -= d;
        n += 1;
    };
    json!({"log":log,"why":reason,"n":n,"r":r,"cpu_ns":cpu_ns()-t})
}

pub(crate) fn pairs(p: &Patterns) {
    let mut m = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
    m.prepare_fast();
    let model = Arc::new(m);
    for line in std::io::stdin().lock().lines() {
        let c: Pair = serde_json::from_str(&line.unwrap()).unwrap();
        let mut cfg = Config::jstris_100l(Some(c.seed));
        cfg.jstris_first_bag = false;
        let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
        let mut mask = 127;
        for &v in &st.snapshot().unwrap().queue {
            see(&mut mask, color_to_idx(v) as u8);
        }
        let mut r = 100;
        for cmd in &c.prefix {
            let empty = cmd.first() == Some(&Input::Hold) && st.snapshot().unwrap().hold.is_none();
            if empty {
                assert!(st.hold());
                see(
                    &mut mask,
                    color_to_idx(st.snapshot().unwrap().queue[5]) as u8,
                );
            }
            r -= play(&mut st, &cmd[usize::from(empty)..], &mut mask).1;
        }
        let x = observe(&st, &st.snapshot().unwrap(), c.prefix.len(), r, mask);
        assert_eq!(json!(x), json!(c.o));
        assert!(x.h.is_some() && p.test(&x, 6, MAX).0 == Verdict::Open);
        let bag: Vec<_> = (0..7)
            .filter(|i| mask & (1 << i) != 0)
            .map(|i| idx_to_color(i).as_char())
            .collect();
        let mut results = vec![];
        for j in 0..4 {
            let w = 13973000000 + 100 * (c.seed % 1000) + j;
            let mut env = st.clone();
            env.resample_unseen_piece_bag(&bag, w);
            env.resample_unseen_holes(w + 1_000_000);
            let mut arms = vec![];
            for i in [j % 2, 1 - j % 2] {
                let cmd = if i == 0 { &c.inc } else { &c.alt };
                arms.push(continue_game(env.clone(), p, &x, cmd, model.clone()));
            }
            if j % 2 == 1 {
                arms.reverse();
            }
            results.push(json!({"world":w,"arms":arms}));
        }
        println!("{}", json!({"seed":c.seed,"results":results}));
    }
}
