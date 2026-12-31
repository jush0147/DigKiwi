//! Real-Game `flux.rs` Landing Omission & Value Audit (#397 + #398 Part B Follow-Up).
//! Usage:
//!   flux_omission_audit --verify
//!   flux_omission_audit --audit <seeds_file> <out_jsonl> [start=0] [count=32]
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard, FastPlace, FastPlaceGen, FastShapeTable},
        kite::selective::FROZEN_V2_SPEC,
    },
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{
    env, fs,
    io::{BufWriter, Write},
    rc::Rc,
    time::Instant,
};

fn make_obs(st: &Stacker, total_lines: u16, dug: u16, locked: u16) -> Observation {
    let mut rows = [0u16; 20];
    for ((y, x), _) in st.matrix() {
        let yi = y as usize;
        if yi < 20 {
            rows[yi] |= 1u16 << (x as u16);
        }
    }
    let snap = st.snapshot().expect("snapshot");
    Observation {
        rows,
        current: snap.queue[0].as_char(),
        hold: snap.hold.map(|c| c.as_char()),
        next: [
            snap.queue[1].as_char(),
            snap.queue[2].as_char(),
            snap.queue[3].as_char(),
            snap.queue[4].as_char(),
            snap.queue[5].as_char(),
        ],
        garbage_rows: st.garbage_rows() as u16,
        remaining: total_lines - dug,
        locked,
    }
}

fn cap_height(obs: &Observation) -> usize {
    let g = obs.garbage_rows as usize;
    let mut h = 0usize;
    for y in g..20 {
        if obs.rows[y] != 0 {
            h = y - g + 1;
        }
    }
    h
}

fn pack_cap(rows: &[u16], g: usize, total_rows: usize) -> u64 {
    let mut cap = 0u64;
    let n = total_rows.saturating_sub(g).min(6);
    for r in 0..n {
        cap |= ((rows[g + r] & 0x3FF) as u64) << (10 * r);
    }
    cap
}

fn apply_inputs(st: &mut Stacker, inputs: &[Input]) -> (usize, usize) {
    for &inp in inputs {
        match inp {
            Input::Left => {
                st.move_horizontal(-1);
            }
            Input::Right => {
                st.move_horizontal(1);
            }
            Input::CW => {
                st.rotate(1);
            }
            Input::CCW => {
                st.rotate(-1);
            }
            Input::Rot180 => {
                st.rotate(2);
            }
            Input::SD => {
                st.sonic_drop();
            }
            Input::Hold => {
                st.hold();
            }
            Input::HD => {
                return st.hard_drop();
            }
        }
    }
    (0, 0)
}

fn run_verify() {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut eng = Engine::new(Strategy::WideV2).expect("engine");
    eng.sample(4, 1);
    eng.learn();
    let mut st = Stacker::new(rules, Config::jstris_100l(Some(7846402816084111374)));
    let total = 100u16;
    let mut dug = 0u16;
    let mut locked = 0u16;
    let mut top_out = false;
    while dug < total && !st.is_top_out() {
        let obs = make_obs(&st, total, dug, locked);
        match eng.decide(&obs, None).expect("decide") {
            Decision::Play { inputs, .. } => {
                let (_, gc) = apply_inputs(&mut st, &inputs);
                locked += 1;
                dug += gc as u16;
                if st.is_top_out() {
                    top_out = true;
                    break;
                }
            }
            _ => {
                top_out = true;
                break;
            }
        }
    }
    println!(
        "VERIFY shipped(7846402816084111374) = {} locks, dug={}, top_out={}",
        locked, dug, top_out
    );
    assert_eq!(locked, 184, "parity mismatch with #265");
    assert!(!top_out);
}

#[derive(Default)]
struct Totals {
    games: usize,
    locks: usize,
    topouts: usize,
    locks_cap_ge5: usize,
    locks_cap_ge6: usize,
    flux_false_positives: usize,
    total_legal_moves: usize,
    omitted_horiz_i_y5: usize,
    omitted_transient_gt6: usize,
    omitted_lands_gt6_clears: usize,
    omitted_stays_gt6: usize,
    locks_with_horiz_i_y5: usize,
    locks_with_transient_gt6: usize,
    locks_with_lands_gt6_clears: usize,
    locks_with_stays_gt6: usize,
    locks_with_stays_gt6_ge5: usize,
    evaled_le6: usize,
    evaled_overflows: usize,
    beats_any: usize,
    beats_sig_2se: usize,
    beats_sig_50mr: usize,
    sum_pos_gain_mr: f64,
    sum_sig_gain_mr: f64,
    best_gain_mr: f64,
}

fn run_audit(seeds_file: &str, out_jsonl: &str, start: usize, count: usize) {
    let text = fs::read_to_string(seeds_file).expect("read seeds");
    let seeds: Vec<u64> = text
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| l.trim().parse::<u64>().expect("parse seed"))
        .collect();
    let end = (start + count).min(seeds.len());
    let rules = Rc::new(Ruleset::jstris_180());
    let fst = FastShapeTable::jstris_180();
    let mut gen = FastPlaceGen::new();
    let mut moves: Vec<FastPlace> = Vec::with_capacity(256);

    let mut eng = Engine::new(Strategy::WideV2).expect("engine");
    eng.sample(4, 4);
    eng.learn();

    let mut out = BufWriter::new(fs::File::create(out_jsonl).expect("create out"));
    let mut tot = Totals::default();
    let t_all = Instant::now();

    for (idx, &seed) in seeds[start..end].iter().enumerate() {
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let total = 100u16;
        let mut dug = 0u16;
        let mut locked = 0u16;
        let mut top_out = false;
        let mut game_evaled = 0usize;
        let mut game_beats_sig = 0usize;

        while dug < total && !st.is_top_out() {
            let obs = make_obs(&st, total, dug, locked);
            let ch = cap_height(&obs);
            let g = obs.garbage_rows as usize;
            let cap = pack_cap(&obs.rows, g, 20);
            let hole_bit = ((!obs.rows[g - 1]) & 0x3FF) as u64;

            // Run shipped WideV2 decision first so last_top2() is populated for this lock.
            let dec = eng.decide(&obs, None).expect("decide");
            let inputs = match dec {
                Decision::Play { inputs, .. } => inputs,
                _ => {
                    top_out = true;
                    break;
                }
            };

            tot.locks += 1;
            if ch >= 5 {
                tot.locks_cap_ge5 += 1;
            }
            if ch >= 6 {
                tot.locks_cap_ge6 += 1;
            }

            // Build exact FastBoard matching obs.
            let mut b = FastBoard::empty();
            b.garbage_rows = g as u8;
            let mut max_r = g;
            for y in 0..20 {
                b.data[y] = obs.rows[y] & 0x3FF;
                if b.data[y] != 0 {
                    max_r = y + 1;
                }
            }
            b.rows = max_r as u8;

            let snap = st.snapshot().expect("snapshot");
            let cur_idx = color_to_idx(snap.queue[0]) as u8;
            let hold_piece = snap
                .hold
                .map(|c| color_to_idx(c) as u8)
                .unwrap_or_else(|| color_to_idx(snap.queue[1]) as u8);

            moves.clear();
            gen.generate_for_state(&fst, &b, Some(cur_idx), Some(hold_piece), &mut moves);
            tot.total_legal_moves += moves.len();

            let flux_cur = eng.flux_landings(cur_idx, cap, hole_bit).expect("flux");
            let flux_hold = if hold_piece == cur_idx {
                flux_cur
            } else {
                eng.flux_landings(hold_piece, cap, hole_bit).expect("flux")
            };

            // Verify zero false positives in flux_landings (only when root cap_h <= 6).
            if ch <= 6 {
                let mut exact_cur = [0u64; 4];
                let mut exact_hold = [0u64; 4];
                for fp in &moves {
                    let cap_i = fp.norm_i - (g as i16);
                    if (-1..=4).contains(&cap_i) {
                        let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                        let bit = 1u64 << ((cap_i + 1) * 10 + fp.norm_j);
                        if fp.did_hold {
                            exact_hold[o.local_mat_idx as usize] |= bit;
                        } else {
                            exact_cur[o.local_mat_idx as usize] |= bit;
                        }
                    }
                }
                for m_idx in 0..4 {
                    tot.flux_false_positives +=
                        (flux_cur[m_idx] & !exact_cur[m_idx]).count_ones() as usize;
                    if hold_piece != cur_idx {
                        tot.flux_false_positives +=
                            (flux_hold[m_idx] & !exact_hold[m_idx]).count_ones() as usize;
                    }
                }
            }

            let mut lock_has_c1 = false;
            let mut lock_has_c2 = false;
            let mut lock_has_c3 = false;
            let mut lock_has_c4 = false;

            let top2_opt = if obs.hold.is_some() {
                eng.last_top2()
            } else {
                None
            };

            for fp in &moves {
                let o = &fst.shapes[fp.color_idx as usize].orients[fp.tf.2 as usize];
                let cap_i = fp.norm_i - (g as i16);
                let cap_top = cap_i + o.mat_rows as i16;
                let flux_m = if fp.did_hold { &flux_hold } else { &flux_cur };
                let in_flux = (-1..=4).contains(&cap_i)
                    && ((flux_m[o.local_mat_idx as usize] >> ((cap_i + 1) * 10 + fp.norm_j)) & 1)
                        != 0;
                if in_flux {
                    continue;
                }

                // Simulate placement & line clear on exact FastBoard.
                let mut b2 = b.clone();
                let (_lc, gc, _) = b2.place_and_sift(o, fp.norm_i, fp.norm_j);
                let cap_h_after = (b2.rows as usize).saturating_sub(b2.garbage_rows as usize);

                let cls: &str = if cap_i == 5 && cap_top == 6 {
                    tot.omitted_horiz_i_y5 += 1;
                    lock_has_c1 = true;
                    "horiz_I_y5"
                } else if (-1..=4).contains(&cap_i) && cap_top <= 6 {
                    tot.omitted_transient_gt6 += 1;
                    lock_has_c2 = true;
                    "transient_gt6_to_le6"
                } else if cap_top > 6 && cap_h_after <= 6 {
                    tot.omitted_lands_gt6_clears += 1;
                    lock_has_c3 = true;
                    "lands_gt6_clears_to_le6"
                } else {
                    tot.omitted_stays_gt6 += 1;
                    lock_has_c4 = true;
                    "stays_gt6"
                };

                if cls != "stays_gt6" {
                    if let Some(mut ctx) = top2_opt {
                        let next_cap =
                            pack_cap(&b2.data, b2.garbage_rows as usize, b2.rows as usize);
                        let next_hand = if fp.did_hold { cur_idx } else { hold_piece };
                        let m_omit = (next_cap, next_hand, gc);
                        // Skip if identical post-lock state to m0.
                        if m_omit != ctx.m1_after {
                            ctx.m2_after = m_omit;
                            let res = eng
                                .eval_rollout_pair(&ctx, &FROZEN_V2_SPEC)
                                .expect("eval_rollout_pair");
                            tot.evaled_le6 += 1;
                            game_evaled += 1;
                            tot.evaled_overflows += res.overflows;
                            let gain_mr = -res.mean_diff_milli;
                            if gain_mr > 0.0 {
                                tot.beats_any += 1;
                                tot.sum_pos_gain_mr += gain_mr;
                            }
                            if gain_mr > tot.best_gain_mr {
                                tot.best_gain_mr = gain_mr;
                            }
                            let sig = res.mean_diff_milli + 2.0 * res.se_diff_milli < 0.0;
                            if sig {
                                tot.beats_sig_2se += 1;
                                game_beats_sig += 1;
                                tot.sum_sig_gain_mr += gain_mr;
                                if gain_mr > 50.0 {
                                    tot.beats_sig_50mr += 1;
                                }
                            }
                            writeln!(
                                out,
                                "{{\"seed\":{},\"lock\":{},\"rem\":{},\"cap_h\":{},\"class\":\"{}\",\"did_hold\":{},\"piece\":{},\"cap_i\":{},\"cap_top\":{},\"gc\":{},\"mean_diff_mr\":{:.2},\"se_mr\":{:.2},\"overflows\":{}}}",
                                seed,
                                locked,
                                obs.remaining,
                                ch,
                                cls,
                                fp.did_hold,
                                fp.color_idx,
                                cap_i,
                                cap_top,
                                gc,
                                res.mean_diff_milli,
                                res.se_diff_milli,
                                res.overflows
                            )
                            .expect("write jsonl");
                        }
                    }
                }
            }

            if lock_has_c1 {
                tot.locks_with_horiz_i_y5 += 1;
            }
            if lock_has_c2 {
                tot.locks_with_transient_gt6 += 1;
            }
            if lock_has_c3 {
                tot.locks_with_lands_gt6_clears += 1;
            }
            if lock_has_c4 {
                tot.locks_with_stays_gt6 += 1;
                if ch >= 5 {
                    tot.locks_with_stays_gt6_ge5 += 1;
                }
            }

            let (_, gc) = apply_inputs(&mut st, &inputs);
            locked += 1;
            dug += gc as u16;
            if st.is_top_out() {
                top_out = true;
                break;
            }
        }
        tot.games += 1;
        if top_out {
            tot.topouts += 1;
        }
        eprintln!(
            "[audit {}/{}] seed={} locks={} evaled_le6={} sig_beats={} ({:.1}s)",
            idx + 1,
            end - start,
            seed,
            locked,
            game_evaled,
            game_beats_sig,
            t_all.elapsed().as_secs_f64()
        );
    }
    out.flush().expect("flush");
    println!(
        "SUMMARY games={} locks={} topouts={} cap_ge5={} ({:.3}%) cap_ge6={} ({:.3}%) flux_fp={} legal_moves={}",
        tot.games,
        tot.locks,
        tot.topouts,
        tot.locks_cap_ge5,
        100.0 * tot.locks_cap_ge5 as f64 / tot.locks as f64,
        tot.locks_cap_ge6,
        100.0 * tot.locks_cap_ge6 as f64 / tot.locks as f64,
        tot.flux_false_positives,
        tot.total_legal_moves
    );
    println!(
        "OMITTED_MOVES horiz_I_y5={} transient_gt6={} lands_gt6_clears={} stays_gt6={}",
        tot.omitted_horiz_i_y5,
        tot.omitted_transient_gt6,
        tot.omitted_lands_gt6_clears,
        tot.omitted_stays_gt6
    );
    println!(
        "OMITTED_LOCKS horiz_I_y5={} ({:.3}%) transient_gt6={} ({:.3}%) lands_gt6_clears={} ({:.3}%) stays_gt6={} ({:.3}%, ge5={}/{})",
        tot.locks_with_horiz_i_y5,
        100.0 * tot.locks_with_horiz_i_y5 as f64 / tot.locks as f64,
        tot.locks_with_transient_gt6,
        100.0 * tot.locks_with_transient_gt6 as f64 / tot.locks as f64,
        tot.locks_with_lands_gt6_clears,
        100.0 * tot.locks_with_lands_gt6_clears as f64 / tot.locks as f64,
        tot.locks_with_stays_gt6,
        100.0 * tot.locks_with_stays_gt6 as f64 / tot.locks as f64,
        tot.locks_with_stays_gt6_ge5,
        tot.locks_cap_ge5
    );
    println!(
        "VALUE_LE6 evaled={} ov={} beats_any={} beats_sig_2se={} ({:.4}%) beats_sig_50mr={} ({:.4}%) sum_pos_mr/lock={:.4} sum_sig_mr/lock={:.4} best_gain_mr={:.2}",
        tot.evaled_le6,
        tot.evaled_overflows,
        tot.beats_any,
        tot.beats_sig_2se,
        100.0 * tot.beats_sig_2se as f64 / tot.locks as f64,
        tot.beats_sig_50mr,
        100.0 * tot.beats_sig_50mr as f64 / tot.locks as f64,
        tot.sum_pos_gain_mr / tot.locks as f64,
        tot.sum_sig_gain_mr / tot.locks as f64,
        tot.best_gain_mr
    );
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage: flux_omission_audit --verify | --audit <seeds> <out_jsonl> [start] [count]");
        std::process::exit(1);
    }
    match args[1].as_str() {
        "--verify" => run_verify(),
        "--audit" => {
            let seeds = &args[2];
            let out = &args[3];
            let start = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(0);
            let count = args.get(5).and_then(|s| s.parse().ok()).unwrap_or(32);
            run_audit(seeds, out, start, count);
        }
        other => {
            eprintln!("Unknown flag: {}", other);
            std::process::exit(1);
        }
    }
}
