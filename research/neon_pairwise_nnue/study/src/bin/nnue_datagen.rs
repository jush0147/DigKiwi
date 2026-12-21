//! Offline DEV dataset & held-out CRN disagreement board generator for Neon's
//! `research/neon/pairwise-residual-nnue` study.
//!
//! Outputs:
//! - `research/neon_pairwise_nnue/results/dev_dataset.bin` (gitignored, 80 DEV games, i=0..80)
//! - `research/neon_pairwise_nnue/results/dev_crn_200.json` (200 held-out disagreement boards, i=1000..1080)

use block_stacker::{Config, PieceType, Ruleset, Stacker};
use blockfish::ai::fast::{color_to_idx, FastBoard, FastPlace};
use blockfish::ai::{BagTracker, BeamConfig, FastAI};
use blockfish::{Input, Orientation, StackerExt};
use neon_pairwise_nnue::{
    apply_keys, extract_afterstate_from_snap, sha256_seed, CrnBoard, EvalMode, Geom, Item, Move,
    NnueSearcher, SearchMode, GOAL, ROW,
};
use serde::Serialize;
use std::fs::{self, File};
use std::io::{BufWriter, Write};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::Instant;

const DEV_GAMES: usize = 80;
const TEACHER_HORIZON: usize = 10;
const TEACHER_WORLDS: usize = 12;
const TEACHER_WIDTH: usize = 80;
const MAX_ROOTS_PER_TURN: usize = 10;

const CRN_SCAN_START: usize = 1000;
const CRN_SCAN_END: usize = 1080;
const CRN_TARGET_BOARDS: usize = 200;
const CRN_MAX_PER_GAME: usize = 4;
const CRN_MIN_GAP_TURNS: usize = 8;
const CRN_FUTURES: usize = 16;
const CRN_HORIZON: usize = 20;

#[derive(Clone, Copy, Debug)]
struct Sample {
    game_idx: u16,
    turn: u16,
    group_id: u32,
    hand: u8,
    dug: u8,
    is_played: u8,
    has_traj20: u8,
    cap: u64,
    holes: [u64; 4],
    deep_q_abs: f32,
    traj_20_digs: f32,
}

#[derive(Serialize)]
struct DatagenMeta {
    dev_games: usize,
    dev_samples: usize,
    dev_groups: usize,
    dev_wall_s: f64,
    crn_boards: usize,
    crn_wall_s: f64,
    teacher_horizon: usize,
    teacher_worlds: usize,
    teacher_width: usize,
    crn_futures: usize,
    crn_horizon: usize,
}

fn idx_to_piecetype(idx: usize) -> PieceType {
    match idx {
        0 => 'I',
        1 => 'O',
        2 => 'T',
        3 => 'S',
        4 => 'Z',
        5 => 'J',
        6 => 'L',
        _ => panic!("bad piece idx {idx}"),
    }
}

fn mask_to_residual(mut mask: u8) -> Vec<PieceType> {
    if mask == 0 {
        mask = 127;
    }
    let mut v = Vec::with_capacity(7);
    for i in 0..7 {
        if (mask & (1 << i)) != 0 {
            v.push(idx_to_piecetype(i));
        }
    }
    v
}

#[allow(clippy::too_many_arguments)]
fn teacher_search_and_record(
    geom: &Geom,
    sr: &mut NnueSearcher,
    ai: &mut FastAI,
    snap: &blockfish::ai::Snapshot,
    g: usize,
    rem: usize,
    mask0: u8,
    game_idx: u16,
    turn: u16,
    group_id: u32,
) -> ((FastPlace, Vec<Input>), Vec<Sample>) {
    let b = FastBoard::from_basic_matrix(&snap.matrix, g as u16);
    if b.rows as usize > g + 6 || g == 0 {
        return (NnueSearcher::fallback_place(geom, ai, snap, g), Vec::new());
    }
    let mut cap = 0u64;
    for y in (g..b.rows as usize).rev() {
        cap = (cap << 10) | (b.data[y] as u64 & ROW);
    }
    let mut holes = [0u64; 24];
    for d in 0..g {
        holes[d] = (!b.data[g - 1 - d]) as u64 & ROW;
    }
    let mut q = [0u8; 24];
    let mut n = 0usize;
    for &c in snap.hold.iter().chain(snap.queue.iter()) {
        q[n] = color_to_idx(c) as u8;
        n += 1;
    }
    let mut mask = mask0;
    if mask.count_ones() == 1 {
        q[n] = mask.trailing_zeros() as u8;
        n += 1;
        mask = 127;
    }
    let horizon = TEACHER_HORIZON;
    let shared = (n - 1).min(if g == rem { n } else { g }).min(horizon);
    let mut first: Vec<Move> = Vec::new();
    let mut prefix = vec![Item { cap, hand: q[0], ..Default::default() }];
    let mut tmp = Vec::new();
    let eval = EvalMode::Flux;

    // Capture exact 1-ply afterstate for every root move emitted at depth 1.
    let mut root_after: Vec<(u64, u8, u8, [u64; 4])> = Vec::new();
    for depth in 1..=shared {
        sr.layer(
            geom,
            eval,
            &prefix,
            &mut tmp,
            &holes,
            q[depth],
            rem,
            depth,
            192,
            &mut first,
            snap.hold.is_some(),
            depth == shared,
        );
        if depth == 1 {
            root_after.reserve(first.len());
            for m in &first {
                let p = &geom.shapes[m.piece as usize];
                let mut found = None;
                for shape in &p.forms {
                    if shape.rot == m.rot {
                        let i = (m.pos + 10) as u32;
                        let (placed, dd) = if i < 10 {
                            (cap | ((shape.mask >> 10) << i), 1usize)
                        } else {
                            (cap | (shape.mask << (i - 10)), 0usize)
                        };
                        let c_after = neon_pairwise_nnue::sift(placed);
                        let hand_after = if m.swap == snap.hold.is_some() {
                            q[1]
                        } else {
                            q[0]
                        };
                        // Note: in layer() at depth=1, (old=q[0], c=q[1]):
                        // swap==true => (piece=old, hand=c=q[1]); swap==false => (piece=c, hand=old=q[0]).
                        // Move.swap is (swap == held), so swap_arg = (m.swap == held).
                        let _ = hand_after;
                        let actual_swap = m.swap == snap.hold.is_some();
                        let h_after = if actual_swap { q[1] } else { q[0] };
                        let mut hs = [0u64; 4];
                        for k in 0..4 {
                            hs[k] = if dd + k < g {
                                holes[dd + k]
                            } else {
                                1u64 << (((dd + k) * 3 + 2) % 10)
                            };
                        }
                        found = Some((c_after, h_after, dd as u8, hs));
                        break;
                    }
                }
                root_after.push(found.unwrap_or((cap, q[0], 0, [holes[0]; 4])));
            }
        }
        std::mem::swap(&mut prefix, &mut tmp);
        if prefix.is_empty() {
            return (NnueSearcher::fallback_place(geom, ai, snap, g), Vec::new());
        }
        if prefix[0].cost == GOAL {
            break;
        }
    }

    let mut available = 0u128;
    for x in &prefix {
        available |= x.roots;
    }
    let mut prefix_best = [i32::MAX; 128];
    for x in &prefix {
        let mut bits = x.roots;
        while bits != 0 {
            let idx = bits.trailing_zeros() as usize;
            bits &= bits - 1;
            if x.cost < prefix_best[idx] {
                prefix_best[idx] = x.cost;
            }
        }
    }

    let mut rng = 0x7A21_99E5_3F10_C4D3u64
        ^ cap.wrapping_mul(0x9e3779b97f4a7c15)
        ^ ((rem as u64) << 8)
        ^ ((game_idx as u64) << 24)
        ^ (turn as u64);
    let mut roll = || {
        rng ^= rng << 13;
        rng ^= rng >> 7;
        rng ^= rng << 17;
        (rng >> 32) as u32
    };

    let mut branch_best_costs: Vec<[i32; 128]> = Vec::new();
    let mut branch_globals: Vec<i32> = Vec::new();
    let mut any_goal_hit = prefix[0].cost == GOAL;

    if available.count_ones() > 1 && !any_goal_hit && horizon > shared {
        let mut layer = Vec::new();
        for wi in 0..TEACHER_WORLDS {
            let mut m = mask;
            for j in n..=horizon {
                if m == 0 {
                    m = 127;
                }
                let mut p = m;
                let idx = if j == n {
                    wi as u32 % m.count_ones()
                } else {
                    roll() % m.count_ones()
                };
                for _ in 0..idx {
                    p &= p - 1;
                }
                q[j] = p.trailing_zeros() as u8;
                m ^= 1 << q[j];
            }
            for j in g..24 {
                loop {
                    let x = (roll() % 18 + 1) / 2;
                    let col = 1u64 << x;
                    if holes[j - 1] != col {
                        holes[j] = col;
                        break;
                    }
                }
            }
            layer.clear();
            layer.extend_from_slice(&prefix[..prefix.len().min(TEACHER_WIDTH)]);
            let mut ok = true;
            for depth in (shared + 1)..=horizon {
                sr.layer(
                    geom,
                    eval,
                    &layer,
                    &mut tmp,
                    &holes,
                    q[depth],
                    rem,
                    depth,
                    TEACHER_WIDTH,
                    &mut first,
                    true,
                    depth == horizon,
                );
                if tmp.is_empty() {
                    ok = false;
                    break;
                }
                std::mem::swap(&mut layer, &mut tmp);
                if layer[0].cost == GOAL {
                    any_goal_hit = true;
                    break;
                }
            }
            if !ok || layer.is_empty() || layer[0].cost == GOAL {
                continue;
            }
            let gb = layer[0].cost;
            let mut rc = [i32::MAX; 128];
            for x in &layer {
                let mut bits = x.roots;
                while bits != 0 {
                    let idx = bits.trailing_zeros() as usize;
                    bits &= bits - 1;
                    if x.cost < rc[idx] {
                        rc[idx] = x.cost;
                    }
                }
            }
            branch_best_costs.push(rc);
            branch_globals.push(gb);
        }
    }

    let mut order: Vec<(f64, usize, f32)> = Vec::new();
    let nb = branch_best_costs.len();
    if nb == 0 || any_goal_hit {
        let mut bits = available;
        while bits != 0 {
            let idx = bits.trailing_zeros() as usize;
            bits &= bits - 1;
            order.push((-(prefix_best[idx] as f64), idx, prefix_best[idx] as f32));
        }
    } else {
        let mut bits = available;
        while bits != 0 {
            let idx = bits.trailing_zeros() as usize;
            bits &= bits - 1;
            let mut sum_abs = 0.0f64;
            let mut sum_r = 0.0f64;
            for k in 0..nb {
                let c_rk = branch_best_costs[k][idx];
                let gb = branch_globals[k];
                let rel = if c_rk == i32::MAX {
                    2500.0
                } else {
                    ((c_rk - gb) as f64).clamp(-2500.0, 2500.0)
                };
                sum_r += -rel / 1000.0;
                sum_abs += gb as f64 + rel;
            }
            let score = sum_r / nb as f64;
            let tie = -((prefix_best[idx] - prefix[0].cost) as f64) * 1e-6;
            order.push((score + tie, idx, (sum_abs / nb as f64) as f32));
        }
    }
    order.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap());

    let mut chosen: Option<(usize, FastPlace, Vec<Input>)> = None;
    for &(_, idx, _) in &order {
        let m = first[idx];
        let o = &geom.fst.shapes[m.piece as usize].orients[m.rot as usize];
        let y = (m.pos + 10) as i16 / 10 + g as i16 - 1;
        let x = (m.pos + 10) as i16 % 10;
        let fp = FastPlace {
            norm_i: y,
            norm_j: x,
            color_idx: m.piece,
            did_hold: m.swap,
            tf: (y - o.offset.0, x - o.offset.1, Orientation::from_u8(m.rot).unwrap()),
        };
        if let Some(keys) = ai.inputs_for_place(&snap.matrix, fp) {
            chosen = Some((idx, fp, keys));
            break;
        }
    }
    let (best_idx, fp, keys) = match chosen {
        Some(v) => v,
        None => {
            return (NnueSearcher::fallback_place(geom, ai, snap, g), Vec::new());
        }
    };

    // Only record non-terminal turns with full multi-world teacher evaluations and >= 2 surviving roots.
    let mut samples = Vec::new();
    if nb >= 4 && !any_goal_hit && rem > 12 && order.len() >= 2 && root_after.len() == first.len() {
        // Select up to MAX_ROOTS_PER_TURN distinct afterstates: top 8 + up to 2 spread suboptimal roots
        // Always include best_idx.
        let mut selected: Vec<(usize, f32)> = Vec::new();
        let mut seen_after: Vec<(u64, u8, u8)> = Vec::new();

        let try_push = |idx: usize,
                        q_abs: f32,
                        sel: &mut Vec<(usize, f32)>,
                        seen: &mut Vec<(u64, u8, u8)>| {
            let (c_a, h_a, d_a, _) = root_after[idx];
            if seen.contains(&(c_a, h_a, d_a)) {
                return false;
            }
            seen.push((c_a, h_a, d_a));
            sel.push((idx, q_abs));
            true
        };

        // Ensure played move is first
        if let Some(&(_, _, q_b)) = order.iter().find(|x| x.1 == best_idx) {
            try_push(best_idx, q_b, &mut selected, &mut seen_after);
        }
        for &(_, idx, q_abs) in &order {
            if selected.len() >= 8 {
                break;
            }
            try_push(idx, q_abs, &mut selected, &mut seen_after);
        }
        // Pick up to 2 spread suboptimal roots from lower half
        if order.len() > 8 && selected.len() < MAX_ROOTS_PER_TURN {
            let mid = order.len() / 2;
            let tail = order.len() - 1;
            for pos in [mid, (mid + tail) / 2, tail] {
                if selected.len() >= MAX_ROOTS_PER_TURN {
                    break;
                }
                let (_, idx, q_abs) = order[pos];
                try_push(idx, q_abs, &mut selected, &mut seen_after);
            }
        }

        if selected.len() >= 2 {
            for (idx, q_abs) in selected {
                let (c_a, h_a, d_a, hs) = root_after[idx];
                samples.push(Sample {
                    game_idx,
                    turn,
                    group_id,
                    hand: h_a,
                    dug: d_a,
                    is_played: (idx == best_idx) as u8,
                    has_traj20: 0,
                    cap: c_a,
                    holes: hs,
                    deep_q_abs: q_abs,
                    traj_20_digs: 0.0,
                });
            }
        }
    }

    ((fp, keys), samples)
}

fn generate_dev_dataset(geom: &Geom) -> (Vec<Sample>, usize, f64) {
    let t0 = Instant::now();
    let results: Arc<Mutex<Vec<(usize, Vec<Sample>)>>> = Arc::new(Mutex::new(Vec::new()));
    let next_idx = Arc::new(Mutex::new(0usize));
    let done_cnt = Arc::new(Mutex::new(0usize));

    thread::scope(|scope| {
        for _ in 0..4 {
            let results = Arc::clone(&results);
            let next_idx = Arc::clone(&next_idx);
            let done_cnt = Arc::clone(&done_cnt);
            scope.spawn(move || {
                let mut ai = FastAI::new(BeamConfig { jstris_official_rules: true, ..Default::default() });
                let mut sr = NnueSearcher::new();
                loop {
                    let gi = {
                        let mut g = next_idx.lock().unwrap();
                        if *g >= DEV_GAMES {
                            break;
                        }
                        let cur = *g;
                        *g += 1;
                        cur
                    };
                    let seed = sha256_seed(&format!("DigKiwi/neon-nnue-dev/v1/{gi}"));
                    let mut bag = BagTracker::new();
                    let mut st = Stacker::new(Ruleset::jstris_180().into(), Config::jstris_100l(Some(seed)));
                    let mut rem = 100usize;
                    let mut turn = 0usize;
                    let mut cum_digs: Vec<usize> = vec![0];
                    let mut game_samples: Vec<Sample> = Vec::new();
                    let mut local_gid = 0u32;

                    while rem > 0 && turn < 260 && !st.is_top_out() {
                        let Some(snap) = st.snapshot() else { break };
                        let g = st.garbage_rows();
                        let mask = bag.observe(snap.hold, &snap.queue);
                        let ((_, keys), mut ts) = teacher_search_and_record(
                            geom,
                            &mut sr,
                            &mut ai,
                            &snap,
                            g,
                            rem,
                            mask,
                            gi as u16,
                            turn as u16,
                            local_gid,
                        );
                        if !ts.is_empty() {
                            local_gid += 1;
                            game_samples.append(&mut ts);
                        }
                        apply_keys(&mut st, &keys);
                        let (_, ds) = st.hard_drop();
                        rem = rem.saturating_sub(ds);
                        cum_digs.push(100 - rem);
                        turn += 1;
                    }

                    // Retroactively fill future 20-step digs for each played move's afterstate.
                    // cum_digs[t+1] is cumulative digs right after turn t; cum_digs[t+21] is 20 moves later.
                    for s in &mut game_samples {
                        if s.is_played == 1 {
                            let t = s.turn as usize;
                            if t + 21 < cum_digs.len() {
                                s.has_traj20 = 1;
                                s.traj_20_digs = (cum_digs[t + 21] - cum_digs[t + 1]) as f32;
                            }
                        }
                    }

                    results.lock().unwrap().push((gi, game_samples));
                    let d = {
                        let mut c = done_cnt.lock().unwrap();
                        *c += 1;
                        *c
                    };
                    if d % 8 == 0 || d == DEV_GAMES {
                        eprintln!(
                            "[datagen] DEV {d}/{DEV_GAMES} games done ({:.1}s elapsed)",
                            t0.elapsed().as_secs_f64()
                        );
                    }
                }
            });
        }
    });

    let mut per_game = Arc::try_unwrap(results).unwrap().into_inner().unwrap();
    per_game.sort_by_key(|x| x.0);
    let mut all_samples = Vec::new();
    let mut global_gid = 0u32;
    for (_, gs) in per_game {
        let mut prev_local: Option<u32> = None;
        for mut s in gs {
            if prev_local != Some(s.group_id) {
                if prev_local.is_some() {
                    global_gid += 1;
                }
                prev_local = Some(s.group_id);
            }
            s.group_id = global_gid;
            all_samples.push(s);
        }
        if prev_local.is_some() {
            global_gid += 1;
        }
    }
    (all_samples, global_gid as usize, t0.elapsed().as_secs_f64())
}

fn save_dev_dataset(path: &str, samples: &[Sample], n_groups: usize) -> std::io::Result<()> {
    let mut w = BufWriter::new(File::create(path)?);
    w.write_all(b"NNUEDAT1")?;
    w.write_all(&(samples.len() as u32).to_le_bytes())?;
    w.write_all(&(n_groups as u32).to_le_bytes())?;
    for s in samples {
        w.write_all(&s.game_idx.to_le_bytes())?;
        w.write_all(&s.turn.to_le_bytes())?;
        w.write_all(&s.group_id.to_le_bytes())?;
        w.write_all(&[s.hand, s.dug, s.is_played, s.has_traj20])?;
        w.write_all(&s.cap.to_le_bytes())?;
        for &h in &s.holes {
            w.write_all(&h.to_le_bytes())?;
        }
        w.write_all(&s.deep_q_abs.to_le_bytes())?;
        w.write_all(&s.traj_20_digs.to_le_bytes())?;
    }
    w.flush()
}

fn rollout_20(
    geom: &Geom,
    sr: &mut NnueSearcher,
    ai: &mut FastAI,
    mut st: Stacker,
    mut rem: usize,
    mut bag: BagTracker,
) -> usize {
    let start_rem = rem;
    for _ in 0..CRN_HORIZON {
        if rem == 0 || st.is_top_out() {
            break;
        }
        let Some(snap) = st.snapshot() else { break };
        let g = st.garbage_rows();
        let mask = bag.observe(snap.hold, &snap.queue);
        let (_, keys) = sr.choose_move(geom, ai, &snap, g, rem, mask, EvalMode::Flux, SearchMode::ExactBag);
        apply_keys(&mut st, &keys);
        let (_, ds) = st.hard_drop();
        rem = rem.saturating_sub(ds);
    }
    start_rem - rem
}

fn generate_crn_boards(geom: &Geom) -> (Vec<CrnBoard>, f64) {
    let t0 = Instant::now();
    // Phase 1: collect candidate disagreement snapshots across i = 1000..1080
    struct RawCand {
        seed_idx: usize,
        seed: u64,
        turn: usize,
        rem: usize,
        mask: u8,
        history: Vec<Vec<Input>>,
        bag: BagTracker,
        fp1: FastPlace,
        keys1: Vec<Input>,
        cap1: u64,
        hand1: u8,
        holes1: [u64; 4],
        dug1: bool,
        fp2: FastPlace,
        keys2: Vec<Input>,
        cap2: u64,
        hand2: u8,
        holes2: [u64; 4],
        dug2: bool,
    }

    let mut cands: Vec<RawCand> = Vec::new();
    let mut ai = FastAI::new(BeamConfig { jstris_official_rules: true, ..Default::default() });
    let mut sr = NnueSearcher::new();
    for si in CRN_SCAN_START..CRN_SCAN_END {
        if cands.len() >= CRN_TARGET_BOARDS {
            break;
        }
        let seed = sha256_seed(&format!("DigKiwi/neon-nnue-dev/v1/{si}"));
        let mut bag = BagTracker::new();
        let mut st = Stacker::new(Ruleset::jstris_180().into(), Config::jstris_100l(Some(seed)));
        let mut rem = 100usize;
        let mut turn = 0usize;
        let mut taken = 0usize;
        let mut last_take: Option<usize> = None;
        let mut history: Vec<Vec<Input>> = Vec::with_capacity(200);

        while rem > 0 && turn < 240 && !st.is_top_out() {
            let Some(snap) = st.snapshot() else { break };
            let g = st.garbage_rows();
            let mask = bag.observe(snap.hold, &snap.queue);
            let (fp1, keys1) =
                sr.choose_move(geom, &mut ai, &snap, g, rem, mask, EvalMode::Flux, SearchMode::ExactBag);
            let ok_gap = last_take.map_or(true, |lt| turn >= lt + CRN_MIN_GAP_TURNS);
            if taken < CRN_MAX_PER_GAME && ok_gap && rem >= 22 && cands.len() < CRN_TARGET_BOARDS {
                let b = FastBoard::from_basic_matrix(&snap.matrix, g as u16);
                if b.rows as usize <= g + 6 {
                    let (fp2, keys2) =
                        sr.choose_move(geom, &mut ai, &snap, g, rem, mask, EvalMode::Flux, SearchMode::PimcH10);
                    let same = fp1.norm_i == fp2.norm_i
                        && fp1.norm_j == fp2.norm_j
                        && fp1.color_idx == fp2.color_idx
                        && fp1.tf.2 == fp2.tf.2;
                    if !same {
                        if let (Some(a1), Some(a2)) = (
                            extract_afterstate_from_snap(geom, &snap, g, &fp1),
                            extract_afterstate_from_snap(geom, &snap, g, &fp2),
                        ) {
                            if (a1.0, a1.1, a1.3) != (a2.0, a2.1, a2.3) {
                                cands.push(RawCand {
                                    seed_idx: si,
                                    seed,
                                    turn,
                                    rem,
                                    mask,
                                    history: history.clone(),
                                    bag: bag.clone(),
                                    fp1,
                                    keys1: keys1.clone(),
                                    cap1: a1.0,
                                    hand1: a1.1,
                                    holes1: a1.2,
                                    dug1: a1.3,
                                    fp2,
                                    keys2,
                                    cap2: a2.0,
                                    hand2: a2.1,
                                    holes2: a2.2,
                                    dug2: a2.3,
                                });
                                taken += 1;
                                last_take = Some(turn);
                            }
                        }
                    }
                }
            }
            let _ = (&fp1, &cands.len());
            apply_keys(&mut st, &keys1);
            let (_, ds) = st.hard_drop();
            history.push(keys1);
            rem = rem.saturating_sub(ds);
            turn += 1;
        }
    }

    eprintln!(
        "[datagen] collected {} CRN disagreement boards in {:.1}s; running {} paired futures x {} locks each...",
        cands.len(),
        t0.elapsed().as_secs_f64(),
        CRN_FUTURES,
        CRN_HORIZON
    );

    // Phase 2: evaluate all disagreement boards in parallel across 4 threads.
    let n_cands = cands.len();
    let cands_arc = Arc::new(cands);
    let next_i = Arc::new(Mutex::new(0usize));
    let done_i = Arc::new(Mutex::new(0usize));
    let out: Arc<Mutex<Vec<(usize, CrnBoard)>>> = Arc::new(Mutex::new(Vec::with_capacity(n_cands)));

    thread::scope(|scope| {
        for _ in 0..4 {
            let cands = Arc::clone(&cands_arc);
            let next_i = Arc::clone(&next_i);
            let done_i = Arc::clone(&done_i);
            let out = Arc::clone(&out);
            scope.spawn(move || {
                let mut ai = FastAI::new(BeamConfig { jstris_official_rules: true, ..Default::default() });
                let mut sr = NnueSearcher::new();
                loop {
                    let idx = {
                        let mut p = next_i.lock().unwrap();
                        if *p >= n_cands {
                            break;
                        }
                        let c = *p;
                        *p += 1;
                        c
                    };
                    let c = &cands[idx];
                    let _ = (&c.fp1, &c.fp2);
                    let mut st_orig = Stacker::new(Ruleset::jstris_180().into(), Config::jstris_100l(Some(c.seed)));
                    for hkeys in &c.history {
                        apply_keys(&mut st_orig, hkeys);
                        st_orig.hard_drop();
                    }
                    let residual = mask_to_residual(c.mask);
                    let mut diffs = [0.0f64; CRN_FUTURES];
                    let mut sum1 = 0.0f64;
                    let mut sum2 = 0.0f64;
                    for f in 0..CRN_FUTURES {
                        let p_seed = sha256_seed(&format!("DigKiwi/neon-nnue-crn-p/v1/{idx}/{f}"));
                        let h_seed = sha256_seed(&format!("DigKiwi/neon-nnue-crn-h/v1/{idx}/{f}"));
                        let mut base = st_orig.clone();
                        base.resample_unseen(p_seed, h_seed, residual.clone());

                        let mut s1 = base.clone();
                        apply_keys(&mut s1, &c.keys1);
                        let (_, d1_0) = s1.hard_drop();
                        let d1_rest = rollout_20(geom, &mut sr, &mut ai, s1, c.rem.saturating_sub(d1_0), c.bag.clone());
                        let tot1 = (d1_0 + d1_rest) as f64;

                        let mut s2 = base;
                        apply_keys(&mut s2, &c.keys2);
                        let (_, d2_0) = s2.hard_drop();
                        let d2_rest = rollout_20(geom, &mut sr, &mut ai, s2, c.rem.saturating_sub(d2_0), c.bag.clone());
                        let tot2 = (d2_0 + d2_rest) as f64;

                        sum1 += tot1;
                        sum2 += tot2;
                        diffs[f] = tot1 - tot2;
                    }
                    let m1 = sum1 / CRN_FUTURES as f64;
                    let m2 = sum2 / CRN_FUTURES as f64;
                    let md = m1 - m2;
                    let var = diffs.iter().map(|&d| (d - md) * (d - md)).sum::<f64>()
                        / (CRN_FUTURES - 1) as f64;
                    let se = (var / CRN_FUTURES as f64).sqrt();

                    out.lock().unwrap().push((
                        idx,
                        CrnBoard {
                            seed_idx: c.seed_idx,
                            seed: c.seed,
                            turn: c.turn,
                            rem: c.rem,
                            cap1: c.cap1,
                            hand1: c.hand1,
                            holes1: c.holes1,
                            dug1: c.dug1,
                            cap2: c.cap2,
                            hand2: c.hand2,
                            holes2: c.holes2,
                            dug2: c.dug2,
                            mean_digs_a1: m1,
                            mean_digs_a2: m2,
                            crn_diff: md,
                            crn_se: se,
                        },
                    ));

                    let d = {
                        let mut dc = done_i.lock().unwrap();
                        *dc += 1;
                        *dc
                    };
                    if d % 20 == 0 || d == n_cands {
                        eprintln!(
                            "[datagen] CRN {d}/{n_cands} boards evaluated ({:.1}s elapsed)",
                            t0.elapsed().as_secs_f64()
                        );
                    }
                }
            });
        }
    });

    let mut rows = Arc::try_unwrap(out).unwrap().into_inner().unwrap();
    rows.sort_by_key(|x| x.0);
    let boards: Vec<CrnBoard> = rows.into_iter().map(|x| x.1).collect();
    (boards, t0.elapsed().as_secs_f64())
}

fn main() {
    let geom = Geom::new();
    let res_dir = "research/neon_pairwise_nnue/results";
    fs::create_dir_all(res_dir).unwrap();

    let (samples, n_groups, dev_wall_s) = generate_dev_dataset(&geom);
    let dev_path = format!("{res_dir}/dev_dataset.bin");
    save_dev_dataset(&dev_path, &samples, n_groups).unwrap();
    let n_played = samples.iter().filter(|s| s.is_played == 1 && s.has_traj20 == 1).count();
    eprintln!(
        "[datagen] saved {dev_path}: {} samples, {} groups, {} played-traj20 in {:.1}s",
        samples.len(),
        n_groups,
        n_played,
        dev_wall_s
    );

    let (crn_boards, crn_wall_s) = generate_crn_boards(&geom);
    let crn_path = format!("{res_dir}/dev_crn_200.json");
    fs::write(&crn_path, serde_json::to_string_pretty(&crn_boards).unwrap()).unwrap();
    eprintln!(
        "[datagen] saved {crn_path}: {} boards in {:.1}s",
        crn_boards.len(),
        crn_wall_s
    );

    let meta = DatagenMeta {
        dev_games: DEV_GAMES,
        dev_samples: samples.len(),
        dev_groups: n_groups,
        dev_wall_s,
        crn_boards: crn_boards.len(),
        crn_wall_s,
        teacher_horizon: TEACHER_HORIZON,
        teacher_worlds: TEACHER_WORLDS,
        teacher_width: TEACHER_WIDTH,
        crn_futures: CRN_FUTURES,
        crn_horizon: CRN_HORIZON,
    };
    fs::write(
        format!("{res_dir}/datagen_meta.json"),
        serde_json::to_string_pretty(&meta).unwrap(),
    )
    .unwrap();
}
