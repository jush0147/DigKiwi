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
