//! Paired complete 100L games through the real engine and rules.
//! exit_race SEEDS_FILE NET THREADS ARM.. where ARM is wide, net or solo:WIDTH:CHANCE
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{ai::exit::Net, decision::{Decision, Engine, Observation, Strategy}, Input, StackerExt};
use std::{convert::TryInto, sync::{atomic::{AtomicUsize, Ordering::Relaxed}, Arc}, time::Instant};

fn play(engine: &mut Engine, seed: u64) -> (u16, u16, f64) {
    let mut st = Stacker::new(std::rc::Rc::new(Ruleset::jstris_180()), Config::jstris_100l(Some(seed)));
    let (mut dug, mut locks, mut cpu) = (0u16, 0u16, 0.);
    while dug < 100 && locks < 400 {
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
        let Decision::Play { mut inputs, .. } = d else { break };
        assert_eq!(inputs.pop(), Some(Input::HD));
        st.run(inputs);
        dug += st.hard_drop().1 as u16;
        locks += 1;
        if dug < 100 && st.is_top_out() {
            break;
        }
    }
    (dug, locks, cpu)
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let seeds: Vec<u64> = std::fs::read_to_string(&a[0]).unwrap().split_whitespace().map(|x| x.parse().unwrap()).collect();
    let net = Net::new(false);
    net.load(&a[1]);
    let net = Arc::new(net);
    let arms = &a[3..];
    let next = AtomicUsize::new(0);
    println!("arm,seed,rows,pieces,seconds");
    std::thread::scope(|s| {
        for _ in 0..a[2].parse().unwrap() {
            s.spawn(|| {
                let mut engines: Vec<Engine> = arms.iter().map(|arm| {
                    let mut e = Engine::new(Strategy::WideV2).unwrap();
                    if arm != "wide" {
                        e.set_exit(net.clone(), arm.strip_prefix("solo:").map(|x| {
                            let (w, c) = x.split_once(':').unwrap();
                            (w.parse().unwrap(), c.parse().unwrap())
                        }));
                    }
                    e
                }).collect();
                loop {
                    let i = next.fetch_add(1, Relaxed);
                    if i >= seeds.len() * arms.len() { break }
                    let (seed, k) = (seeds[i / arms.len()], i % arms.len());
                    let (rows, pieces, secs) = play(&mut engines[k], seed);
                    println!("{},{},{},{},{:.3}", arms[k], seed, rows, pieces, secs);
                }
            });
        }
    });
}
