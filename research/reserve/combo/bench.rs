//! Offline replay only. The bound's interface never receives a trace or a seed.
mod bound;
use blockfish::decision::{Bound, Observation};
use bound::{Config, Mode, ResultKind, Tables};
use serde::Deserialize;
use std::{
    env,
    fs::File,
    io::{BufRead, BufReader},
    time::Instant,
};

#[derive(Deserialize)]
struct Turn {
    obs: Observation,
    ms: f64,
    play: Option<(char, i16, i16, u8)>,
    swap: Option<bool>,
}
#[derive(Deserialize)]
struct Game {
    group: String,
    startup: f64,
    end: usize,
    turns: Vec<Turn>,
}

fn audit(t: &Tables, game: &Game) {
    let mut bag = 127u8;
    let mut draw = |c| {
        let b = 1 << bound::index(c);
        assert_ne!(bag & b, 0);
        bag ^= b;
        if bag == 0 {
            bag = 127;
        }
        bag
    };
    let start = &game.turns[0].obs;
    assert!(start.hold.is_none() && start.locked == 0 && start.remaining == 100);
    let mut expected = draw(start.current);
    for &c in &start.next {
        expected = draw(c);
    }
    for (i, r) in game.turns.iter().enumerate() {
        let o = &r.obs;
        assert_eq!(o.locked as usize, i);
        assert_eq!(o.bag_mask().unwrap(), expected);
        Bound { target: 0 }.upper(o).unwrap();
        if let Some(play) = r.play {
            let swap = r.swap.unwrap();
            assert_eq!(
                play.0,
                if swap {
                    o.hold.unwrap_or(o.next[0])
                } else {
                    o.current
                }
            );
            if let Some(n) = game.turns.get(i + 1) {
                let next = &n.obs;
                let old_g = o.garbage_rows as usize;
                let new_g = next.garbage_rows as usize;
                let kept = old_g - (o.remaining - next.remaining) as usize;
                assert_eq!(&o.rows[..kept], &next.rows[new_g - kept..new_g]);
                let used = 1 + usize::from(swap && o.hold.is_none());
                assert_eq!(next.hold, if swap { Some(o.current) } else { o.hold });
                assert_eq!(o.next[used - 1], next.current);
                assert_eq!(o.next[used..], next.next[..5 - used]);
                for &c in &next.next[5 - used..] {
                    expected = draw(c);
                }
                t.audit(o, next, play);
            }
        }
    }
}

/// Read exactly one fresh spawn per line. No game trace fields are admitted.
fn check_only(target: u16) {
    use serde_json::json;
    let tables = Tables::new();
    let cfg = Config {
        mode: Mode::Combo,
        max_slack: 2,
        nodes: 8192,
        horizon: 14,
    };
    for line in std::io::stdin().lock().lines() {
        let checked = line
            .ok()
            .and_then(|s| serde_json::from_str::<Observation>(&s).ok())
            .and_then(|o| {
                let upper = Bound { target }.upper(&o).ok()?;
                let result = tables.check(&o, target, cfg).ok()?;
                let stop = matches!(result, ResultKind::StrongStop | ResultKind::BaseStop);
                Some(
                    json!({"target":target,"locked":o.locked,"remaining":o.remaining,"upper":upper,
                        "status":format!("{:?}",result),"stop":stop}),
                )
            });
        println!(
            "{}",
            checked.unwrap_or_else(|| json!({"status":"Invalid","stop":false}))
        );
    }
}

fn main() {
    let args: Vec<_> = env::args().collect();
    if args.get(1).map(String::as_str) == Some("--check") {
        return check_only(args[2].parse().expect("expected a u16 total target"));
    }
    let file = &args[1];
    let targets: Vec<Option<u16>> = args[2]
        .split(',')
        .map(|s| {
            if s == "finish" {
                None
            } else {
                Some(s.parse().unwrap())
            }
        })
        .collect();
    let modes: Vec<_> = args[3]
        .split(',')
        .map(|s| match s {
            "src" => Mode::Source,
            "known" => Mode::Known,
            "wild" => Mode::Wild,
            "bag" => Mode::Bag,
            "frag" => Mode::Fragments,
            "fw" => Mode::FragWild,
            "fk" => Mode::FragKnown,
            "combo" => Mode::Combo,
            "cw" => Mode::ComboWild,
            "ck" => Mode::ComboKnown,
            _ => panic!("unknown mode"),
        })
        .collect();
    let max_slack: u16 = args[4].parse().unwrap();
    let nodes: usize = args[5].parse().unwrap();
    let horizon: usize = args[6].parse().unwrap();
    let take: usize = args
        .get(7)
        .map(|s| s.parse().unwrap())
        .unwrap_or(usize::MAX);
    let tables = Tables::new();
    println!("id,group,turns,target,mode,base,new,slack,remaining,visible,base_ms,startup_ms,saved_ms,us,calls,limits,nodes,peak_us,wild_check");
    for (id, line) in BufReader::new(File::open(file).unwrap())
        .lines()
        .take(take)
        .enumerate()
    {
        let game: Game = serde_json::from_str(&line.unwrap()).unwrap();
        audit(&tables, &game);
        let turns = &game.turns;
        let live = game.group.starts_with("live-");
        let archive = game.group.starts_with("archive-");
        if live {
            assert_eq!(
                turns
                    .iter()
                    .position(|r| (Bound { target: 166 }).should_stop(&r.obs).unwrap()),
                Some(game.end)
            );
        }
        for &target in &targets {
            let target = target.unwrap_or(game.end as u16);
            if live {
                assert!(target <= 166);
            }
            let up: Vec<_> = turns
                .iter()
                .map(|r| (Bound { target }).upper(&r.obs).unwrap())
                .collect();
            let base = turns
                .iter()
                .enumerate()
                .position(|(i, r)| up[i] < r.obs.remaining)
                .unwrap_or(game.end);
            let base_ms = if live {
                turns[base].ms - turns[0].ms
            } else {
                0.0
            };
            for &mode in &modes {
                let cfg = Config {
                    mode,
                    max_slack,
                    nodes,
                    horizon,
                };
                let mut stop = base;
                let mut peak = 0u128;
                let (mut calls, mut limits, mut visited, mut us) = (0, 0, 0usize, 0u128);
                for (i, r) in turns[..base].iter().enumerate() {
                    let now = Instant::now();
                    let (result, count) = tables.extra(&r.obs, target, up[i], cfg);
                    let ns = now.elapsed().as_nanos();
                    peak = peak.max(ns);
                    us += ns;
                    calls += usize::from(count > 0);
                    limits += usize::from(result == ResultKind::Limit);
                    visited += count;
                    if result == ResultKind::StrongStop {
                        stop = i;
                        break;
                    }
                }
                if archive {
                    assert!(target <= 161 && base < game.end);
                } else if !live && game.end <= target as usize {
                    assert_eq!(stop, game.end, "cut successful {}", game.group);
                }
                let saved = if live {
                    turns[base].ms - turns[stop].ms
                } else {
                    0.0
                };
                let (slack, remaining, visible) = if stop < base {
                    let o = &turns[stop].obs;
                    assert_eq!(tables.check(o, target, cfg), Ok(ResultKind::StrongStop));
                    (
                        i32::from(up[stop]) - i32::from(o.remaining),
                        o.remaining,
                        o.garbage_rows,
                    )
                } else {
                    (-1, 0, 0)
                };
                // Diagnostic outside timing. Separate visible-hole survivors
                // from a budget-limited wildcard run at the same exact spawn.
                let wild_check = if matches!(mode, Mode::Bag | Mode::Combo) && stop < base {
                    let verify = |mode| {
                        tables
                            .check(
                                &turns[stop].obs,
                                target,
                                Config {
                                    mode,
                                    nodes: cfg.nodes.max(20000),
                                    ..cfg
                                },
                            )
                            .unwrap()
                    };
                    let a = if mode == Mode::Combo {
                        verify(Mode::FragWild)
                    } else {
                        ResultKind::Open
                    };
                    let status = if a == ResultKind::StrongStop {
                        a
                    } else {
                        let b = verify(Mode::Wild);
                        if a == ResultKind::Limit && b == ResultKind::Open {
                            a
                        } else {
                            b
                        }
                    };
                    format!("{:?}", status)
                } else {
                    String::new()
                };
                println!(
                    "{},{},{},{},{},{},{},{},{},{},{:.3},{:.3},{:.3},{:.3},{},{},{},{:.3},{}",
                    id,
                    game.group,
                    turns.len(),
                    target,
                    format_args!("{:?}", mode),
                    base,
                    stop,
                    slack,
                    remaining,
                    visible,
                    base_ms,
                    game.startup,
                    saved,
                    us as f64 / 1000.,
                    calls,
                    limits,
                    visited,
                    peak as f64 / 1000.,
                    wild_check
                );
            }
        }
    }
}
