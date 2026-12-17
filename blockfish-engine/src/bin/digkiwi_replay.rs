//! DigKiwi Replay Viewer & Legal Rules Verifier (`digkiwi-replay`).
//!
//! Independently replays any saved `seed_<N>_pcs_<P>.replay.json` file through the
//! `block-stacker` Guideline SRS simulator (`p=5`, 100L Cheese `min_h=4, max_h=9`,
//! `rand_pcg::Pcg64Mcg::seed_from_u64(seed)`) to:
//! 1. Verify move-by-move legality, piece queue, garbage hole sequence, and line clears.
//! 2. Render an ANSI/ASCII board viewer in the terminal (single step or animated playback).

use block_stacker::{Config as BSConfig, Ruleset, Stacker};
use blockfish::{Input, StackerExt as _};
use serde::Deserialize;
use std::fs::File;
use std::io::{BufReader, Write};
use std::path::PathBuf;
use std::thread;
use std::time::Duration;

#[derive(Deserialize)]
struct ReplayRecord {
    seed: u64,
    status: String,
    completed_100l: bool,
    pieces: usize,
    lines_cleared: usize,
    ds_cleared: usize,
    model_sha256: Option<String>,
}

#[derive(Deserialize)]
struct MoveStep {
    step: usize,
    cur: char,
    hold_before: Option<char>,
    queue_p5: String,
    did_hold: bool,
    placed_piece: char,
    inputs: Vec<String>,
    lines_cleared: usize,
    ds_cleared: usize,
    ds_total: usize,
    g_rows_before: u16,
    rem_g_before: u16,
    h1_col_before: Option<u16>,
    blocks_over_h1: usize,
    cells_above_g: usize,
}

#[derive(Deserialize)]
struct GameReplay {
    record: ReplayRecord,
    moves: Vec<MoveStep>,
}

fn parse_input_name(s: &str) -> Input {
    match s {
        "Left" => Input::Left,
        "Right" => Input::Right,
        "CW" => Input::CW,
        "CCW" => Input::CCW,
        "Rot180" => Input::Rot180,
        "SD" => Input::SD,
        "HD" => Input::HD,
        "Hold" => Input::Hold,
        other => panic!("unknown input name: {}", other),
    }
}

fn garbage_rows(stacker: &Stacker) -> u16 {
    let mut max_g = 0u16;
    let mut any_g = false;
    for ((r, _), cc) in stacker.matrix() {
        if cc == 'G' {
            any_g = true;
            max_g = max_g.max(r + 1);
        }
    }
    if any_g {
        max_g
    } else {
        0
    }
}

fn h1_info(stacker: &Stacker) -> (Option<u16>, usize, usize) {
    let g = garbage_rows(stacker);
    if g == 0 {
        return (None, 0, 0);
    }
    let mut row_g_minus_1 = [false; 10];
    let mut blocks_over = 0usize;
    let mut cells_above = 0usize;
    for ((r, c), _) in stacker.matrix() {
        if r == g - 1 {
            row_g_minus_1[c as usize] = true;
        }
        if r >= g {
            cells_above += 1;
        }
    }
    let h1_col = (0..10u16).find(|&c| !row_g_minus_1[c as usize]);
    if let Some(c1) = h1_col {
        for ((r, c), _) in stacker.matrix() {
            if r >= g && c == c1 {
                blocks_over += 1;
            }
        }
    }
    (h1_col, blocks_over, cells_above)
}

fn color_cell(ch: char) -> &'static str {
    match ch {
        'I' => "\x1b[36m[]\x1b[0m",
        'O' => "\x1b[33m[]\x1b[0m",
        'T' => "\x1b[35m[]\x1b[0m",
        'S' => "\x1b[32m[]\x1b[0m",
        'Z' => "\x1b[31m[]\x1b[0m",
        'J' => "\x1b[34m[]\x1b[0m",
        'L' => "\x1b[38;5;208m[]\x1b[0m",
        'G' => "\x1b[90m##\x1b[0m",
        _ => " .",
    }
}

fn render_board(stacker: &Stacker, mv: &MoveStep, total_pieces: usize, clear_screen: bool) {
    let mut grid = [[' '; 10]; 20];
    for ((r, c), cc) in stacker.matrix() {
        if (r as usize) < 20 && (c as usize) < 10 {
            grid[r as usize][c as usize] = cc;
        }
    }
    let mut out = String::new();
    if clear_screen {
        out.push_str("\x1b[2J\x1b[H");
    }
    out.push_str(&format!(
        "DigKiwi Replay | Step {:3}/{:<3} | RemG: {:3} | DS: {:3}/100 | Hold: {} | Queue(p5): {}\n",
        mv.step,
        total_pieces,
        mv.rem_g_before,
        mv.ds_total,
        mv.hold_before.map(|c| c.to_string()).unwrap_or_else(|| "-".to_string()),
        mv.queue_p5,
    ));
    out.push_str(&format!(
        "Placed: {} (hold={}) | Inputs: {} | Cleared: {} lines ({} ds)\n",
        mv.placed_piece,
        mv.did_hold,
        mv.inputs.join(" "),
        mv.lines_cleared,
        mv.ds_cleared,
    ));
    out.push_str("+--------------------+\n");
    for r in (0..20).rev() {
        out.push('|');
        for c in 0..10 {
            out.push_str(color_cell(grid[r][c]));
        }
        out.push_str("|\n");
    }
    out.push_str("+--------------------+\n");
    print!("{}", out);
    let _ = std::io::stdout().flush();
}

fn print_usage() {
    eprintln!(
        "Usage: digkiwi-replay <replay.json> [OPTIONS]
  --verify              Verify move-by-move legal rules, queue, holes, and line clears (default)
  --view                Render the replay in the terminal
  --step <k>            Display only step k (1-indexed; implies --view)
  --animate             Animate all steps in the terminal (implies --view)
  --delay-ms <ms>       Delay between frames in --animate mode (default: 120)"
    );
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.is_empty() || args.iter().any(|a| a == "-h" || a == "--help") {
        print_usage();
        return;
    }

    let mut path: Option<PathBuf> = None;
    let mut view = false;
    let mut animate = false;
    let mut only_step: Option<usize> = None;
    let mut delay_ms: u64 = 120;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--verify" => {}
            "--view" => view = true,
            "--animate" => {
                view = true;
                animate = true;
            }
            "--step" => {
                i += 1;
                only_step = Some(args[i].parse().expect("invalid --step"));
                view = true;
            }
            "--delay-ms" => {
                i += 1;
                delay_ms = args[i].parse().expect("invalid --delay-ms");
            }
            other if !other.starts_with('-') && path.is_none() => {
                path = Some(PathBuf::from(other));
            }
            other => {
                eprintln!("Unknown argument: {}", other);
                print_usage();
                std::process::exit(2);
            }
        }
        i += 1;
    }

    let path = path.expect("replay.json path is required");
    let f = File::open(&path).unwrap_or_else(|e| panic!("open {}: {}", path.display(), e));
    let replay: GameReplay = serde_json::from_reader(BufReader::new(f))
        .unwrap_or_else(|e| panic!("parse {}: {}", path.display(), e));

    let rules = Ruleset::legacy_bc4();
    assert_eq!(rules.previews, 5, "legal preview count must be 5");
    assert_eq!(rules.cols, 10, "matrix cols must be 10");

    let mut game_cfg = BSConfig::default();
    game_cfg.garbage.total_lines = Some(100);
    game_cfg.prng_seed = Some(replay.record.seed);
    assert_eq!(game_cfg.garbage.min_height, 4);
    assert_eq!(game_cfg.garbage.max_height, 9);

    let mut stacker = Stacker::new(rules.into(), game_cfg);
    assert_eq!(stacker.prng_seed(), replay.record.seed);

    let mut lines_total = 0usize;
    let mut ds_total = 0usize;

    for (index, mv) in replay.moves.iter().enumerate() {
        assert_eq!(index + 1, mv.step, "nonconsecutive replay steps");
        let snap = stacker.snapshot().expect("snapshot available");
        assert!(snap.queue.len() <= 6, "illegal preview length > 6");
        let queue_p5: String = snap.queue.iter().map(|c| c.as_char()).collect();
        let g_rows = garbage_rows(&stacker);
        let (h1_col, blocks_over, cells_above) = h1_info(&stacker);

        assert_eq!(snap.queue[0].as_char(), mv.cur, "step {}: current mismatch", mv.step);
        assert_eq!(stacker.held(), mv.hold_before, "step {}: Hold mismatch", mv.step);
        assert_eq!(100 - ds_total, mv.rem_g_before as usize, "step {}: counter mismatch", mv.step);
        assert_eq!(queue_p5, mv.queue_p5, "step {}: queue_p5 mismatch", mv.step);
        assert_eq!(g_rows, mv.g_rows_before, "step {}: g_rows mismatch", mv.step);
        assert_eq!(h1_col, mv.h1_col_before, "step {}: h1_col mismatch", mv.step);
        assert_eq!(blocks_over, mv.blocks_over_h1, "step {}: blocks_over mismatch", mv.step);
        assert_eq!(cells_above, mv.cells_above_g, "step {}: cells_above mismatch", mv.step);

        let mut inputs: Vec<Input> = mv.inputs.iter().map(|s| parse_input_name(s)).collect();
        assert_eq!(inputs.pop(), Some(Input::HD), "step {}: move must end with HD", mv.step);
        assert!(!inputs.contains(&Input::HD) && !inputs.contains(&Input::Rot180),
                "step {}: unexpected drop or 180 in v0.1 replay", mv.step);
        assert_eq!(inputs.first() == Some(&Input::Hold), mv.did_hold);
        assert_eq!(inputs.iter().filter(|&&k| k == Input::Hold).count(), mv.did_hold as usize);
        stacker.run(inputs);
        assert_eq!(stacker.current_piece_type(), Some(mv.placed_piece),
                   "step {}: placed piece mismatch", mv.step);
        let (lines, ds) = stacker.hard_drop();
        lines_total += lines;
        ds_total += ds;

        assert_eq!(lines, mv.lines_cleared, "step {}: lines_cleared mismatch", mv.step);
        assert_eq!(ds, mv.ds_cleared, "step {}: ds_cleared mismatch", mv.step);
        assert_eq!(ds_total, mv.ds_total, "step {}: ds_total mismatch", mv.step);

        if view {
            if let Some(target_step) = only_step {
                if mv.step == target_step {
                    render_board(&stacker, mv, replay.record.pieces, false);
                }
            } else {
                render_board(&stacker, mv, replay.record.pieces, animate);
                if animate {
                    thread::sleep(Duration::from_millis(delay_ms));
                }
            }
        }
    }

    assert_eq!(replay.moves.len(), replay.record.pieces, "pieces count mismatch");
    assert_eq!(lines_total, replay.record.lines_cleared, "lines_total mismatch");
    assert_eq!(ds_total, replay.record.ds_cleared, "ds_total mismatch");
    assert_eq!(ds_total >= 100, replay.record.completed_100l, "completed_100l mismatch");

    println!(
        "DIGKIWI_REPLAY_VERIFIED: {} | seed={} status={} pieces={} lines={} ds={} model_sha256={}",
        path.display(),
        replay.record.seed,
        replay.record.status,
        replay.record.pieces,
        lines_total,
        ds_total,
        replay.record.model_sha256.as_deref().unwrap_or("n/a"),
    );
}
