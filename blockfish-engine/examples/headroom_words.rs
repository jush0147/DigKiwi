//! headroom_words NET [N] < lines of `headroom_boards`     What V2 Wide says under other settings about the same first locks, in rows; lower is better.
//! One line per board: seed, lock, then for each setting `name=word,word,..` in the order of the locks, NaN for a lock it dropped.
//! `vN` is the vote with 12 N futures (dice other than the player's own, but for `v0`, which is the player itself), `cut3` the vote of 384 with a
//! three times larger margin, `wide` the vote of 48 with beams four times as wide. `aN` plans every lock by itself in N futures and averages, with
//! nothing cut (with N given, only that one); `aN/M` cuts the loss against the best of these locks at M thousandths; `sd` is the spread of a384 between futures.
use blockfish::ai::{exit::{limit::Words, Net}, kite::Knobs};
use std::{io::BufRead, sync::Arc};

fn main() {
    let net = Arc::new(Net::open(&std::env::args().nth(1).unwrap()));
    let only: Option<usize> = std::env::args().nth(2).map(|x| x.parse().unwrap());
    let k = Knobs { worlds: 4, beams: 1, deeper: 0, margin: 1100, even: false, salt: 0, refine: 999, ..Default::default() };
    let dice = 0x2545f4914f6cdd1d;
    let more = |worlds| Knobs { worlds, salt: dice, ..k };
    let set = [("v0", k), ("v1", more(1)), ("v4", more(4)), ("v8", more(8)), ("v16", more(16)), ("v32", more(32)),
        ("cut3", Knobs { margin: 3300, ..more(32) }), ("wide", Knobs { beams: 4, ..more(4) })];
    let mut w = Words::new(&net, &set.map(|x| x.1));
    for l in std::io::stdin().lock().lines().map(|x| x.unwrap()) {
        let p: Vec<&str> = l.split('\t').collect();
        let tried: Vec<(u64, u8, bool)> = p[2].split(';').map(|x| {
            let v: Vec<&str> = x.split(',').collect();
            (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1")
        }).collect();
        let o = serde_json::from_str(p[3]).unwrap();
        let mut line = format!("{}\t{}", p[0], p[1]);
        let mut put = |name: &str, v: &[f64]| line += &format!("\t{name}={}", v.iter().map(|x| format!("{x:.4}")).collect::<Vec<_>>().join(","));
        let mean = |v: &[f64]| v.iter().sum::<f64>() / v.len() as f64;
        if let Some(n) = only {
            put(&format!("a{n}"), &w.apart(0, &o, &tried, n, dice ^ 1).iter().map(|v| mean(v)).collect::<Vec<_>>());
            println!("{line}");
            continue;
        }
        for (i, (name, _)) in set.iter().enumerate() {
            put(name, &w.ask(i, &o, &tried))
        }
        let a = w.apart(0, &o, &tried, 384, dice ^ 1);
        for n in [48, 96, 192, 384] {
            put(&format!("a{n}"), &a.iter().map(|v| mean(&v[..n])).collect::<Vec<_>>())
        }
        let best: Vec<f64> = (0..384).map(|f| a.iter().map(|v| v[f]).fold(f64::MAX, f64::min)).collect();
        for cut in [0.55, 1.1, 2.2] {
            put(&format!("a384/{}", cut * 1000.), &a.iter().map(|v| mean(&v.iter().zip(&best).map(|(x, b)| (x - b).min(cut)).collect::<Vec<_>>())).collect::<Vec<_>>())
        }
        put("sd", &a.iter().map(|v| (mean(&v.iter().map(|x| x * x).collect::<Vec<_>>()) - mean(v).powi(2)).max(0.).sqrt()).collect::<Vec<_>>());
        println!("{line}")
    }
}
