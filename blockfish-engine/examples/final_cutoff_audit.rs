//! Run Part 1 (FINAL=16..256 truncation & timing audit) and Part 2 (2D hole stratification variance audit).

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        final_audit::{AuditEngine, BoardState, FinalAuditSummary, FINALS},
        BagTracker, GameContext, Snapshot,
    },
    decision::{Decision, Engine, Observation, Strategy},
    BasicMatrix, Color, Input, StackerExt,
};
use std::{convert::{TryFrom, TryInto}, rc::Rc, time::Instant};

fn char_to_color(c: char) -> Color {
    Color::try_from(c).expect("valid piece char")
}

fn collect_midgame_boards(n_boards: usize) -> Vec<BoardState> {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut engine = Engine::new(Strategy::WideV2).expect("engine");
    engine.sample(4, 4);
    engine.learn();

    let mut out = Vec::with_capacity(n_boards);
    let mut gidx = 0u64;
    while out.len() < n_boards {
        let seed = 0x2f6e2b1u64.wrapping_add(gidx.wrapping_mul(0x9e3779b97f4a7c15));
        gidx += 1;
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let mut bag = BagTracker::new();
        let mut remaining: u16 = 100;
        let mut locked: u16 = 0;

        while !st.is_top_out() && remaining > 18 && locked < 400 && out.len() < n_boards {
            let mut rows = [0u16; 20];
            for ((i, j), _) in st.matrix() {
                rows[i as usize] |= 1 << j;
            }
            let cur: char = st.current_piece_type().expect("cur");
            let next_v: [char; 5] = st.next().try_into().expect("5 previews");
            let obs = Observation {
                current: cur,
                next: next_v,
                hold: st.held(),
                garbage_rows: st.garbage_rows() as u16,
                remaining,
                locked,
                rows,
            };
            let hold_c = obs.hold.map(char_to_color);
            let mut queue_c = Vec::with_capacity(6);
            queue_c.push(char_to_color(cur));
            for &ch in &next_v {
                queue_c.push(char_to_color(ch));
            }
            let next_mask = bag.observe(hold_c, &queue_c);
            if locked % 2 == 0 {
                let mut matrix = BasicMatrix::with_cols(10);
                for y in 0..20 {
                    for x in 0..10 {
                        if (rows[y] >> x) & 1 != 0 {
                            matrix.set((y as u16, x as u16));
                        }
                    }
                }
                let snap = Snapshot {
                    matrix,
                    hold: hold_c,
                    queue: queue_c,
                };
                let ctx = GameContext {
                    garbage_rows: Some(obs.garbage_rows),
                    remaining_garbage: Some(obs.remaining),
                    next_bag_mask: Some(next_mask),
                };
                if let Some(bs) = BoardState::from_snapshot(&snap, ctx) {
                    if bs.g >= 4 && bs.g <= 9 {
                        out.push(bs);
                    }
                }
            }
            match engine.decide(&obs, None).expect("decide") {
                Decision::Play { mut inputs, .. } => {
                    assert_eq!(inputs.pop(), Some(Input::HD));
                    st.run(inputs);
                    let dug = st.hard_drop().1 as u16;
                    remaining = remaining.saturating_sub(dug);
                    locked += 1;
                }
                _ => break,
            }
        }
    }
    out
}

fn main() {
    let n_boards: usize = std::env::args()
        .nth(1)
        .and_then(|s| s.parse().ok())
        .unwrap_or(200);
    let n_strat_boards: usize = std::env::args()
        .nth(2)
        .and_then(|s| s.parse().ok())
        .unwrap_or(32);

    let t0 = Instant::now();
    eprintln!("Collecting {} mid-game (rem>18, g=4) boards from wide_v2_48_net...", n_boards);
    let boards = collect_midgame_boards(n_boards);
    eprintln!("Collected {} boards in {:.1}s", boards.len(), t0.elapsed().as_secs_f64());

    let mut auditor = AuditEngine::new(4);
    let mut sum = FinalAuditSummary::default();
    for (i, bs) in boards.iter().enumerate() {
        auditor.audit_final_on_board(bs, &mut sum);
        if (i + 1) % 50 == 0 || i + 1 == boards.len() {
            eprintln!("[Part 1] {}/{} boards audited ({:.1}s)", i + 1, boards.len(), t0.elapsed().as_secs_f64());
        }
    }

    println!("\n=== PART 1: FINAL=16..256 Leaf Truncation & Timing Audit ===");
    println!("Boards audited: {} | Worlds audited: {}", sum.boards_audited, sum.worlds_audited);
    let nb = sum.boards_audited.max(1) as f64;
    let nw = sum.worlds_audited.max(1) as f64;
    println!(
        "4-core avg timing/board: prefix={:.2}ms | world_beam={:.2}ms | net_64={:.2}ms | net_256={:.2}ms",
        sum.prefix_ms / nb,
        sum.world_beam_ms / nb,
        sum.net_64_ms / nb,
        sum.net_256_ms / nb
    );
    let bnames = ["0..15", "16..31", "32..47", "48..63", "64..95", "96..127", "128..191", "192..255"];
    println!("\nTrue 256-leaf post-net champion pre-net rank distribution:");
    let mut cum = 0usize;
    for (i, &cnt) in sum.champ_rank_hist.iter().enumerate() {
        cum += cnt;
        println!("  rank {:<8}: {:6} ({:5.2}%) | cum {:6.2}%", bnames[i], cnt, 100.0 * cnt as f64 / nw, 100.0 * cum as f64 / nw);
    }

    println!("\nMove agreement & 256-leaf regret vs FINAL=256:");
    println!("{:>6} | {:>12} | {:>16} | {:>18}", "FINAL", "Agree (%)", "Disagree count", "Mean regret (mr)");
    println!("{}", "-".repeat(62));
    for (fi, &f_cut) in FINALS.iter().enumerate() {
        let ag = sum.move_agree[fi];
        let dis = sum.boards_audited - ag;
        println!(
            "{:>6} | {:>11.2}% | {:>16} | {:>18.3}",
            f_cut,
            100.0 * ag as f64 / nb,
            dis,
            sum.regret_sum_milli[fi] / nb
        );
    }

    // Part 2: 2D Orthogonal Stratification (q[n], holes[g]) variance audit
    eprintln!("\nRunning Part 2 (2D hole stratification variance audit on {} boards x 12 trials)...", n_strat_boards);
    let mut v1_sum = 0.0;
    let mut v2_sum = 0.0;
    let mut ratio_sum = 0.0;
    let mut n_ok = 0usize;
    let mut n_better = 0usize;
    for (i, bs) in boards.iter().take(n_strat_boards).enumerate() {
        if let Some((v1, v2)) = auditor.audit_2d_strat_on_board(bs, 12) {
            if v1 > 1e-6 {
                v1_sum += v1;
                v2_sum += v2;
                ratio_sum += v2 / v1;
                if v2 < v1 {
                    n_better += 1;
                }
                n_ok += 1;
            }
        }
        if (i + 1) % 8 == 0 || i + 1 == n_strat_boards {
            eprintln!("[Part 2] {}/{} boards done ({:.1}s)", i + 1, n_strat_boards, t0.elapsed().as_secs_f64());
        }
    }
    println!("\n=== PART 2: 2D Orthogonal Stratification (q[n], holes[g]) vs 1D (q[n]) ===");
    println!(
        "Boards: {} | Var_1D={:.2} | Var_2D={:.2} | Pooled Var Change={:+.2}% | Mean Ratio={:.3} | 2D<1D: {}/{}",
        n_ok,
        v1_sum / n_ok.max(1) as f64,
        v2_sum / n_ok.max(1) as f64,
        100.0 * (v2_sum - v1_sum) / v1_sum.max(1e-9),
        ratio_sum / n_ok.max(1) as f64,
        n_better,
        n_ok
    );
}
