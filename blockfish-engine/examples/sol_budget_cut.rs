//! Conservative <=161 impossibility check, separate from the search engine.
//! Requires the standard 100L garbage stack and source contract in the report.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastShapeTable},
        search_profile::cpu_ns,
        BeamConfig, FastAI, GameContext, SpatialValueModel,
    },
    Input, StackerExt,
};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::{io::BufRead, sync::Arc, time::Instant};

const O: u8 = 1;
const FULL: u16 = 1023;
const MAX: usize = 50_000;
type Cap = [u16; 4];
#[derive(Serialize, Deserialize)]
struct Obs {
    n: usize,
    r: usize,
    g: usize,
    rows: Vec<u16>,
    deadline: bool,
    q: [u8; 6],
    h: Option<u8>,
    mask: u8,
}

impl Obs {
    // Exact maximum over bag completions, allowing a spare piece in Hold.
    fn slack(&self) -> i32 {
        let left = 161 - self.n;
        let avail = left + usize::from(self.h.is_none());
        let mut best = usize::from(self.h.map_or(false, |v| v != O))
            + self.q.iter().take(avail).filter(|&&v| v != O).count();
        let mut extra = avail.saturating_sub(6);
        let tail = self.mask.count_ones() as usize;
        best += extra.min(tail - usize::from(self.mask & (1 << O) != 0));
        extra = extra.saturating_sub(tail);
        best += 6 * (extra / 7) + extra % 7;
        best.min(left) as i32 - self.r as i32
    }
    fn active(&self) -> bool {
        self.g > 0
            && self.g <= 9
            && self.g <= self.r
            && self.h.is_some()
            && !self.deadline
            && self.rows.len() >= self.g
            && self.rows.len() <= 18
            && self.rows.iter().all(|&v| v < FULL)
            && self.rows[..self.g].iter().all(|x| x.count_ones() == 9)
            && self.rows[..self.g].windows(2).all(|p| p[0] != p[1])
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
enum Verdict {
    Excluded,
    Open,
    Unknown,
    Skip,
}
struct Patterns {
    // A dig has exactly one cell in the current garbage row.
    dig: Vec<Vec<Vec<Cap>>>,
    prep: Vec<Vec<Cap>>,
}
impl Patterns {
    fn new(sh: &FastShapeTable) -> Self {
        let mut p = Self {
            dig: vec![vec![vec![]; 10]; 7],
            prep: vec![vec![]; 7],
        };
        for (i, s) in sh.shapes.iter().enumerate() {
            for t in &s.orients {
                for x in 0..=10 - t.mat_cols {
                    let m = t.row_masks.map(|v| v << x);
                    assert!(m[0] != 0 && m.iter().all(|&v| v <= FULL));
                    assert_eq!(m.iter().map(|v| v.count_ones()).sum::<u32>(), 4);
                    if !p.prep[i].contains(&m) {
                        p.prep[i].push(m);
                        if m[0].count_ones() == 1 {
                            p.dig[i][m[0].trailing_zeros() as usize].push([m[1], m[2], m[3], 0]);
                        }
                    }
                }
            }
        }
        assert!(p.dig[O as usize].iter().all(Vec::is_empty));
        p
    }
    fn test(&self, o: &Obs, depth: usize, limit: usize) -> (Verdict, usize) {
        let s = o.slack();
        if s < 0 {
            return (Verdict::Excluded, 0);
        }
        if s > 2 || !o.active() {
            return (Verdict::Skip, 0);
        }
        let mut b = Band { cap: [0; 4], k: 4 };
        for (dst, &v) in b.cap.iter_mut().zip(&o.rows[o.g..]) {
            *dst = v;
        }
        let mut search = Search {
            p: self,
            o,
            nodes: 0,
            limit,
        };
        let answer = search.visit(b, o.g, o.h.unwrap(), 0, depth.min(161 - o.n), s as usize);
        (answer, search.nodes)
    }
}

#[derive(Copy, Clone)]
struct Band {
    cap: Cap,
    k: usize,
}
impl Band {
    // Any untracked upper row remains untracked even if it descends.
    fn placed(self, m: Cap, y: usize) -> Option<Self> {
        let mut next = Self { cap: [0; 4], k: 0 };
        for i in 0..self.k {
            let row = if i >= y { m[i - y] } else { 0 };
            if row & self.cap[i] != 0 {
                return None;
            }
            let v = self.cap[i] | row;
            if v != FULL {
                next.cap[next.k] = v;
                next.k += 1;
            }
        }
        Some(next)
    }
}
struct Search<'a> {
    p: &'a Patterns,
    o: &'a Obs,
    nodes: usize,
    limit: usize,
}
impl Search<'_> {
    // g counts original rows only. Stop optimistically before the first unknown hole.
    fn visit(&mut self, b: Band, g: usize, h: u8, i: usize, left: usize, s: usize) -> Verdict {
        if self.nodes == self.limit {
            return Verdict::Unknown;
        }
        self.nodes += 1;
        if g == 0 || s >= left || b.k == 0 {
            return Verdict::Open;
        }
        let c = self.o.q[i];
        let hole = (!self.o.rows[g - 1] & FULL).trailing_zeros() as usize;
        for (color, reserve) in [(c, h), (h, c)]
            .iter()
            .copied()
            .take(if c == h { 1 } else { 2 })
        {
            for &m in &self.p.dig[color as usize][hole] {
                if let Some(next) = b.placed(m, 0) {
                    let v = self.visit(next, g - 1, reserve, i + 1, left - 1, s);
                    if v != Verdict::Excluded {
                        return v;
                    }
                }
            }
        }
        for (color, reserve) in [(c, h), (h, c)]
            .iter()
            .copied()
            .take(if c == h { 1 } else { 2 })
        {
            let cost = usize::from(color != O);
            if cost > s {
                continue;
            }
            // Entirely above the band, even if such a landing is impossible.
            let v = self.visit(b, g, reserve, i + 1, left - 1, s - cost);
            if v != Verdict::Excluded {
                return v;
            }
            for &m in &self.p.prep[color as usize] {
                for y in 0..b.k {
                    if let Some(next) = b.placed(m, y) {
                        let v = self.visit(next, g, reserve, i + 1, left - 1, s - cost);
                        if v != Verdict::Excluded {
                            return v;
                        }
                    }
                }
            }
        }
        Verdict::Excluded
    }
}

fn see(mask: &mut u8, c: u8) {
    assert_ne!(*mask & (1 << c), 0);
    *mask ^= 1 << c;
    if *mask == 0 {
        *mask = 127;
    }
}

fn live(p: &Patterns, seed: u64, cut: bool, shadow: bool, unconditional: bool) -> Value {
    let start = Instant::now();
    let cpu = cpu_ns();
    let mut model = SpatialValueModel::load_from_file("models/spatial_bc4.txt").unwrap();
    model.prepare_fast();
    let mut ai = FastAI::new(BeamConfig {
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
    });
    let mut cfg = Config::jstris_100l(Some(seed));
    cfg.jstris_first_bag = !unconditional;
    let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
    let mut mask = 127u8;
    let mut r = 100usize;
    let mut log = vec![];
    let mut checks = vec![];
    let mut check_cpu = 0;
    let mut reason = "limit";
    let mut mark = None;
    let mut tail = 0;
    for n in 0..=161 {
        if r == 0 {
            reason = "win";
            break;
        }
        if st.is_top_out() {
            reason = "top";
            break;
        }
        let snap = st.snapshot().unwrap();
        let g = st.garbage_rows();
        let mut q = [0; 6];
        assert_eq!(snap.queue.len(), 6);
        for (j, &v) in snap.queue.iter().enumerate() {
            q[j] = color_to_idx(v) as u8;
        }
        for &c in &q[if n == 0 { 0 } else { 5 }..] {
            see(&mut mask, c);
        }
        let b = FastBoard::from_basic_matrix(&snap.matrix, g as u16);
        let o = Obs {
            n,
            r,
            g,
            rows: b.data[..b.rows as usize].iter().map(|v| v & FULL).collect(),
            deadline: st.deadline().iter().any(|&c| c != ' '),
            q,
            h: snap.hold.map(|v| color_to_idx(v) as u8),
            mask,
        };
        let s = o.slack();
        let t = cpu_ns();
        let (status, nodes) = if cut && mark.is_none() {
            p.test(&o, 6, MAX)
        } else {
            (Verdict::Skip, 0)
        };
        if mark.is_none() {
            check_cpu += cpu_ns() - t;
        }
        if s <= 2 {
            checks.push(json!([n, status, nodes]));
        }
        if s >= 0 && status == Verdict::Excluded && shadow {
            mark = Some(cpu_ns());
        }
        if s < 0 || (status == Verdict::Excluded && !shadow) {
            if let Some(begin) = mark {
                tail = cpu_ns() - begin;
            }
            reason = if s < 0 { "source" } else { "geometry" };
            log.push(json!([o, s, null]));
            break;
        }
        let ctx = GameContext {
            garbage_rows: Some(g as u16),
            remaining_garbage: Some(r as u16),
            next_bag_mask: Some(mask),
        };
        let mut mv = ai.search_with_ctx(&snap, ctx).unwrap();
        let mut keys = vec![];
        if o.h.is_none() && mv.best_place.did_hold {
            assert_eq!(mv.inputs.remove(0), Input::Hold);
            assert!(st.hold());
            keys.push(Input::Hold);
            let obs = st.snapshot().unwrap();
            assert_eq!(obs.queue[..5], snap.queue[1..]);
            see(&mut mask, color_to_idx(obs.queue[5]) as u8);
            if let Some(new) = ai.search_after_hold(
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
        let (_, d) = st.hard_drop();
        assert!(d <= 1);
        r -= d;
        keys.extend(mv.inputs);
        keys.push(Input::HD);
        log.push(json!([o, s, keys]));
    }
    let locks = log.iter().filter(|v| !v[2].is_null()).count();
    json!({"seed":seed,"cut":cut,"why":reason,"locks":locks,"r":r,"cpu_ns":cpu_ns()-cpu,
 "tail_ns":tail,"check_ns":check_cpu,"wall":start.elapsed().as_secs_f64(),"checks":checks,"log":log})
}
#[path = "support/sol_root.rs"]
mod sol_root;
fn main() {
    let p = Patterns::new(&FastShapeTable::jstris_180());
    let args: Vec<_> = std::env::args().collect();
    if args.len() == 2 && args[1] == "follow" {
        sol_root::follow();
        return;
    }
    if args.len() == 2 && args[1] == "veto-pairs" {
        sol_root::veto::pairs(&p);
        return;
    }
    if args.len() == 2 && args[1] == "veto-check" {
        sol_root::veto::check(&p);
        return;
    }
    if args.len() == 3 {
        if args[1] == "veto-game" {
            println!("{}", live(&p, args[2].parse().unwrap(), true, false, true));
            return;
        }
        if args[1] == "roots" {
            println!("{}", sol_root::run(&p, args[2].parse().unwrap()));
            return;
        }
        assert!(matches!(args[2].as_str(), "cut" | "source" | "shadow"));
        println!(
            "{}",
            live(
                &p,
                args[1].parse().unwrap(),
                args[2] != "source",
                args[2] == "shadow",
                false
            )
        );
        return;
    }
    for l in std::io::stdin().lock().lines() {
        let o: Obs = serde_json::from_str(&l.unwrap()).unwrap();
        let t = cpu_ns();
        let full = p.test(&o, 6, MAX);
        let dt = cpu_ns() - t;
        println!("{}", json!([o.slack(), p.test(&o, 1, MAX), full, dt]));
    }
}
