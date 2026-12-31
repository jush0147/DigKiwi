//! fresh_play NET WIDTH:CHANCE THREADS [LOCKS] < seeds     Whole 100L games of a player of study fresh in the real engine. ZONE and SCRATCH as in training.
//! One line a lock: seed, locks before, observation and decision as JSON, tab-separated; then `seed, end, rows, locks, seconds`.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{ai::exit::Net, decision::{Decision, Engine, Observation, Strategy}, Input, StackerExt};
use std::{convert::TryInto, fmt::Write, io::BufRead, sync::{atomic::{AtomicUsize, Ordering::Relaxed}, Arc}, time::Instant};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let seeds: Vec<u64> = std::io::stdin().lock().lines().map(|x| x.unwrap().trim().parse().unwrap()).collect();
    let net = Arc::new(Net::open(&a[0]));
    let (w, c) = a[1].split_once(':').unwrap();
    let solo = (w.parse().unwrap(), c.parse().unwrap());
    let most = a.get(3).map_or(400, |x| x.parse().unwrap());
    let next = AtomicUsize::new(0);
    std::thread::scope(|s| {
        for _ in 0..a[2].parse().unwrap() {
            s.spawn(|| {
                let mut engine = Engine::new(Strategy::WideV2).unwrap();
                engine.set_exit(net.clone(), Some(solo));
                while let Some(&seed) = seeds.get(next.fetch_add(1, Relaxed)) {
                    let mut st = Stacker::new(std::rc::Rc::new(Ruleset::jstris_180()), Config::jstris_100l(Some(seed)));
                    let (mut dug, mut locks, mut cpu, mut out) = (0u16, 0u16, 0., String::new());
                    while dug < 100 && locks < most {
                        let mut rows = [0u16; 20];
                        for ((i, j), _) in st.matrix() {
                            rows[i as usize] |= 1 << j;
                        }
                        let obs = Observation {
                            current: st.current_piece_type().unwrap(),
                            next: st.next().try_into().unwrap(),
                            hold: st.held(),
                            garbage_rows: st.garbage_rows() as u16,
                            remaining: 100 - dug,
                            locked: locks,
                            rows,
                        };
                        let t = Instant::now();
                        let d = engine.decide(&obs, None).unwrap();
                        cpu += t.elapsed().as_secs_f64();
                        if most == 400 && std::env::var("QUIET").is_err() || most < 400 {
                            writeln!(out, "{seed}\t{locks}\t{}\t{}", serde_json::to_string(&obs).unwrap(), serde_json::to_string(&d).unwrap()).unwrap()
                        }
                        let Decision::Play { mut inputs, .. } = d else { break };
                        assert_eq!(inputs.pop(), Some(Input::HD));
                        st.run(inputs);
                        dug += st.hard_drop().1 as u16;
                        locks += 1;
                        if dug < 100 && st.is_top_out() {
                            break;
                        }
                    }
                    print!("{out}{seed}\tend\t{dug}\t{locks}\t{cpu:.2}\n")
                }
            });
        }
    });
}
