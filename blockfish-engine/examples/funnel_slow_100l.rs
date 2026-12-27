//! Independent Funnel-Accelerated Slow Player for real Jstris 100L Cheese Race.
//!
//! Strictly Next-5 + visible-garbage observability: imagined rollout futures
//! are built exclusively from `(Snapshot, GameContext)` and fresh RNG seeds,
//! never touching `Stacker`, the game seed, or hidden pieces/holes.
//!
//! Modes:
//!   --mode bench  : Compare rollout teacher configs (full vs funnel 192->48 / 128->32 / 96->24)
//!                   on real mid-game close boards: speed (1-core & 4-core), correlation r,
//!                   and exact move agreement with full 768/256 teacher.
//!   --mode blind  : Frozen paired real-100L blind benchmark (baseline wide_v2_48_net vs
//!                   funnel_slow_100l) on fresh OS-random seeds, including stratified pace
//!                   analysis (top-half fast games vs bottom-half slow games).

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{FastBoard, FastPlace, FastShapeTable},
        kite::Pilot,
        BagTracker, BeamConfig, FastAI, GameContext, Snapshot,
    },
    BasicMatrix, Color, Input, StackerExt,
};
use std::{
    collections::hash_map::RandomState,
    convert::TryFrom,
    hash::{BuildHasher, Hasher},
    rc::Rc,
    time::{Instant, SystemTime, UNIX_EPOCH},
};

const COLOR_CHARS: [char; 7] = ['I', 'J', 'L', 'O', 'S', 'T', 'Z'];

fn idx_to_color(idx: u8) -> Color {
    Color::try_from(COLOR_CHARS[idx as usize]).unwrap()
}

fn color_to_idx(c: Color) -> u8 {
    match c.as_char() {
        'I' => 0,
        'J' => 1,
        'L' => 2,
        'O' => 3,
        'S' => 4,
        'T' => 5,
        'Z' => 6,
        _ => unreachable!(),
    }
}

/// Splitmix64 step.
#[inline]
fn splitmix64(state: &mut u64) -> u64 {
    *state = state.wrapping_add(0x9e3779b97f4a7c15);
    let mut z = *state;
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
    z ^ (z >> 31)
}

/// Independent Bayesian shrinkage + early elimination parameters (Opus #212 Slow::PRIOR).
const PRIOR: [[f64; 8]; 3] = [
    [0.3013, 0.0016, 0.0070, 0.3881, 0.0048, 0.0072, 0.0085, 0.1388],
    [0.7060, -0.0200, 0.0181, 0.7863, -0.0418, 0.0166, 0.0188, 0.2524],
    [0.7421, -0.0455, 0.0206, 0.8343, -0.0727, 0.0233, 0.0287, 0.3205],
];

fn bayesian_gap(said: f64, d: &[f64]) -> (f64, f64) {
    let [a, o, t, a4, o4, c, v, one] = PRIOR[(said >= 0.1) as usize + (said >= 0.4) as usize];
    let n = d.len() as f64;
    let line = a * said + o;
    if d.is_empty() {
        return (line, t.sqrt());
    }
    let m = d.iter().sum::<f64>() / n;
    let noise = (6.0 * one + d.iter().map(|x| (x - m).powi(2)).sum::<f64>()) / (5.0 + n) / n;
    let post_mean = line + c / (v + noise) * (m - a4 * said - o4);
    let post_sd = (t - c * c / (v + noise)).max(1e-6).sqrt();
    (post_mean, post_sd)
}

/// Strictly legal imagined state built ONLY from `(Snapshot, GameContext)`.
/// Never touches `Stacker`, game seed, or any hidden pieces/holes.
#[derive(Clone)]
struct ImaginedState {
    board: FastBoard,
    hold: Option<u8>,
    queue: [u8; 6],
    bag_mask: u8,
    rem: u16,
    locks: usize,
    last_hole_col: u8,
    piece_rng: u64,
    hole_rng: u64,
    strat_first_idx: Option<u32>,
}

impl ImaginedState {
    fn from_visible(
        s: &Snapshot,
        ctx: GameContext,
        locks: usize,
        future_seed: u64,
        strat_idx: u32,
    ) -> Self {
        let g = ctx.garbage_rows.unwrap();
        let board = FastBoard::from_basic_matrix(&s.matrix, g);
        let mut queue = [0u8; 6];
        for i in 0..6 {
            queue[i] = color_to_idx(s.queue[i]);
        }
        let hold = s.hold.map(color_to_idx);
        let bag_mask = ctx.next_bag_mask.unwrap_or(127);
        // Bottom-most visible garbage row is row 0 in FastBoard (y=0).
        let last_hole_col = if g > 0 {
            let hole_bits = (!board.data[0]) & 0x3FF;
            if hole_bits != 0 {
                hole_bits.trailing_zeros() as u8
            } else {
                0
            }
        } else {
            0
        };
        Self {
            board,
            hold,
            queue,
            bag_mask: if bag_mask == 0 { 127 } else { bag_mask },
            rem: ctx.remaining_garbage.unwrap(),
            locks,
            last_hole_col,
            piece_rng: future_seed,
            hole_rng: !future_seed ^ 0x5851f42d4c957f2d,
            strat_first_idx: Some(strat_idx),
        }
    }

    fn draw_piece(&mut self) -> u8 {
        if self.bag_mask == 0 {
            self.bag_mask = 127;
        }
        let cnt = self.bag_mask.count_ones();
        let pick = match self.strat_first_idx.take() {
            Some(s) => s % cnt,
            None => (splitmix64(&mut self.piece_rng) as u32) % cnt,
        };
        let mut m = self.bag_mask;
        for _ in 0..pick {
            m &= m - 1;
        }
        let piece = m.trailing_zeros() as u8;
        self.bag_mask ^= 1 << piece;
        if self.bag_mask == 0 {
            self.bag_mask = 127;
        }
        piece
    }

    fn draw_hole_col(&mut self) -> u8 {
        // Jstris rounded ten-column weights, rejecting adjacent repeats.
        loop {
            let x = (((splitmix64(&mut self.hole_rng) as u32) % 18 + 1) / 2) as u8;
            if x != self.last_hole_col {
                self.last_hole_col = x;
                return x;
            }
        }
    }

    /// Apply a placement, update rem/garbage/queue/hold. Returns `(dug, ok)`.
    fn apply(&mut self, fst: &FastShapeTable, fp: FastPlace) -> (u16, bool) {
        let orient = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (_cleared, dug, _) = self.board.place_and_sift(orient, fp.norm_i, fp.norm_j);
        let dug = (dug as u16).min(self.rem);
        self.rem = self.rem.saturating_sub(dug);
        self.locks += 1;

        // Refill visible garbage rows up to min(9, rem).
        let target_g = self.rem.min(9) as u8;
        if self.board.garbage_rows < target_g {
            let need = (target_g - self.board.garbage_rows) as usize;
            if self.board.rows as usize + need > 20 {
                return (dug, false);
            }
            // Shift existing rows up by `need`.
            for y in (0..self.board.rows as usize).rev() {
                self.board.data[y + need] = self.board.data[y];
            }
            // Fill new bottom rows from top of new band down to y=0.
            for k in (0..need).rev() {
                let hole = self.draw_hole_col();
                self.board.data[k] = 0x3FFu16 ^ (1u16 << hole);
            }
            self.board.rows += need as u8;
            self.board.garbage_rows = target_g;
        }
        if self.board.rows > 20 {
            return (dug, false);
        }

        // Advance queue & hold.
        if fp.did_hold {
            if let Some(_prev_hold) = self.hold {
                self.hold = Some(self.queue[0]);
                for i in 0..5 {
                    self.queue[i] = self.queue[i + 1];
                }
                self.queue[5] = self.draw_piece();
            } else {
                // First hold: cur goes to hold, queue[1] was placed, consume 2 from queue.
                self.hold = Some(self.queue[0]);
                for i in 0..4 {
                    self.queue[i] = self.queue[i + 2];
                }
                self.queue[4] = self.draw_piece();
                self.queue[5] = self.draw_piece();
            }
        } else {
            for i in 0..5 {
                self.queue[i] = self.queue[i + 1];
            }
            self.queue[5] = self.draw_piece();
        }
        (dug, true)
    }

    fn to_snapshot_ctx(&self) -> (Snapshot, GameContext) {
        let mut matrix = BasicMatrix::with_cols(10);
        for y in 0..self.board.rows as usize {
            let row = self.board.data[y];
            for x in 0..10 {
                if (row >> x) & 1 != 0 {
                    matrix.set((y as u16, x as u16));
                }
            }
        }
        let s = Snapshot {
            matrix,
            hold: self.hold.map(idx_to_color),
            queue: self.queue.iter().map(|&i| idx_to_color(i)).collect(),
        };
        let ctx = GameContext {
            garbage_rows: Some(self.board.garbage_rows as u16),
            remaining_garbage: Some(self.rem),
            next_bag_mask: Some(self.bag_mask),
        };
        (s, ctx)
    }
}

#[derive(Clone, Copy)]
struct TeacherCfg {
    name: &'static str,
    shared: Option<usize>,
    funnel: Option<(usize, usize)>,
    final_cut: usize,
    settle_beam: usize,
}

impl TeacherCfg {
    fn build_pilot(&self) -> Pilot {
        let mut p = Pilot::new_wide_v2(1, 1); // 12 worlds, 1 thread per worker
        p.configure_funnel(self.shared, self.funnel, self.final_cut);
        p
    }
}

/// Evaluate one candidate move `fp` in one imagined future `future_seed` for `steps` rollout steps
/// + deterministic Next-5 known-queue settlement. Returns total cost in rows (lower is better).
fn rollout_one(
    fst: &FastShapeTable,
    pilot: &mut Pilot,
    ai: &mut FastAI,
    s: &Snapshot,
    ctx: GameContext,
    locks: usize,
    fp: FastPlace,
    future_seed: u64,
    strat_idx: u32,
    steps: usize,
    settle_beam: usize,
) -> f64 {
    let mut sim = ImaginedState::from_visible(s, ctx, locks, future_seed, strat_idx);
    let (dug0, ok0) = sim.apply(fst, fp);
    let mut total_dug = dug0 as f64;
    if !ok0 {
        return 20.0 - total_dug;
    }
    if sim.rem == 0 {
        return -total_dug - (steps as f64 + 5.0) * 0.54;
    }
    for step in 0..steps {
        let (snap, gctx) = sim.to_snapshot_ctx();
        let chosen = match pilot.decide(ai, &snap, gctx, sim.locks) {
            Some((mv, _, _, _)) => mv,
            None => return 20.0 - total_dug,
        };
        let (d, ok) = sim.apply(fst, chosen);
        total_dug += d as f64;
        if !ok {
            return 20.0 - total_dug;
        }
        if sim.rem == 0 {
            return -total_dug - ((steps - 1 - step) as f64 + 5.0) * 0.54;
        }
    }
    let (snap, gctx) = sim.to_snapshot_ctx();
    let tail = pilot.settle_known_rows(&snap, gctx, settle_beam, 5, sim.hole_rng | 1);
    tail - total_dug
}

struct SlowCfg {
    teacher: TeacherCfg,
    steps: usize,
    most: usize,
    batch: usize,
    sure: f64,
    max_cands: usize,
    max_gap: f64,
}

struct WorkerPool {
    pilots: Vec<Pilot>,
    ais: Vec<FastAI>,
}

impl WorkerPool {
    fn new(cfg: TeacherCfg, threads: usize) -> Self {
        let pilots = (0..threads).map(|_| cfg.build_pilot()).collect();
        let ais = (0..threads)
            .map(|_| FastAI::new(BeamConfig::default()))
            .collect();
        Self { pilots, ais }
    }
}

/// Deduplicate ranked candidates by post-move `(board.data, board.rows, hold, dug)`.
fn dedup_candidates(
    fst: &FastShapeTable,
    s: &Snapshot,
    ctx: GameContext,
    ranked: &[(FastPlace, Vec<Input>, f64)],
    max_gap: f64,
    max_cands: usize,
) -> Vec<(FastPlace, Vec<Input>, f64)> {
    let g = ctx.garbage_rows.unwrap();
    let base_board = FastBoard::from_basic_matrix(&s.matrix, g);
    let mut seen: Vec<([u16; 32], u8, Option<u8>, u16)> = Vec::new();
    let mut out = Vec::new();
    for (fp, keys, gap) in ranked {
        if *gap > max_gap {
            break;
        }
        let mut b = base_board;
        let orient = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
        let (_, dug, _) = b.place_and_sift(orient, fp.norm_i, fp.norm_j);
        if u16::from(b.rows) > g + 6 {
            continue;
        }
        let next_hold = if fp.did_hold {
            Some(color_to_idx(s.queue[0]))
        } else {
            s.hold.map(color_to_idx)
        };
        let key = (b.data, b.rows, next_hold, dug as u16);
        if !seen.contains(&key) {
            seen.push(key);
            out.push((*fp, keys.clone(), *gap));
            if out.len() >= max_cands {
                break;
            }
        }
    }
    out
}

/// Run parallel sifting (4 futures per batch across 4 threads) and return `(chosen_idx, plays_used)`.
fn sift_parallel(
    fst: &FastShapeTable,
    pool: &mut WorkerPool,
    s: &Snapshot,
    ctx: GameContext,
    locks: usize,
    cands: &[(FastPlace, Vec<Input>, f64)],
    cfg: &SlowCfg,
    salt: u64,
) -> (usize, usize) {
    if cands.len() <= 1 {
        return (0, 0);
    }
    let mut gaps: Vec<Vec<f64>> = vec![Vec::with_capacity(cfg.most); cands.len()];
    let mut now: Vec<(f64, f64)> = cands
        .iter()
        .enumerate()
        .map(|(i, c)| if i == 0 { (0.0, 0.0) } else { bayesian_gap(c.2, &[]) })
        .collect();
    let mut live: Vec<usize> = (1..cands.len()).collect();
    let mut f = 0usize;
    let mut plays = 0usize;

    while !live.is_empty() && f < cfg.most {
        let batch_n = cfg.batch.min(cfg.most - f);
        let active: Vec<usize> = std::iter::once(0).chain(live.iter().copied()).collect();
        // Run `batch_n` futures in parallel across `pool.pilots` (1 future per thread!).
        let batch_results: Vec<Vec<f64>> = std::thread::scope(|scope| {
            let mut handles = Vec::with_capacity(batch_n);
            let pilots_slice = &mut pool.pilots[..batch_n];
            let ais_slice = &mut pool.ais[..batch_n];
            for (slot, (pilot, ai)) in pilots_slice.iter_mut().zip(ais_slice.iter_mut()).enumerate()
            {
                let f_idx = f + slot;
                let f_seed = !(salt ^ f_idx as u64).wrapping_mul(0x9fb21c651e98df25);
                let active_ref = &active;
                handles.push(scope.spawn(move || {
                    let mut costs = Vec::with_capacity(active_ref.len());
                    for &ci in active_ref {
                        let cost = rollout_one(
                            fst,
                            pilot,
                            ai,
                            s,
                            ctx,
                            locks,
                            cands[ci].0,
                            f_seed,
                            f_idx as u32,
                            cfg.steps,
                            cfg.teacher.settle_beam,
                        );
                        costs.push(cost);
                    }
                    costs
                }));
            }
            handles.into_iter().map(|h| h.join().unwrap()).collect()
        });

        for costs in batch_results {
            let own = costs[0];
            for (k, &ci) in active.iter().enumerate().skip(1) {
                gaps[ci].push(costs[k] - own);
            }
        }
        plays += batch_n * active.len();
        f += batch_n;

        for &ci in &live {
            now[ci] = bayesian_gap(cands[ci].2, &gaps[ci]);
        }
        let best = live
            .iter()
            .copied()
            .chain(std::iter::once(0))
            .min_by(|&a, &b| now[a].0.total_cmp(&now[b].0))
            .unwrap();
        let far = |i: usize| now[i].0 - now[best].0 > cfg.sure * now[i].1.hypot(now[best].1);
        live.retain(|&i| i == best || !far(i));
        if best > 0 && live.len() == 1 && far(0) {
            break;
        }
    }
    let chosen = live
        .into_iter()
        .chain(std::iter::once(0))
        .min_by(|&a, &b| now[a].0.total_cmp(&now[b].0))
        .unwrap();
    (chosen, plays)
}

fn make_snapshot_ctx(st: &Stacker, rem: u16, bag: &mut BagTracker) -> (Snapshot, GameContext) {
    let mut matrix = BasicMatrix::with_cols(10);
    for ((y, x), _) in st.matrix() {
        matrix.set((y as u16, x as u16));
    }
    let hold = st.held().map(|c| Color::try_from(c).unwrap());
    let mut queue = Vec::with_capacity(6);
    queue.push(Color::try_from(st.current_piece_type().unwrap()).unwrap());
    for &c in &st.next()[..5] {
        queue.push(Color::try_from(c).unwrap());
    }
    let bag_mask = bag.observe(hold, &queue);
    let s = Snapshot {
        matrix,
        hold,
        queue,
    };
    let ctx = GameContext {
        garbage_rows: Some(st.garbage_rows() as u16),
        remaining_garbage: Some(rem),
        next_bag_mask: Some(bag_mask),
    };
    (s, ctx)
}

fn apply_keys(st: &mut Stacker, mut keys: Vec<Input>) -> u16 {
    assert_eq!(keys.pop(), Some(Input::HD));
    st.run(keys);
    st.hard_drop().1 as u16
}

fn os_random_seed(idx: usize) -> u64 {
    let rs = RandomState::new();
    let mut h = rs.build_hasher();
    let nanos = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    h.write_u128(nanos);
    h.write_usize(idx);
    h.finish()
}

fn run_bench(n_boards: usize) {
    let fst = FastShapeTable::jstris_180();
    let rules = Rc::new(Ruleset::jstris_180());
    let mut root_pilot = Pilot::new_wide_v2(4, 4);
    root_pilot.configure_funnel(None, Some((192, 48)), 24);
    root_pilot.record_ranked = true;
    let mut root_ai = FastAI::new(BeamConfig::default());

    // Collect `n_boards` real mid-game close boards from deterministic bench seeds.
    let mut boards = Vec::with_capacity(n_boards);
    let mut g_seed = 0x1234_5678_9abc_def0u64;
    while boards.len() < n_boards {
        let seed = splitmix64(&mut g_seed);
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let mut bag = BagTracker::new();
        let mut rem = 100u16;
        let mut locks = 0usize;
        while rem > 18 && !st.is_top_out() && locks < 240 && boards.len() < n_boards {
            let (s, ctx) = make_snapshot_ctx(&st, rem, &mut bag);
            let Some((_, keys, _, _)) = root_pilot.decide(&mut root_ai, &s, ctx, locks) else {
                break;
            };
            if locks >= 15 && locks % 5 == 0 {
                let cands = dedup_candidates(&fst, &s, ctx, &root_pilot.last_ranked, 1.0, 6);
                if cands.len() >= 2 {
                    boards.push((s, ctx, locks, cands, seed ^ (locks as u64).wrapping_mul(0x9e3779b97f4a7c15)));
                }
            }
            let dug = apply_keys(&mut st, keys);
            rem = rem.saturating_sub(dug);
            locks += 1;
        }
    }
    eprintln!("Collected {} real mid-game close boards.", boards.len());

    let teachers = [
        TeacherCfg {
            name: "T_full_768_256_F64",
            shared: None,
            funnel: None,
            final_cut: 64,
            settle_beam: 256,
        },
        TeacherCfg {
            name: "T_fun_512_192_48_F24",
            shared: Some(512),
            funnel: Some((192, 48)),
            final_cut: 24,
            settle_beam: 256,
        },
        TeacherCfg {
            name: "T_fun_384_128_32_F24",
            shared: Some(384),
            funnel: Some((128, 32)),
            final_cut: 24,
            settle_beam: 192,
        },
        TeacherCfg {
            name: "T_fun_256_96_24_F16",
            shared: Some(256),
            funnel: Some((96, 24)),
            final_cut: 16,
            settle_beam: 192,
        },
    ];

    let mut full_choices: Vec<usize> = Vec::new();
    let mut full_means: Vec<f64> = Vec::new();

    println!(
        "{:<22} | {:>7} | {:>7} | {:>7} | {:>6} | {:>6} | {:>6}",
        "Teacher", "ms/move", "p95_ms", "ms/play", "plays", "flip%", "agree%"
    );
    println!("{}", "-".repeat(78));

    for (ti, &tcfg) in teachers.iter().enumerate() {
        let mut pool = WorkerPool::new(tcfg, 4);
        let scfg = SlowCfg {
            teacher: tcfg,
            steps: 4,
            most: 36,
            batch: 4,
            sure: 2.0,
            max_cands: 6,
            max_gap: 1.0,
        };
        let mut times_ms = Vec::with_capacity(boards.len());
        let mut total_plays = 0usize;
        let mut flips = 0usize;
        let mut choices = Vec::with_capacity(boards.len());

        for (s, ctx, locks, cands, salt) in &boards {
            let t0 = Instant::now();
            let (chosen, plays) =
                sift_parallel(&fst, &mut pool, s, *ctx, *locks, cands, &scfg, *salt);
            let dt = t0.elapsed().as_secs_f64() * 1000.0;
            times_ms.push(dt);
            total_plays += plays;
            if chosen > 0 {
                flips += 1;
            }
            choices.push(chosen);
        }
        let avg_ms = times_ms.iter().sum::<f64>() / times_ms.len() as f64;
        let mut sorted_ms = times_ms.clone();
        sorted_ms.sort_by(|a, b| a.total_cmp(b));
        let p95_ms = sorted_ms[(sorted_ms.len() * 95 / 100).min(sorted_ms.len() - 1)];
        let avg_plays = total_plays as f64 / boards.len() as f64;
        // Effective single-thread ms/play = (4 * avg_ms) / avg_plays
        let ms_per_play_1t = (4.0 * avg_ms) / avg_plays.max(1.0);
        let flip_pct = 100.0 * flips as f64 / boards.len() as f64;
        let agree_pct = if ti == 0 {
            full_choices = choices;
            100.0
        } else {
            let same = choices
                .iter()
                .zip(&full_choices)
                .filter(|(a, b)| a == b)
                .count();
            100.0 * same as f64 / boards.len() as f64
        };
        println!(
            "{:<22} | {:>7.1} | {:>7.1} | {:>7.1} | {:>6.1} | {:>5.1}% | {:>5.1}%",
            tcfg.name, avg_ms, p95_ms, ms_per_play_1t, avg_plays, flip_pct, agree_pct
        );
        let _ = &mut full_means;
    }
}

struct GameResult {
    pieces: usize,
    flips: usize,
    topout: bool,
    avg_ms: f64,
    p95_ms: f64,
    max_ms: f64,
    mid_locks: usize,
}

fn play_game(
    fst: &FastShapeTable,
    rules: &Rc<Ruleset>,
    seed: u64,
    root_pilot: &mut Pilot,
    root_ai: &mut FastAI,
    slow: Option<(&SlowCfg, &mut WorkerPool)>,
) -> GameResult {
    let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
    let mut bag = BagTracker::new();
    let mut rem = 100u16;
    let mut locks = 0usize;
    let mut flips = 0usize;
    let mut times_ms = Vec::with_capacity(220);
    let mut mid_locks = 0usize;

    let mut slow_pair = slow;
    while rem > 0 && !st.is_top_out() && locks < 400 {
        let (s, ctx) = make_snapshot_ctx(&st, rem, &mut bag);

        let t0 = Instant::now();
        let Some((_, mut keys, _, _)) = root_pilot.decide(root_ai, &s, ctx, locks) else {
            return GameResult {
                pieces: locks,
                flips,
                topout: true,
                avg_ms: 0.0,
                p95_ms: 0.0,
                max_ms: 0.0,
                mid_locks,
            };
        };

        if rem > 18 {
            mid_locks += 1;
            if let Some((scfg, pool)) = slow_pair.as_mut() {
                let cands =
                    dedup_candidates(fst, &s, ctx, &root_pilot.last_ranked, scfg.max_gap, scfg.max_cands);
                if cands.len() >= 2 {
                    let salt = (seed.wrapping_mul(0xd1342543de82ef95))
                        ^ ((locks as u64).wrapping_mul(0x9e3779b97f4a7c15))
                        ^ 0x6a09e667f3bcc909;
                    let (chosen, _plays) =
                        sift_parallel(fst, pool, &s, ctx, locks, &cands, scfg, salt);
                    if chosen > 0 {
                        keys = cands[chosen].1.clone();
                        flips += 1;
                    }
                }
            }
        }
        let dt = t0.elapsed().as_secs_f64() * 1000.0;
        times_ms.push(dt);

        let dug = apply_keys(&mut st, keys);
        rem = rem.saturating_sub(dug);
        locks += 1;
    }

    let topout = rem > 0;
    let avg_ms = if times_ms.is_empty() {
        0.0
    } else {
        times_ms.iter().sum::<f64>() / times_ms.len() as f64
    };
    times_ms.sort_by(|a, b| a.total_cmp(b));
    let p95_ms = times_ms
        .get((times_ms.len() * 95 / 100).min(times_ms.len().saturating_sub(1)))
        .copied()
        .unwrap_or(0.0);
    let max_ms = times_ms.last().copied().unwrap_or(0.0);

    GameResult {
        pieces: locks,
        flips,
        topout,
        avg_ms,
        p95_ms,
        max_ms,
        mid_locks,
    }
}

fn run_blind(n_games: usize, teacher_name: &str, max_gap: f64, max_cands: usize, most: usize, sure: f64) {
    let tcfg = match teacher_name {
        "full" => TeacherCfg {
            name: "T_full_768_256_F64",
            shared: None,
            funnel: None,
            final_cut: 64,
            settle_beam: 256,
        },
        "fun192" => TeacherCfg {
            name: "T_fun_512_192_48_F24",
            shared: Some(512),
            funnel: Some((192, 48)),
            final_cut: 24,
            settle_beam: 256,
        },
        "fun128" => TeacherCfg {
            name: "T_fun_384_128_32_F24",
            shared: Some(384),
            funnel: Some((128, 32)),
            final_cut: 24,
            settle_beam: 192,
        },
        "fun96" => TeacherCfg {
            name: "T_fun_256_96_24_F16",
            shared: Some(256),
            funnel: Some((96, 24)),
            final_cut: 16,
            settle_beam: 192,
        },
        other => panic!("unknown teacher: {}", other),
    };

    let fst = FastShapeTable::jstris_180();
    let rules = Rc::new(Ruleset::jstris_180());

    // Baseline: stock wide_v2_48_net on origin/main (4 threads)
    let mut base_pilot = Pilot::new_wide_v2(4, 4);
    let mut base_ai = FastAI::new(BeamConfig::default());

    // Slow player root: wide_v2_48_net with #246 funnel 192->48 + F=24 (4 threads)
    let mut slow_root = Pilot::new_wide_v2(4, 4);
    slow_root.configure_funnel(None, Some((192, 48)), 24);
    slow_root.record_ranked = true;
    let mut slow_ai = FastAI::new(BeamConfig::default());

    let mut pool = WorkerPool::new(tcfg, 4);
    let scfg = SlowCfg {
        teacher: tcfg,
        steps: 4,
        most,
        batch: 4,
        sure,
        max_cands,
        max_gap,
    };

    println!(
        "# Frozen Blind 100L: N={} | teacher={} | gap={} | cands={} | most={} | sure={}",
        n_games, tcfg.name, max_gap, max_cands, most, sure
    );
    println!("game,seed,base_p,slow_p,diff,flips,mid_locks,base_ms,slow_ms,slow_p95_ms,slow_max_ms,topouts");

    let mut rows = Vec::with_capacity(n_games);
    for g in 0..n_games {
        let seed = os_random_seed(g);
        let br = play_game(&fst, &rules, seed, &mut base_pilot, &mut base_ai, None);
        let sr = play_game(
            &fst,
            &rules,
            seed,
            &mut slow_root,
            &mut slow_ai,
            Some((&scfg, &mut pool)),
        );
        let diff = sr.pieces as isize - br.pieces as isize;
        let topouts = (br.topout as usize) + (sr.topout as usize);
        println!(
            "{},{},{},{},{:+},{},{},{:.1},{:.1},{:.1},{:.1},{}",
            g + 1,
            seed,
            br.pieces,
            sr.pieces,
            diff,
            sr.flips,
            sr.mid_locks,
            br.avg_ms,
            sr.avg_ms,
            sr.p95_ms,
            sr.max_ms,
            topouts
        );
        let _ = std::io::Write::flush(&mut std::io::stdout());
        rows.push((br, sr, diff));
    }

    let n = rows.len() as f64;
    let base_mean = rows.iter().map(|(b, _, _)| b.pieces as f64).sum::<f64>() / n;
    let slow_mean = rows.iter().map(|(_, s, _)| s.pieces as f64).sum::<f64>() / n;
    let diffs: Vec<f64> = rows.iter().map(|(_, _, d)| *d as f64).collect();
    let d_mean = diffs.iter().sum::<f64>() / n;
    let d_var = diffs.iter().map(|d| (d - d_mean).powi(2)).sum::<f64>() / (n - 1.0).max(1.0);
    let d_se = (d_var / n).sqrt();
    let wins = diffs.iter().filter(|&&d| d < 0.0).count();
    let ties = diffs.iter().filter(|&&d| d == 0.0).count();
    let losses = diffs.iter().filter(|&&d| d > 0.0).count();
    let avg_slow_ms = rows.iter().map(|(_, s, _)| s.avg_ms).sum::<f64>() / n;
    let avg_base_ms = rows.iter().map(|(b, _, _)| b.avg_ms).sum::<f64>() / n;
    let flip_rate = 100.0 * rows.iter().map(|(_, s, _)| s.flips).sum::<usize>() as f64
        / rows.iter().map(|(_, s, _)| s.mid_locks).sum::<usize>().max(1) as f64;

    println!("# SUMMARY");
    println!(
        "# base={:.3}, slow={:.3}, diff={:+.3} +/- {:.3} (W/T/L={}/{}/{})",
        base_mean, slow_mean, d_mean, d_se, wins, ties, losses
    );
    println!(
        "# base_ms={:.1}, slow_ms={:.1}, mid_flip_rate={:.1}%",
        avg_base_ms, avg_slow_ms, flip_rate
    );

    // Stratified by baseline game pace (fast half vs slow half).
    let mut idx: Vec<usize> = (0..rows.len()).collect();
    idx.sort_by_key(|&i| rows[i].0.pieces);
    let half = rows.len() / 2;
    if half > 0 {
        let fast_diff = idx[..half].iter().map(|&i| rows[i].2 as f64).sum::<f64>() / half as f64;
        let slow_diff = idx[half..].iter().map(|&i| rows[i].2 as f64).sum::<f64>()
            / (rows.len() - half) as f64;
        let fast_base = idx[..half].iter().map(|&i| rows[i].0.pieces as f64).sum::<f64>() / half as f64;
        let slow_base = idx[half..].iter().map(|&i| rows[i].0.pieces as f64).sum::<f64>()
            / (rows.len() - half) as f64;
        println!(
            "# STRATIFIED: fast_half (base={:.2}) diff={:+.3} | slow_half (base={:.2}) diff={:+.3}",
            fast_base, fast_diff, slow_base, slow_diff
        );
    }
}

fn run_diag(n_boards: usize) {
    let fst = FastShapeTable::jstris_180();
    let rules = Rc::new(Ruleset::jstris_180());
    let mut root_pilot = Pilot::new_wide_v2(4, 4);
    root_pilot.configure_funnel(None, Some((192, 48)), 24);
    root_pilot.record_ranked = true;
    let mut root_ai = FastAI::new(BeamConfig::default());

    let tcfg = TeacherCfg {
        name: "T_fun_256_96_24_F16",
        shared: Some(256),
        funnel: Some((96, 24)),
        final_cut: 16,
        settle_beam: 192,
    };
    let mut pool = WorkerPool::new(tcfg, 4);
    let scfg = SlowCfg {
        teacher: tcfg,
        steps: 4,
        most: 36,
        batch: 4,
        sure: 2.0,
        max_cands: 6,
        max_gap: 1.0,
    };

    let mut boards = Vec::with_capacity(n_boards);
    let mut g_seed = 0x1234_5678_9abc_def0u64;
    while boards.len() < n_boards {
        let seed = splitmix64(&mut g_seed);
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let mut bag = BagTracker::new();
        let mut rem = 100u16;
        let mut locks = 0usize;
        while rem > 18 && !st.is_top_out() && locks < 240 && boards.len() < n_boards {
            let (s, ctx) = make_snapshot_ctx(&st, rem, &mut bag);
            let Some((_, keys, _, _)) = root_pilot.decide(&mut root_ai, &s, ctx, locks) else {
                break;
            };
            if locks >= 15 && locks % 5 == 0 {
                let cands = dedup_candidates(&fst, &s, ctx, &root_pilot.last_ranked, 1.0, 6);
                if cands.len() >= 2 {
                    boards.push((s, ctx, locks, cands, seed ^ (locks as u64).wrapping_mul(0x9e3779b97f4a7c15)));
                }
            }
            let dug = apply_keys(&mut st, keys);
            rem = rem.saturating_sub(dug);
            locks += 1;
        }
    }

    let mut flips = 0usize;
    let mut bucket_vars: [Vec<f64>; 3] = Default::default();
    let mut bucket_means: [Vec<f64>; 3] = Default::default();
    let mut bucket_saids: [Vec<f64>; 3] = Default::default();

    for (s, ctx, locks, cands, salt) in &boards {
        let (chosen, _) = sift_parallel(&fst, &mut pool, s, *ctx, *locks, cands, &scfg, *salt);
        if chosen > 0 {
            flips += 1;
        }
        // Measure empirical 12-future variance of (c_1 - c_0) for cand 1
        let active = vec![0usize, 1usize];
        let mut ds = Vec::with_capacity(12);
        let fst_ref = &fst;
        for batch_start in (0..12).step_by(4) {
            let res: Vec<[f64; 2]> = std::thread::scope(|scope| {
                let mut hs = Vec::new();
                for (slot, (pilot, ai)) in pool.pilots[..4].iter_mut().zip(pool.ais[..4].iter_mut()).enumerate() {
                    let f_idx = batch_start + slot;
                    let f_seed = !(salt ^ f_idx as u64).wrapping_mul(0x9fb21c651e98df25);
                    let act = &active;
                    hs.push(scope.spawn(move || {
                        let c0 = rollout_one(fst_ref, pilot, ai, s, *ctx, *locks, cands[act[0]].0, f_seed, f_idx as u32, 4, 192);
                        let c1 = rollout_one(fst_ref, pilot, ai, s, *ctx, *locks, cands[act[1]].0, f_seed, f_idx as u32, 4, 192);
                        [c0, c1]
                    }));
                }
                hs.into_iter().map(|h| h.join().unwrap()).collect()
            });
            for [c0, c1] in res {
                ds.push(c1 - c0);
            }
        }
        let m = ds.iter().sum::<f64>() / ds.len() as f64;
        let var = ds.iter().map(|x| (x - m).powi(2)).sum::<f64>() / (ds.len() - 1) as f64;
        let said = cands[1].2;
        let b = (said >= 0.1) as usize + (said >= 0.4) as usize;
        bucket_vars[b].push(var);
        bucket_means[b].push(m);
        bucket_saids[b].push(said);
    }
    println!("Diag (post-OOD-fix, N={}): flip%={:.1}% ({}/{})", boards.len(), 100.0 * flips as f64 / boards.len() as f64, flips, boards.len());
    let labels = ["<0.1", "0.1..0.4", "0.4..1.0"];
    for b in 0..3 {
        let n = bucket_vars[b].len();
        if n > 0 {
            let mv = bucket_vars[b].iter().sum::<f64>() / n as f64;
            let mm = bucket_means[b].iter().sum::<f64>() / n as f64;
            let ms = bucket_saids[b].iter().sum::<f64>() / n as f64;
            println!(
                "  bucket {:8} (n={:2}): mean_said={:.4}, mean_rollout_d={:+.4}, emp_var={:.4} (Opus PRIOR.one={:.4}, ratio={:.2}x)",
                labels[b], n, ms, mm, mv, PRIOR[b][7], mv / PRIOR[b][7]
            );
        }
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mut mode = "bench".to_string();
    let mut n = 32usize;
    let mut teacher = "fun128".to_string();
    let mut max_gap = 1.0f64;
    let mut max_cands = 6usize;
    let mut most = 36usize;
    let mut sure = 2.0f64;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--mode" => {
                i += 1;
                mode = args[i].clone();
            }
            "--n" => {
                i += 1;
                n = args[i].parse().unwrap();
            }
            "--teacher" => {
                i += 1;
                teacher = args[i].clone();
            }
            "--gap" => {
                i += 1;
                max_gap = args[i].parse().unwrap();
            }
            "--cands" => {
                i += 1;
                max_cands = args[i].parse().unwrap();
            }
            "--most" => {
                i += 1;
                most = args[i].parse().unwrap();
            }
            "--sure" => {
                i += 1;
                sure = args[i].parse().unwrap();
            }
            _ => {}
        }
        i += 1;
    }

    match mode.as_str() {
        "bench" => run_bench(n),
        "diag" => run_diag(n),
        "blind" => run_blind(n, &teacher, max_gap, max_cands, most, sure),
        other => panic!("unknown mode: {}", other),
    }
}
