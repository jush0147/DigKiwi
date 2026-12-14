//! Replay already fixed six-lock witnesses only. No policy search.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::fast::{color_to_idx, idx_to_color, FastBoard},
    Input, StackerExt,
};
use serde::Deserialize;
use serde_json::json;
use std::io::BufRead;

#[derive(Deserialize)]
struct Case {
    seed: u64,
    prefix: Vec<Vec<Input>>,
    rows: Vec<u16>,
    q: Vec<u8>,
    h: u8,
    mask: u8,
    lb: usize,
    path: Vec<Vec<Input>>,
    worlds: Vec<u64>,
}
fn run(st: &mut Stacker, keys: &[Input]) -> (usize, usize) {
    assert_eq!(keys.last(), Some(&Input::HD));
    st.run(keys[..keys.len() - 1].iter().copied());
    let p = st.current_piece_type().unwrap();
    let (_, d) = st.hard_drop();
    assert!(!st.is_top_out() && d <= 1);
    (d, usize::from(p != 'O' && d == 0))
}
fn main() {
    for line in std::io::stdin().lock().lines() {
        let c: Case = serde_json::from_str(&line.unwrap()).unwrap();
        let mut st = Stacker::new(
            Ruleset::jstris_180().into(),
            Config::jstris_100l(Some(c.seed)),
        );
        for keys in &c.prefix {
            run(&mut st, keys);
        }
        let obs = st.snapshot().unwrap();
        assert_eq!(
            obs.queue
                .iter()
                .map(|&x| color_to_idx(x) as u8)
                .collect::<Vec<_>>(),
            c.q
        );
        assert_eq!(color_to_idx(obs.hold.unwrap()) as u8, c.h);
        let g = st.garbage_rows();
        assert!(g >= 6);
        let b = FastBoard::from_basic_matrix(&obs.matrix, g as u16);
        assert_eq!(
            c.rows,
            (0..b.rows as usize)
                .map(|i| b.row(i) & 1023)
                .collect::<Vec<_>>()
        );
        let pieces: Vec<_> = (0..7)
            .filter(|i| c.mask & (1 << i) != 0)
            .map(|i| idx_to_color(i).as_char())
            .collect();
        assert_eq!(c.path.len(), 6);
        let mut common = None;
        for &w in &c.worlds {
            let mut env = st.clone();
            env.resample_unseen_piece_bag(&pieces, w);
            env.resample_unseen_holes(w + 1_000_000);
            let mut z = 0;
            let mut dug = 0;
            let mut log = vec![];
            for keys in &c.path {
                let (d, cost) = run(&mut env, keys);
                z += cost;
                dug += d;
                let snap = env.snapshot().unwrap();
                let b = FastBoard::from_basic_matrix(&snap.matrix, env.garbage_rows() as u16);
                assert!(b.rows <= 16 && env.deadline().iter().all(|&x| x == ' '));
                let cap: Vec<_> = (b.garbage_rows as usize..b.rows as usize)
                    .map(|i| b.row(i) & 1023)
                    .collect();
                log.push(json!([
                    dug,
                    z,
                    snap.hold.unwrap().as_char(),
                    b.garbage_rows,
                    cap
                ]));
            }
            assert_eq!(z, c.lb);
            assert_eq!(&log, common.get_or_insert(log.clone()));
        }
        println!("{}", json!({"seed":c.seed,"trace":common}));
    }
}
